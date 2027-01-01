"""run_payload.py: the verdicts of a small pass as the payload of a run page. Every verdict here is made by the lane's own verdict function
(`table_analyze.verdicts`, the vector lane's `verdict` command) on small rows built with the lanes' test helpers, never typed by hand."""

from __future__ import annotations

import ast
import contextlib
import hashlib
import io
import json
import re
from pathlib import Path

import bounded_class as bc
import page_build
import page_model_check
import pytest
import run_payload as rp
import table_analyze as analyze
import table_core
import test_table_lanes as tl
import text_search_cli
import text_search_data
import test_vector_lane_changes as vc
import test_vector_lane_queue as vq
from page_lanes import LANES
from vector_lane import verdict as vector_verdict

HERE = Path(__file__).resolve().parent
RUN = "99.01"
HOST = {"name": "test host", "cpu": "a processor", "memory": "64 GiB", "storage": "a disk", "os": "Linux"}
METRIC_OF = {"table": {"median_ms": 5.0}, "key_value": {"median_ms": 0.5, "ops_per_s": 1000.0}}


SAMPLE_IDS = [f"q{i}" for i in range(200)]
SAMPLE_SHA = text_search_data.sample_sha256(SAMPLE_IDS)


def stages(**peaks):
    """The memory fields of a load: `prepare` and `check` are the harness's own, so their peaks are in no figure."""
    parts = {"prepare": 999.0, **peaks, "check": 999.0}
    return {
        "load_mem_owned_mib": max(peaks.values()),
        "load_stages": [{"stage": k, "s": 1.0, "mem_owned_mib": v, "mem_file_mib": 1.0} for k, v in parts.items()],
    }


def write_fields(lane, engine, klass):
    """The durability fields of a write row, made by the functions the lanes call: key-value and lifecycle name them their own way."""
    back = {"journal_mode": f"{engine} as asked"}
    if lane == "key_value":
        return rp.key_value_cells.kd.row_fields(engine, klass, back)
    if lane == "lifecycle":
        fields = {"durability_readback": back, **rp.lifecycle_cells.durability_fields(engine, klass)}
        return {**fields, "class_flag": "stricter" if engine == "duckdb" else None}
    if engine == "duckdb":
        return {**bc.row_fields("duckdb", klass, back), "durability_flag": "stricter"}
    return {**bc.row_fields("sqlite", klass, back), "durability_flag": None}


def view_fields(cell):
    """What the row of an ArcadeDB `on` arm holds about its Graph Analytical View: the graph, LSQB, and SNB BI reads (not SNB Interactive, not writes)."""
    b, scale = cell["backend"], cell["scale"]
    has = (
        cell["lane"].startswith("graph")
        and b.startswith("arcadedb")
        and not b.endswith("_nogav")
        and not scale.startswith("snbiv1_")
    )
    return {"gav_build_s": 4.0, "gav_memory_bytes": 2 * 1048576} if has else {}


def kit_verdict(lane, special=None, *, sealed=False):
    """The real verdict of every registered cell of a kit, three runs each. `special`: {cell id: outcome, or None for no row at all}."""
    special = special or {}
    rows, t = [], 0.0
    for cid, c in rp.registered_cells(lane, sealed=sealed).items():  # `sealed`: the cells of run 26.12.1
        outcome = special.get(cid, "answered")
        if outcome is None:
            continue
        metrics = METRIC_OF.get(lane, {"median_ms": 2.0})
        if c["workload"].startswith("bulk-load"):
            metrics = {"build_s": 9.0} if lane == "text_search" else {"ingest_s": 9.0}
        metrics = metrics if outcome == "answered" else {}
        scores = {}
        if c["workload"].split(".")[0] in ("T02", "T08") and "clients" not in c["workload"]:
            scores = {"ndcg_cut_10": 0.25, "recall_100": 0.5, "judged_queries": 200, "scored_sample_sha256": SAMPLE_SHA}
        if c["durability_class"] == "strict":
            metrics = {k: 3 * v for k, v in metrics.items()}
        if c["durability_class"] != "-":
            scores.update(write_fields(lane, c["backend"], c["durability_class"]))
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
                    mem_owned_mib=100.0,
                    cpu_window_s=2.0,
                    **view_fields(c),
                    **scores,
                )
            )
    verdict = analyze.verdicts(rows, None, {"needed_spread": 5})
    stores = {table_core.store_name(c) for c in rp.registered_cells(lane).values()}
    if lane == "text_search":
        stores = {f"nq/{b}.aligned" for b in stores}
    memory = stages(data=60.0, index=90.0)
    verdict["loads"] = {s: {"build_s": 7.0, "index_s": 1.0, "store_bytes": 3 * 1048576, **memory} for s in stores}
    return verdict


def vector_files(folder, outcomes=None, *, scale="small", legacy=False):
    """rows.jsonl of every registered vector cell and the verdict.json the lane's `verdict` command prints from them."""
    from vector_lane import __main__ as cli

    outcomes = outcomes or {}
    cells = rp.registered_vector_cells(scale, legacy)
    sift = "sift1m" if scale == "small" else "sift10m"
    control = {"cell": f"sqlite_vec1/{sift}", "copy": f"sqlite_vec1/{sift}@aa"}
    rows, recs = [], []
    for i, cid in enumerate([*cells, control["copy"]]):
        arm = cid.split("/")[0]
        for n in range(3):
            execid = f"e{i}-{n}"
            row = vq._row(execid, f"q{i}", cid)
            row.update(
                backend=arm,
                engine_version="4.5.6",
                recall10=0.97,
                mem_owned_mib=200.0,
                cpu_window_s=3.0,
                disk_bytes=5 * 1048576,
                **stages(data=40.0 + n, index=80.0, finish=70.0),
                outcome=outcomes.get(cid, row.get("outcome")),
                durability_readback={"wal": arm},
                loss_window="a window",
                loss_window_fits_1s="no",
                durability_flag="stricter" if arm == "qdrant" else None,
            )
            rows.append(row)
            recs.append(vq._rec(execid, f"q{i}", cid, start=float(n)))
    folder.mkdir(parents=True)
    vq._write(folder, rows, recs)
    (folder / "queue.json").write_text(
        json.dumps({"cells": cells, "control": control, "needed": 3, "needed_spread": 5})
    )
    with contextlib.redirect_stdout(io.StringIO()) as out:
        assert cli.main(["verdict", "--out-dir", str(folder)]) == 0
    # the command writes the file the builder reads, and still prints it
    assert json.loads((folder / "verdict.json").read_text()) == json.loads(out.getvalue())


def work_root(tmp_path, special=None, vector=None, *, legacy=False):
    root = tmp_path / "work"
    for lane, (folder, _, _) in rp.KITS.items():
        (root / folder / "work").mkdir(parents=True)
        (root / folder / "work" / "verdicts.json").write_text(
            json.dumps(kit_verdict(lane, (special or {}).get(lane), sealed=legacy))
        )
    check = text_search_cli.sample_check(
        {"ndcg_cut_10": 0.25, "recall_100": 0.5}, {"ndcg_cut_10": 0.21, "recall_100": 0.41}, SAMPLE_IDS, ["q1"] * 3452
    )
    check.update(backend="sqlite", config="aligned", dataset="nq")
    (root / "text/work/sample_check_sqlite.aligned.nq.json").write_text(json.dumps(check))
    vector_files(root / "vector" / "run", vector, legacy=legacy)
    return root


def run_json():
    return {
        "run": RUN,
        "payload": "payload.json",
        "host": HOST,
        "lane_overrides": {ln["slug"]: {"data": f"data of {ln['slug']}, version 1"} for ln in LANES},
    }


def is_durability(table_id):
    return table_id.endswith("-durability") or "-strict-cost" in table_id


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


def test_the_payload_names_the_files_it_was_built_from(built):
    root, payload = built
    read = sorted(
        p for p in root.rglob("*") if p.name in ("verdicts.json", "verdict.json", "rows.jsonl", "changes_rows.jsonl")
    )
    assert payload["inputs"] == {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in read}
    assert {"kv/work/verdicts.json", "vector/run/verdict.json", "vector/run/rows.jsonl"} <= set(payload["inputs"])


