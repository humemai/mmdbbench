"""The verdict files of a small pass, as the payload of one run page (humemai/mmdbbench#254, #788).

    uv run --no-project --with numpy --with sqlean.py==3.55.0 --with humemdb==0.13.0 --with requests \\
        python experiments/run_payload.py --results WORK_ROOT --run YY.MM

WORK_ROOT is laid out as the pass leaves it: `<lane>/work/verdicts.json` for `table`, `document`, `kv`, `lifecycle`, `ts`, `text`, `graph` and `cross_model`,
and for the vector lane `vector/run/rows.jsonl` with `vector/run/verdict.json` (`vector_lane verdict` prints it: redirect it to that file).

`runs/<YY.MM>/run.json` is written by hand before this runs:
    {"run": "YY.MM", "payload": "payload.json",
     "host": {"name": ..., "cpu": ..., "memory": ..., "storage": ..., "os": ...},
     "lane_overrides": {<lane slug of page_lanes.LANES>: {"data": <data sets and their versions>}, ...}}
(an override of "queries" is optional: page_lanes.py says them)
This writes `payload.json` and `page.json` beside it.

No figure is computed here: every number is copied from a verdict (bytes are printed as MiB), but for the ratio of `strict` to `bounded`. A figure is
the median over the counted runs, with its minimum and maximum. Each lane shows an overview (operations by database, embedded and server apart), "Size
and cost" (load time, peak memory, CPU seconds, disk), and, collapsed, the per-operation tables and the four ArcadeDB versions. A lane with write cells
also has the durability tables of design 3.0 (durability as configured; what strict costs), which are never ranked; the `strict` check cells are in the
second one only. The registered cells are the roster of `small_pass.ROSTER` through each lane's own `cell_list` (the vector lane:
`schedule.small_cells`). A registered cell with no verdict entry, a cell that is not registered, and an unknown outcome or
metric each stop the build. An engine whose load passed its limit or ran out of memory has no cells in a verdict, only a record in `loads_over_cap`: its cells show the record's outcome.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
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

import bounded_class as bc  # noqa: E402
import client_runner  # noqa: E402
import cross_model_cells  # noqa: E402
import document_cells  # noqa: E402
import graph_cells  # noqa: E402
import key_value_cells  # noqa: E402
import lifecycle_cells  # noqa: E402
import memory_peak  # noqa: E402
import model_types  # noqa: E402
import page_build  # noqa: E402
import small_pass  # noqa: E402
import table_cells  # noqa: E402
import table_core  # noqa: E402
import table_tpcc  # noqa: E402
import text_search_cells  # noqa: E402
import text_search_data  # noqa: E402
import time_series_cells  # noqa: E402
from page_lanes import LANES  # noqa: E402

TPCC_WAREHOUSES = 10  # the small size, as in the kit's config.env


def table_cells_with_tpcc(names, scale):
    return table_cells.cell_list(names, scale, TPCC_WAREHOUSES)


# kit -> (name of its folder under the work root, `cell_list`, the scales of the small size). A kit is a lane of the roster, or a suite of the
# graph lane with a data root of its own (`LANE_OF`)
KITS = {
    "table": ("table", table_cells_with_tpcc, ["tpch_small"]),
    "document": ("document", document_cells.cell_list, ["openalex_small"]),
    "graph": ("graph", graph_cells.cell_list, [graph_cells.scale_name("small")]),
    "graph_lsqb": ("graph_lsqb", graph_cells.cell_list, ["lsqb_small"]),
    "graph_snb": ("graph_snb", graph_cells.cell_list, ["snbiv1_small"]),
    "graph_snb_bi": ("graph_snb_bi", graph_cells.cell_list, ["snbbi_small"]),
    "key_value": ("kv", key_value_cells.cell_list, [key_value_cells.SCALE]),
    "lifecycle": ("lifecycle", lifecycle_cells.cell_list, ["small"]),
    "text_search": ("text", text_search_cells.cell_list, ["beir_nq_small"]),
    "time_series": ("ts", time_series_cells.cell_list, [time_series_cells.scale_name("small")]),
    "cross_model": ("cross_model", cross_model_cells.cell_list, [cross_model_cells.scale_name("small")]),
}

# these run without the arm that has no Graph Analytical View, which an SNB schema does not have (`SNB_BACKENDS` of the kit)
SNB_KITS = ("graph_snb", "graph_snb_bi")
LANE_OF = {"graph_lsqb": "graph", "graph_snb": "graph", "graph_snb_bi": "graph"}

NOT_LDBC = "Run by us with the LDBC queries and data, not audited: these are not LDBC Benchmark Results."
# A published suite inside a lane has its own data, stores, and tables: scale prefix of its cells -> (suffix of the table ids, name in the titles, the
# sentence under each of its tables)
SUITES = {
    "tpcc": ("tpcc", "TPC-C", f"{table_tpcc.NOTE[0].upper()}{table_tpcc.NOTE[1:]}."),
    "lsqb": ("lsqb", "LSQB", NOT_LDBC),
    "snbiv1": ("snb-interactive", "LDBC SNB Interactive", NOT_LDBC),
    "snbbi": (
        "snb-bi",
        "LDBC SNB BI",
        f"{NOT_LDBC} BI1 to BI20 run on the first snapshot; the daily batches of inserts and deletes are left out.",
    ),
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

# latency and sample count of a timed client cell, shown and never ranked
P95_COLUMN, P99_COLUMN, OPS_COLUMN = "p95 ms", "p99 ms", "operations"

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
COLD_COLUMN = "cold ms"  # shown beside the warm figure and never ranked: it has no direction, so no cell of it is bold
# relevance score of a verdict cell -> column; only the scored classes of the text lane have them (#857)
RELEVANCE_COLUMNS = {"ndcg_cut_10": "nDCG@10", "recall_100": "recall@100"}
SCORED_CLASSES = ("T02", "T08")
CHANGE_SPEEDS = [f"{kind}_{p}_ms" for kind in ("add", "replace", "delete", "search") for p in ("p50", "p99")]
TOO_FEW_FOR_P99 = (
    "under 1,000 operations"  # no 99th percentile of fewer (key_value_cells.P99_MIN_OPS), and the page says why
)
RECALL_MIN, RECALL_MEDIAN, RECALL_CHANGES = "recall@10 lowest", "recall@10 median", "recall@10"

# resource of a verdict cell -> (column, divisor)
RESOURCES = {"mem_owned_mib": ("peak memory MiB", 1), "cpu_window_s": ("CPU s", 1), "disk_bytes": ("disk MiB", 1048576)}
LOAD_COLUMN, MEMORY_COLUMN, CPU_COLUMN, DISK_COLUMN = "load s", "peak memory MiB", "CPU s", "disk MiB"
# ArcadeDB's Graph Analytical View, built each time the `on` arm opens its store, apart from the clock of a query (row field -> column, divisor)
VIEW_FIGURES = {"gav_build_s": ("view build s", 1), "gav_memory_bytes": ("view memory MiB", 1048576)}
VIEW_COLUMNS = [column for column, _ in VIEW_FIGURES.values()]
# the lanes whose load time is a cell of the timed pass: (workload of that cell, its metric)
LOAD_CELL = {"text_search": ("bulk-load.aligned", "build_s"), "time_series": (time_series_cells.BULK, "ingest_s")}
# the workload whose cells give a lane's memory and CPU figures; a lane not named here takes its first workload
SOURCE_WORKLOAD = {"key-value": "C.1clients"}

# two cells differ only when their ranges do not overlap and one median is at least this many times the other
# (rule B1, docs/preregistration-draft.md, "When two cells differ")
DIFFER_RATIO = 1.3

MULTI_MODEL = ("ArcadeDB", "ArangoDB", "SurrealDB", "HumemDB")
EMBEDDED_REFERENCES = ("sqlite", "sqlite_vec1", "duckdb", "ladybugdb")

COMPARES = "Run {run} does not compare with run 26.12, because the design changed."
# the sentences on what a latency holds (#901) and on who runs the benchmark (#788, "Rules"): both are promised for the page
LATENCY = (
    "**What a latency holds.** A latency includes the database's driver and the connection to it. A client waits for each answer "
    "before it sends the next operation. "
    "A 99th percentile needs at least 1,000 operations."
)
WHO = (
    "MMDBBench is run by HumemAI, which also publishes an ArcadeDB Python package. MMDBBench's author, Taewoon Kim, works on ArcadeDB and "
    "maintains HumemDB, and both are on the list for that reason. They are measured by the same rules as every other database: the "
    "same tasks, the same machine, published settings, and a result for every failure, except that ArcadeDB is not measured on the table tests. The code and settings are public. A wrong "
    "result is fixed by a new row, not an edit."
)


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


def registered_vector_cells(scale="small", legacy=False):
    from vector_lane import engines, schedule

    roster = {name for name, _ in small_pass.ROSTER["vector"]}
    if legacy:
        roster -= set(small_pass.AFTER_SEAL)
    support = {a: m for a, m in engines.support_table().items() if a in roster}
    if legacy:
        if scale != "small":
            raise PayloadError("26.12.1 has only small vector cells")
        return [
            schedule.cell_id(a, ds)
            for a in sorted(support)
            for ds in ("caselaw1536", "caselaw1536-filtered", "caselaw1536-tenant", "sift1m")
        ]
    if scale not in ("small", "large"):
        raise PayloadError(f"unknown vector size: {scale}")
    return schedule.with_client_cells(schedule.cells_for_size(support, scale))


def lane_of(kit):
    return LANE_OF.get(kit, kit)


def registered_cells(kit, *, sealed=False):
    """{cell id: cell} of a kit, for the engines of the roster; `sealed` for run 26.12.1, without the engines added after its kit."""
    _, cell_list, scales = KITS[kit]
    names = [name for name, _ in small_pass.ROSTER[lane_of(kit)]]
    if sealed and kit in SNB_KITS:  # the sealed BI had no off arm (SNB Interactive has none in any run: graph_cells)
        names = [name for name in names if not name.endswith("_nogav")]
    if sealed:
        names = [name for name in names if name not in small_pass.AFTER_SEAL]
    return {table_core.cell_id(c): c for scale in scales for c in cell_list(names, scale)}


def load_over_cap(lane, cell, records):
    """The record of `records` (a verdict's `loads_over_cap`) that says the load this cell needs passed its limit or ran out of memory, or None."""
    name = table_core.store_name(cell)
    if lane == "text_search":
        cls, config = text_search_cells.split_workload(cell["workload"])
        name = f"{cell['backend']}.{config}.{text_search_data.BY_SCALE[cell['scale']]}" + (
            ".vec" if cls == "T08" else ""
        )
    return next((r for r in records if r["name"] == name and r.get("scale") in (None, cell["scale"])), None)


def read_json(path, missing):
    if not path.is_file():
        missing.append(str(path))
        return {}
    return json.loads(path.read_text())


def input_files(results):
    """The verdict and row files of a pass, each with its SHA-256: a reader of the payload can check that it holds the same files."""
    of_kits = [f"{folder}/work/{name}" for folder, _, _ in KITS.values() for name in ("verdicts.json", "rows.jsonl")]
    of_vectors = [f"vector/run/{name}" for name in ("verdict.json", "rows.jsonl", "changes_rows.jsonl")]
    found = [rel for rel in of_kits + of_vectors if (results / rel).is_file()]
    return {rel: hashlib.sha256((results / rel).read_bytes()).hexdigest() for rel in found}


def check_cells(lane, found, registered):
    unknown = sorted(set(found) - set(registered))
    if unknown:
        raise PayloadError(f"{lane}: cells that are not registered: {', '.join(unknown)}")


def check_outcome(lane, cid, outcome):
    if outcome not in FIGURES + WORDS:
        raise PayloadError(f"{lane}: unknown outcome {outcome!r} of cell {cid}")


def check_counted_runs(lane, cells):
    """The 26.12.1 pass counts exactly three valid runs for each cell with a figure."""
    for cid, cell in cells.items():
        outcome = cell.get("outcome", "answered")
        recall = cell.get("recall10") or {}
        shows_recall = (
            lane == "vector"
            and outcome == "not reached"
            and any(recall.get(key) is not None for key in ("min", "median"))
        )
        if outcome not in FIGURES and not shows_recall:
            continue
        runs = cell.get("runs_used")
        counted = len(runs) if isinstance(runs, list) else 0
        valid = cell.get("n_valid", 0)
        if counted != 3 or not isinstance(valid, int) or valid < 3:
            raise PayloadError(f"{lane}: {cid} needs three valid runs; counted {counted} of {valid} valid runs")


NOT_RUN_REMARK = "not run: failed without a client count"
FEWER_REMARK = "not run: failed with fewer clients"
NOT_RUN_NOTE = (
    "A test that ran over its time limit, ran out of memory, or answered wrong is not run again by that database with more "
    "clients (without a client count, then 1, 2, and 4): those count as failed the same way."
)


def not_run_sentences(lane, slug, order, registered, found):
    """One sentence for each database of the section `slug` that has tests it did not run, naming them."""
    out = []
    for name, label, _ in order:
        tests = [
            workload_label(lane, c["workload"])
            for cid, c in registered.items()
            if c["backend"] == name and slug_of(lane, c) == slug and found[cid].get("not_run_after")
        ]
        if tests:
            out.append(f"{label}, not run: {'; '.join(dict.fromkeys(tests))}.")
    return out


def run_remarks(cell):
    """What a reader must know beside the figures of a cell that answered: transactions that never went through (TPC-C, counted over all its runs with
    their warm-up), and a kill that lost an older change than the class allows (lifecycle, #915)."""
    out = []
    if cell.get("not_run_after"):
        fewer = client_runner.counted(cell["not_run_after"].split("@")[0])
        out.append(FEWER_REMARK if fewer else NOT_RUN_REMARK)
    if cell.get("failed_transactions"):
        out.append(f"{cell['failed_transactions']:,} transactions failed, warm-up included")
    if cell.get("window_flag"):
        out.append(f"{cell['window_flag']} (oldest lost {cell['lost_age_ms_max']:,.0f} ms)")
    return out


def runs_stat(cell):
    """The runs a figure is read from, with the spread and short flags of the verdict."""
    n = len(cell["runs_used"]) if "runs_used" in cell else cell.get("n", 0)
    flags = [
        flag for key, flag in (("short", "short"), ("spread_over_limit", "spread over the limit")) if cell.get(key)
    ]
    flags += run_remarks(cell)
    return {"text": ", ".join([str(n), *flags])}


def column_names(key):
    """The columns of a metric: the median, then the lowest and the highest run."""
    label = METRICS[key][0]
    return [label, f"min {label}", f"max {label}"]


def relevance_columns(key):
    """The columns of a relevance score: the median, then the lowest and the highest run."""
    label = RELEVANCE_COLUMNS[key]
    return [label, f"min {label}", f"max {label}"]


def median_stat(value):
    """The stat of a verdict's {median, min, max}."""
    return {k: value[k] for k in ("median", "min", "max", "n") if k in value}


def figure_stats(lane, cid, cell):
    """{column: stat} of a verdict cell that has figures: the median, minimum and maximum over the counted runs, copied."""
    stats = {}
    for key, value in cell.items():
        if isinstance(value, dict) and "geomean" in value:
            if key not in METRICS:
                raise PayloadError(f"{lane}: unknown metric {key!r} of cell {cid}")
            median, low, high = column_names(key)
            stats[median] = {"median": value["median"], "min": value["min"], "max": value["max"], "n": cell.get("n")}
            stats[low] = {"median": value["min"]}
            stats[high] = {"median": value["max"]}
    tail = cell.get("tail")  # a timed client cell: its latency is no metric of the verdict
    if tail and stats:
        key = "p50_ms" if "p50_ms" in tail else "median_ms"  # the vector lane names its median p50
        latency = tail.get(key)
        if latency:
            median, low, high = column_names(key)
            stats[median] = {**median_stat(latency), "n": cell.get("n")}
            stats[low] = {"median": latency["min"]}
            stats[high] = {"median": latency["max"]}
        if tail.get("p95_ms"):
            stats[P95_COLUMN] = median_stat(tail["p95_ms"])
        if tail.get("ops"):
            stats[OPS_COLUMN] = median_stat(tail["ops"])
        if tail.get("p99_ms"):
            stats[P99_COLUMN] = median_stat(tail["p99_ms"])
        elif tail.get("ops") and tail["ops"]["min"] < client_runner.P99_MIN_OPS:
            stats[P99_COLUMN] = {"text": f"under {client_runner.P99_MIN_OPS:,} operations"}
    cold = (cell.get("resources") or {}).get("cold_ms")
    if cold and stats:
        stats[COLD_COLUMN] = median_stat(cold)
    for key in RELEVANCE_COLUMNS:
        value = cell.get("relevance", {}).get(key)
        if value:
            median, low, high = relevance_columns(key)
            stats[median] = {**median_stat(value), "n": cell.get("n")}
            stats[low] = {"median": value["min"]}
            stats[high] = {"median": value["max"]}
    recall = cell.get("recall10")
    if isinstance(recall, dict):
        for column, key in ((RECALL_MIN, "min"), (RECALL_MEDIAN, "median")):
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
        # `best_cells` ranks the rows of one `scale` together: embedded and server databases are ranked apart
        "scale": group,
        "scale_label": size,
        "workload": cid,
        "n_docs": None,
        "metrics": stats,
    }


