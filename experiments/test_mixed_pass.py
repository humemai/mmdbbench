"""mixed_pass: one plan and one shared queue over the cells of several lanes (humemai/mmdbbench#588). Fake children on a virtual clock; nothing timed."""

import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(HERE, "table_lanes")
for _d in (HERE, TL, os.path.join(HERE, "lifecycle_lane")):
    if _d not in sys.path:
        sys.path.insert(0, _d)

import mixed_pass as mp  # noqa: E402
import shared_queue as sq  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402
from test_shared_queue import Clock, FakeProc  # noqa: E402
from test_table_lanes import _FakeClock, _fake_children  # noqa: E402


def make_lane(tmp_path, name, backend, prefix, n_cells, rss, setup=None, store=True):
    def mk(q):
        return {
            "backend": backend,
            "lane": "table_olap",
            "scale": "tpch_small",
            "workload": q,
            "query": q,
            "durability_class": "-",
        }

    cs = [mk(f"{prefix}{i:02d}") for i in range(n_cells)]
    st = [
        {"id": core.cell_id(c), "rss": rss, "io_rate": float(i), "cores": 1.0, "heat": 1.0, "wall": 0.5}
        for i, c in enumerate(cs)
    ]
    work = tmp_path / name
    work.mkdir()
    if store:  # the loaded store of the backend, which a pass finds on disk (#669)
        (work / "store" / backend).mkdir(parents=True)
    ctx = {
        "work": str(work),
        "data_root": str(tmp_path),
        "mem_gb": 1,
        "solo_cpus": "0-11",
        "claim_cpus": "0-11",
        "nice": None,
        "run_name": "t",
        "queue": {},
        "no_cgroup": True,
    }
    return mp.Lane(name, ctx, core.build_schedule(st), cs, setup), cs


@pytest.fixture(autouse=True)
def fixed_temperature(monkeypatch):
    """The vector lane's queue waits for a cool package before it starts; on a hot machine that wait is 15 minutes, so these tests read a fixed one."""
    from vector_lane import queue_run

    real = queue_run.queue_hooks

    def hooks(*a, **k):
        return real(*a, gate=lambda: (True, 40.0), temp_now=lambda: 40.0, **k)

    monkeypatch.setattr(queue_run, "queue_hooks", hooks)


def cfg(n=3, budget_gb=56, margin=100):
    return sq.QueueConfig(n, 2, f"0-{2 * n - 1}", int(budget_gb * 1024), margin)


def test_one_client_plan_shares_all_eight_performance_cores_between_four_workers(tmp_path, monkeypatch):
    from test_worker_sets import fake_host

    fake_host(monkeypatch, tmp_path, [(c,) for c in range(20)], {"cpu_core": "0-7", "cpu_atom": "8-19"})
    lane, _ = make_lane(tmp_path, "table", "sqlite", "b", 8, 300.0)
    monkeypatch.setattr(mp, "load_lane", lambda _: lane)
    args = ["plan", "--work", str(tmp_path), "--lane", "table=stub", "--budget-gb", "57", "--margin-mb", "1024"]
    assert mp.main(args + ["--part", "one"]) == 0
    queue = json.loads((tmp_path / "queue_mixed.json").read_text())
    config = queue["config"]
    assert queue["n_workers"] == config["slots"] == 4
    assert config["placement"] == "0-7" and config["share"] == 2


def test_every_cell_of_every_lane_is_planned_the_same_number_of_times_with_a_copy_per_modality(tmp_path):
    a, _ = make_lane(tmp_path, "document", "duckdb", "a", 8, 200.0)
    b, _ = make_lane(tmp_path, "table", "sqlite", "b", 6, 300.0)
    queue, solo = mp.merge([a, b], cfg())
    assert solo == {} and sq.check_queue(queue) == []
    per = {}
    for j in queue["jobs"]:
        per.setdefault(j["cell"], []).append(j["rep"])
    for ln in (a, b):
        queued = [c for c in ln.schedule["needed"]]
        assert ln.schedule["aa"]["copy"] in queued  # an A/A copy in every modality
        for c in queued:
            k = mp.key(ln.name, c)
            need = ln.schedule["needed"][c]
            assert sorted(per[k])[:need] == list(range(1, need + 1))  # the lane's own number of runs
            assert len(per[k]) == need + sq.spares_for(need)  # plus the spares, as one lane's queue
            assert queue["modalities"][k] == ln.name
    assert set(per) == {mp.key(ln.name, c) for ln in (a, b) for c in ln.schedule["needed"]}
    # the two lanes' cell ids stay apart, and both modalities are in the one permutation
    assert {mp.split_key(j["cell"])[0] for j in queue["jobs"][:12]} == {"document", "table"}


def test_the_same_cell_id_in_two_lanes_is_two_cells(tmp_path):
    a, _ = make_lane(tmp_path, "document", "duckdb", "q", 6, 200.0)
    b, _ = make_lane(tmp_path, "table", "duckdb", "q", 6, 200.0)
    queue, _ = mp.merge([a, b], cfg())
    assert len(queue["needed"]) == 2 * len(a.schedule["needed"])


def test_modality_is_one_more_balance_term_of_the_neighbour_score():
    cells = [f"a{i}" for i in range(3)] + [f"b{i}" for i in range(3)]
    mods = {c: c[0] for c in cells}
    segregated = [(c, 1) for c in cells]  # three workers: a0 a1 a2 together, then b0 b1 b2 together
    mixed = [(c, 1) for c in ("a0", "b0", "a1", "b1", "a2", "b2")]
    dur = dict.fromkeys(cells, 1.0)

    def term(order):  # what the modality term adds to the imbalance of this order
        return sq.neighbour_score(order, 3, dur, modalities=mods)[1] - sq.neighbour_score(order, 3, dur)[1]

    assert term(mixed) < term(segregated)  # 16 against 24: the interleaved order meets both modalities
    assert sq.neighbour_score(mixed, 3, dur, modalities=None) == sq.neighbour_score(mixed, 3, dur)  # no map, no term
    q = sq.build_queue(cells, 3, seed=3, tries=60, durations=dur, modalities=mods)
    assert q["modalities"] == mods and sq.check_queue(q) == []


def test_memory_is_admitted_across_modalities_against_one_budget(tmp_path):
    a, _ = make_lane(tmp_path, "vector", "duckdb", "a", 6, 5000.0)  # heavy
    b, _ = make_lane(tmp_path, "table", "sqlite", "b", 6, 1000.0)  # light
    c = cfg(
        n=4, budget_gb=11, margin=0
    )  # 11264 MiB: two heavy (10000) never fit beside each other with a light one, one heavy plus lights do
    queue, solo = mp.merge([a, b], c)
    assert solo == {}
    clk, running, peak_used, kinds = Clock(), [], [0], set()
    needs = queue["peaks_mb"]

    def start(job, cpus, need):
        assert need == needs[job["cell"]]
        running.append(job["cell"])
        kinds.add(mp.split_key(job["cell"])[0])
        return FakeProc(clk, 1.0)

    # the concurrent need at every start is read from the run records
    res = sq.run_queue(
        c, queue, needs, start, lambda *_: None, clock=clk.now, sleep=clk.sleep, poll_s=0.01, log=lambda *_: None
    )
    assert not res["short"] and kinds == {"vector", "table"}
    recs = res["records"]
    for r in recs:
        used = sum(o["need_mb"] for o in recs if o["t0"] <= r["t0"] < o["t1"])
        assert used <= c.budget_mb
        peak_used[0] = max(peak_used[0], used)
    assert peak_used[0] > 5000  # heavy and light cells really ran side by side


def test_a_cell_above_the_one_budget_stays_solo_in_its_lane(tmp_path):
    a, _ = make_lane(tmp_path, "document", "duckdb", "a", 6, 200.0)
    b, _ = make_lane(tmp_path, "table", "sqlite", "b", 6, 70000.0)
    queue, solo = mp.merge([a, b], cfg(budget_gb=56))
    assert {mp.split_key(k)[0] for k in solo} == {"table"} and len(solo) == len(b.schedule["needed"])
    assert {mp.split_key(k)[0] for k in queue["needed"]} == {"document"}


def test_two_lanes_with_different_seeds_need_an_explicit_seed(tmp_path):
    a, _ = make_lane(tmp_path, "document", "duckdb", "a", 6, 200.0)
    b, _ = make_lane(tmp_path, "table", "sqlite", "b", 6, 200.0)
    b.schedule["seed"] += 1
    with pytest.raises(sq.QueueError, match="seed"):
        mp.merge([a, b], cfg())
    assert mp.merge([a, b], cfg(), seed=5)[0]["seed"] == 5


