"""The verdict files of a small pass, as the payload of one run page (humemai/mmdbbench#254, #788).

    uv run --no-project --with numpy --with sqlean.py==3.54.1.0 --with humemdb==0.4.1 --with requests \\
        python experiments/run_payload.py --results WORK_ROOT --run YY.MM

WORK_ROOT is laid out as the pass leaves it: `<lane>/work/verdicts.json` for `table`, `document`, `kv`, `lifecycle`, `ts`, `text`, `graph` and `cross_model`,
and for the vector lane `vector/run/rows.jsonl` with `vector/run/verdict.json` (`vector_lane verdict` prints it: redirect it to that file).

`runs/<YY.MM>/run.json` is written by hand before this runs:
    {"run": "YY.MM", "payload": "payload.json",
     "host": {"name": ..., "cpu": ..., "memory": ..., "storage": ..., "os": ...},
     "lane_overrides": {<lane slug of page_lanes.LANES>: {"data": <data sets and their versions>, "queries": ...}, ...}}
This writes `payload.json` and `page.json` beside it.

No figure is computed here: every number is copied from a verdict. The registered cells are the roster of `small_pass.ROSTER` through each lane's own
`cell_list` (the vector lane: `schedule.small_cells`). A registered cell with no verdict entry, a cell that is not registered, and an unknown outcome or
metric each stop the build. An engine whose load passed its limit has no cells in a verdict, only a record in `loads_over_cap`: its cells show `over cap`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _d in (
    "",
    "table_lanes",
    "document_lanes",
    "graph_lanes",
    "key_value_lane",
    "lifecycle_lane",
    "text_search_lane",
    "time_series_lane",
    "cross_model_lane",
):
    sys.path.insert(0, str(HERE / _d))

import cross_model_cells  # noqa: E402
import document_cells  # noqa: E402
import graph_cells  # noqa: E402
import key_value_cells  # noqa: E402
import lifecycle_cells  # noqa: E402
import page_build  # noqa: E402
import small_pass  # noqa: E402
import table_cells  # noqa: E402
import table_core  # noqa: E402
import text_search_cells  # noqa: E402
import text_search_data  # noqa: E402
import time_series_cells  # noqa: E402
from page_lanes import LANES  # noqa: E402

# lane of the kit (and of the roster) -> (name of its folder under the work root, `cell_list`, the scales of the small size)
KITS = {
    "table": ("table", table_cells.cell_list, ["tpch_small"]),
    "document": ("document", document_cells.cell_list, ["openalex_small"]),
    "graph": ("graph", graph_cells.cell_list, [graph_cells.scale_name("small")]),
    "key_value": ("kv", key_value_cells.cell_list, [key_value_cells.SCALE]),
    "lifecycle": ("lifecycle", lifecycle_cells.cell_list, ["small"]),
    "text_search": ("text", text_search_cells.cell_list, ["beir_nq_small"]),
    "time_series": ("ts", time_series_cells.cell_list, [time_series_cells.scale_name("small")]),
    "cross_model": ("cross_model", cross_model_cells.cell_list, [cross_model_cells.scale_name("small")]),
}

# the outcomes that have figures, and the ones that are shown as their own word
FIGURES = ("answered", "rewrite", "reached")
WORDS = (
    "over cap",
    "over the limit",
    "did not finish",
    "not finished",
    "out of memory",
    "not reached",
    "wrong",
    "not supported",
    "cannot express",
    "class unreachable",
    "not run",
    "broken",
    "error",
)

# metric of a verdict -> (column label with its unit, direction of the better value)
METRICS = {
    "median_ms": ("median ms", "down"),
    "ops_per_s": ("operations/s", "up"),
    "total_s": ("total s", "down"),
    "ingest_s": ("load s", "down"),
    "build_s": ("build s", "down"),
    "p50_ms": ("p50 ms", "down"),
    "qps": ("queries/s", "up"),
    "load_s": ("load and index s", "down"),
}
VECTOR_METRICS = ("p50_ms", "qps", "load_s")
CHANGE_SPEEDS = [f"{kind}_{p}_ms" for kind in ("add", "replace", "delete", "search") for p in ("p50", "p99")]
RECALL_MIN, RECALL_MEAN, RECALL_CHANGES = "recall@10 lowest", "recall@10 mean", "recall@10 median"

MULTI_MODEL = ("ArcadeDB", "ArangoDB", "SurrealDB", "HumemDB")
EMBEDDED_REFERENCES = ("sqlite", "sqlite_vec1", "duckdb", "ladybugdb")

COMPARES = "Run {run} does not compare with run 26.12, because the design changed."


class PayloadError(SystemExit):
    pass


def engines_of(lane):
    """[(name, label, deployment)] of a lane of the roster: the multi-model databases, then PostgreSQL, then the specialists."""

    def rank(item):
        what = item[1]
        for i, m in enumerate(MULTI_MODEL):
            if what.startswith(m):
                return i
        return len(MULTI_MODEL) + (0 if "PostgreSQL" in what or "TimescaleDB" in what else 1)

    out = []
    for name, what in sorted(small_pass.ROSTER[lane], key=rank):
        label = re.sub(r" \(reference[^)]*\)", "", what)
        embedded = " embedded" in what or name in EMBEDDED_REFERENCES
        out.append((name, label, "embedded" if embedded else "server"))
    return out


def in_main_table(label):
    """ArcadeDB shows its embedded native and its server JVM version in the main tables; all four are in a table of their own (#788)."""
    return not label.startswith("ArcadeDB") or label in ("ArcadeDB embedded native", "ArcadeDB server JVM")


def is_arcadedb(label):
    return label.startswith("ArcadeDB")


def registered_vector_cells():
    from vector_lane import engines, schedule

    roster = {name for name, _ in small_pass.ROSTER["vector"]}
    support = {a: m for a, m in engines.support_table().items() if a in roster}
    return schedule.small_cells(support)


def registered_cells(lane):
    """{cell id: cell} of a kit, for the engines of the roster."""
    _, cell_list, scales = KITS[lane]
    names = [name for name, _ in small_pass.ROSTER[lane]]
    return {table_core.cell_id(c): c for scale in scales for c in cell_list(names, scale)}


def load_over_cap(lane, cell, records):
    """True when `records` (a verdict's `loads_over_cap`) say that the load this cell needs passed its limit."""
    name = cell["backend"]
    if lane == "text_search":
        cls, config = text_search_cells.split_workload(cell["workload"])
        name = f"{name}.{config}.{text_search_data.BY_SCALE[cell['scale']]}" + (".vec" if cls == "T08" else "")
    return any(r["name"] == name and r.get("scale") in (None, cell["scale"]) for r in records)


def read_json(path, missing):
    if not path.is_file():
        missing.append(str(path))
        return {}
    return json.loads(path.read_text())


def check_cells(lane, found, registered):
    unknown = sorted(set(found) - set(registered))
    if unknown:
        raise PayloadError(f"{lane}: cells that are not registered: {', '.join(unknown)}")


def check_outcome(lane, cid, outcome):
    if outcome not in FIGURES + WORDS:
        raise PayloadError(f"{lane}: unknown outcome {outcome!r} of cell {cid}")


def runs_stat(cell):
    """The runs a figure is read from, with the spread and short flags of the verdict."""
    n = len(cell["runs_used"]) if "runs_used" in cell else cell.get("n", 0)
    flags = [
        flag for key, flag in (("short", "short"), ("spread_over_limit", "spread over the limit")) if cell.get(key)
    ]
    return {"text": ", ".join([str(n), *flags])}


def figure_stats(lane, cid, cell):
    """{column: stat} of a verdict cell that has figures: geometric means, copied."""
    stats = {}
    for key, value in cell.items():
        if isinstance(value, dict) and "geomean" in value:
            if key not in METRICS:
                raise PayloadError(f"{lane}: unknown metric {key!r} of cell {cid}")
            stats[METRICS[key][0]] = {"median": value["geomean"], "n": cell.get("n"), "sd_log": value.get("sd_log")}
    recall = cell.get("recall10")
    if isinstance(recall, dict):
        for column, key in ((RECALL_MIN, "min"), (RECALL_MEAN, "mean")):
            if recall.get(key) is not None:
                stats[column] = {"median": recall[key]}
    return stats


def entry(label, name, deployment, cid, versions, group, stats, row_label=None, size="small"):
    version = ", ".join(versions.get(name, [])) or "version not recorded"
    return {
        "backend": row_label or label,
        "backend_key": name,
        "is_arcadedb": is_arcadedb(label),
        "deployment": deployment,
        "precision": None,
        "build": None,
        "image": None,
        "version_name": f"{label}: {version}",
        "host": None,
        # the page bolds the best value among the rows of one `scale`: embedded and server databases are ranked apart, and the two durability classes too
        "scale": group,
        "scale_label": size,
        "workload": cid,
        "n_docs": None,
        "metrics": stats,
    }


def table_of(table_id, title, dataset, source, rows, column_order):
    """A table of the payload from `rows` [(entry, word or None)]: a row with a word shows it in every figure column."""
    present = {c for e, _ in rows for c in e["metrics"]}
    columns = [c for c in column_order if c in present] or ["result"]
    for e, word in rows:
        for column in columns:
            e["metrics"].setdefault(column, {"text": word or "not measured"})
        e["metrics"]["runs"] = e.pop("runs")
    directions = {label: d for label, d in METRICS.values() if label in columns}
    directions.update({c: "up" for c in (RECALL_MIN, RECALL_MEAN, RECALL_CHANGES) if c in columns})
    directions.update({c: "down" for c in columns if c.endswith((" p50 ms", " p99 ms"))})
    return {
        "id": table_id,
        "title": title,
        "dataset": dataset,
        "columns": [*columns, "runs"],
        "directions": directions,
        "conditions": [],
        "declared_absences": [],
        "entries": [e for e, _ in rows],
        "source_path": source,
        "source_paths": [source],
        "source_url": None,
        "source_urls": None,
        "sizes": [],
        "withheld_scales": [],
        "withheld_reason": None,
        "instrument": None,
    }


def slug_of(lane, cell):
    """The lane slug of the page: the table, document and graph kits hold an OLTP and an OLAP lane each, named on the cell."""
    return cell["lane"].replace("_", "-") if lane in ("table", "document", "graph") else lane.replace("_", "-")


def workload_label(lane, workload):
    if lane == "key_value":
        letter, clients = key_value_cells.split_workload(workload)
        return f"workload {letter}, {clients} client{'' if clients == 1 else 's'}"
    if lane == "text_search":
        cls, config = text_search_cells.split_workload(workload)
        return f"{cls}, {config} configuration"
    return workload


def workload_order(lane, cells):
    """The workloads of a lane in the order of its `cell_list`, without the engine."""
    seen = {}
    for c in cells.values():
        seen.setdefault((slug_of(lane, c), c["workload"]), None)
    return list(seen)


def kit_tables(lane, verdict, source):
    """(tables of one kit, by lane slug: {slug: [table]}, missing cell ids)."""
    registered = registered_cells(lane)
    found = {cid: c for cid, c in verdict.get("cells", {}).items() if not cid.endswith(table_core.AA_SUFFIX)}
    check_cells(lane, found, registered)
    over = verdict.get("loads_over_cap", [])
    missing = []
    for cid, cell in registered.items():
        if cid not in found:
            if load_over_cap(lane, cell, over):
                found[cid] = {"outcome": "over cap", "runs_used": []}
            else:
                missing.append(f"{lane}: {cid}")
    if missing:
        return {}, missing
    versions = verdict.get("engine_versions", {})
    order = engines_of(lane)
    out, arcade = {}, {}
    columns = [label for label, _ in METRICS.values()]
    for slug, workload in workload_order(lane, registered):
        cells = [(cid, c) for cid, c in registered.items() if c["workload"] == workload and slug_of(lane, c) == slug]
        main = []
        for name, label, deployment in order:
            for cid, c in cells:
                if c["backend"] != name:
                    continue
                cell = found[cid]
                outcome = cell.get("outcome", "answered")
                check_outcome(lane, cid, outcome)
                strict = c["durability_class"] == "strict"
                shown = label + (", strict durability" if strict else "")
                word = None if outcome in FIGURES else outcome

                def row(row_label, group):
                    stats = {} if word else figure_stats(lane, cid, cell)
                    e = entry(label, name, deployment, cid, versions, group, stats, row_label=row_label)
                    e["runs"] = runs_stat(cell)
                    return e, word

                if in_main_table(label):
                    main.append(row(shown, f"{deployment} {c['durability_class']}"))
                if is_arcadedb(label):
                    arcade.setdefault(slug, []).append(
                        row(
                            f"{shown}, {workload_label(lane, workload)}",
                            f"{deployment} {workload} {c['durability_class']}",
                        )
                    )
        title = f"{_title(slug)}: {workload_label(lane, workload)}"
        table_id = f"{slug}-{workload}".replace(".", "-").lower()
        out.setdefault(slug, []).append(table_of(table_id, title, cells[0][1]["scale"], source, main, columns))
    for slug, rows in arcade.items():
        scale = KITS[lane][2][0]
        out[slug].append(
            table_of(f"{slug}-arcadedb", f"{_title(slug)}: ArcadeDB, all versions", scale, source, rows, columns)
        )
    return out, []


def _title(slug):
    return next(ln["title"] for ln in LANES if ln["slug"] == slug)


def vector_tables(verdict, versions, source):
    from vector_lane import schedule

    registered = registered_vector_cells()
    found = {c: v for c, v in verdict.get("cells", {}).items() if not c.endswith(schedule.CONTROL_SUFFIX)}
    changes = {c: v for c, v in verdict.get("changes", {}).items() if not c.endswith(schedule.CONTROL_SUFFIX)}
    check_cells("vector", [*found, *changes], registered)
    missing = [f"vector: {cid}" for cid in registered if cid not in found]
    if missing:
        return [], missing
    for cid, cell in found.items():
        check_outcome("vector", cid, cell.get("outcome"))
    datasets = list(dict.fromkeys(schedule.split_cell(c)[1] for c in registered))
    order = engines_of("vector")
    main_columns = [METRICS[m][0] for m in VECTOR_METRICS] + [RECALL_MIN, RECALL_MEAN]
    change_columns = [s.replace("_", " ") for s in CHANGE_SPEEDS] + [RECALL_CHANGES]
    tables, arcade = [], []
    for dataset in datasets:
        main, changed = [], []
        for name, label, deployment in order:
            cid = schedule.cell_id(name, dataset)
            if cid not in found:
                continue
            cell = found[cid]
            outcome = cell["outcome"]
            word = None if outcome in FIGURES else outcome

            def row(row_label, group):
                stats = {} if word else figure_stats("vector", cid, cell)
                if (
                    outcome == "not reached"
                ):  # a run under the recall floor has no speed; its recall is still a fact (#881)
                    stats = {k: v for k, v in figure_stats("vector", cid, cell).items() if k.startswith("recall")}
                e = entry(label, name, deployment, cid, versions, group, stats, row_label=row_label)
                e["runs"] = runs_stat(cell)
                return e, word

            if in_main_table(label):
                main.append(row(label, deployment))
            if is_arcadedb(label):
                arcade.append(row(f"{label}, {dataset}", f"{deployment} {dataset}"))
            if changes and in_main_table(label):
                changed.append(_change_row(cid, changes.get(cid), word, label, name, deployment, versions))
        tables.append(table_of(f"vector-{dataset}", f"Vector: {dataset}", dataset, source, main, main_columns))
        if changes:
            tables.append(
                table_of(
                    f"vector-changes-{dataset}",
                    f"Vector: changing top 10, {dataset}",
                    dataset,
                    source,
                    changed,
                    change_columns,
                )
            )
    tables.append(table_of("vector-arcadedb", "Vector: ArcadeDB, all versions", "small", source, arcade, main_columns))
    return tables, []


def _change_row(cid, change, cell_word, label, name, deployment, versions):
    """One row of a changing-top-10 table. A cell with no changes entry shows the outcome word of the cell, or `not run`."""
    stats, word, runs = {}, cell_word or "not run", {"text": "0"}
    if change is not None:
        check_outcome("vector changes", cid, change["outcome"])
        word = None if change["outcome"] in FIGURES else change["outcome"]
        if change.get("recall10") is not None:
            stats[RECALL_CHANGES] = {"median": change["recall10"], "n": change["n"]}
        if not word:
            for key in CHANGE_SPEEDS:
                if change.get(key) is not None:
                    stats[key.replace("_", " ")] = {
                        "median": change[key],
                        "n": change["n"],
                        "spread": change.get("spread"),
                    }
        runs = runs_stat({"n": change["n"], "spread_over_limit": change.get("spread_over_limit")})
    e = entry(label, name, deployment, cid, versions, deployment, stats)
    e["runs"] = runs
    return e, word


def vector_versions(path, missing):
    """{arm: versions} of the vector rows (its verdict carries none)."""
    if not path.is_file():
        missing.append(str(path))
        return {}
    out = {}
    for line in path.read_text().splitlines():
        row = json.loads(line) if line.strip() else {}
        if row.get("engine_version") and row.get("role", "data") == "data":
            out.setdefault(row["backend"], set()).add(str(row["engine_version"]))
    return {k: sorted(v) for k, v in out.items()}


def build_payload(results, run):
    """The payload of the run `run` (its run.json) from the work root `results`."""
    name = run["run"]
    host = run.get("host") or {}
    overrides = run.get("lane_overrides", {})
    wanted = [ln["slug"] for ln in LANES]
    lacking = [s for s in wanted if not (overrides.get(s, {}).get("data") and overrides.get(s, {}).get("queries"))]
    if not host.get("name") or lacking:
        raise PayloadError(
            f"run.json of {name} needs host.name and lane_overrides.<lane>.data and .queries; lacking for: {', '.join(lacking) or 'host'}"
        )
    by_slug, missing, all_versions = {}, [], {}
    for lane, (folder, _, _) in KITS.items():
        rel = f"{folder}/work/verdicts.json"
        absent = []
        verdict = read_json(results / rel, absent)
        tables, lost = kit_tables(lane, verdict, rel)
        missing += [f"no file {p}" for p in absent] + lost
        for slug, t in tables.items():
            by_slug.setdefault(slug, []).extend(t)
        all_versions[lane] = verdict.get("engine_versions", {})
    absent = []
    rel = "vector/run/verdict.json"
    verdict = read_json(results / rel, absent)
    all_versions["vector"] = vector_versions(results / "vector/run/rows.jsonl", absent)
    by_slug["vector"], lost = vector_tables(verdict, all_versions["vector"], rel)
    missing += [f"no file {p}" for p in absent] + lost
    if missing:
        raise PayloadError("the pass is not complete; missing:\n  " + "\n  ".join(missing))

    versions = []
    for lane, by_engine in all_versions.items():
        labels = {n: label for n, label, _ in engines_of(lane)}
        named = [f"{labels[n]} {', '.join(v)}" for n, v in by_engine.items() if n in labels]
        versions.append(f"Engine versions, {lane.replace('_', ' ')} lane: {'; '.join(named) or 'not recorded'}.")
    arcade = sorted({v for by in all_versions.values() for n, vs in by.items() if n.startswith("arcadedb") for v in vs})
    method = list(page_build.METHOD)
    method[4] = (
        "**Repeated runs.** A figure is the geometric mean over the runs the cell is read from (3, or 5 when the first 3 spread by more than "
        "5 percent); a changing-top-10 figure is their median. In a table, an arrow ↑ after a column name means higher is better and ↓ "
        "means lower is better; the best value of a column among embedded databases, and among server databases, is bold."
    )
    tables = [t for slug in wanted for t in by_slug.get(slug, [])]
    return {
        "source": "the verdict files of the pass",
        "generator": "experiments/run_payload.py",
        "arcadedb_version": None,
        "arcadedb_engines": arcade,
        "instrument": name,
        "setup": {"hosts": {host["name"]: {k: v for k, v in host.items() if k != "name"}}},
        "status": {
            "stamp": f"Run {name} · measured on {host['name']}",
            "release": f"ArcadeDB release of the rows: {', '.join(arcade) or 'not recorded'}.",
        },
        "pending_tables": {},
        "conditions": [f"Host: {host['name']}.", *versions],
        "compares": COMPARES.format(run=name),
        "method": method,
        "lane_tables": {slug: [t["id"] for t in by_slug.get(slug, [])] for slug in wanted},
        "tables": tables,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--results", required=True, type=Path, help="the work root of the pass")
    ap.add_argument("--run", required=True, help="YY.MM; runs/<YY.MM>/run.json must exist")
    args = ap.parse_args(argv)
    run = page_build.load_run_spec(args.run)
    payload = build_payload(args.results, run)
    target = page_build.RUNS / args.run / run["payload"]
    target.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {target}")
    print(f"wrote {page_build.write_page(args.run)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