def test_figures_are_copied_from_the_verdict(built):
    root, payload = built
    verdict = json.loads((root / "kv/work/verdicts.json").read_text())
    cell = verdict["cells"][next(c for c in verdict["cells"] if c.startswith("redis/") and "/A.4clients@bounded" in c)]
    table, rows = cells_of(payload, "key-value-a-4clients")
    assert table["title"] == "Key-value: workload A, 4 clients"
    assert table["columns"] == [
        "stored as",
        "durability flag",
        *("median ms", "min median ms", "max median ms"),
        *("operations/s", "min operations/s", "max operations/s"),
        "runs",
    ]
    assert rows["Redis"]["operations/s"]["median"] == cell["ops_per_s"]["median"]
    assert rows["Redis"]["min median ms"]["median"] == cell["median_ms"]["min"]
    assert rows["Redis"]["max median ms"]["median"] == cell["median_ms"]["max"]
    assert rows["Redis"]["runs"] == {"text": "3"}
    vector = json.loads((root / "vector/run/verdict.json").read_text())["cells"]["qdrant/sift1m"]
    _, rows = cells_of(payload, "vector-sift1m")
    assert rows["Qdrant"]["queries/s"]["median"] == vector["qps"]["median"]
    assert rows["Qdrant"]["recall@10 lowest"]["median"] == vector["recall10"]["min"]


def test_a_verdict_carries_median_range_spread_and_resources():
    values = [10.0, 30.0, 11.0, 12.0, 13.0]
    rows = [
        tl._row("q01", "parallel", v, t1=float(i), mem_owned_mib=100.0 + i, cpu_window_s=None)
        for i, v in enumerate(values)
    ]
    cell = next(iter(analyze.verdicts(rows, None, {"needed_spread": 5})["cells"].values()))
    figure = cell["median_ms"]
    assert (figure["median"], figure["min"], figure["max"]) == (12.0, 10.0, 30.0)
    assert figure["geomean"] == pytest.approx((10 * 30 * 11 * 12 * 13) ** 0.2)
    assert cell["spread_over_limit"] is True
    assert cell["resources"] == {"mem_owned_mib": {"median": 102.0, "min": 100.0, "max": 104.0, "n": 5}}
    assert rp.runs_stat(cell) == {"text": "5, spread over the limit"}


def test_a_verdict_carries_what_its_rows_say_about_durability():
    """The two namings of the flag and of "within 1 s", the setting READ BACK (never the one asked), and nothing for a fact that no row has."""
    kit = {**bc.row_fields("duckdb", "bounded", {"wal": "on", "class_flag": "stricter"}), "durability_flag": "stricter"}
    assert bc.durability_of([{}, kit]) == {
        "setting": "wal=on",
        "loss_window": "none: syncs at every commit",
        "within_1s": "not applicable",
        "flag": "stricter than the class",
    }
    other = {"class_flag": "class unreachable", "window_within_1s": "not verified", "durability_setting": "asked"}
    assert bc.durability_of([other]) == {"within_1s": "not verified", "flag": "class unreachable"}
    assert (
        bc.durability_of([rp.key_value_cells.kd.row_fields("sqlite", "bounded", {"error": "closed"})])["flag"] == "none"
    )
    assert "setting" not in bc.durability_of([rp.key_value_cells.kd.row_fields("sqlite", "bounded", None)])
    assert bc.durability_of([{"backend": "x"}]) == {}
    # DuckDB pins no key, so its read-back is empty; a value that was only asked for is not shown
    duck = {**bc.row_fields("duckdb", "bounded", {}), "durability_flag": "stricter"}
    assert bc.durability_of([duck])["setting"] == "no setting to read back"
    assert bc.durability_of([{"durability_readback": {"appendfsync": "always", "appendfsync_asked": "no"}}])[
        "setting"
    ] == ("appendfsync=always")
    # memory, threads and build identity are on the same read-back and are not the setting
    back = {"txWalFlush": 0, "heap": "4g", "arcadedb_form": "server", "store": {"sync": "1s", "threads": 2}}
    assert bc.durability_of([{"durability_readback": back}])["setting"] == "txWalFlush=0, store=(sync=1s)"
    neo4j = {"durability_readback": {"heap": "4g", "pagecache": "2g"}, "durability_flag": "stricter"}
    assert bc.durability_of([neo4j])["setting"] == "no setting to read back"
    postgres = {
        "synchronous_commit": "off",
        "shared_buffers": "2GB",
        "effective_cache_size": "6GB",
    }  # the lifecycle lane
    assert bc.durability_of([{"durability_readback": postgres}])["setting"] == "synchronous_commit=off"
    surreal = {"sync": "1s", "core": "4.0.0", "read_back_from": "the `sync` option of the store path"}  # the graph lane
    assert bc.durability_of([{"durability_readback": surreal}])["setting"] == "sync=1s"
    stack = {"sqlite_synchronous": "NORMAL", "members": "x", "member_settings": {"vectors": "no setting changed"}}
    assert bc.durability_of([{"durability_readback": stack}])["setting"] == (
        "sqlite_synchronous=NORMAL, member_settings=(vectors=no setting changed)"
    )
    # a key that could not be read is left out, so the read-back of a later run is used
    unread = {"durability_readback": {"rocksdb.sync-interval": "unreadable: ServerError", "waitForSync": None}}
    good = {"durability_readback": {"rocksdb.sync-interval": 100}}
    assert bc.durability_of([unread]) == {}
    assert bc.durability_of([unread, good])["setting"] == "rocksdb.sync-interval=100"
    assert "`" not in bc.durability_of([bc.row_fields("sqlite", "bounded", None)])["loss_window"]
    arango = {"waitForSync": {"person": False, "knows": False}, "OMP_NUM_THREADS": "2"}  # the graph lane
    assert bc.durability_of([{"durability_readback": arango}])["setting"] == "waitForSync=(person=False, knows=False)"
    rows = [tl._row("q01", "parallel", 1.0, t1=1.0, **kit)]
    cell = next(iter(analyze.verdicts(rows, None, {"needed_spread": 5})["cells"].values()))
    assert cell["durability"]["flag"] == "stricter than the class"