def test_a_mixed_pass_with_stub_children_scores_rows_in_every_modality(tmp_path, monkeypatch):
    setups = []
    a, ca = make_lane(tmp_path, "document", "duckdb", "a", 8, 200.0, setup=lambda: setups.append("document"))
    b, cb = make_lane(tmp_path, "table", "sqlite", "b", 6, 300.0, setup=lambda: setups.append("table"))
    clock = _FakeClock()
    _fake_children(monkeypatch, clock, {c["query"]: 0.4 + 0.1 * i for i, c in enumerate(ca + cb)})
    work = tmp_path / "mixed"
    res = mp.mixed_pass([a, b], cfg(), str(work), log=lambda *_: None)
    assert not res["short"] and not res["broken"]
    q = json.load(open(work / "queue_mixed.json"))
    assert q["problems"] == [] and q["lanes"] == ["document", "table"] and q["config"]["budget_mb"] == 56 * 1024
    assert {"document", "table"} <= set(setups)  # each lane's harness globals were put in place for its own runs
    for ln in (a, b):
        rows = core.read_rows(os.path.join(ln.ctx["work"], "rows.jsonl"))  # each modality's own rows file
        par = [r for r in rows if r["mode"] == "parallel"]
        assert len(par) > 0  # scored rows in this modality
        assert {r["modality"] for r in par} == {ln.name} and all(r["mixed_pass"] and r["valid"] for r in par), [
            (r.get("mixed_pass"), r["valid"], r.get("invalid_reason"))
            for r in par
            if not (r.get("mixed_pass") and r["valid"])
        ][:3]
        valid = {}
        for r in par:
            valid[core.row_key(r)] = valid.get(core.row_key(r), 0) + 1
        assert all(valid.get(c, 0) >= 3 for c in ln.schedule["needed"]) and valid.get(ln.schedule["aa"]["copy"], 0) >= 3
        assert any(r.get("aa_copy") for r in par)
        assert all({"overlaps", "busy_fraction", "worker", "need_mb", "n_workers"} <= set(r) for r in par)
    # the neighbours of a run are named with their lane, so a document run recorded table neighbours
    docs = core.read_rows(os.path.join(a.ctx["work"], "rows.jsonl"))
    assert any(o["cell"].startswith("table|") for r in docs for o in r["overlaps"])
    # never two runs of one cell at once
    for ln in (a, b):
        par = [r for r in core.read_rows(os.path.join(ln.ctx["work"], "rows.jsonl")) if r["mode"] == "parallel"]
        for x in par:
            for y in par:
                if x is not y and core.row_key(x) == core.row_key(y):
                    assert x["t1"] <= y["t0"] or y["t1"] <= x["t0"]


def test_a_lane_without_parallel_lane_is_refused(tmp_path):
    p = tmp_path / "x_cli.py"
    p.write_text("def parser():\n    raise SystemExit\n")
    with pytest.raises(sq.QueueError, match="parallel_lane"):
        mp.load_lane(f"x={p} parallel")


def test_the_table_lane_puts_its_own_registration_back_after_another_lane_family_changed_it():
    import table_cli

    saved = (core.HARNESS, list(core.LANES), list(core.OLTP_LANES), driver.CLI)
    try:
        core.HARNESS = "other_lane/1"
        core.use_lanes(("other",), ("other",))
        table_cli.setup()
        assert (core.HARNESS, tuple(core.LANES), tuple(core.OLTP_LANES)) == core.DEFAULTS
        assert driver.CLI == os.path.abspath(table_cli.__file__)
    finally:
        core.HARNESS = saved[0]
        core.use_lanes(saved[1], saved[2])
        driver.CLI = saved[3]


def _par_row(cid, i, mixed=None, run="t"):
    r = {
        "mode": "parallel",
        "role": "data",
        "valid": True,
        "outcome": "answered",
        "run": run,
        "backend": cid.split("/")[0],
        "lane": cid.split("/")[1],
        "scale": cid.split("/")[2],
        "workload": cid.split("/")[3].split("@")[0],
        "durability_class": "-",
        "t0": float(i),
        "t1": i + 0.5,
        "metrics": {"median_ms": 1.0 + i},
    }
    if mixed:
        r["mixed_pass"] = mixed
    return r


def test_resume_and_analysis_count_only_the_rows_of_their_own_pass(tmp_path):
    import table_analyze as analyze

    cid = "duckdb/table_olap/tpch_small/a00@-"
    rows_path = tmp_path / "rows.jsonl"
    for i in range(3):  # three per-lane rows and two of the mixed pass, one run name
        core.append_row(str(rows_path), _par_row(cid, i))
    for i in range(3, 5):
        core.append_row(str(rows_path), _par_row(cid, i, mixed="mixed-document+table-t"))
    core.append_row(str(rows_path), _par_row(cid, 5, mixed="mixed-other-t"))  # another mixed pass
    ctx = {"work": str(tmp_path), "run_name": "t"}
    assert driver.have_valid(ctx, {cid}) == {cid: 3}
    assert driver.have_valid(ctx, {cid}, mixed_pass="mixed-document+table-t") == {cid: 2}
    assert driver.have_valid(ctx, {cid}, mixed_pass="mixed-none") == {}
    rows = core.read_rows(str(rows_path))
    try:
        analyze.PASS_ID = None
        assert analyze.verdicts(rows)["cells"][cid]["n_valid"] == 3
        analyze.PASS_ID = "mixed-document+table-t"
        assert analyze.verdicts(rows)["cells"][cid]["n_valid"] == 2
    finally:
        analyze.PASS_ID = None


def test_a_restart_of_the_mixed_pass_resumes_from_its_own_rows_and_not_from_the_lane_pass(tmp_path, monkeypatch):
    a, ca = make_lane(tmp_path, "document", "duckdb", "a", 6, 200.0)
    b, cb = make_lane(tmp_path, "table", "sqlite", "b", 6, 300.0)
    for c in ca[:1]:  # five valid per-lane rows of the same run name: they must not shorten the mixed pass
        for i in range(5):
            core.append_row(os.path.join(a.ctx["work"], "rows.jsonl"), _par_row(core.cell_id(c), i))
    clock = _FakeClock()
    _fake_children(monkeypatch, clock, {c["query"]: 0.4 + 0.1 * i for i, c in enumerate(ca + cb)})
    mp.mixed_pass([a, b], cfg(), str(tmp_path / "m"), log=lambda *_: None)
    rows = core.read_rows(os.path.join(a.ctx["work"], "rows.jsonl"))
    mixed = [r for r in rows if r.get("mixed_pass") == mp.default_pass_id([a, b])]
    first = core.cell_id(ca[0])
    assert (
        sum(1 for r in mixed if core.row_key(r) == first and r["valid"]) >= 3
    )  # the cell was run again for its own 3: the five rows of the lane pass do not count
    n = len(rows)
    mp.mixed_pass([a, b], cfg(), str(tmp_path / "m"), log=lambda *_: None)  # a restart: nothing short, nothing repeated
    assert len(core.read_rows(os.path.join(a.ctx["work"], "rows.jsonl"))) == n


def test_every_lane_labels_its_containers_with_the_one_label_the_driver_recognizes():
    import re

    import lifecycle_served

    assert lifecycle_served.LABEL == tl_label()
    seen = {}
    for root, _, files in os.walk(HERE):
        if "results" in root.split(os.sep) or "fixtures" in root.split(os.sep):
            continue
        for f in files:
            if f.endswith(".py") and not f.startswith("test_"):
                for m in re.finditer(r"mmdb\.[a-z_]+=1", open(os.path.join(root, f), encoding="utf-8").read()):
                    seen.setdefault(m.group(0), []).append(f)
    assert set(seen) == {tl_label()}, (
        seen
    )  # no lane (document, time series, text, key-value, cross model, lifecycle) has a label of its own


def tl_label():
    import table_engines

    return table_engines.LABEL


@pytest.mark.parametrize("unit", ["", "study.service"])
def test_foreign_check_reads_the_cache_helper_and_servers_in_one_snapshot(monkeypatch, unit):
    import lifecycle_served

    assert lifecycle_served.LABEL == tl_label()
    monkeypatch.setenv("HUMEMOPS_JOB", unit)
    calls = []

    def snapshot(*args):
        calls.append(args)
        assert args[:2] == ("ps", "--format")
        if unit:
            assert "humemops.job" in args[2]
            return [f"server|{unit}", f"helper|{unit}", "other|", "different|other.service"]
        assert "mmdb.table_lanes" in args[2]
        return ["server|1", "helper|1", "other|"]

    monkeypatch.setattr(driver, "_docker_lines", snapshot)
    assert driver.foreign_containers() == (["other", "different"] if unit else ["other"])
    assert len(calls) == 1