def best_cells(cells, direction):
    """The indexes of the best cells of one column (rules B1 and B2). `cells` is the whole column as [(group, stat)]; each group is ranked alone, and
    `direction` says whether "up" or "down" is better. Best are the best median of a group and every cell that does not differ from it. A cell that
    is a word is never best, a group of one row has no best, and a column with a `not run` has none at all. A stat without min and max is a range of one
    point, so the ratio of the medians alone decides between two such cells."""
    if any(stat.get("text") == "not run" for _, stat in cells):
        return set()

    def differ(a, b):
        low, high = sorted((a["median"], b["median"]))
        apart = a.get("max", a["median"]) < b.get("min", b["median"]) or b.get("max", b["median"]) < a.get(
            "min", a["median"]
        )
        return apart and (
            high >= DIFFER_RATIO * low or math.isclose(high, DIFFER_RATIO * low)
        )  # a median of 0 differs from any other

    out = set()
    for group in {g for g, _ in cells}:
        rows = [(i, stat) for i, (g, stat) in enumerate(cells) if g == group]
        figures = [(i, stat) for i, stat in rows if "median" in stat]
        if len(rows) < 2 or not figures:
            continue
        top = (max if direction == "up" else min)(stat["median"] for _, stat in figures)
        tops = [stat for _, stat in figures if stat["median"] == top]
        out |= {i for i, stat in figures if not all(differ(stat, t) for t in tops)}
    return out