def test_every_registered_class_setting_is_shown():
    """A setting that a durability class pins is a durability setting, so the page shows it when it is read back."""
    keys = set()
    for path in Path(bc.__file__).parent.glob("*_lane*/**/*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "CLASS_SETTINGS" for t in node.targets):
                for cls in node.value.values if isinstance(node.value, ast.Dict) else ():
                    keys |= {k.value for k in getattr(cls, "keys", ()) if isinstance(k, ast.Constant)}
    assert {"synchronous", "txWalFlush", "waitForSync"} <= keys
    assert [k for k in sorted(keys) if not bc.DURABILITY_KEY.search(k)] == []


def test_every_write_lane_has_the_settings_and_the_cost_of_strict(built):
    """Design 3.0, "What the page shows about durability": both tables beside the write cells, never ranked, and `strict` in no other table."""
    _, payload = built
    write = {
        rp.slug_of(rp.lane_of(lane), c)
        for lane in rp.KITS
        for c in rp.registered_cells(lane).values()
        if c["durability_class"] != "-"
    }
    ids = {t["id"] for t in payload["tables"]}
    assert {i.removesuffix("-durability") for i in ids if i.endswith("-durability")} == write
    strict = {
        rp.slug_of(rp.lane_of(lane), c)
        for lane in rp.KITS
        for c in rp.registered_cells(lane).values()
        if c["durability_class"] == "strict"
    }
    assert write - strict == {"table-oltp-tpcc", "graph-oltp-snb-interactive"}  # suites with no check cell of their own
    assert {i.split("-strict-cost")[0] for i in ids if "-strict-cost" in i} == strict
    for table in payload["tables"]:
        if is_durability(table["id"]):
            assert not any("best" in s for e in table["entries"] for s in e["metrics"].values()), table["id"]
            slug = table["id"].split("-durability")[0].split("-strict-cost")[0]
            blocks = payload["lane_blocks"][rp.section_of(slug)[0]]
            assert {"type": "benchmarkTable", "tableId": table["id"], "showDigests": False} in blocks
        else:
            assert not any("strict" in e["backend"] or "@strict" in e["workload"] for e in table["entries"])
    table, rows = cells_of(payload, "table-oltp-durability")
    assert table["columns"] == ["setting as read back", "loss window", "window within 1 s", "durability flag"]
    assert rows["SQLite"]["setting as read back"] == {"text": "journal_mode=sqlite as asked"}
    assert rows["SQLite"]["durability flag"] == {"text": "none"}
    assert rows["DuckDB"]["durability flag"] == {"text": "stricter than the class"}
    table, rows = cells_of(payload, "table-oltp-strict-cost")
    columns = ["median ms at bounded", "median ms at strict", "ratio strict / bounded"]
    assert table["columns"] == [*columns, "runs at bounded", "runs at strict"]
    assert [rows["SQLite"][c]["median"] for c in columns] == [5.0, 15.0, 3.0]
    assert rows["SQLite"]["runs at strict"] == {"text": "3"}
    assert {e["version_name"] for e in table["entries"] if e["backend"] == "SQLite"} == {"SQLite: 1.2.3"}
    assert rows["DuckDB"]["median ms at bounded"]["median"] == 5.0
    assert rows["DuckDB"]["median ms at strict"] == {"text": "stricter than the class"}


def test_every_write_row_carries_the_mark_of_its_engine(built):
    _, payload = built
    _, rows = cells_of(payload, "table-oltp-read_modify_write-1clients")
    assert rows["DuckDB"]["durability flag"] == {"text": "stricter than the class"}
    assert rows["SQLite"]["durability flag"] == {"text": "none"}
    _, rows = cells_of(payload, "table-oltp-overview-embedded")
    assert rows["durability flag"]["DuckDB"] == {"text": "stricter than the class"}
    _, rows = cells_of(payload, "key-value-arcadedb")
    assert {m["durability flag"]["text"] for r, m in rows.items() if "workload C" in r} == {"read or bulk load"}
    assert "durability flag" not in cells_of(payload, "key-value-c-1clients")[0]["columns"]
    assert "durability flag" not in cells_of(payload, "table-olap-q02")[0]["columns"]


def test_a_verdict_without_the_durability_facts_says_not_recorded(built):
    """A verdict of rows that lack the fields: the build does not stop and guesses nothing."""
    verdict = json.loads((built[0] / rp.KITS["graph"][0] / "work/verdicts.json").read_text())
    for cell in verdict["cells"].values():
        cell.pop("durability", None)
    tables, missing = rp.kit_tables("graph", verdict, "s")
    assert not missing
    table = next(t for t in tables["graph-oltp"][0] if t["id"] == "graph-oltp-durability")
    assert {s["text"] for e in table["entries"] for s in e["metrics"].values()} == {"not recorded"}


def test_the_vector_lane_has_only_the_settings_table(built):
    root, payload = built
    assert not [t for t in payload["tables"] if t["id"] == "vector-durability"]  # no changing test, no write
    verdict = json.loads((root / "vector/run/verdict.json").read_text())
    verdict["changes"] = {"qdrant/sift1m": vector_verdict.changes_figure([vc._second()])}
    (tables, blocks), _ = rp.vector_tables(verdict, {}, "v")
    by_id = {t["id"]: {e["backend"]: e["metrics"] for e in t["entries"]} for t in tables}
    assert by_id["vector-durability"]["Qdrant"]["setting as read back"] == {"text": "wal=qdrant"}
    assert by_id["vector-durability"]["Qdrant"]["durability flag"] == {"text": "stricter than the class"}
    assert by_id["vector-changes-sift1m"]["Qdrant"]["durability flag"] == {"text": "stricter than the class"}
    assert not [i for i in by_id if "strict-cost" in i]
    four = next(t for t in tables if t["id"] == "vector-arcadedb-changes")
    assert "result" in four["columns"]  # no ArcadeDB version has a figure: the table still says `not run`
    assert {e["metrics"]["result"]["text"] for e in four["entries"]} == {"not run"}
    assert {"type": "benchmarkTable", "tableId": "vector-durability", "showDigests": False} in blocks


def test_the_load_records_of_a_work_folder(tmp_path):
    for store in ("sqlite", "nq/sqlite.aligned"):
        (tmp_path / "store" / store).mkdir(parents=True)
        (tmp_path / "store" / store / "load.json").write_text(
            json.dumps({"build_s": 2.5, "store_bytes": 10, "rows": 1})
        )
    got = table_core.load_records(str(tmp_path))
    assert got["sqlite"] == got["nq/sqlite.aligned"] == {"build_s": 2.5, "index_s": None, "store_bytes": 10}


def test_every_row_says_whether_the_database_used_a_built_in_type(built):
    """#788, "Rules": a column where a row is a database, a first row where a column is one."""
    _, payload = built
    for table in payload["tables"]:
        if is_durability(table["id"]):  # the columns of design 3.0 and no other
            assert "stored as" not in table["columns"], table["id"]
        elif "-overview-" in table["id"]:
            first = table["entries"][0]
            assert first["backend"] == "stored as", table["id"]
            assert all(first["metrics"][c]["text"] for c in table["columns"]), table["id"]
        else:
            assert table["columns"][0] == "stored as", table["id"]
            assert all(e["metrics"]["stored as"]["text"] for e in table["entries"]), table["id"]
    _, rows = cells_of(payload, "table-olap-q02")
    assert rows["SQLite"]["stored as"] == {"text": "built-in: SQL tables"}
    assert rows["ArcadeDB server JVM"]["stored as"] == {"text": "not measured"}
    assert any("model-types.md" in m for m in payload["method"])


def test_every_metric_a_lane_records_has_a_label():
    """Walks the lanes' own cell code for the names it puts in a row's `metrics`, and the vector lane's metric constants."""
    names = set()
    for path in HERE.glob("*/*_cells.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            values = []
            if isinstance(node, ast.Dict):
                pairs = zip(node.keys, node.values)
                values = [v for k, v in pairs if isinstance(k, ast.Constant) and k.value == "metrics"]
            elif isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Subscript) and getattr(t.slice, "value", None) == "metrics" for t in node.targets
            ):
                values = [node.value]
            for value in values:
                for sub in ast.walk(value):
                    if isinstance(sub, ast.Dict):
                        names.update(k.value for k in sub.keys if isinstance(k, ast.Constant))
    assert {"median_ms", "ops_per_s", "total_s", "build_s", "ingest_s"} <= names, "the walk found too little"
    assert names | set(vector_verdict.METRICS) <= set(rp.METRICS)
    assert tuple(rp.CHANGE_SPEEDS) == vector_verdict.CHANGE_SPEEDS


def test_overview_size_and_cost_then_collapsed_tables(built):
    _, payload = built
    blocks = payload["lane_blocks"]["table-olap"]
    assert [b.get("tableId") for b in payload["lane_blocks"]["key-value"][2:5]] == [
        "key-value-size",
        "key-value-load-memory",
        "key-value-durability",
    ]
    assert [b.get("tableId") for b in blocks[:4]] == [
        "table-olap-overview-embedded",
        "table-olap-overview-server",
        "table-olap-size",
        "table-olap-load-memory",
    ]
    assert [b["type"] for b in blocks[4:]] == ["details"]  # no table of ArcadeDB's versions: it is not measured here
    assert payload["lane_blocks"]["document-olap"][-1]["body"] == [
        {"type": "benchmarkTable", "tableId": "document-olap-arcadedb"},
        {"type": "benchmarkTable", "tableId": "document-olap-arcadedb-size"},
        {"type": "benchmarkTable", "tableId": "document-olap-arcadedb-load-memory"},
    ]
    table, rows = cells_of(payload, "table-olap-overview-embedded")
    assert "PostgreSQL" not in table["columns"] and "SQLite" in table["columns"]
    assert rows["q01, median ms"]["SQLite"] == {"text": "did not finish"}
    assert rows["q02, median ms"]["SQLite"]["median"] == 5.0
    table, rows = cells_of(payload, "table-olap-size")
    assert table["columns"] == ["stored as", "load s", "peak memory MiB", "CPU s", "disk MiB"]
    assert rows["HumemDB embedded"]["load s"] == {"median": 7.0, "best": True}
    assert rows["HumemDB embedded"]["disk MiB"] == {"median": 3.0, "best": True}
    assert rows["HumemDB embedded"]["peak memory MiB"]["median"] == 100.0
    assert rows["SQLite"]["peak memory MiB"] == {"text": "did not finish"}
    assert "q01" in table["conditions"][0] and "outside the timed pass" in table["conditions"][0]
    # text search and time series take the load from the timed bulk-load cell
    _, rows = cells_of(payload, "time-series-size")
    assert rows["HumemDB embedded"]["load s"]["median"] == 9.0
    _, rows = cells_of(payload, "vector-size")
    assert rows["Qdrant, sift1m"]["load s"]["median"] == 30.0
    assert rows["Qdrant, sift1m"]["disk MiB"] == {"median": 5.0, "min": 5.0, "max": 5.0, "n": 3, "best": True}
    assert rows["Qdrant, sift1m"]["CPU s"]["median"] == 3.0


def test_the_memory_of_the_load_is_shown_per_stage(built):
    _, payload = built
    columns = ["whole load MiB", "rows going in MiB", "building indexes MiB", "last steps MiB"]
    table, rows = cells_of(payload, "document-olap-load-memory")
    assert table["columns"] == ["stored as", *columns]
    mine = [rows["HumemDB embedded"][c] for c in columns]
    assert mine == [
        {"median": 90.0, "best": True},
        {"median": 60.0},
        {"median": 90.0},
        {"text": "in no part of its own"},
    ]
    assert rp.LOAD_MEMORY_NOTE in table["conditions"]
    _, rows = cells_of(payload, "vector-load-memory")
    mine = [rows["Qdrant, sift1m"][c]["median"] for c in columns]
    assert mine == [80.0, 41.0, 80.0, 70.0]  # medians over the runs: each run of a vector cell loads its own store
    ids = {t["id"] for t in payload["tables"]}
    assert {i.removesuffix("-size") for i in ids if i.endswith("-size")} - {"lifecycle", "lifecycle-arcadedb"} == {
        i.removesuffix("-load-memory") for i in ids if i.endswith("-load-memory")
    }


