"""The export of the next small run (research/studies/small-pass-20270102, humemai/mmdbbench#254): the verdicts of every cell the kit plans, and the loads
its `loads` label makes, through `run_payload.py` and the page build. The engines come from the kit's config.env, the cells from each lane's `cell_list` (the
vector lane: its `plan` command), and the stores from the kit's own `load_units`; the verdicts are made by the lanes' own verdict code."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess

import client_runner
import load_queue
import mixed_pass
import page_build
import page_model_check
import pytest
import run_payload as rp
import table_analyze as analyze
import table_core
import test_run_payload as trp
import test_small_pass_kit as kit
import test_table_lanes as tl
import test_vector_lane_changes as vc
import test_vector_lane_queue as vq
import text_search_cli
from vector_lane import __main__ as vector_cli
from vector_lane import changes

RUN = "26.12.1"  # the kit's config.env
BACKENDS = {  # the engine list of the kit that each part of the export reads (`graph_def` and `lane_def` of its run_ab.sh)
    "table": "TL",
    "document": "DL",
    "graph": "GL",
    "graph_lsqb": "GL",
    "graph_snb": "SNB",
    "graph_snb_bi": "GL",
    "key_value": "KV",
    "lifecycle": "LL",
    "text_search": "TX",
    "time_series": "TS",
    "cross_model": "CM",
}
BUILDS = (5.0, 9.0, 7.0)  # the three loads of every store: median 7, and the last one is the store that stays


def planned(name):
    """{cell id: cell} that the kit's queue holds for one part of the export."""
    _, cell_list, scales = rp.KITS[name]
    engines = kit.config()[f"{BACKENDS[name]}_BACKENDS"].split(",")
    return {table_core.cell_id(c): c for scale in scales for c in cell_list(engines, scale)}


def load_units():
    """[(lane folder, store name)] as the kit's `loads` label writes them."""
    functions = "\n".join(kit.shell_function(n) for n in ("graph_def", "lane_def", "load_units"))
    script = f"set -a; . ./config.env; set +a; EXP() {{ echo x; }}; STUDYQ() {{ :; }}; {functions}\nload_units"
    env = {"PATH": os.environ["PATH"], "HOME": "/nonexistent", "WORK_ROOT": "/work"}
    out = subprocess.run(["bash", "-euc", script], cwd=kit.KIT, env=env, capture_output=True, text=True, check=True)
    return [tuple(line.split("\t")[:2]) for line in out.stdout.splitlines()]


# (part of the export, engine) -> the outcome of every load of that engine: it leaves a record and no store
FAILED_LOADS = {("document", "mongodb"): "over cap", ("table", "duckdb.tpcc_small"): "out of memory"}
# part of the export -> the outcome of one test without a client count: the tests with 1, 2, and 4 clients of that engine are not run
FAILED_TESTS = {
    "document": "wrong",
    "graph": "out of memory",
    "time_series": "over cap",
    "cross_model": "did not finish",
    "text_search": "over cap",
}


def loads(work, folder, units):
    """The stores and load samples of one lane's work folder, as `load_queue` leaves them."""
    for name in [n for lane, n in units if lane == folder]:
        if (folder, name) in FAILED_LOADS:
            record = {"name": name, "outcome": FAILED_LOADS[folder, name], "cap_s": 3600, "error": "x"}
            record["scale"] = load_queue.scale_for(folder, name)
            table_core.write_json_atomic(table_core.load_over_cap_path(str(work), name), record)
            continue
        rel = load_queue.rel_of(folder, name)
        samples = [
            {"build_s": b, "index_s": 1.0, "store_bytes": 3 * 1048576, **trp.stages(data=50.0 + b, index=80.0 + b)}
            for b in BUILDS
        ]
        os.makedirs(work / "store" / rel)
        (work / "store" / rel / "load.json").write_text(json.dumps(samples[-1]))
        os.makedirs(os.path.dirname(table_core.load_samples_path(str(work), rel)) or ".", exist_ok=True)
        table_core.write_json_atomic(table_core.load_samples_path(str(work), rel), {"loads": samples})


