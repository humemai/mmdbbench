"""Only the test with the most clients is calibrated; the other client counts take its peak and wall time (#1351). Stub children on a virtual clock."""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _d in (HERE, os.path.join(HERE, "table_lanes")):
    if _d not in sys.path:
        sys.path.insert(0, _d)

import client_runner  # noqa: E402
import mixed_pass as mp  # noqa: E402
import shared_queue as sq  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402
from test_table_lanes import _FakeClock, _fake_children  # noqa: E402


def test_a_count_takes_the_figure_of_a_larger_count_only():
    cells = [f"a/q.{n}clients@-" for n in (1, 2, 4)] + ["a/q@-", "a/q.4clients@-~aa"]
    assert sq.calibration_cell(cells[0], cells) == cells[2]
    assert sq.calibration_cell(cells[0], cells, exclude={cells[2]}) == cells[1]
    assert sq.calibration_cell(cells[3], cells) == cells[3]
    assert sq.borrow_calibration({cells[2]: 7}, cells) == {c: 7 for c in cells[:3]}
    assert sq.borrow_calibration({cells[0]: 7}, cells) == {cells[0]: 7}
    # a 4-client test with a solo peak is not calibrated, so the largest one that needs a run stands for the rest
    schedule = {
        "peak_source": {cells[0]: "cap", cells[1]: "cap", cells[2]: "solo"},
        "needed": dict.fromkeys(cells[:3], 3),
    }
    schedule["peaks_mb"] = dict.fromkeys(cells[:3], 100)
    ctx = {"work": "/nonexistent", "run_name": "t"}
    assert driver.calibration_todo(ctx, None, schedule, dict.fromkeys(cells)) == [cells[1]]
    assert sq.borrow_calibration({cells[1]: 5, cells[2]: 7}, cells)[cells[0]] == 7


def test_one_calibration_run_serves_all_client_counts(tmp_path, monkeypatch):
    def mk(w):
        return {"backend": "duckdb", "lane": "table_olap", "scale": "tpch_small", "workload": w, "query": w,
                "durability_class": "-"}  # fmt: skip

    cells = [mk(client_runner.with_clients("q00", n)) for n in (1, 2, 4)]
    ids = [core.cell_id(c) for c in cells]
    schedule = core.build_schedule(core.plan_stats([], ids, 1.0))
    work = tmp_path / "table"
    (work / "store" / "duckdb").mkdir(parents=True)
    ctx = {"work": str(work), "data_root": str(tmp_path), "mem_gb": 1, "solo_cpus": "0-11", "claim_cpus": "0-11",
           "nice": None, "run_name": "t", "queue": {}, "no_cgroup": True}  # fmt: skip
    lane = mp.Lane("table", ctx, schedule, cells)

    clock = _FakeClock()
    _fake_children(monkeypatch, clock, {c["query"]: 0.4 for c in cells})
    stub = driver.subprocess.Popen
    started = []

    def child(cmd, stdout=None, **k):
        started.append(json.loads(cmd[cmd.index("--cell-json") + 1])["workload"])

        class Out:
            def write(self, text):
                row = json.loads(text[4:])
                row.update(cgroup_peak_mib=100.0)
                stdout.write("ROW " + json.dumps(row) + "\n")

            def flush(self):
                stdout.flush()

        return stub(cmd, stdout=Out(), **k)

    monkeypatch.setattr(driver.subprocess, "Popen", child)
    monkeypatch.setattr(driver, "run_peak_mib", lambda row: 100.0)
    cfg = sq.QueueConfig(3, 2, "0-5", 56 * 1024, 100)
    peaks = mp.calibrate_all([lane], cfg, log=lambda *_: None, part="clients")["table"]
    assert started == ["q00.4clients"]
    assert {c: v for c, v in peaks.items() if not sq.is_copy(c)} == {c: 100.0 for c in ids}
    assert list(json.load(open(work / "peaks.json"))) == [ids[2]]  # the file holds what was measured
    mp.calibrate_all([lane], cfg, log=lambda *_: None, part="clients")  # a restart has nothing left to run
    assert started == ["q00.4clients"]
    # the next plan gives every count the measured wall time, so none keeps the placeholder
    stats = core.calibration_stats(core.read_rows(os.path.join(work, "rows.jsonl")))
    assert list(stats) == [ids[2]]
    walls = {s["id"]: s["wall"] for s in core.plan_stats([], ids, 1.0, calibration=stats)}
    assert walls == {c: stats[ids[2]]["wall"] for c in ids} and core.FALLBACK_WALL_S not in walls.values()


def test_the_vector_lane_calibrates_the_most_clients_and_lends_its_figures(tmp_path):
    from test_mixed_pass import cfg, make_vector_lane

    v = make_vector_lane(tmp_path)
    cells = [client_runner.with_clients("sqlite_vec1/sift1m", n) for n in (1, 2, 4)]
    v.sched["cells"] = cells
    os.makedirs(tmp_path / "vout", exist_ok=True)
    assert list(v.calibration_plan(cfg())) == [cells[2]]
    (tmp_path / "vout" / "rows_CALIBRATION.jsonl").write_text(
        json.dumps({"exec_id": "e", "outcome": "answered"}) + "\n"
    )
    rec = {"cell": cells[2], "exec_id": "e", "job": "c0", "start": 10.0, "end": 90.0}
    (tmp_path / "vout" / "queue_CALIBRATION.jsonl").write_text(json.dumps(rec) + "\n")
    with open(v.peaks_path, "w") as fh:
        json.dump({cells[2]: 500.0}, fh)
    assert v.read_peaks() == {c: 500.0 for c in cells}
    assert v.calibration_walls() == {cells[2]: 80.0}
    v.sched.update(cells=cells, control={"cell": cells[2], "copy": cells[2] + "@aa"}, needed=3)
    assert {c: x["wall"] for c, x in v.items(v.read_peaks(), cfg())[0].items()} == {
        c: 80.0 for c in [*cells, cells[2] + "@aa"]
    }
    assert v.calibration_plan(cfg()) == {} and v.missing_peaks(v.read_peaks()) == []