def test_a_load_with_no_memory_record_says_why():
    verdict = kit_verdict("key_value")
    verdict["loads"]["sqlite"] = {"build_s": 7.0, "index_s": 1.0, "store_bytes": 1}
    tables = rp.kit_tables("key_value", verdict, "x")[0]["key-value"][0]
    table = next(t for t in tables if t["id"] == "key-value-load-memory")
    row = next(e["metrics"] for e in table["entries"] if e["backend_key"] == "sqlite")
    assert {row[c]["text"] for c in rp.LOAD_MEMORY.values()} == {"not recorded"}
    # a query that ran out of memory says nothing about the load; a load that did leaves a record of its own
    first = next(i for i, c in rp.registered_cells("key_value").items() if c["backend"] == "sqlite")
    for change, word in (
        ({}, "not recorded"),
        ({"loads_over_cap": [{"name": "sqlite", "outcome": "out of memory"}]}, "out of memory"),
    ):
        verdict["cells"][first] = {"outcome": "out of memory", "n": 0}
        verdict["loads"].pop("sqlite", None)
        tables = rp.kit_tables("key_value", {**verdict, **change}, "x")[0]["key-value"][0]
        table = next(t for t in tables if t["id"] == "key-value-load-memory")
        row = next(e["metrics"] for e in table["entries"] if e["backend_key"] == "sqlite")
        assert {row[c]["text"] for c in rp.LOAD_MEMORY.values()} == {word}
    same = {
        "load_stages": [
            {"stage": n, "mem_owned_mib": m}
            for n, m in (("data", 5.0), ("index", 9.0), ("data", 7.0), ("check", 50.0), ("finish", None))
        ]
    }
    assert rp.memory_peak.stage_peaks(same) == {"data": 7.0, "index": 9.0, "finish": None}
    stats = rp.load_memory_stats(
        rp.load_memory_of(
            {"load_mem_owned_mib": 9.0, "load_stages": [*same["load_stages"][:1], same["load_stages"][-1]]}
        ),
        "x",
    )
    assert [s.get("median", s.get("text")) for s in stats.values()] == [
        9.0,
        5.0,
        "in no part of its own",
        "not recorded",
    ]


def test_the_memory_of_a_failed_load_is_never_best_and_a_failed_vector_cell_says_so(tmp_path):
    verdict = kit_verdict("time_series")
    cid = next(
        i
        for i, c in rp.registered_cells("time_series").items()
        if (c["backend"], c["workload"], c["durability_class"]) == ("sqlite", rp.LOAD_CELL["time_series"][0], "bounded")
    )
    verdict["cells"][cid] = {"outcome": "wrong", "n": 0}
    verdict["loads"]["sqlite"]["load_mem_owned_mib"] = 1.0
    tables = rp.kit_tables("time_series", verdict, "x")[0]["time-series"][0]
    table = next(t for t in tables if t["id"] == "time-series-load-memory")
    whole = {e["backend_key"]: e["metrics"]["whole load MiB"] for e in table["entries"]}
    assert whole["sqlite"] == {"median": 1.0} and whole["humemdb"]["best"]
    vector_files(tmp_path / "run", {"qdrant/sift1m": "out of memory"})
    tables = rp.vector_tables(json.loads((tmp_path / "run/verdict.json").read_text()), {}, "x")[0][0]
    table = next(t for t in tables if t["id"] == "vector-load-memory")
    row = next(e["metrics"] for e in table["entries"] if e["backend"] == "Qdrant, sift1m")
    assert {row[c]["text"] for c in rp.LOAD_MEMORY.values()} == {"out of memory"}


def test_an_outcome_without_a_speed_is_shown_as_its_word(built):
    _, payload = built
    _, rows = cells_of(payload, "table-olap-q01")
    assert rows["SQLite"]["median ms"] == {"text": "did not finish"}
    assert rows["PostgreSQL"]["median ms"] == {"text": "cannot express"}
    assert rows["DuckDB"]["median ms"] == {"text": "out of memory"}
    _, rows = cells_of(payload, "vector-sift1m")
    assert rows["ArangoDB server"]["queries/s"] == {"text": "not reached"}
    # the overview keeps the recall that was reached, and no speed
    _, rows = cells_of(payload, "vector-overview-server")
    recall = next(k for k in rows if k.startswith("sift1m, recall@10"))
    assert rows[recall]["ArangoDB server"] == {"median": 0.97}
    assert all(
        m["ArangoDB server"] == {"text": "not reached"}
        for k, m in rows.items()
        if k.startswith("sift1m, ") and k != recall
    )


def test_a_size_table_marks_no_vector_cell_without_a_result(built):
    """Every database has the same disk figure here: those that were reached tie for best, and the one that was not is never marked."""
    verdict = json.loads((built[0] / "vector/run/verdict.json").read_text())
    cells = verdict["cells"]
    cells["arangodb/sift1m"]["resources"] = cells["qdrant/sift1m"]["resources"]
    (tables, _), _ = rp.vector_tables(verdict, {}, "s")
    rows = {e["backend"]: e["metrics"] for t in tables if t["id"] == "vector-size" for e in t["entries"]}
    figure_ = {"median": 5.0, "min": 5.0, "max": 5.0, "n": 3}
    assert rows["Qdrant, sift1m"]["disk MiB"] == {**figure_, "best": True}
    assert rows["ArangoDB server, sift1m"]["disk MiB"] == figure_


def test_the_disk_of_a_failed_load_is_printed_and_never_best(built):
    verdict = json.loads((built[0] / rp.KITS["time_series"][0] / "work/verdicts.json").read_text())
    cid = next(
        c for c in verdict["cells"] if c.startswith("sqlite/") and f"/{rp.LOAD_CELL['time_series'][0]}@bounded" in c
    )
    verdict["cells"][cid]["outcome"] = "wrong"
    tables, _ = rp.kit_tables("time_series", verdict, "s")
    table = next(t for t in tables["time-series"][0] if t["id"] == "time-series-size")
    rows = {e["backend"]: e["metrics"] for e in table["entries"]}
    assert rows["SQLite"]["load s"] == {"text": "wrong"}
    assert "median" in rows["SQLite"]["disk MiB"] and "best" not in rows["SQLite"]["disk MiB"]
    assert rows["HumemDB embedded"]["disk MiB"]["best"]
    assert rows["SQLite"]["peak memory MiB"]["best"]  # a figure of its query cell, which was answered
    assert not any("not_ranked" in e for e in table["entries"])


def test_a_database_that_did_not_run_leaves_its_size_table_without_a_best(tmp_path):
    cid = "sqlite/table_olap/tpch_small/q01@-"
    root = work_root(tmp_path, {"table": {cid: "not run"}})
    verdict = json.loads((root / rp.KITS["table"][0] / "work/verdicts.json").read_text())
    verdict["loads"].pop("sqlite", None)
    tables, _ = rp.kit_tables("table", verdict, "s")
    table = next(t for t in tables["table-olap"][0] if t["id"] == "table-olap-size")
    sqlite = next(e for e in table["entries"] if e["backend"] == "SQLite")["metrics"]
    assert sqlite["load s"] == sqlite["disk MiB"] == {"text": "not run"}
    assert not any(stat.get("best") for e in table["entries"] for stat in e["metrics"].values())


def test_size_rows_of_two_data_sets_are_not_ranked_together(built):
    table, _ = cells_of(built[1], "vector-size")
    groups = {e["backend"]: e["scale"] for e in table["entries"]}
    assert groups["Qdrant, sift1m"] == "server sift1m" and len(set(groups.values())) > 2


FOUR_VERSIONS = {f"ArcadeDB {v}" for v in ("embedded JVM", "embedded native", "server JVM", "server native")}


def test_every_arcadedb_version_has_its_size_and_cost(built):
    """#793: the main tables show two versions, the ArcadeDB tables show all four, size and cost too."""
    _, payload = built
    for table_id in ("document-olap-arcadedb-size", "vector-arcadedb-size"):
        _, four = cells_of(payload, table_id)
        assert {r.split(",")[0] for r in four} == FOUR_VERSIONS
    for table_id in ("document-olap-size", "vector-size"):
        _, main = cells_of(payload, table_id)
        assert {r.split(",")[0] for r in main if r.startswith("ArcadeDB")} == {
            "ArcadeDB embedded native",
            "ArcadeDB server JVM",
        }


