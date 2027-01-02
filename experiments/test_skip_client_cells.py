"""A database whose test without a client count failed is not run with 1, 2, or 4 clients (#1351). Stub children on a virtual clock."""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _d in (HERE, os.path.join(HERE, "table_lanes")):
    if _d not in sys.path:
        sys.path.insert(0, _d)

import client_runner  # noqa: E402
import mixed_pass as mp  # noqa: E402
import run_payload  # noqa: E402
import shared_queue as sq  # noqa: E402
import table_analyze  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402
from test_table_lanes import _FakeClock, _fake_children  # noqa: E402


def test_the_id_of_the_test_without_a_client_count():
    assert sq.without_clients("a/table_olap/s/q01.4clients@-") == "a/table_olap/s/q01@-"
    assert sq.without_clients("a/table_olap/s/q01.4clients@-~aa") == "a/table_olap/s/q01@-"
    assert sq.without_clients("humemdb/sift1m.2clients@aa") == "humemdb/sift1m"
    assert sq.without_clients("a/table_olap/s/q01@-") is None


def test_the_client_tests_of_a_failed_test_are_recorded_without_running(tmp_path, monkeypatch):
    # what the test without a client count does; its client tests answer
    plain = {"q00": "wrong", "q01": "over cap", "q02": "out of memory", "q03": "answered", "q04": "error"}

    def mk(w):
        return {"backend": "duckdb", "lane": "table_olap", "scale": "tpch_small", "workload": w, "query": w,
                "durability_class": "-"}  # fmt: skip

    cells = [mk(w) for q in plain for w in (q, *(client_runner.with_clients(q, n) for n in (1, 2, 4)))]
    stats = [
        {"id": core.cell_id(c), "rss": 200.0, "io_rate": float(i), "cores": 1.0, "heat": 1.0, "wall": 0.5}
        for i, c in enumerate(cells)
    ]
    work = tmp_path / "table"
    (work / "store" / "duckdb").mkdir(parents=True)
    ctx = {"work": str(work), "data_root": str(tmp_path), "mem_gb": 1, "solo_cpus": "0-11", "claim_cpus": "0-11",
           "nice": None, "run_name": "t", "queue": {}, "no_cgroup": True}  # fmt: skip
    lane = mp.Lane("table", ctx, core.build_schedule(stats), cells)

    clock = _FakeClock()
    _fake_children(monkeypatch, clock, {c["query"]: 0.4 for c in cells})
    stub = driver.subprocess.Popen
    started = []

    def child(cmd, stdout=None, **k):
        cell = json.loads(cmd[cmd.index("--cell-json") + 1])
        started.append(cell["workload"])
        outcome = plain.get(cell["workload"], "answered")

        class Out:
            def write(self, text):
                row = json.loads(text[4:])
                row.update(outcome=outcome)
                stdout.write("ROW " + json.dumps(row) + "\n")

            def flush(self):
                stdout.flush()

        return stub(cmd, stdout=Out(), **k)

    monkeypatch.setattr(driver.subprocess, "Popen", child)
    cfg = sq.QueueConfig(3, 2, "0-5", 56 * 1024, 100)
    mixed = str(tmp_path / "mixed")
    logs = []
    mp.mixed_pass([lane], cfg, mixed, part="one", pass_id="p", log=logs.append)
    assert not [w for w in started if "clients" in w]
    started.clear()
    res = mp.mixed_pass([lane], cfg, mixed, part="clients", pass_id="p", log=logs.append)
    assert not res["short"]
    ran = {client_runner.split(w)[0] for w in started}
    assert ran == {"q03", "q04"}  # an errored run is not the database's recorded failure, so its client tests run
    mp.mixed_pass([lane], cfg, mixed, part="clients", pass_id="p", log=logs.append)  # a restart writes no second row
    rows = core.read_rows(os.path.join(work, "rows.jsonl"))
    static = [r for r in rows if r["mode"] == "static"]
    copies = [r for r in static if r.get("aa_copy")]  # the A/A controls of the client counts are q00's
    assert (
        len(copies) == 3 and len(static) - len(copies) == 9 and all(r["host"] and r["harness_commit"] for r in static)
    )

    monkeypatch.setattr(table_analyze, "PASS_ID", "p")
    verdicts = table_analyze.verdicts(rows, lane.schedule["classes"], lane.schedule)["cells"]
    for q, outcome in list(plain.items())[:3]:
        for n in (1, 2, 4):
            cell = verdicts[f"duckdb/table_olap/tpch_small/{q}.{n}clients@-"]
            assert cell["outcome"] == outcome and not cell["short"] and cell["n_valid"] == 0
            assert cell["not_run_after"] == f"duckdb/table_olap/tpch_small/{q}@-"
            assert run_payload.runs_stat(cell) == {"text": "0, " + run_payload.NOT_RUN_REMARK}
    assert verdicts["duckdb/table_olap/tpch_small/q03.4clients@-"]["outcome"] == "answered"
    controls = table_analyze.verdicts(rows, lane.schedule["classes"], lane.schedule)
    assert len(controls["aa_clients"]) == len(lane.schedule["aa_clients"]) == 3  # none disappears