def failures(name, cells):
    """{cell id: (outcome, the test it was not run after or None)} of one part of the export, the not-run tests as the pass itself finds them."""
    out = {}
    for cid, c in cells.items():
        record = FAILED_LOADS.get((rp.KITS[name][0], table_core.store_name(c)))
        if record:
            out[cid] = (record, None)
    if name not in FAILED_TESTS:
        return out
    queued = [c for c in cells if client_runner.counted(c.split("@")[0].rsplit("/", 1)[-1])]
    plain = next(p for c in queued if (p := mixed_pass.sq.without_clients(c)) in cells and p not in out)
    out[plain] = (FAILED_TESTS[name], None)

    class Settled:
        def have_settled(self, tests, pass_id):
            return {t: out[t][0] for t in tests if t in out}

    for cid, (outcome, source) in mixed_pass.failed_without_clients(Settled(), queued, "p").items():
        out.setdefault(cid, (outcome, source))
    return out


def lane_rows(name, cells):
    """The rows the pass writes for the cells of one part: three runs each, or the row of a test that was not run."""
    failed = failures(name, cells)
    rows, t = [], 0.0
    for cid, c in cells.items():
        keys = {k: c[k] for k in ("backend", "lane", "scale", "durability_class")}
        outcome, source = failed.get(cid, ("answered", None))
        if source or (name, table_core.store_name(c)) in FAILED_LOADS:
            error = mixed_pass.not_run_text(source, outcome) if source else "the load failed"
            extra = {"not_run_after": source} if source else {}
            rows.append(tl._row(c["workload"], "static", None, "static", **keys, outcome=outcome, error=error, **extra))
            continue
        clients = client_runner.counted(c["workload"])
        timed = {}
        if c["workload"].startswith("bulk-load"):
            metrics = {"build_s": 90.0} if name == "text_search" else {"ingest_s": 90.0}
        elif name == "key_value":
            metrics = {"median_ms": 0.5, "ops_per_s": 1000.0}
        elif clients:
            metrics = {"ops_per_s": 100.0}
            timed = {"median_ms": 2.0, "p95_ms": 3.0, "p99_ms": 4.0, "latency_samples": 5000}
        else:
            metrics = {"median_ms": 2.0}
        if clients:
            timed.update(clients=client_runner.split(c["workload"])[1], client_mode="threads")
        if c["workload"].split(".")[0] in ("T02", "T08") and not clients:
            timed.update(ndcg_cut_10=0.25, recall_100=0.5, judged_queries=200, scored_sample_sha256=trp.SAMPLE_SHA)
        if c["durability_class"] != "-":
            timed.update(trp.write_fields(name, c["backend"], c["durability_class"]))
        for _ in range(3):
            t += 1.0
            rows.append(
                tl._row(
                    c["workload"],
                    "parallel",
                    None,
                    **keys,
                    outcome=outcome,
                    metrics=metrics if outcome == "answered" else {},
                    t1=t,
                    engine_version="1.2.3",
                    mem_owned_mib=100.0,
                    cpu_window_s=2.0,
                    **trp.view_fields(c),
                    **timed,
                )
            )
    return rows


OVER_CAP_VECTOR = "pgvector/sift1m"  # its tests with clients are not run
NOT_REACHED_VECTOR = "qdrant/cohere1m-tenant"  # one run of three under the recall floor: recall, and no speed
NO_STORE_VECTOR = "arangodb/cohere1m"  # the build of its one store ran out of memory
UNDER_WITH_CLIENTS = "qdrant/cohere1m.2clients"  # one run of three under the recall floor: no speed, latencies included
SHORT_CHANGES = "humemdb/cohere1m"  # the changing test of one run left no row