def test_every_suite_has_its_own_tables_in_the_section_of_its_lane(built):
    """TPC-C, LSQB, and the two LDBC suites: other data than the lane's own queries, so never in one table with them."""
    root, payload = built
    tables = {t["id"]: t for t in payload["tables"]}
    assert len(tables) == len(payload["tables"])
    of_section = payload["lane_tables"]
    for section, slug, name, scale, operations in (
        ("table-oltp", "table-oltp-tpcc", "Table OLTP, TPC-C", "tpcc_small", 3),
        (
            "graph-olap",
            "graph-olap-lsqb",
            "Graph OLAP, LSQB",
            "lsqb_small",
            36,
        ),  # 9 queries, each also at 1, 2, and 4 clients
        (
            "graph-oltp",
            "graph-oltp-snb-interactive",
            "Graph OLTP, LDBC SNB Interactive",
            "snbiv1_small",
            4 * 29,
        ),  # the 29 queries also at 1, 2, and 4 clients
        ("graph-olap", "graph-olap-snb-bi", "Graph OLAP, LDBC SNB BI", "snbbi_small", 4 * 20),
    ):
        mine = [i for i in of_section[section] if i.startswith(slug)]
        assert {f"{slug}-overview-embedded", f"{slug}-overview-server", f"{slug}-size"} <= set(mine)
        assert all(tables[i]["title"].startswith(name) for i in mine)
        assert (
            sum(tables[i]["dataset"] == scale and i != f"{slug}-durability" and i != f"{slug}-arcadedb" for i in mine)
            == operations
        )
        note = rp.section_of(slug)[2]
        assert all(note in json.dumps(tables[i]) for i in mine)
        shown = json.dumps(payload["lane_blocks"][section])
        assert all(f'"{i}"' in shown for i in mine)
    # the size of a TPC-C row is of the TPC-C store, not of the TPC-H one
    verdict = json.loads((root / rp.KITS["table"][0] / "work/verdicts.json").read_text())
    verdict["loads"]["sqlite.tpcc_small"]["store_bytes"] = 40 * 1048576
    got, missing = rp.kit_tables("table", verdict, "x")
    disk = {
        slug: next(
            e for t in got[slug][0] if t["id"] == f"{slug}-size" for e in t["entries"] if e["backend_key"] == "sqlite"
        )
        for slug in ("table-oltp", "table-oltp-tpcc")
    }
    assert not missing
    assert [disk[s]["metrics"]["disk MiB"]["median"] for s in disk] == [3, 40]


def test_the_cells_are_the_ones_the_kit_runs():
    """The engine lists of the kit's config.env, not of the roster: the two SNB suites leave one arm out."""
    text = (HERE.parent / "research/studies/small-pass-20261227/config.env").read_text()
    listed = dict(re.findall(r"^([A-Z]+_BACKENDS)=(\S+)", text, re.M))
    of_kit = {
        "table": "TL",
        "document": "DL",
        "graph": "GL",
        "graph_lsqb": "GL",
        "graph_snb": "SNB",
        "graph_snb_bi": "SNB",
        "key_value": "KV",
        "lifecycle": "LL",
        "text_search": "TX",
        "time_series": "TS",
        "cross_model": "CM",
    }
    assert set(of_kit) == set(rp.KITS)
    for kit, prefix in of_kit.items():
        ran = {c["backend"] for c in rp.registered_cells(kit, sealed=True).values()}
        assert ran == set(listed[f"{prefix}_BACKENDS"].split(",")), kit
        # the next run also expects the engines that joined the roster after the sealed kit
        later = {c["backend"] for c in rp.registered_cells(kit).values()} - ran
        expected = {"humemdb_server"} if "humemdb" in ran else set()
        if kit in ("graph", "graph_lsqb", "graph_snb_bi"):  # every ArcadeDB build also without its view (#1346)
            expected |= {
                f"arcadedb_{v}_nogav" for v in ("embedded", "embedded_native", "server", "server_native")
            } - ran
        assert later == expected, kit
    for legacy in (True, False):
        arms = {c.split("/")[0] for c in rp.registered_vector_cells(legacy=legacy)}
        assert ("humemdb_server" in arms) is not legacy
    assert f"TPCC_WAREHOUSES={rp.TPCC_WAREHOUSES}\n" in text


def test_failed_transactions_are_shown():
    verdict = kit_verdict("table")
    cid = next(
        i
        for i, c in rp.registered_cells("table").items()
        if (c["backend"], c["workload"]) == ("sqlite", "tpcc.4clients")
    )
    verdict["cells"][cid]["failed_transactions"] = 1200
    tables = {t["id"]: t for t in rp.kit_tables("table", verdict, "x")[0]["table-oltp-tpcc"][0]}
    runs = {e["backend_key"]: e["metrics"]["runs"]["text"] for e in tables["table-oltp-tpcc-tpcc-4clients"]["entries"]}
    assert runs["sqlite"] == "3, 1,200 transactions failed, warm-up included" and runs["humemdb"] == "3"
    assert any("1,200 transactions failed" in s for s in tables["table-oltp-tpcc-overview-embedded"]["conditions"])
    assert not any("transactions failed" in s for s in tables["table-oltp-tpcc-overview-server"]["conditions"])


def test_a_lost_change_older_than_the_window_is_shown():
    verdict = kit_verdict("lifecycle")
    cid = next(
        i
        for i, c in rp.registered_cells("lifecycle").items()
        if (c["backend"], c["workload"], c["durability_class"]) == ("sqlite", "kill", "bounded")
    )
    verdict["cells"][cid].update(window_flag="over the window", lost_age_ms_max=1500.4)
    tables = rp.kit_tables("lifecycle", verdict, "x")[0]["lifecycle"][0]
    overview = next(t for t in tables if t["id"] == "lifecycle-overview-embedded")
    assert any("over the window (oldest lost 1,500 ms)" in s for s in overview["conditions"])
    assert "over the window (oldest lost 1,500 ms)" in json.dumps(tables)


def test_large_vector_tables_use_large_labels_and_reject_mixed_inputs(tmp_path):
    folder = tmp_path / "vector"
    vector_files(folder, scale="large")
    verdict = json.loads((folder / "verdict.json").read_text())
    (tables, _), missing = rp.vector_tables(verdict, {}, "v", scale="large")
    assert not missing and any(t["id"] == "vector-cohere10m" for t in tables)
    rp.stored_as("vector", tables)
    assert {e["scale_label"] for t in tables for e in t["entries"]} == {"large"}
    with pytest.raises(rp.PayloadError):
        rp.vector_tables(verdict, {}, "v", legacy=True)


@pytest.fixture
def single_client_pass(tmp_path):
    root = work_root(tmp_path, legacy=True)
    vector_path = root / "vector/run/verdict.json"
    vector = json.loads(vector_path.read_text())
    vector["changes"] = {"qdrant/caselaw1536": vector_verdict.changes_figure([vc._second()])}
    vector_path.write_text(json.dumps(vector))
    run = dict(run_json(), run="26.12.1")
    with pytest.raises(rp.PayloadError, match="unexpected multi-client result"):
        rp.build_payload(root, run)
    excluded = set()
    for folder, _, _ in rp.KITS.values():
        path = root / folder / "work" / "verdicts.json"
        verdict = json.loads(path.read_text())
        for cid in list(verdict["cells"]):
            if any(
                lane in cid for lane in ("/graph_", "/time_series", "/table_olap/", "/cross_model_read/")
            ) and rp.client_runner.counted(cid.split("@")[0]):
                del verdict["cells"][
                    cid
                ]  # 26.12.1 ran no graph, time-series, cross-model, or TPC-H cell with a client count (#1065)
            elif rp.client_runner.split(cid.split("@")[0])[1] > 1:
                excluded.add(cid)
                verdict["cells"][cid] = {"outcome": "not run", "n_valid": 0, "short": True}
        path.write_text(json.dumps(verdict))
    return root, run, excluded


def test_single_client_pass_omits_unscheduled_concurrency_without_hiding_results(
    tmp_path, monkeypatch, single_client_pass
):
    root, run, excluded = single_client_pass
    payload = rp.build_payload(root, run)
    shown = {e["workload"] for t in payload["tables"] for e in t["entries"]}
    assert excluded and not shown.intersection(excluded)
    assert any(t["id"] == "vector-caselaw1536" for t in payload["tables"])
    assert not any("vector-changes" in t["id"] for t in payload["tables"])
    assert any(".1clients@" in cid for cid in shown if cid)
    assert not any("4 clients" in t["title"] for t in payload["tables"])
    folder = tmp_path / "runs" / run["run"]
    folder.mkdir(parents=True)
    (folder / "run.json").write_text(json.dumps(run))
    (folder / "payload.json").write_text(json.dumps(payload))
    monkeypatch.setattr(page_build, "RUNS", folder.parent)
    page = json.dumps(page_build.build(run["run"]))
    assert "One client per test" in page
    assert "one client and with" not in page


