"""run_payload.py: the verdicts of a small pass as the payload of a run page. Every verdict here is made by the lane's own verdict function
(`table_analyze.verdicts`, the vector lane's `verdict` command) on small rows built with the lanes' test helpers, never typed by hand."""

from __future__ import annotations

import contextlib
import io
import json
import shutil
from pathlib import Path

import page_build
import page_model_check
import pytest
import run_payload as rp
import table_analyze as analyze
import test_table_lanes as tl
import test_vector_lane_queue as vq
from page_lanes import LANES

HERE = Path(__file__).resolve().parent
RUN = "99.01"
HOST = {"name": "test host", "cpu": "a processor", "memory": "64 GiB", "storage": "a disk", "os": "Linux"}
METRIC_OF = {"table": {"median_ms": 5.0}, "key_value": {"median_ms": 0.5, "ops_per_s": 1000.0}}


def kit_verdict(lane, special=None):
    """The real verdict of every registered cell of a kit, three runs each. `special`: {cell id: outcome, or None for no row at all}."""
    special = special or {}
    rows, t = [], 0.0
    for cid, c in rp.registered_cells(lane).items():
        outcome = special.get(cid, "answered")
        if outcome is None:
            continue
        metrics = METRIC_OF.get(lane, {"median_ms": 2.0}) if outcome == "answered" else {}
        for _ in range(3):
            t += 1.0
            keys = {k: c[k] for k in ("backend", "lane", "scale", "durability_class")}
            rows.append(
                tl._row(
                    c["workload"],
                    "parallel",
                    None,
                    **keys,
                    outcome=outcome,
                    metrics=metrics,
                    t1=t,
                    engine_version="1.2.3",
                )
            )
    return analyze.verdicts(rows, None, {"needed_spread": 5})


def vector_files(folder, outcomes=None):
    """rows.jsonl of every registered vector cell and the verdict.json the lane's `verdict` command prints from them."""
    from vector_lane import __main__ as cli

    outcomes = outcomes or {}
    cells = rp.registered_vector_cells()
    control = {"cell": "sqlite_vec1/sift1m", "copy": "sqlite_vec1/sift1m@aa"}
    rows, recs = [], []
    for i, cid in enumerate([*cells, control["copy"]]):
        arm = cid.split("/")[0]
        for n in range(3):
            execid = f"e{i}-{n}"
            row = vq._row(execid, f"q{i}", cid)
            row.update(
                backend=arm, engine_version="4.5.6", recall10=0.97, outcome=outcomes.get(cid, row.get("outcome"))
            )
            rows.append(row)
            recs.append(vq._rec(execid, f"q{i}", cid, start=float(n)))
    folder.mkdir(parents=True)
    vq._write(folder, rows, recs)
    (folder / "queue.json").write_text(
        json.dumps({"cells": cells, "control": control, "needed": 3, "needed_spread": 5})
    )
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert cli.main(["verdict", "--out-dir", str(folder)]) == 0
    (folder / "verdict.json").write_text(out.getvalue())


def work_root(tmp_path, special=None, vector=None):
    root = tmp_path / "work"
    for lane, (folder, _, _) in rp.KITS.items():
        (root / folder / "work").mkdir(parents=True)
        (root / folder / "work" / "verdicts.json").write_text(json.dumps(kit_verdict(lane, (special or {}).get(lane))))
    vector_files(root / "vector" / "run", vector)
    return root


def run_json():
    return {
        "run": RUN,
        "payload": "payload.json",
        "host": HOST,
        "lane_overrides": {
            ln["slug"]: {"data": f"data of {ln['slug']}, version 1", "queries": f"queries of {ln['slug']}"}
            for ln in LANES
        },
    }


def cells_of(payload, table_id):
    table = next(t for t in payload["tables"] if t["id"] == table_id)
    return table, {e["backend"]: e["metrics"] for e in table["entries"]}


SPECIAL = {
    "table": {
        "sqlite/table_olap/tpch_small/q01@-": "did not finish",
        "postgresql/table_olap/tpch_small/q01@-": "cannot express",
        "duckdb/table_olap/tpch_small/q01@-": "out of memory",
    }
}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("pass")
    root = work_root(tmp, SPECIAL, {"arangodb/sift1m": "not reached"})
    return root, rp.build_payload(root, run_json())


def test_figures_are_copied_from_the_verdict(built):
    root, payload = built
    verdict = json.loads((root / "kv/work/verdicts.json").read_text())
    cell = verdict["cells"][next(c for c in verdict["cells"] if c.startswith("redis/") and "/A.8clients@bounded" in c)]
    table, rows = cells_of(payload, "key-value-a-8clients")
    assert table["title"] == "Key-value: workload A, 8 clients"
    assert table["columns"] == ["median ms", "operations/s", "runs"]
    assert rows["Redis"]["operations/s"]["median"] == cell["ops_per_s"]["geomean"]
    assert rows["Redis"]["median ms"]["median"] == cell["median_ms"]["geomean"]
    assert rows["Redis"]["runs"] == {"text": "3"}
    vector = json.loads((root / "vector/run/verdict.json").read_text())["cells"]["qdrant/sift1m"]
    _, rows = cells_of(payload, "vector-sift1m")
    assert rows["Qdrant"]["queries/s"]["median"] == vector["qps"]["geomean"]
    assert rows["Qdrant"]["recall@10 lowest"]["median"] == vector["recall10"]["min"]