def vector_run(folder):
    """The schedule the kit's `vector-plan` label writes, rows and queue records of every cell of it, and the lane's verdict."""
    folder.mkdir(parents=True)
    schedule_file = folder / "schedule-three.json"
    with contextlib.redirect_stdout(io.StringIO()):
        assert not vector_cli.main(["plan", "--needed", "3", "--out", str(schedule_file)])
    sched = json.loads(schedule_file.read_text())
    rows, records, second = [], [], []
    for i, cid in enumerate([*sched["cells"], sched["control"]["copy"]]):
        real = cid.removesuffix("@aa")
        arm = real.split("/")[0]
        counted = client_runner.counted(real)
        plain = mixed_pass.sq.without_clients(real) if counted else None
        if plain == OVER_CAP_VECTOR:
            error = mixed_pass.not_run_text(plain, "over cap")
            rows.append(
                {"cell": cid, "mode": "static", "role": "static", "outcome": "over cap", "not_run_after": plain}
                | {"error": error}
            )
            continue
        for n in range(3):
            execid = f"e{i}-{n}"
            row = vq._row(execid, f"q{i}", real, backend=arm, engine_version="4.5.6", recall10=0.97)
            row.update(mem_owned_mib=200.0, cpu_window_s=3.0, disk_bytes=5 * 1048576, durability_readback={"wal": arm})
            if counted:
                del row["ingest_s"], row["index_s"]
                build = {"ingest_s": 10.0, "index_s": 20.0, "build_s": 30.0}
                row.update(store_phase="measure", store_build=build, clients=client_runner.split(real)[1])
                row.update(client_mode="threads", p95_ms=3.0, p99_ms=4.0, ops=5000)
                if plain == NO_STORE_VECTOR:
                    row.update(outcome="out of memory", qps=None, p50_ms=None, recall10=None)
                if cid == UNDER_WITH_CLIENTS and n == 0:
                    row.update(outcome="not reached", recall10=0.9)
            else:
                row.update(trp.stages(data=40.0 + n, index=80.0, finish=70.0))
                if cid == OVER_CAP_VECTOR:
                    row.update(outcome="over cap")
                if cid == NOT_REACHED_VECTOR and n == 0:
                    row.update(outcome="not reached", recall10=0.9)
                spec = vector_cli.datasets.SPECS[real.split("/")[1]]
                if changes.wanted(spec, row) and not (cid == SHORT_CHANGES and n == 0):
                    second.append(vc._second(exec_id=execid, job=f"q{i}"))
            rows.append(row)
            records.append(vq._rec(execid, f"q{i}", cid, start=float(len(records))))
    vq._write(folder, rows, records)
    (folder / "changes_rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in second))
    with contextlib.redirect_stdout(io.StringIO()):
        assert vector_cli.main(["verdict", "--out-dir", str(folder), "--schedule", str(schedule_file)]) == 0
    return sched


@pytest.fixture(scope="module")
def export(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("export")
    root, runs, units = tmp / "work", tmp / "runs", load_units()
    cells = {}
    for name, (folder, _, _) in rp.KITS.items():
        work = root / folder / "work"
        os.makedirs(work)
        cells[name] = planned(name)
        if name != "lifecycle":
            loads(work, folder, units)
        # the rule of the kit's schedules: three valid runs, no spread rule
        verdict = analyze.verdicts(lane_rows(name, cells[name]), None, {"needed": dict.fromkeys(cells[name], 3)})
        verdict["loads"] = table_core.load_records(str(work))
        verdict["loads_over_cap"] = table_core.over_cap_notes(str(work))[0]
        (work / "verdicts.json").write_text(json.dumps(verdict, default=str))
    check = text_search_cli.sample_check(
        {"ndcg_cut_10": 0.25, "recall_100": 0.5},
        {"ndcg_cut_10": 0.21, "recall_100": 0.41},
        trp.SAMPLE_IDS,
        ["q1"] * 3452,
    )
    check.update(backend="sqlite", config="aligned", dataset="nq")
    (root / "text/work/sample_check_sqlite.aligned.nq.json").write_text(json.dumps(check))
    sched = vector_run(root / "vector" / "run")
    cells["vector"] = dict.fromkeys(sched["cells"])

    (runs / RUN).mkdir(parents=True)
    run = dict(trp.run_json(), run=RUN)
    (runs / RUN / "run.json").write_text(json.dumps(run))
    with pytest.MonkeyPatch.context() as patch, contextlib.redirect_stdout(io.StringIO()):
        patch.setattr(page_build, "RUNS", runs)
        assert rp.main(["--results", str(root), "--run", RUN]) == 0
    payload = json.loads((runs / RUN / "payload.json").read_text())
    model = json.loads((runs / RUN / "page.json").read_text())
    return cells, payload, model, run


def test_the_export_expects_the_cells_the_kit_plans(export):
    for name in rp.KITS:
        assert set(rp.registered_cells(name)) == set(planned(name)), name
    assert set(rp.registered_vector_cells()) == set(export[0]["vector"])
    assert f"{rp.TPCC_WAREHOUSES}" == kit.config()["TPCC_WAREHOUSES"]


def entries(payload):
    return {(t["id"], e["workload"], e["backend"]): e["metrics"] for t in payload["tables"] for e in t["entries"]}


def row(payload, table_id, backend):
    found = [m for (t, _, b), m in entries(payload).items() if t == table_id and b == backend]
    assert len(found) == 1, (table_id, backend, len(found))
    return found[0]


def test_every_planned_cell_is_on_the_page(export):
    cells, payload, model, run = export
    shown = {w for _, w, _ in entries(payload)}
    for name, planned_cells in cells.items():
        missing = [
            c
            for c, cell in planned_cells.items()
            if c not in shown and (cell or {}).get("durability_class") != "strict"
        ]
        assert not missing, (name, len(missing), missing[:3])
    assert page_model_check.problems(model, run) == []
    assert "not run yet" not in json.dumps(model["sections"]).lower()


def test_load_time_and_memory_are_the_medians_of_the_loads(export):
    payload = export[1]
    sizes = [
        t for t in payload["tables"] if t["id"].endswith("-size") and not t["id"].startswith(("vector", "lifecycle"))
    ]
    assert {"text-search-size", "time-series-size", "table-oltp-tpcc-size", "graph-oltp-size"} <= {
        t["id"] for t in sizes
    }
    for table in sizes:
        loads_s = [e["metrics"]["load s"] for e in table["entries"] if "median" in e["metrics"].get("load s", {})]
        assert loads_s, table["id"]
        assert {(x["median"], x["min"], x["max"]) for x in loads_s} == {(7.0, 5.0, 9.0)}, table["id"]
        assert "median of the loads" in " ".join(table["conditions"]), table["id"]
    for section, sqlite in (("text-search", "SQLite FTS5"), ("time-series", "SQLite"), ("key-value", "SQLite")):
        memory = row(payload, f"{section}-load-memory", sqlite)["whole load MiB"]
        assert (memory["median"], memory["min"], memory["max"]) == (87.0, 85.0, 89.0), section
    assert row(payload, "document-oltp-load-memory", "MongoDB")["whole load MiB"]["text"] == "over cap"
    assert row(payload, "table-oltp-tpcc-size", "DuckDB")["load s"]["text"] == "out of memory"


@pytest.mark.parametrize("build_s", [7.0, {"median": 7.0, "min": 5.0, "max": 7.0, "n": 2}])
def test_a_load_figure_of_fewer_than_three_loads_stops_the_build(build_s):
    with pytest.raises(rp.PayloadError, match="three loads"):
        rp.check_counted_loads("document", planned("document"), {"sqlite": {"build_s": build_s}})


def test_failures_are_words_on_the_page(export):
    payload = export[1]
    words = {m[c]["text"] for m in entries(payload).values() for c in m if "text" in m[c]}
    assert {"over cap", "out of memory", "wrong", "did not finish"} <= words
    runs = {m["runs"]["text"] for m in entries(payload).values() if "runs" in m}
    assert f"0, {rp.NOT_RUN_REMARK}" in runs


def test_the_vector_tests_with_clients(export):
    payload = export[1]
    one = row(payload, "vector-cohere1m", "ArcadeDB embedded native")
    assert one["load and index s"]["median"] == 30.0
    many = row(payload, "vector-cohere1m-4clients", "ArcadeDB embedded native")
    assert many["queries/s"]["median"] == 500.0 and "load and index s" not in many
    assert row(payload, "vector-sift1m-2clients", "PostgreSQL pgvector")["runs"]["text"] == f"0, {rp.NOT_RUN_REMARK}"
    assert row(payload, "vector-cohere1m-1clients", "ArangoDB server")["queries/s"]["text"] == "out of memory"
    tenant = row(payload, "vector-cohere1m-tenant", "Qdrant")
    assert tenant["queries/s"]["text"] == "not reached" and tenant["recall@10 lowest"]["median"] == 0.9
    short = row(payload, "vector-cohere1m-tenant-4clients", "Qdrant")
    assert short["queries/s"]["median"] == 500.0  # only its one-client test missed the floor
    under = row(payload, "vector-cohere1m-2clients", "Qdrant")
    assert {under[c]["text"] for c in ("queries/s", "p50 ms", rp.P95_COLUMN, rp.P99_COLUMN)} == {"not reached"}
    assert row(payload, "vector-changes-cohere1m", "HumemDB embedded")["add p50 ms"] == {"text": "not recorded"}
    assert "median" in row(payload, "vector-changes-cohere1m", "SQLite vec1")["add p50 ms"]
    assert {t["id"] for t in payload["tables"]} >= {"vector-changes-cohere1m"}


def test_the_analytical_view_is_shown_on_and_off(export):
    payload = export[1]
    for section in ("graph-olap", "graph-olap-lsqb", "graph-olap-snb-bi"):
        on = row(payload, f"{section}-arcadedb-size", "ArcadeDB embedded native")
        off = row(payload, f"{section}-arcadedb-size", "ArcadeDB embedded native, no analytical view")
        assert on["view build s"]["median"] == 4.0 and off["view build s"]["text"] == "no view", section