@pytest.mark.parametrize(
    "relative_path, cid, count",
    [
        ("table/work/verdicts.json", "sqlite/table_olap/tpch_small/q01@-", 2),
        ("vector/run/verdict.json", "qdrant/sift1m", 2),
        ("vector/run/verdict.json", "qdrant/sift1m", 5),
    ],
)
def test_fixed_pass_refuses_a_figure_from_the_wrong_number_of_runs(single_client_pass, relative_path, cid, count):
    root, run, _ = single_client_pass
    path = root / relative_path
    verdict = json.loads(path.read_text())
    cell = verdict["cells"][cid]
    assert cell["outcome"] == "answered"
    cell.update(n_valid=count, runs_used=[str(i) for i in range(count)])
    path.write_text(json.dumps(verdict))
    with pytest.raises(rp.PayloadError, match=rf"{cid} needs three valid runs; counted {count}"):
        rp.build_payload(root, run)


def test_fixed_pass_keeps_recall_but_no_partial_speed(single_client_pass):
    root, run, _ = single_client_pass
    path = root / "vector/run/verdict.json"
    verdict = json.loads(path.read_text())
    cell = verdict["cells"]["arangodb/sift1m"]
    cell["recall10"].update(min=0.94, median=0.97, runs_with_a_speed=2)
    cell["load_s"] = {"median": 2.0, "min": 1.0, "max": 3.0, "geomean": 1.8}
    cell["outcomes_of_runs_used"] = ["answered", "not reached"]
    path.write_text(json.dumps(verdict))
    payload = rp.build_payload(root, run)
    _, rows = cells_of(payload, "vector-sift1m")
    assert rows["ArangoDB server"]["queries/s"] == {"text": "not reached"}
    assert rows["ArangoDB server"][rp.RECALL_MIN]["median"] == 0.94
    assert rows["ArangoDB server"]["load and index s"]["median"] == 2.0
    _, rows = cells_of(payload, "vector-overview-server")
    recall = next(k for k in rows if k.startswith("sift1m, recall@10"))
    assert rows[recall]["ArangoDB server"] == {"median": 0.97, "min": 0.94, "max": 0.97}
    assert all(
        m["ArangoDB server"] == {"text": "not reached"}
        for k, m in rows.items()
        if k.startswith("sift1m, ") and "recall" not in k
    )


def test_unpublished_control_copy_cannot_change_the_ranked_cells(single_client_pass):
    root, run, _ = single_client_pass
    path = root / "vector/run/verdict.json"
    verdict = json.loads(path.read_text())
    verdict["cells"]["sqlite_vec1/sift1m@aa"].update(n_valid=2, runs_used=["a", "b"])
    path.write_text(json.dumps(verdict))
    payload = rp.build_payload(root, run)
    assert all(not e["workload"].endswith("@aa") for t in payload["tables"] for e in t["entries"])


def test_fixed_pass_checks_visible_recall_and_preserves_failures():
    cell = {"outcome": "not reached", "runs_used": ["a", "b"], "n_valid": 2, "recall10": {"median": 0.8}}
    with pytest.raises(rp.PayloadError, match="vector: arm needs three valid runs"):
        rp.check_counted_runs("vector", {"arm": cell})
    for outcome in ("wrong", "over cap", "not run"):
        rp.check_counted_runs("vector", {"arm": {**cell, "outcome": outcome}})


@pytest.mark.parametrize("runs, valid", [(["a", "b", "c"], 2), ("abc", 3), (None, 3), (["a", "b", "c"], None)])
def test_fixed_pass_checks_both_counts(runs, valid):
    with pytest.raises(rp.PayloadError, match="table: arm needs three valid runs"):
        rp.check_counted_runs("table", {"arm": {"runs_used": runs, "n_valid": valid}})


def test_a_failed_tpcc_load_is_not_a_failed_tpch_load():
    verdict = kit_verdict("table")
    cells = [
        i for i, c in rp.registered_cells("table").items() if c["backend"] == "sqlite" and c["scale"] == "tpcc_small"
    ]
    assert cells
    for cid in cells:
        del verdict["cells"][cid]
    _, missing = rp.kit_tables("table", verdict, "x")
    assert len(missing) == len(cells)
    verdict["loads_over_cap"] = [{"name": "sqlite", "scale": "tpch_small", "outcome": "over cap"}]
    assert len(rp.kit_tables("table", verdict, "x")[1]) == len(cells)
    verdict["loads_over_cap"] = [{"name": "sqlite.tpcc_small", "scale": "tpcc_small", "outcome": "over cap"}]
    assert rp.kit_tables("table", verdict, "x")[1] == []


def test_order_ranking_groups_and_the_arcadedb_table(built):
    _, payload = built
    table, rows = cells_of(payload, "table-olap-q02")
    assert list(rows)[:9] == [
        "ArcadeDB embedded native",
        "ArcadeDB server JVM",
        "ArangoDB server",
        "SurrealDB embedded",
        "SurrealDB server",
        "HumemDB embedded",
        "HumemDB server",
        "PostgreSQL",
        "SQLite",
    ]
    groups = {e["backend"]: e["scale"] for e in table["entries"]}
    assert groups["SQLite"] == groups["HumemDB embedded"] != groups["PostgreSQL"]
    _, four = cells_of(payload, "document-olap-arcadedb")
    assert {r.split(",")[0] for r in four} == {
        f"ArcadeDB {v}" for v in ("embedded JVM", "embedded native", "server JVM", "server native")
    }


def test_arcadedb_is_not_measured_on_the_table_tables_and_the_reason_is_under_each(built):
    """docs/decisions.md, 2026-12-26: never a blank, never an error, and the reason beside the cells."""
    _, payload = built
    reason = rp.small_pass.NOT_MEASURED["table"][2]
    shown = ("ArcadeDB embedded native", "ArcadeDB server JVM")
    seen = 0
    for table in payload["tables"]:
        tid = table["id"]
        if not tid.startswith(("table-oltp", "table-olap")):
            assert reason not in table["conditions"], tid
            continue
        seen += 1
        assert reason in table["conditions"] and "arcadedb" not in tid, tid
        if "-overview-" in tid:
            column = shown[0] if tid.endswith("-embedded") else shown[1]
            assert table["columns"][0] == column, tid
            assert all(e["metrics"][column] == {"text": "not measured"} for e in table["entries"]), tid
        else:
            rows = {e["backend"]: e["metrics"] for e in table["entries"]}
            for label in shown:
                assert set(rows[label]) == set(table["columns"]), tid
                assert all(v == {"text": "not measured"} for v in rows[label].values()), tid
    assert seen > 20
    assert not any(reason in t["conditions"] for t in payload["tables"] if t["id"].startswith("document-"))


def test_relevance_scores_and_the_sample_check_are_on_the_text_tables(built):
    """#857: the scores of the sample are copied from the verdict, and the table says how many questions they are of."""
    _, payload = built
    table, rows = cells_of(payload, "text-search-t02-aligned")
    assert rows["SQLite FTS5"]["nDCG@10"]["median"] == rows["SQLite FTS5"]["min nDCG@10"]["median"] == 0.25
    assert rows["SQLite FTS5"]["recall@100"]["max"] == rows["SQLite FTS5"]["max recall@100"]["median"] == 0.5
    assert table["directions"]["nDCG@10"] == table["directions"]["recall@100"] == "up"
    sample, check = table["conditions"]
    assert (
        "200 of the 3,452 judged questions" in sample
        and "scored T02 on all of them too" in check
        and "0.210 on all of them" in check
    )
    hybrid, _ = cells_of(payload, "text-search-t08-aligned")
    assert hybrid["conditions"][0] == sample and "250,000 passages" in hybrid["conditions"][1]
    assert not any("on all of them" in c for c in hybrid["conditions"])
    four, four_rows = cells_of(payload, "text-search-arcadedb")
    assert {m["nDCG@10"].get("text") for r, m in four_rows.items() if ", T01" in r} == {"not scored"}
    together = [m for r, m in four_rows.items() if r.endswith(", 4 clients, timed window")]
    assert together and {m["max recall@100"].get("text") for m in together} == {"not scored"}
    titles = [t["title"] for t in payload["tables"]]
    assert "Text search: T02, aligned configuration, 4 clients, timed window" in titles
    assert len(titles) == len(set(titles))

    assert [c for c in four["conditions"]] == [sample, check, hybrid["conditions"][1]]
    other, _ = cells_of(payload, "text-search-t01-aligned")
    assert "nDCG@10" not in other["columns"] and not other["conditions"]