def table_of(table_id, title, dataset, source, rows, column_order, conditions=(), runs=True):
    """A table of the payload from `rows` [(entry, word or None)]: a row with a word shows it in every figure column."""
    present = {c for e, _ in rows for c in e["metrics"]}
    columns = [c for c in column_order if c in present]
    if not set(columns) - {FLAG_COLUMN}:  # no figure in the table: the words need a column
        columns.append("result")
    for e, word in rows:
        for column in columns:
            e["metrics"].setdefault(column, {"text": word or "not recorded"})
        if runs:
            e["metrics"]["runs"] = e.pop("runs")
    directions = {label: d for label, d in METRICS.values() if label in columns}
    up = (RECALL_MIN, RECALL_MEDIAN, RECALL_CHANGES, *RELEVANCE_COLUMNS.values())
    directions.update({c: "up" for c in up if c in columns})
    directions.update(
        {c: "down" for c in columns if c.endswith((" p50 ms", " p99 ms")) and not c.startswith(("min ", "max "))}
    )
    directions.update(
        {
            c: "down"
            for c in (LOAD_MEMORY["load"], MEMORY_COLUMN, CPU_COLUMN, DISK_COLUMN, *VIEW_COLUMNS)
            if c in columns
        }
    )
    for column, direction in directions.items():
        if column in up:  # a quality score between 0 and 1: the ratio rule would mark nearly every database
            continue
        # a row passed with a word is not ranked, also where it keeps a figure (the disk of a vector cell that reached no recall)
        words = [word or e.get("not_ranked", {}).get(column) for e, word in rows]
        cells = [(e["scale"], {"text": w} if w else e["metrics"][column]) for (e, _), w in zip(rows, words)]
        for i in best_cells(cells, direction):
            e = rows[i][0]
            e["metrics"][column] = {**e["metrics"][column], "best": True}
    for e, _ in rows:
        e.pop("not_ranked", None)
    return {
        "id": table_id,
        "title": title,
        "dataset": dataset,
        "columns": [*columns, "runs"] if runs else columns,
        "directions": directions,
        "best_marked": True,  # the stats say which cells are best ("best": true); the page chooses none itself
        "conditions": list(conditions),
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


STORED_AS = (
    f"**Built-in type or plain table.** `{model_types.COLUMN}` says whether a database used a type or an index made for the model, or a plain "
    f"table or collection. The definition and the source of each label are on [a page of their own]({page_build.DOCS}model-types.md)."
)


def stored_as(lane, tables):
    """Put on every row of `tables` of `lane` whether the database used a built-in type for the model or a plain table or collection (#788,
    model_types.py): a column where a row is a database, a first row where a column is one."""
    names = {label: name for name, label, _ in engines_of(lane)}

    def cell(name):  # a table cell of the page prints as written, so without the code marks of the docs page
        return {"text": model_types.label(lane, name).replace("`", "")}

    for table in tables:
        if all(e["backend_key"] for e in table["entries"]):
            table["columns"] = [model_types.COLUMN, *table["columns"]]
            for e in table["entries"]:
                e["metrics"] = {model_types.COLUMN: cell(e["backend_key"]), **e["metrics"]}
        else:  # an overview: the columns are databases
            stats = {c: cell(names[c]) for c in table["columns"]}
            first = entry(
                model_types.COLUMN,
                "",
                "",
                model_types.COLUMN,
                {},
                "overview",
                stats,
                size=table["entries"][0]["scale_label"],
            )
            first.update({"version_name": None, "is_arcadedb": False, "deployment": table["entries"][0]["deployment"]})
            table["entries"] = [first, *table["entries"]]
    return tables


def not_measured(lane, overview, tables):
    """Put the database that the lane does not measure (`small_pass.NOT_MEASURED`) on the lane's tables, every cell as `not measured` and the reason under each table: a
    column on an `overview` table, a row (first, as in the roster's order) on each of `tables`. After the best cells are marked: a word is never ranked."""
    if lane not in small_pass.NOT_MEASURED:
        return
    _, versions, reason = small_pass.NOT_MEASURED[lane]
    shown = [
        (name, label, "embedded" if " embedded" in label else "server")
        for name, label in versions
        if in_main_table(label)
    ]

    def word():
        return {"text": small_pass.NOT_MEASURED_WORD}

    for table in overview:
        deployment = table["entries"][0]["deployment"]
        columns = [label for _, label, d in shown if d == deployment]
        table["columns"] = [*columns, *table["columns"]]
        for e in table["entries"]:
            e["metrics"] = {**{c: word() for c in columns}, **e["metrics"]}
        page_build.keep_under(table, reason)
    for table in tables:
        rows = []
        for name, label, deployment in shown:
            stats = {c: word() for c in table["columns"]}
            e = entry(label, name, deployment, label, {}, deployment, stats)
            e.update({"version_name": None, "workload": table["id"]})
            rows.append(e)
        table["entries"] = [*rows, *table["entries"]]
        page_build.keep_under(table, reason)


CLIENT_COLUMN = "client model"  # processes or threads, on the rows of a several-client cell (docs/multi-client.md)
FLAG_COLUMN = "durability flag"  # the mark on the write rows of design 3.0: a column, because the database labels are keys elsewhere


def engine_durability(cells):
    """One record of an engine from the verdict cells of its writes: every value that a cell recorded, once."""
    out = {}
    for field in bc.DURABILITY_FIELDS:
        seen = list(dict.fromkeys(c["durability"][field] for c in cells if field in c.get("durability", {})))
        if field == "flag" and len(seen) > 1:
            seen = [v for v in seen if v != "none"]
        if seen:
            out[field] = "; ".join(seen)
    return out


def flag_stat(record):
    return {"text": record.get("flag", "not recorded")}


def durability_table(slug, scale, source, order, records, versions):
    """ "Durability as configured": one row per engine of `records` {engine name: record}. Words only, so nothing is ranked."""
    columns = {
        "setting as read back": "setting",
        "loss window": "loss_window",
        "window within 1 s": "within_1s",
        FLAG_COLUMN: "flag",
    }
    rows = []
    for name, label, deployment in order:
        if name not in records:
            continue
        stats = {column: {"text": records[name].get(field, "not recorded")} for column, field in columns.items()}
        rows.append((entry(label, name, deployment, "durability", versions, "durability", stats), None))
    title = f"{_title(slug)}: durability as configured"
    return table_of(f"{slug}-durability", title, scale, source, rows, list(columns), runs=False)


def strict_cost_tables(lane, slug, registered, found, records, scale, source, versions):
    """ "What strict costs": per engine the median of the check workload at `bounded`, at `strict`, and their ratio. An engine with no `strict` cell
    has one median and says why where the other would be. Never ranked."""
    cells = {
        (c["backend"], c["workload"], c["durability_class"]): found[cid]
        for cid, c in registered.items()
        if slug_of(lane, c) == slug
    }
    out = []
    for workload in dict.fromkeys(w for _, w, klass in cells if klass == "strict"):  # one per lane (design 3.0)
        of_workload = [cell for (_, w, _), cell in cells.items() if w == workload]
        metric = next((k for k in METRICS if any(isinstance(cell.get(k), dict) for cell in of_workload)), "median_ms")
        # the check workload of the lifecycle lane is `kill`: its median is the time to recover, not to write
        label = "recovery ms" if (lane, metric) == ("lifecycle", "median_ms") else METRICS[metric][0]
        # the runs with their flags (short, spread over the limit): the `strict` cell is in no other table that could say them
        columns = [f"{label} at bounded", f"{label} at strict", "ratio strict / bounded"]
        columns += ["runs at bounded", "runs at strict"]

        def stat(cell):
            outcome = cell.get("outcome", "answered")
            if outcome not in FIGURES:
                return {"text": outcome}
            return median_stat(cell[metric]) if metric in cell else {"text": "not recorded"}

        rows = []
        for name, engine, deployment in engines_of(lane):
            if (name, workload, "bounded") not in cells:
                continue
            bounded = stat(cells[name, workload, "bounded"])
            if (name, workload, "strict") in cells:
                strict = stat(cells[name, workload, "strict"])
                both = bounded.get("median") and "median" in strict
                ratio = {"median": strict["median"] / bounded["median"]} if both else {"text": "no ratio"}
                strict_runs = runs_stat(cells[name, workload, "strict"])
            else:
                flag = records.get(name, {}).get("flag", "none")
                strict = {"text": "one cell only" if flag == "none" else flag}
                ratio = strict_runs = {"text": "one cell only"}
            runs = runs_stat(cells[name, workload, "bounded"])
            stats = dict(zip(columns, (bounded, strict, ratio, runs, strict_runs)))
            rows.append((entry(engine, name, deployment, workload, versions, "durability", stats), None))
        title = f"{_title(slug)}: what strict costs, {workload_label(lane, workload)}"
        out.append(table_of(f"{slug}-strict-cost", title, scale, source, rows, columns, runs=False))
    return out


def flag_row(tables, order, records):
    """The mark of the write rows on an overview, where a database is a column: one more first row."""
    names = {label: name for name, label, _ in order}
    for table in tables:
        stats = {c: flag_stat(records.get(names[c], {})) for c in table["columns"]}
        first = entry(FLAG_COLUMN, "", "", FLAG_COLUMN, {}, "overview", stats)
        first.update({"version_name": None, "is_arcadedb": False, "deployment": table["entries"][0]["deployment"]})
        table["entries"] = [first, *table["entries"]]


def table_block(table_id, digests=True):
    block = {"type": "benchmarkTable", "tableId": table_id}
    return block if digests else {**block, "showDigests": False}


def lane_blocks(overview, size, details, arcade, suite=None):
    """The blocks of a lane section, or of one suite in it: the overview, size and cost, then the per-operation tables and the ArcadeDB versions, collapsed."""
    blocks = [table_block(t["id"], False) for t in [*overview, *size]]
    for summary, tables in (
        ("Per-operation tables, with the lowest and highest run and the number of runs", details),
        ("ArcadeDB, all four versions", arcade),
    ):
        if tables:
            summary = (
                f"{suite}: {summary[0].lower() if summary.startswith('Per') else summary[0]}{summary[1:]}"
                if suite
                else summary
            )
            blocks.append({"type": "details", "summary": summary, "body": [table_block(t["id"]) for t in tables]})
    return blocks


def overview_tables(slug, source, rows):
    """Two overview tables, embedded and server: `rows` is [(row label, deployment, {database: stat})] in the order of the lane."""
    out = []
    for deployment in ("embedded", "server"):
        mine = [(label, stats) for label, d, stats in rows if d == deployment]
        columns = list(dict.fromkeys(name for _, stats in mine for name in stats))
        if not columns:
            continue
        entries = []
        for label, stats in mine:
            e = entry(
                label, "", deployment, label, {}, "overview", {c: stats.get(c, {"text": "not tested"}) for c in columns}
            )
            e.update({"version_name": None, "is_arcadedb": False})
            entries.append((e, None))
        title = f"{_title(slug)}: overview, {deployment} databases (medians)"
        out.append(
            table_of(
                f"{slug}-overview-{deployment}", title, "operations by database", source, entries, columns, runs=False
            )
        )
    return out


def overview_rows(rows_of, order):
    """[(row label, deployment, {database: stat})] from `rows_of` = [(workload label, metric keys, {engine name: (cell, word)})]."""
    out = []
    for workload, keys, cells in rows_of:
        for key in keys or [None]:
            row_label = workload if key is None else f"{workload}, {METRICS[key][0] if key in METRICS else key}"
            for deployment in ("embedded", "server"):
                stats = {}
                for name, label, d in order:
                    if d != deployment or not in_main_table(label) or name not in cells:
                        continue
                    cell, word = cells[name]
                    value = cell.get(key) or cell.get("tail", {}).get(key)
                    if word is None and key is not None and isinstance(value, dict):
                        stats[label] = median_stat(value)
                    elif (
                        word in (None, "not reached")
                        and key == "recall10"
                        and (cell.get("recall10") or {}).get("median") is not None
                    ):  # a run under the recall floor has no speed; its recall is still a fact (#881)
                        stats[label] = {"median": cell["recall10"]["median"]}
                    else:
                        stats[label] = {"text": word or "not recorded"}
                if stats:
                    out.append((row_label, deployment, stats))
    return out


def recorded(value, divisor=1):
    """A size-and-cost figure as a stat, or None. A figure over several loads comes as {median, min, max, n}."""
    if isinstance(value, dict):
        return {k: v if k == "n" else v / divisor for k, v in median_stat(value).items()}
    if not isinstance(value, (int, float)):  # None, or `not recorded`
        return None
    return {"median": value / divisor}


def size_entry(label, name, deployment, versions, row_label, cell, word, load, disk, group=None):
    """One row of a "Size and cost" table: memory and CPU from `cell`, `load` and `disk` as the caller read them ((stat or word)). `group`: the rows that are ranked together (default: the deployment)."""
    stats = {LOAD_COLUMN: load, DISK_COLUMN: disk}
    for key, column in (("mem_owned_mib", MEMORY_COLUMN), ("cpu_window_s", CPU_COLUMN)):
        value = (cell.get("resources") or {}).get(key)
        stats[column] = median_stat(value) if value and not word else {"text": word or "not recorded"}
    return entry(label, name, deployment, row_label, versions, group or deployment, stats, row_label=row_label)


# the memory of a load: name in a verdict -> column (memory_peak.py says what each stage holds)
LOAD_MEMORY = {
    "load": "whole load MiB",
    "data": "rows going in MiB",
    "index": "building indexes MiB",
    "finish": "last steps MiB",
}
LOAD_MEMORY_NOTE = (
    "Peak memory (owned) of the database while it loads the data, and of each part of the load: the rows going in, the indexes built after them, and "
    "the last steps (statistics, a checkpoint, a merge). `in no part of its own`: the database does that work while the rows go in, or has none. A server's figure holds its client too, as everywhere."
)
SIZE_COLUMNS = [LOAD_COLUMN, MEMORY_COLUMN, CPU_COLUMN, DISK_COLUMN]


def slug_of(lane, cell):
    """The slug that the tables of a cell start with: the section of the page (the table, document and graph lanes hold an OLTP and an OLAP section each,
    named on the cell), then the suite when the cell belongs to one (`SUITES`)."""
    slug = cell["lane"].replace("_", "-") if lane in ("table", "document", "graph") else lane.replace("_", "-")
    suite = SUITES.get(cell["scale"].split("_")[0])
    return f"{slug}-{suite[0]}" if suite else slug


def section_of(slug):
    """(the section of the page that a slug of `slug_of` belongs to, the name of its suite or None, the sentence under its tables or None)."""
    for suffix, name, note in SUITES.values():
        if slug.endswith(f"-{suffix}"):
            return slug.removesuffix(f"-{suffix}"), name, note
    return slug, None, None


def workload_label(lane, workload):
    if lane == "key_value":
        letter, clients = key_value_cells.split_workload(workload)
        return f"workload {letter}, {clients} client{'' if clients == 1 else 's'}"
    if lane == "table" and table_tpcc.is_tpcc(workload):
        clients = table_tpcc.clients_of(workload)
        return f"transactions, {clients} client{'' if clients == 1 else 's'}"
    if lane == "text_search":
        cls, config = text_search_cells.split_workload(workload)
        clients = client_runner.split(workload)[1]
        label = f"{cls}, {config} configuration"
        if client_runner.counted(workload):
            return f"{label}, {clients} client{'' if clients == 1 else 's'}, timed window"
        return f"{label}, one query after another" if cls in text_search_cells.QUERY_CLASSES else label
    if lane == "document":
        wl, clients = client_runner.split(workload)
        if client_runner.counted(workload):
            return f"{wl}, {clients} client{'' if clients == 1 else 's'}, timed window"
        return f"{wl}, one query after another" if wl in document_cells.OLAP else wl
    if (
        lane.startswith("graph")
        or lane in ("time_series", "cross_model")
        or (lane == "table" and workload.startswith("q"))
    ):
        wl, clients = client_runner.split(workload)
        if client_runner.counted(workload):
            return f"{wl}, {clients} client{'' if clients == 1 else 's'}, timed window"
    return workload


def workload_order(lane, cells):
    """The workloads of a lane in the order of its `cell_list`, without the engine."""
    seen = {}
    for c in cells.values():
        seen.setdefault((slug_of(lane, c), c["workload"]), None)
    return list(seen)


def sample_check_notes(results, verdict, missing):
    """{class: sentences} of the relevance scores of the text lane, from the `sample_check_<engine>.<config>.<dataset>.json` of the pass
    (`text_search_cli.py sample-check`, #857): the scores of the sample beside the scores of every judged question, for T02, the class that was checked.
    T08 searches a subset of the passages, so the check is not quoted under it. A pass without a check is not complete: the decision of 2026-12-20 puts
    the comparison on the page. The build stops when the check is of another sample than the scores, or a dataset has two checks."""
    folder = results / "text" / "work"
    shown = [text_search_data.BY_SCALE[scale] for scale in KITS["text_search"][2]]  # the datasets on the page
    checks = {}
    for path in sorted(folder.glob("sample_check_*.json")):
        check = json.loads(path.read_text())
        if check["dataset"] not in shown:
            continue
        if check["dataset"] in checks:
            raise PayloadError(
                f"two sample checks of the dataset {check['dataset']}: {checks[check['dataset']][0]} and {path.name}"
            )
        checks[check["dataset"]] = (path.name, check)
    for dataset in shown:
        if dataset not in checks:
            missing.append(
                f"{folder}/sample_check_<engine>.<config>.{dataset}.json (`text_search_cli.py sample-check`)"
            )
    scores = [c["relevance"] for c in verdict.get("cells", {}).values() if c.get("relevance")]
    judged = {s["judged_queries"] for s in scores}
    samples = {s.get("sample_sha256") for s in scores}
    labels = {n: label for n, label, _ in engines_of("text_search")}
    notes = {cls: [] for cls in SCORED_CLASSES}
    for dataset, (name, check) in checks.items():
        if judged - {check["sample_queries"]}:
            raise PayloadError(
                f"{name} is of a sample of {check['sample_queries']} questions, the scores of the verdict are of {sorted(judged, key=str)}"
            )
        if samples - {check["sample_sha256"]}:
            raise PayloadError(
                f"{name} is of the sample {check['sample_sha256']}, the scores of the verdict are of {sorted(samples, key=str)}"
            )
        figures = "; ".join(
            f"{column} {check[key]['sample']:.3f} on the sample and {check[key]['all']:.3f} on all of them"
            for key, column in RELEVANCE_COLUMNS.items()
        )
        sample = (
            f"nDCG@10 and recall@100 are scored on a fixed sample of {check['sample_queries']:,} of the {check['all_queries']:,} judged "
            "questions, the same for every database."
        )
        notes["T02"] += [
            sample,
            f"One untimed check on {labels.get(check['backend'], check['backend'])} ({check['config']} configuration) scored T02 on all "
            f"of them too: {figures}.",
        ]
        passages = text_search_data.DATASETS[dataset]["hybrid_passages"]
        notes["T08"] += [
            sample,
            f"T08 searches a subset of {passages:,} passages of the corpus that holds every judged passage, so its scores are not "
            "comparable with the T02 scores or with published results on the full corpus.",
        ]
    return notes


def scored(table, registered, notes):
    """The table with the notes of its scored classes kept under it, when it shows a relevance score."""
    if not any(column in table["columns"] for column in RELEVANCE_COLUMNS.values()):
        return table
    shown = {
        text_search_cells.split_workload(registered[e["workload"]]["workload"])[0]
        for e in table["entries"]
        if e["workload"] in registered
    }
    sentences = dict.fromkeys(s for cls in SCORED_CLASSES if cls in shown for s in notes.get(cls, []))
    return page_build.keep_under(table, *sentences)


def kit_tables(kit, verdict, source, *, one_client=False):
    """({slug: (tables, blocks)} of one kit, missing cell ids)."""
    lane = lane_of(kit)
    registered = registered_cells(kit, sealed=one_client)  # `one_client` is run 26.12.1
    found = {cid: c for cid, c in verdict.get("cells", {}).items() if not cid.endswith(table_core.AA_SUFFIX)}
    check_cells(kit, found, registered)
    if one_client:
        # The lane schedules also list other client counts. Their unrun verdicts
        # are outside this pass, so they must not suppress the one-client rankings.
        for cid in list(registered):
            workload = registered[cid]["workload"]
            # a one-client pass has no graph, time-series, cross-model, or TPC-H cell with a client count, not even `.1clients`: those cells are the ones without
            without = lane in ("graph", "time_series", "cross_model") or (lane == "table" and workload.startswith("q"))
            if client_runner.split(workload)[1] > 1 or (without and client_runner.counted(workload)):
                cell = found.pop(cid, {})
                if cell.get("n_valid") or cell.get("n_own_invalid") or cell.get("runs_used") or cell.get("wrong_run"):
                    raise PayloadError(f"{kit}: unexpected multi-client result in a one-client pass: {cid}")
                del registered[cid]
        check_counted_runs(kit, found)
    over = verdict.get("loads_over_cap", [])
    missing = []
    for cid, cell in registered.items():
        if cid not in found:
            rec = load_over_cap(lane, cell, over)
            if rec:
                found[cid] = {"outcome": rec.get("outcome", "over cap"), "runs_used": []}
            else:
                missing.append(f"{kit}: {cid}")
    if missing:
        return {}, missing
    for cid, cell in found.items():
        check_outcome(lane, cid, cell.get("outcome", "answered"))
    versions = verdict.get("engine_versions", {})
    order = engines_of(lane)
    columns = [name for key in METRICS for name in column_names(key)]
    columns += [P95_COLUMN, P99_COLUMN, OPS_COLUMN, COLD_COLUMN]
    columns += [name for key in RELEVANCE_COLUMNS for name in relevance_columns(key)]
    # the flag is a property of the engine: one record per engine and lane, from all its writes, marks every write row
    writes_of = {}
    for cid, c in registered.items():
        if c["durability_class"] == "bounded":
            writes_of.setdefault(slug_of(lane, c), {}).setdefault(c["backend"], []).append(found[cid])
    flags = {s: {n: engine_durability(of) for n, of in by.items()} for s, by in writes_of.items()}
    per_slug = {}
    for slug, workload in workload_order(lane, registered):
        cells = [(cid, c) for cid, c in registered.items() if c["workload"] == workload and slug_of(lane, c) == slug]
        lane_data = per_slug.setdefault(slug, {"details": [], "arcade": [], "rows_of": [], "workloads": []})
        lane_data["workloads"].append(workload)
        main, engines = [], {}
        writes = any(c["durability_class"] != "-" for _, c in cells)
        for name, label, deployment in order:
            for cid, c in cells:
                if c["backend"] != name:
                    continue
                if c["durability_class"] == "strict":  # in "What strict costs" only, a table of its own (design 3.0)
                    continue
                cell = found[cid]
                outcome = cell.get("outcome", "answered")
                word = None if outcome in FIGURES else outcome
                engines[name] = (cell, word)

                def row(row_label, group):
                    stats = {} if word else figure_stats(lane, cid, cell)
                    if cell.get("client_mode"):  # a wrong or over-cap attempt ran that way too
                        stats = {CLIENT_COLUMN: {"text": cell["client_mode"]}, **stats}
                    if lane == "text_search" and not word:
                        cls = text_search_cells.split_workload(c["workload"])[0]
                        scored_cell = cls in SCORED_CLASSES and not client_runner.counted(c["workload"])
                        if not scored_cell and row_label != label:  # the all-versions table mixes the classes
                            stats.update(
                                {col: {"text": "not scored"} for k in RELEVANCE_COLUMNS for col in relevance_columns(k)}
                            )
                    if writes:
                        stats = {FLAG_COLUMN: flag_stat(flags[slug].get(name, {})), **stats}
                    # the all-versions table has the cells without a class too
                    elif slug in flags and row_label != label:
                        stats = {FLAG_COLUMN: {"text": "read or bulk load"}, **stats}
                    e = entry(label, name, deployment, cid, versions, group, stats, row_label=row_label)
                    e["runs"] = runs_stat(cell)
                    if cell.get("tail"):  # a timed client cell: its latency is shown, and no database is best by it
                        e["not_ranked"] = {
                            **e.get("not_ranked", {}),
                            **{col: "latency" for col in column_names("median_ms")},
                        }
                    return e, word

                if in_main_table(label):
                    main.append(row(label, f"{deployment} {c['durability_class']}"))
                if is_arcadedb(label):
                    lane_data["arcade"].append(
                        row(
                            f"{label}, {workload_label(lane, workload)}",
                            f"{deployment} {workload} {c['durability_class']}",
                        )
                    )
        keys = [
            k
            for k in METRICS
            if any(
                isinstance(cell.get(k) or cell.get("tail", {}).get(k), dict)
                for cell, word in engines.values()
                if not word
            )
        ]
        lane_data["rows_of"].append((workload_label(lane, workload), keys, engines))
        title = f"{_title(slug)}: {workload_label(lane, workload)}"
        table_id = f"{slug}-{workload}".replace(".", "-").lower()
        lane_data["details"].append(
            table_of(table_id, title, cells[0][1]["scale"], source, main, [FLAG_COLUMN, CLIENT_COLUMN, *columns])
        )
        if any(found[cid].get("not_run_after") for cid, _ in cells):
            page_build.keep_under(lane_data["details"][-1], NOT_RUN_NOTE)
    out = {}
    for slug, data in per_slug.items():
        scale = next(c["scale"] for c in registered.values() if slug_of(lane, c) == slug)
        overview = overview_tables(slug, source, overview_rows(data["rows_of"], order))
        figures = (lane, slug, data["workloads"], registered, found, verdict.get("loads", {}), versions, source)
        size = [size_table(*figures)]
        loaded = (lane, slug, registered, found, verdict, versions, source)
        if lane != "lifecycle":  # its load is a part of the growth cell, with no record of its own
            size.append(load_memory_table(*loaded))
        four = (f"{slug}-arcadedb-size", f"{_title(slug)}: ArcadeDB, all versions, size and cost")
        arcade = []
        if data["arcade"]:  # a lane where ArcadeDB is not measured has no table of its versions
            arcade = [
                table_of(
                    f"{slug}-arcadedb",
                    f"{_title(slug)}: ArcadeDB, all versions",
                    scale,
                    source,
                    data["arcade"],
                    [FLAG_COLUMN, CLIENT_COLUMN, *columns],
                ),
                size_table(*figures, keep=is_arcadedb, table=four),
            ]
            if lane != "lifecycle":
                four = (f"{slug}-arcadedb-load-memory", f"{_title(slug)}: ArcadeDB, all versions, memory of the load")
                arcade.append(load_memory_table(*loaded, keep=is_arcadedb, table=four))
        durability = []
        if slug in flags:
            flag_row(overview, order, flags[slug])
            durability = [durability_table(slug, scale, source, order, flags[slug], versions)]
            durability += strict_cost_tables(lane, slug, registered, found, flags[slug], scale, source, versions)
        stored_as(lane, [*overview, *size, *data["details"], *arcade])  # after the flag: "stored as" stays first
        not_measured(lane, overview, [*size, *durability, *data["details"]])
        for table in overview:  # a database is a column there, so what its runs column says is told under the table
            for name, label, _ in order:
                if label not in table["columns"]:
                    continue
                for cid, c in registered.items():
                    if c["backend"] != name or slug_of(lane, c) != slug or c["durability_class"] == "strict":
                        continue
                    remarks = [
                        s for s in run_remarks(found[cid]) if s not in (NOT_RUN_REMARK, FEWER_REMARK)
                    ]  # one note says it below
                    if remarks:
                        page_build.keep_under(
                            table, f"{label}, {workload_label(lane, c['workload'])}: {'; '.join(remarks)}."
                        )
        skipped = not_run_sentences(lane, slug, order, registered, found)
        for table in overview if skipped else []:  # a reader of the overview must tell them from tests that ran
            page_build.keep_under(table, NOT_RUN_NOTE, *skipped)
        note = section_of(slug)[2]
        for table in [*overview, *size, *durability, *data["details"], *arcade] if note else []:
            page_build.keep_under(table, note)
        out[slug] = (
            [*overview, *size, *durability, *data["details"], *arcade],
            lane_blocks(overview, [*size, *durability], data["details"], arcade, section_of(slug)[1]),
        )
    return out, []


def store_of(lane, cell):
    """The store that the query cells of a lane open, as the verdict's `loads` name it."""
    if lane == "text_search":
        return f"{text_search_data.BY_SCALE[cell['scale']]}/{cell['backend']}.aligned"
    return table_core.store_name(cell)


def size_table(lane, slug, workloads, registered, found, loads, versions, source, keep=in_main_table, table=None):
    """ "Size and cost" of a lane: memory and CPU from each database's cell of one named workload, load time and disk from its load."""
    wanted = SOURCE_WORKLOAD.get(slug, workloads[0])
    wanted = wanted if wanted in workloads else workloads[0]
    load_cell = LOAD_CELL.get(lane)
    rows, views = [], []
    for name, label, deployment in engines_of(lane):
        if not keep(label):
            continue
        mine = {
            c["workload"]: (cid, c)
            for cid, c in registered.items()
            if c["backend"] == name and slug_of(lane, c) == slug and c["durability_class"] != "strict"
        }
        if wanted not in mine:
            continue
        cid, c = mine[wanted]
        cell = found[cid]
        outcome = cell.get("outcome", "answered")
        word = None if outcome in FIGURES else outcome
        record = loads.get(store_of(lane, c)) or {}
        gone = outcome if outcome in ("over cap", "out of memory", "not run") else "not recorded"
        disk = recorded(record.get("store_bytes"), 1048576) or {"text": gone}
        load = recorded(record.get("build_s")) or {"text": gone}
        failed_load = {}
        if load_cell:
            workload, metric = load_cell
            bulk = [
                found[i]
                for i, x in registered.items()
                if x["backend"] == name and x["workload"] == workload and x["durability_class"] != "strict"
            ]
            state = bulk[0].get("outcome", "answered") if bulk else "not tested"
            value = bulk[0].get(metric) if bulk else None
            load = (
                median_stat(value)
                if state in FIGURES and value
                else {"text": "not recorded" if state in FIGURES else state}
            )
            if bulk and state not in FIGURES:
                failed_load = {DISK_COLUMN: state}
        # load and disk are figures of the load, not of the query cell: they are ranked whatever the query cell ended as, unless the load itself failed
        e = size_entry(label, name, deployment, versions, label, cell, word, load, disk)
        rows.append(({**e, "not_ranked": failed_load}, None))
        if lane == "graph":
            views.append((e, cell, word))
    columns, view_note = SIZE_COLUMNS, ""
    if any((cell.get("resources") or {}).get(key) for _, cell, _ in views for key in VIEW_FIGURES):
        for e, cell, word in views:
            has_view = e["backend_key"].startswith("arcadedb") and not e["backend_key"].endswith("_nogav")
            for key, (column, divisor) in VIEW_FIGURES.items():
                value = (cell.get("resources") or {}).get(key)
                if value and not word:
                    e["metrics"][column] = median_stat({k: v / divisor if k != "n" else v for k, v in value.items()})
                else:
                    e["metrics"][column] = {"text": (word or "not recorded") if has_view else "no view"}
        columns = [*SIZE_COLUMNS, *VIEW_COLUMNS]
        view_note = (
            " The view columns are ArcadeDB's Graph Analytical View: it is built each time the store is opened, before any query is timed, and the build "
            "is not part of the load time."
        )
    how = (
        "load time (index build included) is the bulk-load cell of the timed pass"
        if load_cell
        else "load time (index build included) is the median of the loads made outside the timed pass"
        if any(isinstance(r.get("build_s"), dict) for r in loads.values())
        else "load time (index build included) is one load of the data step, outside the timed pass"
    )
    note = (
        f"{_title(slug)}: peak memory (owned) and CPU seconds (timed parts) are each database's {workload_label(lane, wanted)} cell; "
        f"{how}; disk is what that database's load left.{view_note}"
    )
    table_id, title = table or (f"{slug}-size", f"{_title(slug)}: size and cost")
    return page_build.keep_under(table_of(table_id, title, "medians", source, rows, columns, runs=False), note)


def failed_bulk_load(lane, name, registered, found):
    """The outcome of the timed bulk load of an engine, in the lanes that have one, when it gave no figure; else None."""
    if lane not in LOAD_CELL:
        return None
    of = [
        i
        for i, c in registered.items()
        if (c["backend"], c["workload"]) == (name, LOAD_CELL[lane][0]) and c["durability_class"] != "strict"
    ]
    outcome = found[of[0]].get("outcome", "answered") if of else "answered"
    return None if outcome in FIGURES else outcome


def load_memory_stats(figures, gone):
    """The columns of a "Memory of the load" row from {name of LOAD_MEMORY: stat, or None for a stage that ran unread}; with no figure at all every column
    says why (`gone`)."""
    if not any(figures.values()):
        return {column: {"text": gone} for column in LOAD_MEMORY.values()}
    return {
        column: figures.get(name) or {"text": "not recorded" if name in figures else "in no part of its own"}
        for name, column in LOAD_MEMORY.items()
    }


def load_memory_of(record):
    """{name of LOAD_MEMORY: stat or None} of one load record of a verdict (`table_core.load_records`)."""
    figures = record.get("load_memory") or {"load": record.get("load_mem_owned_mib"), **memory_peak.stage_peaks(record)}
    return {name: recorded(value) for name, value in figures.items()}


def load_memory_table(lane, slug, registered, found, verdict, versions, source, keep=in_main_table, table=None):
    """ "Memory of the load" of a lane: the highest memory of each database while it loads, for the whole load and for each stage of it."""
    rows = []
    for name, label, deployment in engines_of(lane):
        cid = next((i for i, c in registered.items() if c["backend"] == name and slug_of(lane, c) == slug), None)
        if cid is None or not keep(label):
            continue
        record = verdict.get("loads", {}).get(store_of(lane, registered[cid]))
        failed = None if record else load_over_cap(lane, registered[cid], verdict.get("loads_over_cap", []))
        gone = (
            failed.get("outcome", "over cap") if failed else "not recorded"
        )  # how the load ended, never how a query did
        stats = load_memory_stats(load_memory_of(record or {}), gone)
        e = entry(label, name, deployment, label, versions, deployment, stats, row_label=label)
        failed = failed_bulk_load(
            lane, name, registered, found
        )  # the figures of the prepared store stay, and are not ranked
        rows.append(({**e, "not_ranked": {LOAD_MEMORY["load"]: failed} if failed else {}}, None))
    table_id, title = table or (f"{slug}-load-memory", f"{_title(slug)}: memory of the load")
    repeated = any("load_memory" in r for r in verdict.get("loads", {}).values())
    what = "the median of the loads" if repeated else "one load"
    out = table_of(table_id, title, what, source, rows, list(LOAD_MEMORY.values()), runs=False)
    return page_build.keep_under(out, LOAD_MEMORY_NOTE)


def _title(slug):
    section, suite, _ = section_of(slug)
    title = next(ln["title"] for ln in LANES if ln["slug"] == section)
    return f"{title}, {suite}" if suite else title


def vector_tables(verdict, versions, source, *, scale="small", legacy=False):
    """((tables, blocks) of the vector lane, missing cell ids)."""
    from vector_lane import schedule
    from vector_lane.verdict import RECALL_FLOOR

    registered = registered_vector_cells(scale, legacy)
    found = {c: v for c, v in verdict.get("cells", {}).items() if not c.endswith(schedule.CONTROL_SUFFIX)}
    changes = {c: v for c, v in verdict.get("changes", {}).items() if not c.endswith(schedule.CONTROL_SUFFIX)}
    check_cells("vector", [*found, *changes], registered)
    if legacy:
        check_counted_runs("vector", found)
        changes = {}  # #1068: this secondary stream reused tuning queries. Retain the raw verdict only.
    missing = [f"vector: {cid}" for cid in registered if cid not in found]
    if missing:
        return ([], []), missing
    for cid, cell in found.items():
        check_outcome("vector", cid, cell.get("outcome"))
    datasets = list(dict.fromkeys(schedule.split_cell(c)[1] for c in registered))
    # the changing test runs on one data set: the others get no row, because a row of `not run` would say that a database missed it
    with_changes = {schedule.split_cell(c)[1] for c in changes}
    order = engines_of("vector")
    # what the engine said on the cells of the data sets that the changing test runs on: the changes rows are written by the same engine
    records = {
        name: engine_durability(
            [
                v
                for c, v in found.items()
                if schedule.split_cell(c)[0] == name and schedule.split_cell(c)[1] in with_changes
            ]
        )
        for name, _, _ in order
        if any(schedule.cell_id(name, d) in found for d in with_changes)
    }
    main_columns = [name for key in VECTOR_METRICS for name in column_names(key)]
    main_columns += [P95_COLUMN, P99_COLUMN, OPS_COLUMN, COLD_COLUMN, RECALL_MIN, RECALL_MEDIAN]
    change_columns = [
        column
        for s in CHANGE_SPEEDS
        for column in (s.replace("_", " "), f"min {s.replace('_', ' ')}", f"max {s.replace('_', ' ')}")
    ] + [RECALL_CHANGES]
    change_columns = [FLAG_COLUMN, *change_columns]
    details, arcade, size, rows_of = [], [], [], []
    arcade_size, arcade_changes = [], []
    loading, arcade_loading = [], []
    counts = () if legacy else client_runner.CLIENT_COUNTS
    for dataset, clients in [(d, n) for d in datasets for n in (None, *counts)]:
        variant = client_runner.with_clients(dataset, clients) if clients else dataset
        main, changed, engines, recalls = [], [], {}, {}
        for name, label, deployment in order:
            cid = schedule.cell_id(name, variant)
            if cid not in found:
                continue
            cell = found[cid]
            outcome = cell["outcome"]
            word = None if outcome in FIGURES else outcome
            speed_word = word
            if legacy and not word:
                # The run index also requires a timed load. A prebuilt store can have three
                # valid speeds and no index, so use the same recall test as metric_value.
                lowest = (cell.get("recall10") or {}).get("min")
                if "not reached" in cell.get("outcomes_of_runs_used", []) or (
                    lowest is not None and lowest < RECALL_FLOOR
                ):
                    speed_word = "not reached"
            engines[name] = (cell, speed_word)
            recalls[name] = (cell, word)

            def row(row_label, group):
                stats = {} if word else figure_stats("vector", cid, cell)
                if word == "not reached":
                    stats = {k: v for k, v in figure_stats("vector", cid, cell).items() if k.startswith("recall")}
                elif speed_word != word:
                    # Only the search metrics depend on recall. Preserve load time and its ranking.
                    for column in [c for metric in ("p50_ms", "qps") for c in column_names(metric)] + [COLD_COLUMN]:
                        if column != COLD_COLUMN or column in stats:
                            stats[column] = {"text": speed_word}
                e = entry(label, name, deployment, cid, versions, group, stats, row_label=row_label)
                if cell.get("tail"):  # a timed client cell: no database is best by its latency
                    e["not_ranked"] = {col: "latency" for col in column_names("p50_ms")}
                e["runs"] = runs_stat(cell)
                return e, word

            if (
                clients
            ):  # the size, the load and the changes are the one-client cell's, and so is the table of all versions
                if in_main_table(label):
                    main.append(row(label, deployment))
                continue
            if in_main_table(label) or is_arcadedb(label):
                load = (
                    median_stat(cell["load_s"]) if not word and "load_s" in cell else {"text": word or "not recorded"}
                )
                built = (cell.get("resources") or {}).get("disk_bytes")
                disk = (  # MiB, with the lowest and highest run: rule B1 needs the range
                    {k: v if k == "n" else v / 1048576 for k, v in median_stat(built).items()}
                    if built
                    else {"text": word or "not recorded"}
                )
                for kept, rows in ((in_main_table(label), size), (is_arcadedb(label), arcade_size)):
                    if kept:  # `table_of` writes into the metrics of a row, so each table gets its own
                        e = size_entry(
                            label,
                            name,
                            deployment,
                            versions,
                            f"{label}, {dataset}",
                            cell,
                            word,
                            dict(load),
                            dict(disk),
                            group=f"{deployment} {dataset}",
                        )
                        rows.append((e, word))  # load and search are one cell here, so its outcome counts for both
                for kept, rows in ((in_main_table(label), loading), (is_arcadedb(label), arcade_loading)):
                    if kept:
                        stats = load_memory_stats(
                            {} if word else dict(cell.get("load_memory") or {}), word or "not recorded"
                        )
                        row_label, group = f"{label}, {dataset}", f"{deployment} {dataset}"
                        rows.append(
                            (
                                entry(label, name, deployment, row_label, versions, group, stats, row_label=row_label),
                                word,
                            )
                        )
            if in_main_table(label):
                main.append(row(label, deployment))
            if is_arcadedb(label):
                arcade.append(row(f"{label}, {dataset}", f"{deployment} {dataset}"))
            if dataset in with_changes and in_main_table(label):
                changed.append(_change_row(cid, changes.get(cid), word, label, name, deployment, versions))
                changed[-1][0]["metrics"][FLAG_COLUMN] = flag_stat(records[name])
            if dataset in with_changes and is_arcadedb(label):
                four = (f"{label}, {dataset}", f"{deployment} {dataset}")
                arcade_changes.append(
                    _change_row(cid, changes.get(cid), word, label, name, deployment, versions, *four)
                )
                arcade_changes[-1][0]["metrics"][FLAG_COLUMN] = flag_stat(records[name])
        if clients:  # throughput with that many clients; the overview stays the one-client pass
            title = f"Vector: {dataset}, {clients} client{'' if clients == 1 else 's'}, timed window"
            details.append(table_of(f"vector-{dataset}-{clients}clients", title, dataset, source, main, main_columns))
            if any(cell.get("not_run_after") for cell, _ in engines.values()):
                page_build.keep_under(details[-1], NOT_RUN_NOTE)
            continue
        rows_of.append((dataset, ["p50_ms", "qps"], engines))
        rows_of.append((f"{dataset}, recall@10", ["recall10"], recalls))
        details.append(table_of(f"vector-{dataset}", f"Vector: {dataset}", dataset, source, main, main_columns))
        if dataset in with_changes:
            title = f"Vector: changing top 10, {dataset}"
            details.append(table_of(f"vector-changes-{dataset}", title, dataset, source, changed, change_columns))
    overview = overview_tables("vector", source, overview_rows(rows_of, order))
    note = "Vector: peak memory (owned), CPU seconds (timed parts), load time (index build included), and disk are each database's cell on that data set."

    def size_of(table_id, title, rows):
        table = table_of(table_id, title, "medians", source, rows, SIZE_COLUMNS, runs=False)
        return page_build.keep_under(table, note)  # both size tables need it beside their figures

    def load_memory(table_id, title, rows):
        table = table_of(table_id, title, "medians", source, rows, list(LOAD_MEMORY.values()), runs=False)
        return page_build.keep_under(table, LOAD_MEMORY_NOTE)

    sizes = [size_of("vector-size", "Vector: size and cost", size)]
    sizes.append(load_memory("vector-load-memory", "Vector: memory of the load", loading))
    arcades = [table_of("vector-arcadedb", "Vector: ArcadeDB, all versions", scale, source, arcade, main_columns)]
    arcades.append(size_of("vector-arcadedb-size", "Vector: ArcadeDB, all versions, size and cost", arcade_size))
    title = "Vector: ArcadeDB, all versions, memory of the load"
    arcades.append(load_memory("vector-arcadedb-load-memory", title, arcade_loading))
    if changes:
        title = "Vector: ArcadeDB, all versions, changing top 10"
        arcades.append(table_of("vector-arcadedb-changes", title, scale, source, arcade_changes, change_columns))
    durability = [durability_table("vector", scale, source, order, records, versions)] if records else []
    tables = [*overview, *sizes, *durability, *details, *arcades]
    for table in tables:
        for record in table["entries"]:
            record["scale_label"] = scale
    return (tables, lane_blocks(overview, [*sizes, *durability], details, arcades)), []


def _change_row(cid, change, cell_word, label, name, deployment, versions, row_label=None, group=None):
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
                    column = key.replace("_", " ")
                    kind, percentile, _ = key.split("_")
                    if percentile == "p99" and not change.get(f"{kind}_ops"):
                        raise PayloadError(
                            f"vector changes: {cid} has a {kind} p99 and no count of its operations; run the verdict again"
                        )
                    if percentile == "p99" and change[f"{kind}_ops"] < key_value_cells.P99_MIN_OPS:
                        for name_of in (column, f"min {column}", f"max {column}"):
                            stats[name_of] = {"text": TOO_FEW_FOR_P99}
                        continue
                    low, high = change["range"][key]
                    stats[column] = {"median": change[key], "min": low, "max": high, "n": change["n"]}
                    stats[f"min {column}"], stats[f"max {column}"] = {"median": low}, {"median": high}
        runs = runs_stat({"n": change["n"], "spread_over_limit": change.get("spread_over_limit")})
    e = entry(label, name, deployment, cid, versions, group or deployment, stats, row_label=row_label)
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


def repetition_note(results):
    """Only describe a shared rule when the saved queues agree."""
    general = "The run count follows the study schedule. The spread flag marks variation above its recorded threshold."
    rules = set()
    for filename in ("queue_mixed.json", "queue_mixed_clients.json"):
        path = results / "queue" / filename
        if not path.is_file():
            continue
        queue = json.loads(path.read_text())
        targets = queue.get("needed")
        if not isinstance(targets, dict) or set(targets.values()) != {3} or queue.get("spread_limit", 0.05) != 0.05:
            return general
        rules.add(queue.get("needed_spread"))
    if rules == {None}:
        return (
            "Each cell targets three valid runs. The spread flag marks a highest run figure more than 5% above the lowest. "
            "That variation does not add runs."
        )
    if rules == {5}:
        return "This study targeted five valid runs when the highest of the first three figures exceeded the lowest by more than 5%, and three otherwise."
    return general


def build_payload(results, run):
    """The payload of the run `run` (its run.json) from the work root `results`."""
    name = run["run"]
    host = run.get("host") or {}
    overrides = run.get("lane_overrides", {})
    wanted = [ln["slug"] for ln in LANES]
    lacking = [s for s in wanted if not overrides.get(s, {}).get("data")]
    if not host.get("name") or lacking:
        raise PayloadError(
            f"run.json of {name} needs host.name and lane_overrides.<lane>.data; lacking for: {', '.join(lacking) or 'host'}"
        )
    by_slug, missing, all_versions = {}, [], {}
    for kit, (folder, _, _) in KITS.items():
        lane = lane_of(kit)
        rel = f"{folder}/work/verdicts.json"
        absent = []
        verdict = read_json(results / rel, absent)
        tables, lost = kit_tables(kit, verdict, rel, one_client=name == "26.12.1")
        if lane == "text_search":
            notes = sample_check_notes(results, verdict, absent)
            for table in tables.get("text-search", ([], []))[0]:
                scored(table, registered_cells(lane, sealed=name == "26.12.1"), notes)
        missing += [f"no file {p}" for p in absent] + lost
        for slug, (of_slug, blocks) in tables.items():  # the suites of a section come after its own tables
            section = by_slug.setdefault(section_of(slug)[0], ([], []))
            section[0].extend(of_slug)
            section[1].extend(blocks)
        of_lane = all_versions.setdefault(lane, {})
        for engine, seen in verdict.get("engine_versions", {}).items():
            of_lane[engine] = sorted({*of_lane.get(engine, []), *seen})
    absent = []
    rel = "vector/run/verdict.json"
    verdict = read_json(results / rel, absent)
    all_versions["vector"] = vector_versions(results / "vector/run/rows.jsonl", absent)
    by_slug["vector"], lost = vector_tables(
        verdict, all_versions["vector"], rel, scale=run.get("vector_size", "small"), legacy=name == "26.12.1"
    )
    stored_as("vector", [t for t in by_slug["vector"][0] if t["id"] != "vector-durability"])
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
    method.append(STORED_AS)
    method[4] = (
        f"**Repeated runs.** {repetition_note(results)} "
        "The per-operation tables show the median, lowest, and highest values. In a table, an arrow ↑ "
        "after a column name means higher is better and ↓ means lower is better. Embedded and server databases are ranked apart, and the "
        "durability tables are never ranked; a table with several data sets or workloads ranks each apart. The best value of a column and every value that does not differ from it are marked together, in bold: two "
        "values differ only when their ranges from the lowest to the highest run do not overlap and one median is at least 1.3 times the other "
        "(where no range is recorded, the medians alone). Recall and relevance scores are never bold, a figure of a load or a query that failed is printed and never bold, and the only database "
        "of its group has none to be compared with, so it is not bold either. A column with a `not run` has no bold value."
    )
    if name == "26.12.1":
        method.append(
            "**One client per test.** Independent tests ran in parallel. Each database instance served one client."
            " The client and each database server had separate CPU and memory limits. Embedded databases shared the client limit."
            " The separate Caselaw update test reused tuning queries. Its raw rows are excluded from the held-out comparison."
        )
    method.append(LATENCY)
    tables = [t for slug in wanted for t in by_slug.get(slug, ([], []))[0]]
    return {
        "source": "the verdict files of the pass",
        "generator": "experiments/run_payload.py",
        "inputs": input_files(results),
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
        "who": WHO,
        "lane_tables": {slug: [t["id"] for t in by_slug.get(slug, ([], []))[0]] for slug in wanted},
        "lane_blocks": {slug: by_slug[slug][1] for slug in wanted if slug in by_slug},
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