def test_a_wrapper_package_variable_replaces_its_default_in_deps_and_the_start_check(tmp_path, monkeypatch):
    (tmp_path / "run_ab.sh").write_text(
        'cli() { uv run --with duckdb==2.0.1 --with "${KV_PKG_655:-no-such-default-655==1}" python "$CLI" "$@"; }\n'
    )
    cli = str(tmp_path / "x_cli.py")
    monkeypatch.delenv("KV_PKG_655", raising=False)
    assert mp.wrapper_deps(cli) == ["duckdb==2.0.1", "no-such-default-655==1"]
    monkeypatch.setenv("KV_PKG_655", "")  # set but empty: the default stays
    assert mp.wrapper_deps(cli) == ["duckdb==2.0.1", "no-such-default-655==1"]
    monkeypatch.setenv("KV_PKG_655", "pytest==9")
    assert mp.wrapper_deps(cli) == ["duckdb==2.0.1", "pytest==9"]
    lane = mp.Lane("x", {}, {"seed": 1, "needed": {}, "cells": {}}, [], deps=mp.wrapper_deps(cli)[1:])
    mp.check_env([lane])  # the override is installed here, the default is not: no refusal
    monkeypatch.delenv("KV_PKG_655")
    with pytest.raises(sq.QueueError, match="no-such-default-655"):
        mp.check_env([mp.Lane("x", {}, {"seed": 1, "needed": {}, "cells": {}}, [], deps=mp.wrapper_deps(cli)[1:])])


def test_the_environment_is_derived_from_the_lane_wrappers_and_checked_before_the_pass(tmp_path):
    import shared_queue

    doc = mp.wrapper_deps(os.path.join(HERE, "document_lanes", "document_cli.py"))
    kv = mp.wrapper_deps(os.path.join(HERE, "key_value_lane", "key_value_cli.py"))
    assert (
        "duckdb==2.0.1" in doc and "psycopg[binary]==3.3.11" in doc and "arcadedb==26.12.1.post1" in kv
    )  # the ${VAR:-default} form
    assert mp.wrapper_deps(str(tmp_path / "x_cli.py")) == []
    assert mp.union_deps({"d": ["duckdb==2.0.1", "numpy==2.6.0"], "t": ["duckdb==2.0.1"]}) == [
        "duckdb==2.0.1",
        "numpy==2.6.0",
    ]
    with pytest.raises(
        shared_queue.QueueError, match=r"arcadedb-jvm==26\.11\.1 \(d\).*arcadedb-jvm==26\.11\.1\.post4 \(c\)"
    ):
        mp.union_deps({"d": ["arcadedb-jvm==26.11.1"], "c": ["arcadedb-jvm==26.11.1.post4"]})
    lane = mp.Lane(
        "x",
        {"work": str(tmp_path), "run_name": "t"},
        {"seed": 1, "needed": {}, "cells": {}},
        [],
        deps=["no-such-pkg-588==1"],
    )
    with pytest.raises(shared_queue.QueueError, match="no-such-pkg-588"):
        mp.check_env([lane])
    mp.check_env(
        [
            mp.Lane(
                "y",
                {"work": str(tmp_path), "run_name": "t"},
                {"seed": 1, "needed": {}, "cells": {}},
                [],
                deps=[
                    f"pytest=={pytest.__version__}"
                ],  # a lane's package carries its version (#873); the check reads what is installed
            )
        ]
    )


def test_the_pass_id_keeps_which_run_name_each_lane_had_and_ignores_lane_order(tmp_path):
    def lanes_of(runs):
        out = []
        for name, run in runs:
            ln, _ = make_lane(tmp_path, f"{name}-{run}-{len(list(tmp_path.iterdir()))}", "duckdb", "a", 6, 200.0)
            ln.name, ln.ctx["run_name"] = name, run
            out.append(ln)
        return out

    one = mp.default_pass_id(lanes_of([("document", "A"), ("table", "B"), ("lifecycle", "A")]))
    two = mp.default_pass_id(lanes_of([("document", "A"), ("table", "B"), ("lifecycle", "B")]))
    assert one != two
    assert one == mp.default_pass_id(
        lanes_of([("lifecycle", "A"), ("document", "A"), ("table", "B")])
    )  # lane order is not identity
    # both passes in one rows file: neither counts the other's rows, for resume or for analysis
    import table_analyze as analyze

    cid = "duckdb/table_olap/tpch_small/a00@-"
    path = str(tmp_path / "rows.jsonl")
    for i in range(3):
        core.append_row(path, _par_row(cid, i, mixed=one))
    for i in range(3, 5):
        core.append_row(path, _par_row(cid, i, mixed=two))
    ctx = {"work": str(tmp_path), "run_name": "t"}
    assert driver.have_valid(ctx, {cid}, mixed_pass=one) == {cid: 3}
    assert driver.have_valid(ctx, {cid}, mixed_pass=two) == {cid: 2}
    rows = core.read_rows(path)
    try:
        analyze.PASS_ID = one
        assert analyze.verdicts(rows)["cells"][cid]["n_valid"] == 3
        analyze.PASS_ID = two
        assert analyze.verdicts(rows)["cells"][cid]["n_valid"] == 2
    finally:
        analyze.PASS_ID = None


def make_vector_lane(tmp_path, name="vector", extra=()):
    import vector_lane.__main__ as vm
    from vector_lane import schedule as vs

    cells = ["sqlite_vec1/sift1m", "humemdb/sift1m"]
    if "--store-root" in extra:  # only a test with a client count searches a built store
        cells = vs.with_client_cells(cells)
    (tmp_path / "vs.json").write_text(json.dumps(vs.build_schedule(cells)))
    argv = ["run-plan", "--data-root", str(tmp_path), "--schedule", str(tmp_path / "vs.json")]
    argv += ["--out-dir", str(tmp_path / "vout"), "--phase", "queue", "--run-name", "t", *extra]
    return mp.VectorLane(name, vm.parser().parse_args(argv), vm)


def test_the_vector_lane_joins_with_its_own_cells_peaks_and_copy(tmp_path):
    a, _ = make_lane(tmp_path, "table", "sqlite", "b", 6, 300.0)
    v = make_vector_lane(tmp_path)
    learned = {"vector": {"sqlite_vec1/sift1m": 1000.0, "humemdb/sift1m": 2000.0}}
    queue, solo = mp.merge([a, v], cfg(), learned)
    assert not solo
    vec = {mp.split_key(k)[1]: k for k in queue["needed"] if mp.split_key(k)[0] == "vector"}
    assert set(vec) == {
        "sqlite_vec1/sift1m",
        "sqlite_vec1/sift1m@aa",
        "humemdb/sift1m",
    }  # the lane's cells and its A/A copy
    assert all(queue["needed"][k] == 3 and queue["modalities"][k] == "vector" for k in vec.values())
    assert queue["aa_cells"] == sorted([vec["sqlite_vec1/sift1m@aa"], mp.key("table", a.schedule["aa"]["copy"])])
    assert queue["peaks_mb"][vec["sqlite_vec1/sift1m"]] == queue["peaks_mb"][vec["sqlite_vec1/sift1m@aa"]] == 1200
    assert queue["peaks_mb"][vec["humemdb/sift1m"]] == 2400  # 1.2 times the learned peak, as the lane's own queue
    assert {mp.split_key(j["cell"])[0] for j in queue["jobs"][:12]} == {"table", "vector"}
    assert mp.default_pass_id([a, v]) == 'mixed-[["table","t"],["vector","t"]]'