def test_a_sample_check_of_another_dataset_is_left_out(tmp_path):
    root = work_root(tmp_path)
    check = json.loads((root / "text/work/sample_check_sqlite.aligned.nq.json").read_text())
    other = dict(check, dataset="hotpotqa", sample_sha256="0" * 64)
    (root / "text/work/sample_check_sqlite.aligned.hotpotqa.json").write_text(json.dumps(other))
    table, _ = cells_of(rp.build_payload(root, run_json()), "text-search-t02-aligned")
    assert len(table["conditions"]) == 2


def test_a_pass_without_the_sample_check_is_not_complete(tmp_path):
    root = work_root(tmp_path)
    (root / "text/work/sample_check_sqlite.aligned.nq.json").unlink()
    with pytest.raises(SystemExit, match="sample_check"):
        rp.build_payload(root, run_json())


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda check: {"x": dict(check, sample_queries=199)}, "sample of 199 questions"),
        (lambda check: {"x": dict(check, sample_sha256="0" * 64)}, "is of the sample 000"),
        (lambda check: {"x": dict(check, dataset="hotpotqa")}, "sample_check_<engine>.<config>.nq.json"),
        (lambda check: {"sqlite.aligned.nq": check, "duckdb.aligned.nq": check}, "two sample checks of the dataset nq"),
    ],
)
def test_a_sample_check_that_does_not_belong_to_the_scores_fails_the_build(tmp_path, change, message):
    root = work_root(tmp_path)
    path = root / "text/work/sample_check_sqlite.aligned.nq.json"
    check = json.loads(path.read_text())
    path.unlink()
    for name, content in change(check).items():
        (root / f"text/work/sample_check_{name}.json").write_text(json.dumps(content))
    with pytest.raises((SystemExit, rp.PayloadError), match=message):
        rp.build_payload(root, run_json())


@pytest.mark.parametrize("outcome", ["over cap", "out of memory"])
def test_an_engine_whose_load_passed_its_limit_shows_over_cap(tmp_path, outcome):
    cells = [c for c in rp.registered_cells("document") if c.startswith("mongodb/")]
    root = work_root(tmp_path, {"document": dict.fromkeys(cells)})
    path = root / "document/work/verdicts.json"
    verdict = json.loads(path.read_text())
    verdict["loads_over_cap"] = [{"name": "mongodb", "scale": "openalex_small", "outcome": outcome}]
    del verdict["loads"]["mongodb"]  # a load that passed its limit leaves no record
    path.write_text(json.dumps(verdict))
    payload = rp.build_payload(root, run_json())
    words = {
        v.get("text")
        for t in payload["tables"]
        if t["id"].startswith("document-") and not is_durability(t["id"])
        for e in t["entries"]
        if e["backend_key"] == "mongodb"
        for k, v in e["metrics"].items()
        if k not in ("runs", "stored as", "durability flag")
    }
    assert words == {outcome}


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
    verdict["changes"] = {
        "qdrant/sift1m": vector_verdict.changes_figure([vc._second(f=1.0), vc._second(f=2.0), vc._second(f=4.0)]),
        "pgvector/sift1m": vector_verdict.changes_figure([vc._second("not reached", recall=0.9)]),
    }
    (tables, _), missing = rp.vector_tables(verdict, {}, "v")
    assert not missing
    rows = {e["backend"]: e["metrics"] for t in tables if t["id"] == "vector-changes-sift1m" for e in t["entries"]}
    assert rows["Qdrant"]["add p99 ms"]["median"] == 2.0
    assert (rows["Qdrant"]["min add p99 ms"]["median"], rows["Qdrant"]["max add p99 ms"]["median"]) == (1.0, 4.0)
    assert rows["Qdrant"]["runs"] == {"text": "3, spread over the limit"}
    assert rows["PostgreSQL pgvector"]["add p50 ms"] == {"text": "not reached"}
    assert rows["SurrealDB embedded"]["add p50 ms"] == {"text": "not run"}
    assert rows["ArangoDB server"]["add p50 ms"] == {"text": "not reached"}  # no changes entry: the cell's own outcome
    four = next(t for t in tables if t["id"] == "vector-arcadedb-changes")
    # only the data set of the changing test has rows: a `not run` row of another one would take every best mark away
    assert {t["id"] for t in tables if t["id"].startswith("vector-changes")} == {"vector-changes-sift1m"}
    assert {e["backend"].split(", ")[1] for e in four["entries"]} == {"sift1m"}
    assert {e["backend"].split(",")[0] for e in four["entries"]} == FOUR_VERSIONS


def test_a_99th_percentile_of_fewer_than_1000_operations_is_not_shown(built):
    root, _ = built
    verdict = json.loads((root / "vector/run/verdict.json").read_text())
    verdict["changes"] = {"qdrant/sift1m": vector_verdict.changes_figure([vc._second(search_ops=999)])}
    (tables, _), _ = rp.vector_tables(verdict, {}, "v")
    rows = {e["backend"]: e["metrics"] for t in tables if t["id"] == "vector-changes-sift1m" for e in t["entries"]}
    for column in ("search p99 ms", "min search p99 ms", "max search p99 ms"):
        assert rows["Qdrant"][column] == {"text": "under 1,000 operations"}
    assert rows["Qdrant"]["search p50 ms"]["median"] == 1.0 and rows["Qdrant"]["add p99 ms"]["median"] == 1.0
    del verdict["changes"]["qdrant/sift1m"]["search_ops"]  # a verdict written before the counts were
    with pytest.raises(rp.PayloadError, match="no count"):
        rp.vector_tables(verdict, {}, "v")


def test_the_page_of_the_run_passes_the_page_model_check(tmp_path, built, monkeypatch):
    root, _ = built
    runs = tmp_path / "runs"
    (runs / RUN).mkdir(parents=True)
    (runs / RUN / "run.json").write_text(json.dumps(run_json()))
    monkeypatch.setattr(page_build, "RUNS", runs)
    assert rp.main(["--results", str(root), "--run", RUN]) == 0
    model = json.loads((runs / RUN / "page.json").read_text())
    assert page_model_check.problems(model, run_json()) == []
    text = json.dumps(model["sections"], ensure_ascii=False)
    assert f"Run {RUN} does not compare with run 26.12, because the design changed." in text  # what run_json() says
    assert "1.2.3" in text and "4.5.6" in text and "data of vector, version 1" in text
    assert "not run yet" not in text.lower()
    # the built page keeps the notes of the scores under each table that shows them, not in the list of shared notes
    under = {t["id"]: " ".join(t["conditions"]) for t in model["dataset"]["tables"]}
    for tid in ("text-search-t02-aligned", "text-search-t02-vendor", "text-search-t08-aligned", "text-search-arcadedb"):
        assert "200 of the 3,452 judged questions" in under[tid], tid
    assert "200 of the 3,452" not in text and '"keep_conditions"' not in json.dumps(model)
    for tid in ("table-olap-size", "document-olap-arcadedb-size", "vector-size", "vector-arcadedb-size"):
        assert "peak memory (owned)" in under[tid], tid
    assert "peak memory (owned)" not in text
    assert model["dataset"]["setup"]["hosts"]["test host"]["cpu"] == "a processor"


def figure(median, low=None, high=None):
    return {"median": median} if low is None else {"median": median, "min": low, "max": high}


@pytest.mark.parametrize(
    "stats,direction,best",
    [
        ([figure(10.0, 9.8, 10.4), figure(10.2, 10.0, 10.5)], "down", {0, 1}),  # a tie
        ([figure(10.0, 9.8, 10.4), figure(20.0, 19.0, 21.0)], "down", {0}),  # a clear winner
        ([figure(10.0, 9.8, 10.4), figure(20.0, 19.0, 21.0)], "up", {1}),
        ([figure(10.0, 9.0, 15.0), figure(20.0, 14.0, 21.0)], "down", {0, 1}),  # twice, but the ranges overlap
        ([figure(10.0, 9.9, 10.1), figure(12.9, 12.8, 13.0)], "down", {0, 1}),  # apart, but under 1.3 times
        ([figure(3.0, 2.9, 3.1), figure(3.9, 3.8, 4.0)], "down", {0}),  # exactly 1.3 times
        ([figure(10.0, 9.8, 10.4), {"text": "wrong"}], "down", {0}),  # a word is never best
        ([{"text": "wrong"}, {"text": "over cap"}], "down", set()),
        ([figure(10.0, 9.8, 10.4)], "down", set()),  # one row has no best
        ([figure(100.0), figure(129.0), figure(131.0)], "down", {0, 1}),  # no range: the ratio alone
        ([figure(0.0), figure(0.0), figure(0.01)], "down", {0, 1}),  # a median of zero
        ([figure(0.0), figure(5.0)], "up", {1}),
        ([figure(10.0), figure(11.0), {"text": "not run"}], "down", set()),
    ],
)
def test_the_best_cell_and_every_cell_that_does_not_differ_from_it(stats, direction, best):
    assert rp.best_cells([("g", s) for s in stats], direction) == best