def test_a_wrong_answer_of_the_copy_wins_over_the_tests_own_outcome():
    class Lane:
        def have_settled(self, cells, pass_id):
            return {"a/q@-": "over cap", "a/q@-~aa": "wrong", "v/d": "out of memory", "v/d@aa": "wrong"}

    got = mp.failed_without_clients(Lane(), ["a/q.4clients@-", "v/d.2clients"], "p")
    assert [outcome for outcome, _ in got.values()] == ["wrong", "wrong"]


def test_a_wrong_answer_of_the_copy_still_wins_over_the_clients_above():
    cells = [f"l|b/q.{n}clients@-" for n in (1, 2)] + ["l|b/q.1clients@-~aa"]
    jobs = [{"job": f"j{r}{i}", "cell": c, "rep": r, "block": 1} for r in (1, 2, 3) for i, c in enumerate(cells)]
    ends = {cells[0]: "over cap", cells[2]: "wrong"}

    class Done:
        def __init__(self, ticks):
            self.ticks = ticks

        def poll(self):
            self.ticks -= 1
            return 0 if self.ticks < 0 else None

    def finish(job, proc, rec):
        rec["figure"] = None
        rec["settled"] = ends[job["cell"]]
        if job["cell"] == cells[2]:
            rec["twin"] = cells[0]

    res = sq.run_queue(
        sq.QueueConfig(3, 2, "0-5", 56 * 1024, 100), {"needed": dict.fromkeys(cells, 3), "jobs": jobs, "seed": 0},
        dict.fromkeys(cells, 100.0), lambda job, cpus, need: Done(5 if job["cell"] == cells[2] else 0), finish,
        sleep=lambda s: None, log=lambda *_: None, carry_up=True,
    )  # fmt: skip
    assert res["carried"][cells[1]][0] == "wrong"


def test_a_vector_cell_that_was_not_run_shows_the_failure(tmp_path, capsys, monkeypatch):
    from test_mixed_pass import make_vector_lane

    v = make_vector_lane(tmp_path)
    os.makedirs(tmp_path / "vout", exist_ok=True)
    v.mixed_work, v.pass_id = str(tmp_path), "p"
    cell = "sqlite_vec1/sift1m"
    for _ in range(2):  # a restart writes no second row
        v.record_not_run({cell: ("out of memory", "sqlite_vec1/other")}, "p")
    assert len(v.vm.read_rows(v.rows_path)) == 1
    v.analyze()
    out = json.loads(capsys.readouterr().out)["cells"][cell]
    assert out["outcome"] == "out of memory" and out["not_run_after"] == "sqlite_vec1/other" and out["censored"]
    assert v.have_settled([cell], "p") == {} and v.have([cell], "p") == {}


def test_a_failure_with_fewer_clients_travels_up_in_a_permuted_queue():
    cells = [f"l|b/q.{n}clients@-" for n in (1, 2, 4)] + [f"l|b/w.{n}clients@-" for n in (1, 2, 4)]
    cells.append("l|b/q.4clients@-~aa")
    jobs = [{"job": f"j{r}{i}", "cell": c, "rep": r, "block": 1} for r in (1, 2, 3) for i, c in enumerate(cells[::-1])]
    queue = {"needed": dict.fromkeys(cells, 3), "jobs": jobs, "seed": 0}
    started, clock = [], [0.0]

    class Done:
        def poll(self):
            return 0

    def start(job, cpus, need):
        started.append((job["cell"], job["rep"]))
        return Done()

    def finish(job, proc, rec):
        rec["figure"] = 1.0
        if job["cell"] == cells[1] and job["rep"] == 2:  # the 2-client test fails on its second run
            rec["settled"] = "out of memory"
        # a run that ended at a booked limit below the full one is due again and carries nothing
        if job["cell"] == cells[3] and job["rep"] == 1 and rec["need_mb"] < 900:
            return f"{sq.MEMORY_END_PREFIX}: killed"

    peaks = dict.fromkeys(cells, 100.0)
    res = sq.run_queue(
        sq.QueueConfig(3, 2, "0-5", 56 * 1024, 100), queue, peaks, start, finish,
        clock=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + s), log=lambda *_: None,
        full_mb=dict.fromkeys(cells, 900), carry_up=True,
    )  # fmt: skip
    ran = [c for c, _ in started]
    assert ran.count(cells[0]) == 3 and ran.count(cells[1]) == 2
    assert cells[2] not in ran and cells[6] not in ran  # neither the 4-client test nor its copy
    assert res["carried"] == {cells[2]: ("out of memory", cells[1]), cells[6]: ("out of memory", cells[1])}
    assert [ran.count(c) for c in cells[3:6]] == [4, 3, 3]  # the run due again at the full limit, and no skip
    assert not res["short"]
    # a count starts only after the smaller ones are done
    assert max(i for i, c in enumerate(ran) if c == cells[3]) < ran.index(cells[4])


def test_the_overview_names_what_a_database_did_not_run():
    cells = {
        f"b/{n}": {"backend": "b", "workload": f"q01.{n}clients", "lane": "table_olap", "scale": "tpch_small"}
        for n in (2, 4)
    }
    found = {c: {"not_run_after": "x"} for c in cells}
    got = run_payload.not_run_sentences(
        "table", "table-olap", [("b", "B", "server"), ("c", "C", "server")], cells, found
    )
    assert len(got) == 1 and got[0].startswith("B, not run: ") and "2 clients" in got[0] and "4 clients" in got[0]