def test_an_outcome_without_a_speed_is_shown_as_its_word(built):
    _, payload = built
    _, rows = cells_of(payload, "table-olap-q01")
    assert rows["SQLite"]["median ms"] == {"text": "did not finish"}
    assert rows["PostgreSQL"]["median ms"] == {"text": "cannot express"}
    assert rows["DuckDB"]["median ms"] == {"text": "out of memory"}
    _, rows = cells_of(payload, "vector-sift1m")
    assert rows["ArangoDB server"]["queries/s"] == {"text": "not reached"}


def test_order_ranking_groups_and_the_arcadedb_table(built):
    _, payload = built
    table, rows = cells_of(payload, "table-olap-q02")
    assert list(rows)[:8] == [
        "ArcadeDB embedded native",
        "ArcadeDB server JVM",
        "ArangoDB server",
        "SurrealDB embedded",
        "SurrealDB server",
        "HumemDB embedded",
        "PostgreSQL",
        "SQLite",
    ]
    groups = {e["backend"]: e["scale"] for e in table["entries"]}
    assert groups["SQLite"] == groups["HumemDB embedded"] != groups["PostgreSQL"]
    _, four = cells_of(payload, "table-olap-arcadedb")
    assert {r.split(",")[0] for r in four} == {
        f"ArcadeDB {v}" for v in ("embedded JVM", "embedded native", "server JVM", "server native")
    }


def test_an_engine_whose_load_passed_its_limit_shows_over_cap(tmp_path):
    cells = [c for c in rp.registered_cells("document") if c.startswith("mongodb/")]
    root = work_root(tmp_path, {"document": dict.fromkeys(cells)})
    path = root / "document/work/verdicts.json"
    verdict = json.loads(path.read_text())
    verdict["loads_over_cap"] = [{"name": "mongodb", "scale": "openalex_small", "outcome": "over cap"}]
    path.write_text(json.dumps(verdict))
    payload = rp.build_payload(root, run_json())
    words = {
        v.get("text")
        for t in payload["tables"]
        if t["id"].startswith("document-")
        for e in t["entries"]
        if e["backend_key"] == "mongodb"
        for k, v in e["metrics"].items()
        if k != "runs"
    }
    assert words == {"over cap"}


@pytest.mark.parametrize("change", ["missing", "unknown cell", "unknown outcome"])
def test_an_incomplete_or_unknown_verdict_fails_the_build(tmp_path, change):
    root = work_root(tmp_path)
    path = root / "graph/work/verdicts.json"
    verdict = json.loads(path.read_text())
    cid = next(iter(verdict["cells"]))
    if change == "missing":
        del verdict["cells"][cid]
    elif change == "unknown cell":
        verdict["cells"]["nosuch/graph_olap/snb_small/q@-"] = verdict["cells"][cid]
    else:
        verdict["cells"][cid]["outcome"] = "lost"
    path.write_text(json.dumps(verdict))
    with pytest.raises(SystemExit) as err:
        rp.build_payload(root, run_json())
    assert ("lost" if change == "unknown outcome" else "nosuch" if change == "unknown cell" else cid) in str(err.value)


def test_the_changes_key_of_the_vector_verdict_is_optional_and_shown(built):
    root, payload = built
    assert not [t for t in payload["tables"] if t["id"].startswith("vector-changes")]
    verdict = json.loads((root / "vector/run/verdict.json").read_text())
    speeds = {f"{k}_{p}_ms": 1.5 for k in ("add", "replace", "delete", "search") for p in ("p50", "p99")}
    verdict["changes"] = {
        "qdrant/sift1m": {
            "workload": "changing_top10",
            "outcome": "reached",
            "n": 3,
            "recall10": 0.97,
            "spread_over_limit": True,
            **speeds,
        },
        "pgvector/sift1m": {"workload": "changing_top10", "outcome": "not reached", "n": 3, "recall10": 0.9},
    }
    tables, missing = rp.vector_tables(verdict, {}, "v")
    assert not missing
    rows = {e["backend"]: e["metrics"] for t in tables if t["id"] == "vector-changes-sift1m" for e in t["entries"]}
    assert rows["Qdrant"]["add p99 ms"]["median"] == 1.5
    assert rows["Qdrant"]["runs"] == {"text": "3, spread over the limit"}
    assert rows["PostgreSQL pgvector"]["add p50 ms"] == {"text": "not reached"}
    assert rows["SurrealDB embedded"]["add p50 ms"] == {"text": "not run"}
    assert rows["ArangoDB server"]["add p50 ms"] == {"text": "not reached"}  # no changes entry: the cell's own outcome


def test_the_page_of_the_run_passes_the_page_model_check(tmp_path, built, monkeypatch):
    root, _ = built
    runs = tmp_path / "runs"
    shutil.copytree(HERE / "runs" / "26.12", runs / "26.12")
    (runs / RUN).mkdir()
    (runs / RUN / "run.json").write_text(json.dumps(run_json()))
    monkeypatch.setattr(page_build, "RUNS", runs)
    assert rp.main(["--results", str(root), "--run", RUN]) == 0
    model = json.loads((runs / RUN / "page.json").read_text())
    assert page_model_check.problems(model, run_json()) == []
    text = json.dumps(model["sections"], ensure_ascii=False)
    assert f"Run {RUN} does not compare with run 26.12, because the design changed." in text
    assert "1.2.3" in text and "4.5.6" in text and "data of vector, version 1" in text
    assert "not run yet" not in text.lower()
    assert model["dataset"]["setup"]["hosts"]["test host"]["cpu"] == "a processor"


def test_run_2612_builds_to_the_same_bytes(monkeypatch):
    monkeypatch.setattr(page_build, "run_names", lambda: ["26.12"])
    assert page_build.render("26.12") == (HERE / "runs" / "26.12" / "page.json").read_text()