def test_groups_are_ranked_apart_and_a_not_run_clears_the_column():
    cells = [("embedded", figure(1.0)), ("embedded", figure(5.0)), ("server", figure(50.0)), ("server", figure(90.0))]
    assert rp.best_cells(cells, "down") == {0, 2}
    assert rp.best_cells([*cells, ("server", {"text": "not run"})], "down") == set()


def test_the_payload_marks_the_best_cells(built):
    _, payload = built
    assert all(t["best_marked"] for t in payload["tables"])
    table, rows = cells_of(payload, "table-olap-q02")  # every database has the same figure: a tie in each group
    assert rows["SQLite"]["median ms"]["best"] and rows["DuckDB"]["median ms"]["best"]
    assert "best" not in rows["SQLite"]["min median ms"]
    # recall and relevance scores keep their arrow and get no mark, while the speeds of the same tables do
    for table_id, database, scores, speed in (
        ("vector-sift1m", "Qdrant", ("recall@10 lowest", "recall@10 median"), "queries/s"),
        ("text-search-t02-aligned", "SQLite FTS5", ("nDCG@10", "recall@100"), "median ms"),
    ):
        table, rows = cells_of(payload, table_id)
        assert rows[database][speed]["best"], table_id
        for column in scores:
            assert table["directions"][column] == "up" and "best" not in rows[database][column], column
    assert "marked together" in payload["method"][4] and "scores are never bold" in payload["method"][4]
    assert "study schedule" in payload["method"][4]


def test_repetition_note_reads_the_saved_queue(tmp_path):
    queue = tmp_path / "queue" / "queue_mixed.json"
    queue.parent.mkdir()
    fixed = {"needed": {"a": 3, "aa": 3}}
    queue.write_text(json.dumps(fixed))
    assert "three valid runs" in rp.repetition_note(tmp_path) and "5%" in rp.repetition_note(tmp_path)
    adaptive = dict(fixed, needed_spread=5, spread_limit=0.05)
    clients = queue.with_name("queue_mixed_clients.json")
    clients.write_text(json.dumps(adaptive))
    assert "study schedule" in rp.repetition_note(tmp_path)
    queue.write_text(json.dumps(adaptive))
    assert "five valid runs" in rp.repetition_note(tmp_path)
    clients.write_text(json.dumps({"needed": {"a": 5}}))
    assert "study schedule" in rp.repetition_note(tmp_path)


def test_the_page_says_what_a_latency_holds_and_who_runs_it(built, tmp_path, monkeypatch):
    """The sentences promised for the page (#901), and the statement of #788 on the two databases I work on."""
    _, payload = built
    run = tmp_path / "runs" / RUN
    run.mkdir(parents=True)
    (run / "run.json").write_text(json.dumps(run_json()))
    (run / "payload.json").write_text(json.dumps(payload))
    monkeypatch.setattr(page_build, "RUNS", tmp_path / "runs")
    sections = {s["id"]: s["body"] for s in page_build.build(RUN)["sections"]}
    method = sections["method"][0]
    for said in (
        "driver and the connection",
        "waits for each answer",
        "at least 1,000 operations",
    ):
        assert said in method
    assert "2 µs" not in method
    assert "MMDBBench's author, Taewoon Kim, works on ArcadeDB and maintains HumemDB" in sections["who"][0]
    assert "both are on the list for that reason" in sections["who"][0]


def test_the_cold_figure_stands_beside_the_warm_one_and_is_never_bold():
    def cell(warm, cold):
        return {
            "n": 3,
            "p50_ms": {"geomean": warm, "median": warm, "min": warm, "max": warm},
            "resources": {"cold_ms": {"median": cold, "min": cold, "max": cold, "n": 3}},
        }

    rows = []
    for name, warm, cold in (("a", 1.0, 100.0), ("b", 50.0, 5.0)):
        stats = rp.figure_stats("vector", name, cell(warm, cold))
        rows.append((rp.entry(name, name, "embedded", name, {}, "embedded", stats), None))
    columns = [rp.column_names("p50_ms")[0], rp.COLD_COLUMN]
    table = rp.table_of("t", "T", "small", "source", rows, columns, runs=False)
    assert table["columns"][:2] == columns and rp.COLD_COLUMN not in table["directions"]
    shown = [e["metrics"][rp.COLD_COLUMN] for e in table["entries"]]
    assert [s["median"] for s in shown] == [100.0, 5.0] and not any(s.get("best") for s in shown)


def test_labels_say_how_each_one_client_figure_was_measured():
    for lane, sequential, counted in (
        ("document", "D08", "D08.1clients"),
        ("text_search", "T01.aligned", "T01.aligned.1clients"),
    ):
        assert rp.workload_label(lane, sequential).endswith(", one query after another")
        assert rp.workload_label(lane, counted).endswith(", 1 client, timed window")
    assert rp.workload_label("graph", "G01.4clients") == "G01, 4 clients, timed window"
    assert rp.workload_label("document", "D02") == "D02"  # a write with no second way of measuring


@pytest.mark.parametrize("outcome", ["wrong", "over cap"])
def test_a_censored_row_and_the_all_versions_table_keep_the_client_model(outcome):
    registered = rp.registered_cells("table")
    cells = {
        cid: {"outcome": outcome, "client_mode": "threads", "runs_used": [], "n_valid": 0}
        for cid, c in registered.items()
        if c["workload"] == "point_read.2clients"
    }
    cells = {cid: cells.get(cid, {"outcome": "not run", "runs_used": [], "n_valid": 0}) for cid in registered}
    tables, lost = rp.kit_tables("table", {"cells": cells}, "verdicts.json")
    assert not lost
    seen = {
        t["id"]: [e for e in t["entries"] if e["metrics"].get(rp.CLIENT_COLUMN, {}).get("text") == "threads"]
        for of_slug, _ in tables.values()
        for t in of_slug
        if t["id"].endswith(("-point_read-2clients", "-arcadedb"))
    }
    assert seen and all(seen.values()), {k: len(v) for k, v in seen.items()}


def test_the_size_tables_of_the_graph_reads_show_what_the_view_costs(built):
    """#1346: the build time and memory of ArcadeDB's view beside load and memory, `no view` for the arm without it and for the other databases."""
    _, payload = built
    columns = set(rp.VIEW_COLUMNS)
    sizes = {t["id"]: t for t in payload["tables"] if t["id"].endswith("-size")}
    with_view = {i for i, t in sizes.items() if columns <= {c for e in t["entries"] for c in e["metrics"]}}
    assert with_view and all(i.startswith("graph-") and "interactive" not in i for i in with_view)
    assert {i for i in sizes if "lsqb" in i or "snb-bi" in i} <= with_view
    for table_id in with_view:
        for e in sizes[table_id]["entries"]:
            build, memory = (e["metrics"][c] for c in rp.VIEW_COLUMNS)
            if e["backend_key"].startswith("arcadedb") and not e["backend_key"].endswith("_nogav"):
                assert (build["median"], memory["median"]) == (4.0, 2.0), (table_id, e["backend"])
            else:
                assert build == memory == {"text": "no view"}, (table_id, e["backend"])
    four = next(t for i, t in sizes.items() if i in with_view and "arcadedb" in i)
    assert len(four["entries"]) == 8  # four builds, with and without the view


def test_the_view_arms_are_in_the_graph_lsqb_and_bi_reads_only():
    off = {f"arcadedb_{v}_nogav" for v in ("embedded", "embedded_native", "server", "server_native")}
    for kit in ("graph", "graph_lsqb", "graph_snb_bi"):
        cells = rp.registered_cells(kit).values()
        assert off <= {c["backend"] for c in cells}, kit
        assert not any(
            c["backend"] in off and c["workload"].split(".")[0] in rp.graph_cells.writes.IDS for c in cells
        ), kit
    assert not off & {c["backend"] for c in rp.registered_cells("graph_snb").values()}
    assert not any(c["backend"].endswith("_nogav") for c in rp.registered_cells("graph_snb_bi", sealed=True).values())