def test_the_vector_lane_takes_its_walls_from_the_calibration_runs(tmp_path):
    """#794: the vector rows carry no wall time, so the queue counted every vector cell as one unit and the estimate left the lane out."""
    v = make_vector_lane(tmp_path)
    queue, _ = mp.merge([v], cfg())
    assert set(queue["durations"].values()) == {core.FALLBACK_WALL_S}
    assert "NOT AN ESTIMATE" in "\n".join(mp.balance_report(queue))

    def run(exec_id, cell, start, end, outcome=None):
        return {"exec_id": exec_id, "job": exec_id, "cell": cell, "start": start, "end": end, "outcome": outcome}

    log = [
        run("a", "sqlite_vec1/sift1m", 0.0, 50.0),  # at the first limit, then again at the cap
        run("b", "sqlite_vec1/sift1m", 100.0, 220.0),
        run("c", "humemdb/sift1m", 0.0, 400.0, "did not finish"),  # stopped at the run cap: no row, a real time
        run("d", "humemdb/sift1m", 500.0, 501.0),  # a failed run: its row has the outcome `error`
    ]
    rows = [{"exec_id": "a", "outcome": "reached"}, {"exec_id": "b", "outcome": "reached"}]
    rows.append({"exec_id": "d", "outcome": "error", "error": "boom"})
    out = tmp_path / "vout"
    (out / "queue_CALIBRATION.jsonl").write_text("".join(json.dumps(r) + "\n" for r in log))
    (out / "rows_CALIBRATION.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    queue, _ = mp.merge([v], cfg())
    walls = {mp.split_key(k)[1]: w for k, w in queue["durations"].items()}
    assert walls == {"sqlite_vec1/sift1m": 120.0, "sqlite_vec1/sift1m@aa": 120.0, "humemdb/sift1m": 400.0}
    text = "\n".join(mp.balance_report(queue))
    assert "NOT AN ESTIMATE" not in text and "0 cells have no wall time" in text
    assert "3 vector cells are timed by their calibration run" in text and "upper bound" in text

    # the lane's own `calibrate` logs the runs at the lane cap apart; an over-limit run has an error and still has a real time
    log = [run("e", "sqlite_vec1/sift1m", 0.0, 30.0)]
    (out / "queue_CALIBRATION_FALLBACK.jsonl").write_text("".join(json.dumps(r) + "\n" for r in log))
    rows.append({"exec_id": "e", "outcome": "over cap", "error": "one query passed the cap"})
    (out / "rows_CALIBRATION.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    queue, _ = mp.merge([v], cfg())
    assert {w for k, w in queue["durations"].items() if "sqlite_vec1" in k} == {30.0}

    # a saved peak with no logged run: the placeholder stays, and `balance` says which entry to delete
    (out / "queue_CALIBRATION.jsonl").unlink()
    queue, _ = mp.merge([v], cfg(), {"vector": {"sqlite_vec1/sift1m": 1000.0, "humemdb/sift1m": 2000.0}})
    text = "\n".join(mp.balance_report(queue))
    assert "1 vector cells have a saved peak and no logged calibration run" in text and "|humemdb/sift1m" in text
    assert "NOT AN ESTIMATE" in text


def test_a_vector_cell_without_a_learned_peak_needs_the_lane_cap(tmp_path):
    v = make_vector_lane(tmp_path)
    items, solo = v.items({}, cfg())
    assert not solo and {it["peak"] for it in items.values()} == {24 * 1024}


def test_the_vector_lane_refuses_a_dry_run(tmp_path):
    with pytest.raises(sq.QueueError, match="run-plan --phase queue"):
        make_vector_lane(tmp_path, extra=["--dry-run"])


def test_the_vector_verdict_of_a_mixed_pass_reports_the_mixed_result_not_a_stale_one(tmp_path, capsys):
    v = make_vector_lane(tmp_path)
    (tmp_path / "vout").mkdir(exist_ok=True)
    (tmp_path / "vout" / "result.json").write_text(json.dumps({"short": {"stale/cell": 3}, "broken": ["stale/cell"]}))
    work = tmp_path / "mixed"
    work.mkdir()
    (work / "queue_mixed_result.json").write_text(
        json.dumps(
            {
                "short": {"vector|sqlite_vec1/sift1m": 2, "table|a00": 1},
                "broken": ["table|a01"],
                "stopped": {},
            }
        )
    )
    with pytest.raises(sq.QueueError, match="--work"):
        v.analyze()
    v.mixed_work = str(work)
    with pytest.raises(sq.QueueError, match="pass id"):
        v.analyze()
    v.pass_id = "p1"
    mp_result = mp.result_path(str(work), "p1")
    os.replace(work / "queue_mixed_result.json", mp_result)
    v.analyze()
    out = json.loads(capsys.readouterr().out)
    assert out["pass"] == {"short": {"sqlite_vec1/sift1m": 2}, "broken": [], "stopped": {}}


def test_two_passes_in_one_work_keep_their_own_result_status(tmp_path, capsys):
    """#673: the status file is per pass id, so the analysis of pass A reports A's short, broken and stopped even after pass B wrote its own in the same --work."""
    v = make_vector_lane(tmp_path)
    work = tmp_path / "mixed"
    work.mkdir()
    a, b = mp.result_path(str(work), "mixed-A"), mp.result_path(str(work), "mixed-B")
    assert a != b and os.path.dirname(a) == str(work)
    json.dump({"short": {"vector|sqlite_vec1/sift1m": 2}, "broken": [], "stopped": {}}, open(a, "w"))
    json.dump({"short": {}, "broken": ["vector|humemdb/sift1m"], "stopped": {}}, open(b, "w"))
    v.mixed_work = str(work)
    for pid, want in (
        ("mixed-A", {"short": {"sqlite_vec1/sift1m": 2}, "broken": [], "stopped": {}}),
        ("mixed-B", {"short": {}, "broken": ["humemdb/sift1m"], "stopped": {}}),
    ):
        v.pass_id = pid
        v.analyze()
        assert json.loads(capsys.readouterr().out)["pass"] == want


def test_a_pass_writes_its_result_status_under_its_pass_id(tmp_path, monkeypatch):
    a, ca = make_lane(tmp_path, "document", "duckdb", "a", 4, 200.0)
    clock = _FakeClock()
    _fake_children(monkeypatch, clock, {c["query"]: 0.5 for c in ca})
    work = tmp_path / "mixed"
    mp.mixed_pass([a], cfg(), str(work), log=lambda *_: None, pass_id="mixed-A")
    assert os.path.exists(mp.result_path(str(work), "mixed-A"))
    assert not os.path.exists(mp.result_path(str(work), "mixed-B")) and not (work / "queue_mixed_result.json").exists()


def test_plan_refuses_a_lane_whose_stores_are_missing_and_names_the_lane_and_path(tmp_path):
    a, _ = make_lane(tmp_path, "document", "duckdb", "a", 4, 200.0)
    b, _ = make_lane(tmp_path, "table", "sqlite", "b", 4, 300.0, store=False)
    mp.check_stores([a])  # a lane with its stores passes
    with pytest.raises(sq.QueueError) as e:
        mp.check_stores([a, b])
    msg = str(e.value)
    assert "lane table" in msg and str(tmp_path / "table" / "store" / "sqlite") in msg and "`load`" in msg
    assert "document" not in msg
    (tmp_path / "table" / "store" / "sqlite").mkdir(parents=True)
    mp.check_stores([a, b])
    b.store_of_cell = None  # a lane whose cells open no store (lifecycle) has nothing to check
    (tmp_path / "table" / "store" / "sqlite").rmdir()
    mp.check_stores([a, b])


def test_a_pass_refuses_to_start_with_a_lane_whose_stores_are_missing(tmp_path):
    a, _ = make_lane(tmp_path, "document", "duckdb", "a", 4, 200.0, store=False)
    with pytest.raises(sq.QueueError, match="lane document"):
        mp.mixed_pass([a], cfg(), str(tmp_path / "mixed"), log=lambda *_: None)
    assert not (tmp_path / "mixed").exists()  # nothing was calibrated, started or written


def test_a_stand_in_cell_defaults_to_the_stand_in_counts_and_takes_explicit_ones(tmp_path, monkeypatch):
    import vector_lane.__main__ as vm

    seen = []
    monkeypatch.setattr(vm.containers, "install_term_handlers", lambda: None)
    monkeypatch.setattr(vm.containers, "sweep_dead_owners", lambda: None)
    # the cell runs under its supervisor in a forked child (#866); here inline, so that the stand-in sees the counts
    monkeypatch.setattr(vm.limits.core, "run_supervised", lambda target, *a, **kw: target())
    monkeypatch.setattr(vm.cellmod, "run_cell", lambda *a, **kw: seen.append(kw) or {"outcome": "reached"})
    base = ["cell", "--data-root", str(tmp_path), "--arm", "sqlite_vec1", "--dataset", "caselaw1536", "--smoke-data"]
    vm.cmd_cell(vm.parser().parse_args(base))
    vm.cmd_cell(vm.parser().parse_args(base + ["--n-base", "500", "--n-queries", "7"]))
    vm.cmd_cell(vm.parser().parse_args(base[:-1]))  # no --smoke-data: no default count
    assert [(k["n_base"], k["n_queries"]) for k in seen] == [(vm.SMOKE_ROWS, vm.SMOKE_QUERIES), (500, 7), (None, None)]


def test_a_mixed_queue_defaults_to_three_and_refuses_a_stale_spread_rule(tmp_path):
    a, _ = make_lane(tmp_path, "document", "duckdb", "a", 8, 200.0)
    v = make_vector_lane(tmp_path)
    queue, _ = mp.merge([a, v], cfg(), {"vector": {"sqlite_vec1/sift1m": 1000.0, "humemdb/sift1m": 2000.0}})
    assert "needed_spread" not in queue and "spread_limit" not in queue
    assert set(queue["needed"].values()) == {3}
    b, _ = make_lane(tmp_path, "table", "sqlite", "b", 6, 300.0)
    b.schedule = dict(b.schedule, needed_spread=7)
    with pytest.raises(sq.QueueError, match="run rules"):
        mp.merge([a, b], cfg())
    c, _ = make_lane(tmp_path, "olap", "sqlite", "c", 6, 300.0)
    c.schedule = dict(c.schedule, needed_spread=5, spread_limit=0.05)
    with pytest.raises(sq.QueueError, match="run rules"):
        mp.merge([a, c], cfg())


def test_a_mixed_queue_refuses_lanes_with_different_base_needed(tmp_path):
    a, _ = make_lane(tmp_path, "document", "duckdb", "a", 6, 200.0)
    b, _ = make_lane(tmp_path, "table", "sqlite", "b", 6, 300.0)
    b.schedule = dict(b.schedule, needed={c: 4 for c in b.schedule["needed"]})
    with pytest.raises(sq.QueueError, match="run rules"):
        mp.merge([a, b], cfg())


def make_cap_lane(tmp_path, name, backend, prefix, n_cells):
    """A lane whose odd cells have no solo peak, so the queue admits them by the lane's cap until a calibration run measures them."""
    lane, cs = make_lane(tmp_path, name, backend, prefix, n_cells, 200.0)
    ids = [core.cell_id(c) for c in cs]
    st = [
        {"id": i, "rss": 0.0 if k % 2 else 200.0, "io_rate": float(k), "cores": 1.0, "heat": 1.0, "wall": 1.0 + k}
        for k, i in enumerate(ids)
    ]
    return mp.Lane(name, dict(lane.ctx, mem_gb=24), core.build_schedule(core.plan_stats(st, ids, 24)), cs), cs


def fresh_lane(tmp_path):
    lane, cells = make_lane(tmp_path, "table", "sqlite", "b", 6, 300.0)
    stats = core.plan_stats([], [core.cell_id(c) for c in cells], 24)
    return mp.Lane(lane.name, lane.ctx, core.build_schedule(stats), cells)


@pytest.mark.parametrize(
    "relative",
    [
        "mixed/excluded_cells.json",
        "table/peaks.json",
        "table/peaks_censored.json",
        "table/rows.jsonl",
        "vout/rows.jsonl",
        "vout/changes_rows.jsonl",
        "vout/queue.jsonl",
        "vout/rows_CALIBRATION.jsonl",
        "vout/changes_rows_CALIBRATION.jsonl",
        "vout/queue_CALIBRATION.jsonl",
        "vout/queue_CALIBRATION_FALLBACK.jsonl",
        "vout/oppoints.json",
        "vout/peaks.json",
        "vout/peaks_censored.json",
    ],
)
def test_fresh_checks_all_lanes_before_calibrating(tmp_path, monkeypatch, relative):
    lanes = {"table": fresh_lane(tmp_path), "vector": make_vector_lane(tmp_path)}
    work = tmp_path / "mixed"
    work.mkdir()
    store = tmp_path / "table/store/sqlite/loaded"
    store.write_bytes(b"prepared")
    monkeypatch.setattr(mp.worker_sets, "queue_config", lambda *a: cfg())
    monkeypatch.setattr(mp, "load_lane", lanes.__getitem__)
    called = []
    monkeypatch.setattr(mp, "calibrate_all", lambda *a, **k: called.append(k) or {})
    args = [
        "calibrate",
        "--work",
        str(work),
        "--pass-id",
        "different",
        "--part",
        "one",
        "--lane",
        "table",
        "--lane",
        "vector",
    ]
    assert mp.main(args + ["--fresh"]) == 0
    old = tmp_path / relative
    old.write_bytes(b"earlier run")
    with pytest.raises(SystemExit, match=relative):
        mp.main(args + ["--fresh"])
    assert len(called) == 1 and old.read_bytes() == b"earlier run" and store.read_bytes() == b"prepared"
    assert mp.main(args) == 0 and len(called) == 2  # existing resume path


def test_fresh_refuses_empty_schedules(tmp_path):
    lane = fresh_lane(tmp_path)
    lane.schedule = core.build_schedule(core.plan_stats([], list(lane.cbid), None))
    assert "unmeasured" not in lane.schedule
    vector = make_vector_lane(tmp_path)
    vector.sched["cells"] = []
    for empty in (lane, vector):
        with pytest.raises(sq.QueueError, match=f"empty schedule for {empty.name}"):
            mp.require_fresh_calibration([empty], tmp_path)


@pytest.mark.parametrize("source", ["legacy", "solo", "calibration"])
def test_fresh_rejects_replanned_schedules_even_when_every_peak_uses_the_cap(tmp_path, source):
    lane = fresh_lane(tmp_path)
    if source == "legacy":
        del lane.schedule["unmeasured"]
    else:
        ids = list(lane.cbid)
        # A measured duration may even coincide with the placeholder.
        sample = dict(wall=core.FALLBACK_WALL_S, cores=0.0, io_rate=0.0, heat=0.0)
        solo = [dict(sample, id=ids[0], rss=None)] if source == "solo" else []
        cal = {ids[0]: sample} if source == "calibration" else {}
        lane.schedule = core.build_schedule(core.plan_stats(solo, ids, 24, calibration=cal))
    assert set(lane.schedule["peak_source"].values()) == {"cap"}
    with pytest.raises(sq.QueueError, match="unmeasured schedule for table"):
        mp.require_fresh_calibration([lane], tmp_path)


@pytest.mark.parametrize("change", ["added", "removed", "swapped"])
def test_fresh_refuses_a_changed_runnable_roster_before_any_lane_starts(tmp_path, monkeypatch, change):
    lane = fresh_lane(tmp_path)
    original = lane.cells[-1]
    new = dict(original, backend="another")
    current = list(lane.cells)
    if change != "added":
        current.pop()
    if change != "removed":
        current.append(new)
    lanes = {"vector": make_vector_lane(tmp_path), "table": mp.Lane(lane.name, lane.ctx, lane.schedule, current)}
    monkeypatch.setattr(mp.worker_sets, "queue_config", lambda *a: cfg())
    monkeypatch.setattr(mp, "load_lane", lanes.__getitem__)
    called = []
    monkeypatch.setattr(mp, "calibrate_all", lambda *a, **k: called.append(k) or {})
    args = ["calibrate", "--work", str(tmp_path), "--part", "one", "--lane", "vector", "--lane", "table"]
    with pytest.raises(SystemExit, match="roster mismatch for table") as exc:
        mp.main(args + ["--fresh"])
    if change != "removed":
        assert f"missing from schedule: {core.cell_id(new)}" in str(exc.value)
    if change != "added":
        assert f"no longer runnable: {core.cell_id(original)}" in str(exc.value)
    assert not called
    assert mp.main(args) == 0 and len(called) == 1


def test_fresh_refuses_custom_vector_peaks_and_marks(tmp_path):
    peaks = tmp_path / "external.json"
    lane = make_vector_lane(tmp_path, extra=("--peaks", str(peaks)))
    peaks.symlink_to(tmp_path / "missing")
    with pytest.raises(sq.QueueError, match="external.json"):
        mp.require_fresh_calibration([lane], tmp_path)
    peaks.unlink()
    (tmp_path / sq.MARKS_FILE).write_text("{}")
    with pytest.raises(sq.QueueError, match=sq.MARKS_FILE):
        mp.require_fresh_calibration([lane], tmp_path)


def test_fresh_rejects_an_inherited_solo_schedule_and_other_commands(tmp_path):
    lane, _ = make_cap_lane(tmp_path, "table", "sqlite", "b", 6)
    with pytest.raises(sq.QueueError, match="needs a cap for table"):
        mp.require_fresh_calibration([lane], tmp_path)
    with pytest.raises(SystemExit) as exc:
        mp.main(["parallel", "--fresh"])
    assert exc.value.code == 2


def test_calibrate_measures_the_capped_cells_without_a_timed_run_and_parallel_then_runs_the_planned_queue(
    tmp_path, monkeypatch
):
    a, ca = make_cap_lane(tmp_path, "document", "duckdb", "a", 8)
    b, cb = make_cap_lane(tmp_path, "table", "sqlite", "b", 6)
    clock = _FakeClock()
    _fake_children(monkeypatch, clock, {c["query"]: 0.4 + 0.1 * i for i, c in enumerate(ca + cb)})
    monkeypatch.setattr(driver, "run_peak_mib", lambda row: 1000.0 + int(row["workload"][1:]))
    work = tmp_path / "mixed"
    lines = []
    peaks = mp.calibrate_all([a, b], cfg(), log=lines.append)
    capped = {
        ln.name: sorted(
            c for c, v in ln.schedule["peak_source"].items() if v == "cap" and not c.endswith(core.AA_SUFFIX)
        )
        for ln in (a, b)
    }
    assert all(capped.values())
    for ln in (a, b):
        assert (
            set(capped[ln.name]) <= set(peaks[ln.name]) and ln.read_peaks() == peaks[ln.name]
        )  # written to peaks.json
        rows = core.read_rows(os.path.join(ln.ctx["work"], "rows.jsonl"))
        assert rows and {r["mode"] for r in rows} == {"calibration"}  # no timed run
    assert not (work / "queue_mixed.json").exists()
    # `plan` after `calibrate` is the queue of `parallel`: the same jobs, and no calibration run again
    planned, _ = mp.merge([a, b], cfg(), {ln.name: ln.read_peaks() for ln in (a, b)})
    n = {ln.name: len(core.read_rows(os.path.join(ln.ctx["work"], "rows.jsonl"))) for ln in (a, b)}
    mp.mixed_pass([a, b], cfg(), str(work), log=lambda *_: None)
    q = json.load(open(work / "queue_mixed.json"))
    assert q["jobs"] == planned["jobs"] and q["score"] == planned["score"]
    for ln in (a, b):
        rows = core.read_rows(os.path.join(ln.ctx["work"], "rows.jsonl"))
        assert len([r for r in rows if r["mode"] == "calibration"]) == n[ln.name]


def _balance_queue():
    """Two modalities of two cells, two workers, every run one time unit: the queue runs a1|b1 together, then a2|b2, then a1|b2, then a2|b1."""
    mods = {"a|1": "a", "a|2": "a", "b|1": "b", "b|2": "b"}
    order = [("a|1", 1), ("b|1", 1), ("a|2", 1), ("b|2", 1), ("a|1", 2), ("b|2", 2), ("a|2", 2), ("b|1", 2)]
    conflicts, imbalance, score = sq.neighbour_score(order, 2, {}, None, mods)
    return {
        "n_workers": 2,
        "needed": {c: 2 for c in mods},
        "modalities": mods,
        "durations": {},
        "classes": {},
        "score": score,
        "jobs": [{"job": f"q{i:04d}", "cell": c, "rep": r, "block": 1} for i, (c, r) in enumerate(order)],
    }


def test_balance_reports_the_time_each_modality_spends_beside_the_others_and_the_pairs_met_most_and_least():
    lines = mp.balance_report(_balance_queue(), top=2)
    text = "\n".join(lines)
    assert lines[0].startswith("balance: 8 runs of 4 cells, 2 workers, score ") and "differ" not in lines[0]
    # each cell sits beside the other modality for 2 units (its two other-modality cells once each): even
    assert "a (2 cells): mean time per cell beside b 2.0; min 2.0, max 2.0, ratio 1.00" in text
    assert "b (2 cells): mean time per cell beside a 2.0; min 2.0, max 2.0, ratio 1.00" in text
    assert "cell pairs: 6, never met 2" in text  # a|1 + a|2 and b|1 + b|2 share no slot
    assert "most met: " in text and "least met: a|1 + a|2 0.0; b|1 + b|2 0.0" in text


def test_balance_command_reads_the_queue_file_alone_and_asks_for_plan_first(tmp_path, capsys):
    with pytest.raises(SystemExit, match="run `plan` first"):
        mp.main(["balance", "--work", str(tmp_path)])
    (tmp_path / "queue_mixed.json").write_text(json.dumps(_balance_queue()))
    assert mp.main(["balance", "--work", str(tmp_path)]) == 0
    assert capsys.readouterr().out.startswith("balance: 8 runs of 4 cells")


def test_a_planned_queue_records_what_balance_needs(tmp_path):
    a, _ = make_lane(tmp_path, "document", "duckdb", "a", 8, 200.0)
    b, _ = make_lane(tmp_path, "table", "sqlite", "b", 6, 300.0)
    queue, _ = mp.merge([a, b], cfg())
    assert queue["durations"] and queue["classes"]
    lines = mp.balance_report(json.loads(json.dumps(queue)))
    assert "differ" not in lines[0]  # the recomputed score is the one the queue was chosen by


def test_calibrate_fails_and_lists_the_cells_that_still_have_no_peak_and_keeps_the_written_ones(tmp_path, monkeypatch):
    a, ca = make_cap_lane(tmp_path, "document", "duckdb", "a", 8)
    clock = _FakeClock()
    _fake_children(monkeypatch, clock, {c["query"]: 0.4 + 0.1 * i for i, c in enumerate(ca)})
    failed = [sorted(a.missing_peaks({}))[0]]
    bad = {"on": True}  # the first cell's calibration run fails: no peak
    monkeypatch.setattr(
        driver,
        "run_peak_mib",
        lambda row: None if bad["on"] and core.row_key(row) == failed[0] else 1000.0 + int(row["workload"][1:]),
    )
    with pytest.raises(sq.QueueError, match="calibration is incomplete") as e:
        mp.calibrate_all([a], cfg(), log=lambda *_: None)
    assert mp.key("document", failed[0]) in str(e.value)
    assert failed[0] not in a.read_peaks() and len(a.read_peaks()) == len(a.missing_peaks({})) - 1  # the others stay
    # a cell named as broken may stay out
    assert mp.calibrate_all([a], cfg(), log=lambda *_: None, allow_missing=[mp.key("document", failed[0])])


def test_the_vector_lane_names_a_missing_built_store(tmp_path):
    v = make_vector_lane(tmp_path, extra=["--store-root", str(tmp_path / "stores")])
    missing = v.missing_stores()
    assert missing and all(p.startswith(str(tmp_path / "stores")) and step == "build" for p, step in missing.items())
    with pytest.raises(sq.QueueError, match="lane vector"):
        mp.check_stores([v])
    assert make_vector_lane(tmp_path).missing_stores() == {}  # no --store-root: every cell runs as one claim
    v.sched["cells"] = [c for c in v.sched["cells"] if not v.vm.schedule.clients_of(c)]
    assert v.missing_stores() == {}  # a test without a client count builds in its own run


def test_a_cell_the_schedule_does_not_run_needs_no_store(tmp_path):
    b, cb = make_lane(tmp_path, "table", "sqlite", "b", 4, 300.0, store=False)
    assert b.missing_stores()
    with pytest.raises(sq.QueueError, match="store.*missing"):
        mp.calibrate_all([b], cfg())
    b.schedule["needed"] = {}  # the lane arguments list the backend, the schedule measures none of its cells
    assert b.missing_stores() == {}


@pytest.mark.parametrize("outcome", ["over cap", "out of memory"])
def test_vector_preflight_keeps_recorded_failed_builds(tmp_path, outcome):
    v = make_vector_lane(tmp_path, extra=["--store-root", str(tmp_path / "stores"), "--workdir", str(tmp_path)])
    paths = v.missing_stores()
    assert paths
    for path in paths:
        arm, ds = os.path.basename(os.path.dirname(path)), os.path.basename(path)
        name = v.vm.limits.load_name(arm, ds)
        core.write_json_atomic(
            core.load_over_cap_path(str(tmp_path), name),
            {"name": name, "outcome": outcome, "cap_s": 1, "error": outcome},
        )
    mp.check_stores([v])


def test_a_vector_store_needs_its_payload_and_not_only_its_meta(tmp_path):
    v = make_vector_lane(tmp_path, extra=["--store-root", str(tmp_path / "stores")])
    store = v.vm.cellmod.store
    built = [p for p in v.missing_stores()]
    assert built
    for p in built:  # the meta alone: the payload is missing, the child would write a StoreError row
        arm = os.path.basename(os.path.dirname(p))
        store.write_meta(p, {"arm": arm, "engine_version": f"{arm} {v.vm.humemdb_pin.VERSION}"})
    assert set(v.missing_stores()) == set(built)
    with pytest.raises(sq.QueueError, match="lane vector"):
        mp.check_stores([v])
    for p in built:
        os.makedirs(os.path.join(p, store.DB))
    assert v.missing_stores() == {}
    mp.check_stores([v])

    saved = store.store_dir(v.a.store_root, "humemdb", "sift1m")
    for record in ({}, {"arm": "humemdb", "engine_version": "humemdb stale"}):
        store.write_meta(saved, record)
        with pytest.raises(sq.QueueError, match="lane vector: .*fresh --store-root"):
            mp.check_stores([v])


def test_a_cell_allowed_to_stay_without_a_peak_stays_out_of_plan_and_parallel(tmp_path, monkeypatch):
    a, ca = make_cap_lane(tmp_path, "document", "duckdb", "a", 8)
    clock = _FakeClock()
    _fake_children(monkeypatch, clock, {c["query"]: 0.4 + 0.1 * i for i, c in enumerate(ca)})
    monkeypatch.setattr(driver, "run_peak_mib", lambda row: 1000.0 + int(row["workload"][1:]))
    failed = [sorted(a.missing_peaks({}))[0]]
    bad = {"on": True}
    monkeypatch.setattr(
        driver,
        "run_peak_mib",
        lambda row: None if bad["on"] and core.row_key(row) == failed[0] else 1000.0 + int(row["workload"][1:]),
    )
    work = str(tmp_path / "mixed")
    with pytest.raises(sq.QueueError, match="calibration is incomplete"):
        mp.calibrate_all([a], cfg(), log=lambda *_: None, work=work)
    assert not os.path.exists(mp.excluded_path(work))  # a refused calibration records nothing
    k = mp.key("document", failed[0])
    mp.calibrate_all([a], cfg(), log=lambda *_: None, allow_missing=[k], work=work)
    assert mp.read_excluded(work) == {k}
    # a later calibrate without the flag keeps the exclusion
    mp.calibrate_all([a], cfg(), log=lambda *_: None, work=work)
    assert mp.read_excluded(work) == {k}
    # plan: the queue leaves the cell out and lists it among the cells that stay out
    learned = {"document": a.read_peaks()}
    queue, solo = mp.merge([a], cfg(), learned, exclude=mp.read_excluded(work))
    assert k not in queue["needed"] and k in solo and "excluded" in solo[k]
    other, _ = mp.merge([a], cfg(), learned)
    assert set(queue["needed"]) <= set(other["needed"]) and len(queue["needed"]) == len(other["needed"]) - 1
    # parallel: the calibration retry now succeeds, and the cell still stays out
    bad["on"] = False
    mp.mixed_pass([a], cfg(), work, log=lambda *_: None)
    assert failed[0] in a.read_peaks()
    q = json.load(open(os.path.join(work, "queue_mixed.json")))
    assert k not in q["needed"] and set(q["needed"]) == set(queue["needed"])
    # an excluded cell that gets a peak is dropped from the file at the next calibrate
    mp.calibrate_all([a], cfg(), log=lambda *_: None, work=work)
    assert mp.read_excluded(work) == set()


def test_an_excluded_vector_cell_is_out_before_the_admission_check_of_a_small_budget(tmp_path):
    v = make_vector_lane(tmp_path)
    learned = {"vector": {"humemdb/sift1m": 1000.0}}
    with pytest.raises(sq.QueueError):  # the cell without a peak needs the 24 GiB cap, above this budget
        mp.merge([v], cfg(n=1, budget_gb=10), learned)
    gone = mp.key("vector", "sqlite_vec1/sift1m")
    queue, solo = mp.merge([v], cfg(n=1, budget_gb=10), learned, exclude={gone})
    assert set(queue["needed"]) == {mp.key("vector", "humemdb/sift1m")}
    assert "excluded" in solo[gone]


def test_excluding_an_original_cell_excludes_its_aa_copy_in_every_lane_kind(tmp_path):
    a, _ = make_lane(tmp_path, "table", "sqlite", "b", 6, 300.0)
    v = make_vector_lane(tmp_path)
    learned = {"vector": {"sqlite_vec1/sift1m": 1000.0, "humemdb/sift1m": 2000.0}}
    ctl = a.schedule["aa"]["cell"]
    copy = a.schedule["aa"]["copy"]
    base = mp.merge([a, v], cfg(), learned)[0]
    ex = {mp.key("vector", "sqlite_vec1/sift1m"), mp.key("table", ctl)}
    queue, solo = mp.merge([a, v], cfg(), learned, exclude=ex)
    for k in (*ex, mp.key("vector", "sqlite_vec1/sift1m@aa"), mp.key("table", copy)):
        assert k not in queue["needed"] and "excluded" in solo[k]
    assert set(base["needed"]) - set(queue["needed"]) == set(solo)
    assert not any(k in queue["aa_cells"] for k in solo)
    # a pair with no exclusion stays whole
    other, _ = mp.merge([a, v], cfg(), learned, exclude={mp.key("vector", "humemdb/sift1m")})
    assert mp.key("vector", "sqlite_vec1/sift1m@aa") in other["needed"] and mp.key("table", copy) in other["needed"]


def test_a_control_left_out_of_the_pass_is_replaced_by_an_admitted_cell(tmp_path):
    a, _ = make_lane(tmp_path, "table", "sqlite", "b", 6, 300.0)
    ctl = a.schedule["aa"]["cell"]
    items, _ = a.items({}, cfg(), exclude={ctl})
    copies = [c for c in items if c.endswith(core.AA_SUFFIX)]
    assert len(copies) == 1 and copies[0] != ctl + core.AA_SUFFIX
    assert items[copies[0]]["aa"] and copies[0].removesuffix(core.AA_SUFFIX) in items
    assert a.cbid[copies[0]] == a.cbid[copies[0].removesuffix(core.AA_SUFFIX)]
    again, _ = a.items({}, cfg(), exclude={ctl})  # a restart picks the same one
    assert sorted(again) == sorted(items)


def test_an_excluded_test_with_a_client_count_that_is_calibrated_again_is_checked_before_any_run(tmp_path, monkeypatch):
    lane, cs = make_cap_lane(tmp_path, "graph", "neo4j", "a", 4)
    lane.ctx["served_backends"] = ["neo4j"]
    gone = core.cell_id(cs[-1])
    monkeypatch.setattr(core, "is_client_cell", lambda cid: cid == gone)
    monkeypatch.setattr(driver.subprocess, "Popen", lambda *a, **k: pytest.fail("a test was started"))
    monkeypatch.setattr(sq, "run_queue", lambda *a, **k: pytest.fail("the queue was started"))
    with pytest.raises(sq.QueueError, match="#1112"):
        mp.calibrate_together([lane], cfg(), log=lambda *_: None, exclude={"graph": {gone}})


def test_calibration_skips_an_excluded_vector_cell_that_does_not_fit_a_small_budget_and_retries_it_when_it_fits(
    tmp_path, monkeypatch
):
    v = make_vector_lane(tmp_path)
    seen = []
    monkeypatch.setattr(v.vm, "calibrate_cells", lambda a, s, c, sp, missing, *r, **kw: seen.append(sorted(missing)))
    gone = "sqlite_vec1/sift1m"
    # a 10 GiB budget cannot hold the 24 GiB cap of a calibration run: an unexcluded cell stops the start, the excluded one is skipped
    assert v.calibrate(cfg(n=1, budget_gb=10), print, exclude={gone}) == {}
    assert seen == [sorted(c for c in v.sched["cells"] if c != gone)]
    seen.clear()
    v.calibrate(cfg(n=1, budget_gb=56), print, exclude={gone})  # the budget suffices: the excluded cell is retried
    assert seen == [sorted(v.sched["cells"])]


def test_parallel_does_not_stop_on_an_excluded_unpeaked_cell_under_a_small_budget(tmp_path, monkeypatch):
    v = make_vector_lane(tmp_path)
    calls = []
    monkeypatch.setattr(
        v.vm,
        "run_block",
        lambda a, s, c, sp, missing, peaks, pp, calibration: calls.append((calibration, sorted(missing))),
    )
    monkeypatch.setattr(mp, "check_env", lambda lanes: None)
    monkeypatch.setattr(mp, "check_stores", lambda lanes: None)
    gone = mp.key("vector", "sqlite_vec1/sift1m")
    work = str(tmp_path / "mixed")
    os.makedirs(work)
    with open(mp.excluded_path(work), "w", encoding="utf-8") as fh:
        json.dump([gone], fh)
    json.dump({"humemdb/sift1m": 1000.0}, open(v.peaks_path, "w"))
    ran = []
    monkeypatch.setattr(
        sq,
        "run_queue",
        lambda c, queue, *r, **kw: (
            ran.append(queue) or dict(valid={}, short={}, broken={}, stopped={}, dropped=[], topups=[])
        ),
    )
    mp.mixed_pass(
        [v], cfg(n=1, budget_gb=10), work, log=lambda *_: None
    )  # no admission refusal of the excluded cell's 24 GiB cap
    assert len(ran) == 1 and gone not in ran[0]["needed"] and mp.key("vector", "humemdb/sift1m") in ran[0]["needed"]
    assert calls == []  # the excluded cell was not sent to calibration at the 24 GiB cap


def test_calibration_skips_an_excluded_table_cell_above_the_budget_and_retries_it_when_it_fits(tmp_path, monkeypatch):
    a, _ = make_cap_lane(tmp_path, "document", "duckdb", "a", 8)
    seen = []

    def block(ctx, cfg_, schedule, cbid, cells, caps, name, log):
        seen.append(sorted(cells))
        return {}

    monkeypatch.setattr(driver, "calibration_block", block)
    monkeypatch.setattr(driver, "client_scoped", lambda ctx: False)
    allc = sorted(
        c
        for c, v in a.schedule["peak_source"].items()
        if v == "cap"
        and not c.endswith(core.AA_SUFFIX)
        and c in a.schedule["needed"]
        and c in a.cbid
        and a.schedule["peaks_mb"][c] > 0
    )
    gone = allc[0]
    small = cfg(n=1, budget_gb=10)
    with pytest.raises(
        SystemExit, match="CALIBRATION_BUDGET"
    ):  # the others still go past the cap check of the budget: the lane refuses as it did
        a.calibrate(small, print)
    a.calibrate(small, print, exclude=set(allc))  # all excluded and too big: nothing to calibrate, no refusal
    assert seen == []
    a.calibrate(cfg(), print, exclude={gone})  # fits: the excluded cell is retried
    assert gone in seen[0]


def test_balance_estimates_the_hours_of_the_part_from_the_calibration_walls():
    """The estimate of the timed wall time (#794): the sum of runs x wall over the cells that have one, divided by the workers."""
    queue = _balance_queue()
    cells = sorted(queue["needed"])
    queue["needed"] = dict.fromkeys(cells, 3)
    queue["durations"] = dict.fromkeys(cells[:3], 1200.0)
    text = "\n".join(mp.balance_report(queue))
    assert "estimate: 3.0 worker-hours at the queued runs, about 1.5 h on 2 workers" in text
    assert "1 cells have no wall time" in text


def test_balance_reads_the_measured_walls_in_the_kit_order_plan_calibrate_plan_balance(tmp_path, monkeypatch, capsys):
    """#794: the first `plan` of a new work folder has no run of any cell, so every wall is the placeholder; the lane's `plan` after `calibrate` reads the calibration rows."""
    import argparse

    import table_cli

    def cell(q):
        return {
            "backend": "duckdb",
            "lane": "table_olap",
            "scale": "tpch_small",
            "workload": q,
            "query": q,
            "durability_class": "-",
        }

    cs = [cell(f"q{i:02d}") for i in range(6)]
    monkeypatch.setattr(table_cli, "study_cells", lambda a: [(c, {"form": True}) for c in cs])
    work = tmp_path / "table"
    (work / "store" / "duckdb").mkdir(parents=True)
    ctx = {
        "work": str(work),
        "data_root": str(tmp_path),
        "mem_gb": 1,
        "solo_cpus": "0-11",
        "claim_cpus": "0-11",
        "nice": None,
        "run_name": "t",
        "queue": {},
        "no_cgroup": True,
    }

    def plan():
        table_cli.cmd_plan(argparse.Namespace(work=str(work), allow_problems=True, peak_fallback_gb=24))
        return mp.Lane("table", ctx, json.load(open(work / "schedule.json")), cs)

    def balance(lane):
        queue, solo = mp.merge([lane], cfg(), {"table": lane.read_peaks()})
        mp.write_queue(str(tmp_path / "mixed"), queue, cfg(), solo, [lane])
        rc = mp.main(["balance", "--work", str(tmp_path / "mixed")])
        return rc, capsys.readouterr().out

    lane = plan()
    _fake_children(monkeypatch, _FakeClock(), {c["query"]: 100.0 * (i + 1) for i, c in enumerate(cs)}, row_walls=True)
    monkeypatch.setattr(driver, "run_peak_mib", lambda row: 1000.0)
    mp.calibrate_all([lane], cfg(), log=lambda *_: None)
    rc, text = balance(lane)  # without the second plan: every wall is still the placeholder
    assert rc == 1 and "NOT AN ESTIMATE: 7 cells have the placeholder wall of 3600 s" in text
    rc, text = balance(plan())
    assert rc == 0 and "NOT AN ESTIMATE" not in text
    walls = json.load(open(tmp_path / "mixed" / "queue_mixed.json"))["durations"]
    assert len(walls) == 7 and all(90 < w < 700 for w in walls.values())


def test_the_estimate_names_the_lane_whose_cells_it_does_not_count():
    queue = _balance_queue()
    cells = sorted(queue["needed"])
    queue["durations"] = dict.fromkeys(cells[:2], 1200.0)
    assert "2 cells have no wall time and are not counted (b 2)" in "\n".join(mp.balance_report(queue))


def test_a_calibration_run_stopped_over_its_limit_keeps_its_time_and_is_never_the_aa_control():
    """#794: an over-cap row has no `wall_s`; planned as 1 s it was the cheapest cell of its lane and became the A/A control, which has no figure."""
    ids = [f"duckdb/table_olap/tpch_small/q{i}@-" for i in range(3)]

    def row(i, outcome, **time):
        cell = {"backend": "duckdb", "lane": "table_olap", "scale": "tpch_small", "workload": f"q{i}"}
        return dict(cell, durability_class="-", mode="calibration", valid=True, outcome=outcome, **time)

    stats = core.calibration_stats(
        [
            row(0, "over cap", t0=1000.0, t1=1300.0),
            row(1, "cannot express", wall_s=2.0),
            row(2, "answered", wall_s=40.0),
        ]
    )
    assert [stats[i]["wall"] for i in ids] == [300.0, 2.0, 40.0]
    sched = core.build_schedule(core.plan_stats([], ids, 24, stats))
    assert sched["aa"]["cell"] == ids[2]
    assert core.calibration_stats([row(0, "over cap")])[ids[0]]["wall"] == core.FALLBACK_WALL_S


def test_calibrate_of_a_part_runs_only_the_cells_of_that_part(tmp_path, monkeypatch):
    a, cs = make_cap_lane(tmp_path, "table", "sqlite", "a", 6)
    eight = {core.cell_id(c) for c in cs[:2]}
    monkeypatch.setattr(core, "is_client_cell", lambda cid: cid in eight)
    _fake_children(monkeypatch, _FakeClock(), {c["query"]: 0.5 for c in cs})
    monkeypatch.setattr(driver, "run_peak_mib", lambda row: 1000.0)
    capped = {c for c, v in a.schedule["peak_source"].items() if v == "cap" and not c.endswith(core.AA_SUFFIX)}
    mp.calibrate_all([a], cfg(), log=lambda *_: None, part="one")
    assert set(a.read_peaks()) == capped - eight
    mp.calibrate_all([a], cfg(), log=lambda *_: None, part="clients")
    assert set(a.read_peaks()) == capped


def test_excluded_table_cells_must_fit_the_startup_floor_in_both_calibration_paths(tmp_path):
    lane, _ = make_cap_lane(tmp_path, "graph", "neo4j", "a", 4)
    lane.ctx["memory_floor"] = lambda backend: 23552
    caps = lane.schedule["peaks_mb"]
    lane.schedule["peaks_mb"] = dict.fromkeys(caps, 8192)
    small = cfg(n=1, budget_gb=20, margin=1024)
    excluded = set(caps)
    assert lane.calibration_plan(small, exclude=excluded) == {}
    assert lane.calibrate(small, print, exclude=excluded) == {}
    assert lane.calibration_plan(cfg(), exclude=excluded)


@pytest.mark.parametrize("step", ["calibrate", "plan", "time"])
def test_a_client_count_is_refused_while_the_server_has_a_container_of_its_own(tmp_path, monkeypatch, step):
    lane, cs = make_cap_lane(tmp_path, "graph", "neo4j", "a", 4)
    lane.ctx["served_backends"] = ["neo4j"]
    monkeypatch.setattr(core, "is_client_cell", lambda cid: True)
    monkeypatch.setattr(driver.subprocess, "Popen", lambda *a, **k: pytest.fail("a test was started"))
    with pytest.raises(sq.QueueError, match=r"container of its own.*#1112"):
        if step == "calibrate":
            mp.calibrate_all([lane], cfg(), log=lambda *_: None, part="clients")
        elif step == "plan":
            peaks = {c: 100.0 for c in lane.schedule["needed"]}
            mp.merge([lane], cfg(), {"graph": peaks}, part="clients")
        else:
            driver.Run(cs[0], "0-1", "0-1", lane.ctx, "data", "solo")


@pytest.mark.parametrize(
    "cli,backend,served",
    [
        ("table_cli.py", "postgresql", ["postgresql"]),  # moved into one container
        ("table_cli.py", "sqlite", []),  # embedded
    ],
)
def test_a_client_count_is_accepted_when_the_server_and_the_clients_share_one_budget(monkeypatch, cli, backend, served):
    monkeypatch.setattr(driver, "CLI", cli)
    cell = {
        "backend": backend,
        "lane": "table",
        "scale": "s",
        "workload": "point_read.4clients",
        "durability_class": "bounded",
    }
    assert core.is_client_cell(core.cell_id(cell))
    driver.refuse_clients_beside_server({"served_backends": served}, [cell])


def test_smoke_runs_a_client_count_beside_a_server_that_has_not_moved(monkeypatch):
    monkeypatch.setattr(core, "is_client_cell", lambda cid: True)
    monkeypatch.setattr(driver, "CLI", "graph_cli.py")
    cell = {
        "backend": "qdrant",
        "lane": "graph",
        "scale": "s",
        "workload": "a.4clients",
        "durability_class": "bounded",
    }
    driver.refuse_clients_beside_server({"served_backends": ["qdrant"], "smoke_check": True}, [cell])
    for name in ("pass", "smoke"):  # a run name alone never skips the check
        with pytest.raises(sq.QueueError, match="#1112"):
            driver.refuse_clients_beside_server({"served_backends": ["qdrant"], "run_name": name}, [cell])


@pytest.mark.parametrize("step", ["parallel", "solo"])
def test_a_lane_pass_refuses_before_it_starts_any_run(tmp_path, monkeypatch, step):
    lane, cs = make_cap_lane(tmp_path, "graph", "qdrant", "a", 4)
    lane.ctx["served_backends"] = ["qdrant"]
    lane.ctx["queue"] = {"budget_gb": 56, "margin_mb": 100}
    last = core.cell_id(cs[-1])  # only the last cell is refused: no run of an earlier one may start
    monkeypatch.setattr(core, "is_client_cell", lambda cid: cid == last)
    monkeypatch.setattr(driver, "queue_config", lambda ctx: cfg())
    monkeypatch.setattr(driver, "Run", lambda *a, **k: pytest.fail("a run was started"))
    with pytest.raises(sq.QueueError, match="#1112"):
        if step == "parallel":
            driver.parallel_pass(lane.ctx, lane.schedule, cs)
        else:
            driver.solo_pass(lane.ctx, [(c, True) for c in cs])
