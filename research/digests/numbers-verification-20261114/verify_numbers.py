#!/usr/bin/env python3
"""Independent verifier: every number the benchmark page prints, recomputed from the freeze CSV.

Stdlib only (csv, json, hashlib, statistics-free: the median is written here). It imports NO harness
module: not export_web, not make_paper_tables, not bench_common. The payload (the page's JSON) is read
as data, the freeze CSV is read as data, and each payload cell that prints a median is found in the CSV
by the keys the payload itself records (table, backend_key, build, scale, workload, label) and
recomputed from the repetition rows with the code below.

Usage:
    uv run --no-project python -I verify_numbers.py --payload dbbench-benchmarks.json \
        --csv runs_paper.csv [--runs-log runs.jsonl] [--report out.json]

Exit 0: every payload cell is either VERIFIED or listed under a declared NOT-VERIFIED reason that is
not a failure, and there is no difference. Exit 1: any difference, or any payload cell that could not
be mapped to source rows. Exit 2: bad arguments or unreadable input.

THE RULES THIS FILE APPLIES, and where each comes from (the independence limit of the check):
  PAGE TEXT  (the table's own conditions and column headers in the payload)
    - a column header names its unit ("... ms", "... s", "... GiB", "... /s"); GiB columns are MiB / 1024.
    - "Durability is matched at the relaxed end": a table reads the relaxed rows of a cell; a cell
      with no relaxed rows (an engine with no setting) keeps its strict rows.
    - "Disk is the engine's writable layer plus its volumes after the cell, minus the same engine's
      empty footprint, in GiB": a served row is server_disk_mb - server_disk_baseline_mb, an embedded
      row is disk_data_mb (already net of its baseline).
    - "cost of waiting" is the strict median over the relaxed median.
  EXPORTER SOURCE (read, not imported; the page does not state these)
    - a cell is the rows of one (lane, backend, scale, build); native and JVM builds never mix.
    - the document lane pools its two workloads per cell, except the memory columns, which read the
      transactional rows only (a median over two runs of one memory reading describes neither).
    - a throughput column is the per-row (count fields / seconds) rate, then the median.
    - "view build s" ignores rows that record 0 (no view built).
    - the durability table pools a write's rows across the lane's sizes except for the cross-model
      transaction, which stays per size; an engine whose rows say durability_no_setting prints one
      number, in the waiting column.
    - medians are shown to 4 decimals, the ratio to 2 (compared with a half-unit tolerance here, the
      exact-round count is reported separately).
  PAGE CODE (site src/components/editorial-sections.tsx formatStat, ported in format_stat below).
"""
import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from decimal import ROUND_HALF_UP, Decimal

# ---------------------------------------------------------------- page table -> source rows
# From each table's own title and dataset text in the payload ("Graph OLTP: LDBC-SNB Interactive" is the
# graph lane's transactional workload, and so on).
TABLES = {
    "l2": ("l2", "oltp"),
    "l2olap": ("l2", "olap"),
    "e2": ("e2", "hybrid"),
    "e2atom": ("e2", "atomicity"),
    "docs_oltp": ("l1tpc", "oltp"),
    "docs_olap": ("l1tpc", "olap"),
}
POOLED_WORKLOAD_LANES = {"l1tpc"}
MEM_FIELDS = {"peak_owned_mib_sum", "mem_queries_owned_mib"}

# header -> source. ("f", field) | ("mib", field) | ("rate", [count fields], seconds field) | ("disk",)
# | ("pos", field)
OP = {  # the insert/update/delete columns read different fields on the two lanes
    "l2": {"insert p50 ms": "write_p50_ms", "update p50 ms": "update_p50_ms", "delete p50 ms": "delete_p50_ms"},
    "docs_oltp": {"insert p50 ms": "crud_insert_p50_ms", "update p50 ms": "crud_update_p50_ms",
                  "delete p50 ms": "crud_delete_p50_ms", "read p50 ms": "crud_read_p50_ms"},
}
COLS = {
    "point p50 ms": ("f", "point_p50_ms"), "point p99 ms": ("f", "point_p99_ms"),
    "1-hop p50 ms": ("f", "hop1_p50_ms"), "2-hop p50 ms": ("f", "hop2_p50_ms"),
    "3-hop filtered p50 ms": ("f", "hop3f_p50_ms"),
    "cold first query ms": ("f", "cold_first_query_ms"),
    "ingest vertices+edges/s": ("rate", ["n_persons_ingested", "n_edges_ingested"], "build_s"),
    "ingest+index vertices+edges/s": ("rate", ["n_products", "n_edges"], "build_s"),
    "ingest documents/s": ("rate", ["n_lineitem", "n_part"], "build_s"),
    "ingest total s": ("f", "build_s"), "ingest+index total s": ("f", "build_s"),
    "ingest s": ("f", "ingest_s"), "index s": ("f", "index_s"),
    "peak memory GiB": ("mib", "peak_owned_mib_sum"),
    "owned memory after queries GiB": ("mib", "mem_queries_owned_mib"),
    "disk GiB": ("disk",),
    "average friend age p50 ms": ("f", "friend_age_by_city_p50_ms"),
    "average friend age p99 ms": ("f", "friend_age_by_city_p99_ms"),
    "friends in same city p50 ms": ("f", "same_city_edges_p50_ms"),
    "most friends p50 ms": ("f", "top_degree_p50_ms"),
    "degree distribution p50 ms": ("f", "degree_dist_p50_ms"),
    "triangle count p50 ms": ("f", "triangles_p50_ms"),
    "view build s": ("pos", "gav_build_s"),
    "transaction p50 ms": ("f", "hybrid_p50_ms"), "transaction p99 ms": ("f", "hybrid_p99_ms"),
    "retrieval p50 ms": ("f", "retrieval_p50_ms"),
    "graph-filtered search p50 ms": ("f", "filtered_p50_ms"),
    "retrieval recall@10": ("f", "recall_retrieval"), "filtered recall@10": ("f", "recall_filtered"),
    "new-order p50 ms": ("f", "neworder_p50_ms"), "new-order p99 ms": ("f", "neworder_p99_ms"),
    "payment p50 ms": ("f", "payment_p50_ms"), "OLTP ops/s": ("f", "oltp_ops_per_s"),
    "Q1 p50 ms": ("f", "q1_ms"), "Q1 p99 ms": ("f", "q1_p99_ms"), "Q6 p50 ms": ("f", "q6_ms"),
    "top parts p50 ms": ("f", "top_parts_ms"), "ship mode p50 ms": ("f", "ship_mode_ms"),
    "by month p50 ms": ("f", "by_month_ms"),
    "trials": ("f", "trials"), "torn results": ("f", "torn_count"),
}
for _q in range(1, 10):
    COLS[f"LSQB Q{_q} p50 ms"] = ("f", f"lsqb_q{_q}_p50_ms")

# durability table: op key -> (lane, workload, field, per_scale)
DUR_OPS = {
    "doc_neworder": ("l1tpc", "oltp", "neworder_p50_ms", False),
    "doc_payment": ("l1tpc", "oltp", "payment_p50_ms", False),
    "doc_insert": ("l1tpc", "oltp", "crud_insert_p50_ms", False),
    "doc_update": ("l1tpc", "oltp", "crud_update_p50_ms", False),
    "doc_delete": ("l1tpc", "oltp", "crud_delete_p50_ms", False),
    "doc_read": ("l1tpc", "oltp", "crud_read_p50_ms", False),
    "graph_insert": ("l2", "oltp", "write_p50_ms", False),
    "graph_update": ("l2", "oltp", "update_p50_ms", False),
    "graph_delete": ("l2", "oltp", "delete_p50_ms", False),
    "crossmodel_txn": ("e2", "hybrid", "hybrid_p50_ms", True),
}

# censored-query sentences: table -> (lane, workload, {query key: column words})
BUDGET_TABLES = {
    "docs_olap": ("l1tpc", "olap", {"q1": "Q1", "q6": "Q6", "top_parts": "top parts",
                                    "ship_mode": "ship mode", "by_month": "by month"}),
    "l2olap": ("l2", "olap", dict({"friend_age_by_city": "average friend age", "same_city_edges": "friends in same city",
                                   "top_degree": "most friends", "degree_dist": "degree distribution",
                                   "triangles": "triangle count"},
                                  **{f"lsqb_q{i}": f"LSQB Q{i}" for i in range(1, 10)})),
    "l2": ("l2", "oltp", {"point": "point", "hop1": "1-hop", "hop2": "2-hop", "hop3f": "3-hop filtered"}),
}
# the multimodel table names one engine family for two arm labels (exporter MULTIMODEL_ALIASES)
MM_ALIAS = {"PostgreSQL + pgvector + AGE": "PostgreSQL + AGE"}
NUMBER_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]


# ---------------------------------------------------------------- small helpers (own code)
def num(v):
    try:
        if v is None or str(v).strip() == "":
            return None
        return float(v)
    except ValueError:
        return None


def median(xs):
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return None
    if n % 2:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2.0


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def js_round(v):
    """Math.round: half toward +infinity."""
    return int(Decimal(repr(v)).quantize(Decimal(1), rounding=ROUND_HALF_UP)) if v >= 0 else -js_round(-v)


def js_to_fixed(v, d):
    """Number.prototype.toFixed: exact decimal value of the double, ties to the larger n."""
    q = Decimal(1).scaleb(-d)
    return str(Decimal(v).quantize(q, rounding=ROUND_HALF_UP))


def js_to_precision2(v):
    """toPrecision(2) for 0 < v < 0.1."""
    d = Decimal(v)
    exp = d.adjusted()
    q = Decimal(1).scaleb(exp - 1)
    return str(d.quantize(q, rounding=ROUND_HALF_UP))


def group_int(n):
    return f"{n:,}"


def format_stat(v, column):
    """Port of the page's formatStat (median cells only), so a displayed string can be compared."""
    if column in ("cost of waiting", "gain", "vs Java"):
        return js_to_fixed(v, 1 if v >= 10 else 2) + "x"
    if v == 0 and column.endswith(" ms"):
        return "<0.01"
    if column.endswith("/s"):
        if v >= 1e6:
            return js_to_fixed(v / 1e6, 2) + "M"
        if v >= 1e4:
            return group_int(js_round(v / 1000)) + "k"
        return group_int(js_round(v))
    if float(v).is_integer() and v < 1e4:
        return group_int(int(v))
    if v >= 1e6:
        return js_to_fixed(v / 1e6, 2) + "M"
    if v >= 1e4:
        return group_int(js_round(v / 1000)) + "k"
    if v >= 1000:
        return group_int(js_round(v))
    if v >= 10:
        return js_to_fixed(v, 1)
    if 0 < v < 0.1:
        return js_to_precision2(v)
    return js_to_fixed(v, 2)


def strip_build(label):
    return re.sub(r", (native|JVM) build\)", ")", label)


def timeout_label(seconds):
    if seconds % 3600 == 0:
        return f">{seconds // 3600}h"
    return f">{seconds // 60}m"          # whole minutes, rounded down: "over 122 minutes"


# ---------------------------------------------------------------- row selection
class Rows:
    def __init__(self, csv_path):
        with open(csv_path, newline="") as fh:
            self.rows = list(csv.DictReader(fh))
        self.by_cell = defaultdict(list)       # (lane, backend, scale, workload) -> rows
        for r in self.rows:
            self.by_cell[(r["lane"], r["backend"], r["scale"], r["workload"])].append(r)

    def cell(self, lane, backend, scale, workload, build):
        """Rows of one cell at one workload, one build, the durability class the page reads."""
        rs = [r for r in self.by_cell.get((lane, backend, scale, workload), [])
              if (r.get("engine_backend") or "") == (build or "")]
        relaxed = [r for r in rs if r.get("durability_class") == "relaxed"]
        return relaxed if relaxed else rs


def served_disk_gib(r):
    if r.get("server_image"):
        sv, sb = num(r.get("server_disk_mb")), num(r.get("server_disk_baseline_mb")) or 0.0
        if sv is None:
            return None
        return (sv - sb) / 1024.0
    v = num(r.get("disk_data_mb"))
    return None if v is None else v / 1024.0


def row_values(spec, rows):
    """The per-row numbers a column aggregates, by the rule for its header."""
    kind = spec[0]
    out = []
    for r in rows:
        if kind == "f":
            v = num(r.get(spec[1]))
        elif kind == "mib":
            v = num(r.get(spec[1]))
            if v is None and spec[1] == "peak_owned_mib_sum":
                v = None                    # no fallback here: a row without it is a row to look at
            if v is not None:
                v = v / 1024.0
        elif kind == "rate":
            n = sum((num(r.get(f)) or 0) for f in spec[1])
            t = num(r.get(spec[2]))
            v = (n / t) if (n and t) else None
        elif kind == "disk":
            v = served_disk_gib(r)
        elif kind == "pos":
            v = num(r.get(spec[1]))
            if v is not None and not v > 0:
                v = None
        else:
            raise ValueError(spec)
        if v is not None:
            out.append(v)
    return out


def stats(vals):
    return {"median": median(vals), "min": min(vals), "max": max(vals), "n": len(vals)}


# ---------------------------------------------------------------- the check
class Result:
    def __init__(self):
        self.verified = 0
        self.exact4 = 0
        self.tolerance = 0
        self.diffs = []
        self.unmapped = []       # (where, why)
        self.not_verified = []   # (where, why): declared, not a failure
        self.display_checked = 0
        self.cells = []          # compact audit trail
        self.kind = Counter()    # what each verified item was

    def diff(self, where, field, page, recomputed, diagnosis):
        self.diffs.append({"cell": where, "field": field, "page": page, "recomputed": recomputed,
                           "diagnosis": diagnosis})


def close(page, mine, digits=4):
    return abs(page - mine) <= 0.5 * 10 ** (-digits) * (1 + 1e-9) + 1e-12


def compare_stat(res, where, header, page, vals, digits=4):
    """page: payload {median,min,max,n}; vals: recomputed per-row numbers."""
    if not vals:
        res.diff(where, "rows", page, "no source value in any rep", "cell has a number, source rows have none")
        return
    mine = stats(vals)
    ok = True
    for k in ("median", "min", "max"):
        p, m = page.get(k), mine[k]
        if p is None or not close(p, m, digits):
            res.diff(where, k, p, round(m, 6), "differs beyond rounding")
            ok = False
        elif p == round(m, digits):
            res.exact4 += 1
        else:
            res.tolerance += 1
    if page.get("n") != mine["n"]:
        res.diff(where, "n", page.get("n"), mine["n"], "rep count differs")
        ok = False
    if ok:
        res.verified += 1
        res.kind["numeric median cells (median, min, max, n)"] += 1
        a, b = format_stat(page["median"], header), format_stat(round(mine["median"], digits), header)
        res.display_checked += 1
        if a != b:
            res.diff(where, "displayed", a, b, "page would print a different string")
        res.cells.append([where, header, page["median"], page["n"]])


def heaps_of(rows):
    hs = set()
    for r in rows:
        h = (r.get("heap") or r.get("server_heap") or "").strip()
        if not h and str(r.get("server_jvm_defaults")).lower() in ("true", "1"):
            b = num(r.get("server_jvm_max_heap_bytes"))
            if b is not None:
                h = (f"{b / 2**30:.1f}").rstrip("0").rstrip(".") + "g"
        if h and h[-1].lower() == "m" and h[:-1].isdigit():
            h = (f"{float(h[:-1]) / 1024:.2f}").rstrip("0").rstrip(".") + "g"
        if h and h[-1].lower() == "g" and h[:-1].replace(".", "").isdigit():
            hs.add(h)
    return hs


def is_gav_label(label):
    """True for the label of the view-built arm of l2 olap: "ArcadeDB (embedded, GAV)", "ArcadeDB (embedded, GAV, native build)" (export_web puts GAV before the build).
    The check used to be label.endswith("GAV)"), which read every split-build GAV entry as the no-view arm and recomputed its cells from the other arm's rows."""
    return bool(re.search(r"(?:\(|, )GAV(?:,|\))", str(label)))


def verify_table(res, t, R, runlog):
    tid = t["id"]
    lane, wl = TABLES[tid]
    pooled = lane in POOLED_WORKLOAD_LANES
    for e in t["entries"]:
        where = f"{tid}/{e['backend']}/{e['scale']}"
        key = e.get("backend_key")
        build = e.get("build")
        # which rows: the entry's workload, pooled with the other workload on the document lane
        wls = sorted({w for (l, b, s, w) in R.by_cell if l == lane and b == key and s == e["scale"]}) if pooled else [wl]
        sets = {w: R.cell(lane, key, e["scale"], w, build) for w in wls}
        if tid == "l2olap" and e.get("is_arcadedb"):
            want = "True" if is_gav_label(e["backend"]) else "False"        # the label also carries the build: "ArcadeDB (embedded, GAV, native build)"
            sets = {w: [r for r in rs if r.get("gav") == want] for w, rs in sets.items()}
        allrows = [r for w in wls for r in sets[w]]
        oltp_rows = sets.get("oltp") or allrows
        metrics = e.get("metrics", {})
        own = sets.get(wl, [])
        for header, cell in metrics.items():
            if "text" in cell:
                verify_text_cell(res, where, tid, lane, wl, e, header, cell, own, runlog, oltp_rows)
                continue
            if not allrows:
                res.unmapped.append((f"{where} / {header}", "payload prints a number, no source rows in the CSV"))
                continue
            spec = COLS.get(header)
            if header in OP.get(tid, {}):
                spec = ("f", OP[tid][header])
            if spec is None:
                res.unmapped.append((f"{where} / {header}", "no source mapping for this header in the verifier"))
                continue
            src = oltp_rows if (pooled and spec[0] in ("mib",) and spec[1] in MEM_FIELDS) else allrows
            compare_stat(res, f"{where} / {header}", header, cell, row_values(spec, src))
        # reverse direction: a column whose source rows hold a value must be printed
        for header in t["columns"]:
            spec = COLS.get(header)
            if header in OP.get(tid, {}):
                spec = ("f", OP[tid][header])
            if spec is None or header in metrics or not allrows:
                continue
            src = oltp_rows if (pooled and spec[0] in ("mib",) and spec[1] in MEM_FIELDS) else allrows
            got = row_values(spec, src)
            if got:
                res.diff(f"{where} / {header}", "cell", "(absent)", round(median(got), 4), "rows hold the value, page omits the cell")
        # a heap that exactly one value describes must be printed beside the peak
        if "peak memory GiB" in metrics and "text" not in metrics.get("peak memory GiB", {}):
            hs = heaps_of(oltp_rows)
            if len(hs) == 1 and "JVM heap" not in metrics:
                res.diff(where, "JVM heap", "(absent)", sorted(hs)[0], "rows name one heap, page omits it")
            if len(hs) != 1 and "JVM heap" in metrics:
                res.diff(where, "JVM heap", metrics["JVM heap"].get("text"), sorted(hs), "page prints a heap the rows do not name once")


def verify_text_cell(res, where, tid, lane, wl, e, header, cell, rows, runlog, oltp_rows=None):
    text = cell["text"]
    w = f"{where} / {header}"
    if header == "JVM heap":
        hs = heaps_of(oltp_rows if oltp_rows is not None else rows)
        if hs == {text}:
            res.verified += 1
            res.kind["text cells: heap, OOM and cap labels"] += 1
            res.cells.append([w, header, text, None])
        else:
            res.diff(w, "text", text, sorted(hs), "heap string differs from the rows")
        return
    # outcome cells: OOM or a time cap. The evidence is a run-log row with an error, never a CSV row
    # (the freeze keeps rc == 0 rows only).
    if rows:
        res.not_verified.append((w, f"payload prints '{text}' while the CSV holds {len(rows)} clean rows: a withheld-by-rule cell"))
        return
    if runlog is None:
        res.not_verified.append((w, f"declared outcome '{text}': no run log given"))
        return
    cands = [r for r in runlog if r.get("lane") == lane and r.get("backend") == e.get("backend_key")
             and str(r.get("scale")) == e["scale"] and r.get("workload") == wl
             and ((r.get("engine_backend") or "") == (e.get("build") or ""))]
    errs = [r for r in cands if str(r.get("error") or "").strip()]
    clean = [r for r in cands if not str(r.get("error") or "").strip()]
    if clean:
        res.diff(w, "text", text, f"{len(clean)} clean log rows", "page says no row, the run log has clean rows")
        return
    if not errs:
        res.not_verified.append((w, f"declared outcome '{text}': no run-log row for the cell (commit scoping or build tag)"))
        return
    if text == "OOM":
        if any(str(r.get("oom_killed")).lower() in ("true", "1") or "memory" in str(r.get("error")).lower()
               or "oom" in str(r.get("error")).lower() for r in errs):
            res.verified += 1
            res.kind["text cells: heap, OOM and cap labels"] += 1
            res.cells.append([w, header, text, None])
        else:
            res.not_verified.append((w, "OOM cell: the log row does not say out-of-memory in oom_killed or error"))
        return
    secs = set()
    for r in errs:
        m = re.match(r"timeout_after_(\d+)s?$", str(r.get("error")).strip())
        if m:
            secs.add(int(m.group(1)))
    labels = {timeout_label(s) for s in secs}
    if text in labels:
        res.verified += 1
        res.kind["text cells: heap, OOM and cap labels"] += 1
        res.cells.append([w, header, text, None])
    else:
        res.diff(w, "text", text, sorted(labels) or [str(r.get("error"))[:40] for r in errs[:2]],
                 "cap label differs from the timeout recorded in the log")


# ---------------------------------------------------------------- durability table
def verify_durability(res, t, R, label_maps, e2_scale_labels):
    for e in t["entries"]:
        where = f"durability/{e['backend']}/{e['scale']}"
        op = e["scale"]
        per_scale_corpus = None
        if op.startswith("crossmodel_txn_"):
            op_key = "crossmodel_txn"
            per_scale_corpus = e["scale_label"].rsplit(", ", 1)[1].rstrip(")")
        else:
            op_key = op
        if op_key not in DUR_OPS:
            res.unmapped.append((where, "operation key unknown to the verifier"))
            continue
        lane, wl, field, per_scale = DUR_OPS[op_key]
        backend = label_maps.get(lane, {}).get(e["backend"])
        if backend is None:
            res.unmapped.append((where, "backend label not found in the lane's tables (cannot map to a CSV backend)"))
            continue
        rows = [r for r in R.rows if r["lane"] == lane and r["workload"] == wl and r["backend"] == backend
                and (r.get("engine_backend") or "") == (e.get("build") or "")]
        if per_scale:
            sc = e2_scale_labels.get(per_scale_corpus)
            rows = [r for r in rows if r["scale"] == sc]
        if not rows:
            res.unmapped.append((where, "no source rows"))
            continue
        relaxed = [r for r in rows if r.get("durability_class") == "relaxed"]
        strict = [r for r in rows if r.get("durability_class") == "strict"]
        nosetting = any(str(r.get("durability_no_setting")).lower() in ("true", "1") for r in rows)
        spec = ("f", field)
        m = e["metrics"]
        exp = {}
        if nosetting:
            exp["waits for the disk ms"] = row_values(spec, rows)
        else:
            exp["no wait ms"] = row_values(spec, relaxed)
            exp["waits for the disk ms"] = row_values(spec, strict)
        for header, cell in m.items():
            if header == "cost of waiting":
                a, b = row_values(spec, relaxed), row_values(spec, strict)
                if not a or not b or not median(a):
                    res.diff(f"{where} / {header}", "rows", cell, "no relaxed or strict value", "ratio without both medians")
                    continue
                ratio = median(b) / median(a)
                if close(cell["median"], ratio, 2) and cell["n"] == min(len(a), len(b)):
                    res.verified += 1
                    res.kind["ratio cells (strict/relaxed)"] += 1
                    res.display_checked += 1
                    if format_stat(cell["median"], header) != format_stat(round(ratio, 2), header):
                        res.diff(f"{where} / {header}", "displayed", format_stat(cell["median"], header),
                                 format_stat(round(ratio, 2), header), "page would print a different string")
                else:
                    res.diff(f"{where} / {header}", "median/n", [cell["median"], cell["n"]],
                             [round(ratio, 4), min(len(a), len(b))], "ratio of medians differs")
                continue
            vals = exp.get(header)
            if vals is None:
                res.unmapped.append((f"{where} / {header}", "header has no durability mapping"))
                continue
            compare_stat(res, f"{where} / {header}", header, cell, vals)
        for header in exp:
            if exp[header] and header not in m:
                res.diff(where, header, "(absent)", round(median(exp[header]), 4), "rows have the value, page omits it")


# ---------------------------------------------------------------- censored-query declarations
def verify_censored_sentences(res, payload, R):
    """Every query whose rep row says `<q>_censored` True must be declared under its table, with the
    span of starts or iterations it reached. The declaration is read from the page's own sentence
    ("<engine> at <size>: <query> (<a> to <b> starts ...)") and compared with the CSV twice: over the
    reps whose medians the page prints (the relaxed class) and over every rep of the lane."""
    tabs = {t["id"]: t for t in payload["tables"]}
    for tid, (lane, wl, labels) in BUDGET_TABLES.items():
        t = tabs.get(tid)
        if not t:
            continue
        conds = " ".join(t.get("conditions", []))
        scale_labels, entry_label = {}, {}
        for e in t["entries"]:
            scale_labels[e["scale"]] = e["scale_label"]
            # the two arms of l2 olap share (backend_key, build): the label is read per arm, not overwritten by the entry listed last
            entry_label[e["backend_key"], e.get("build"), is_gav_label(e["backend"])] = strip_build(e["backend"])
        hits = {"printed": defaultdict(list), "all": defaultdict(list)}
        for r in R.rows:
            if r["lane"] != lane or r["workload"] != wl or r["scale"] not in scale_labels:
                continue
            row_gav = tid == "l2olap" and r["backend"].startswith("arcadedb") and r.get("gav") not in ("False", "")
            lab = entry_label.get((r["backend"], r.get("engine_backend") or None, row_gav))
            if lab is None:
                continue
            in_printed = not (r.get("durability_class") == "strict" and any(
                x.get("durability_class") == "relaxed" for x in R.by_cell[(lane, r["backend"], r["scale"], wl)]
                if (x.get("engine_backend") or "") == (r.get("engine_backend") or "")))
            for q, words in labels.items():
                if str(r.get(f"{q}_censored") or "").strip().lower() == "true":
                    it = num(r.get(f"{q}_iters"))
                    k = (lab, r["scale"], words)
                    hits["all"][k].append(int(it) if it is not None else 0)
                    if in_printed:
                        hits["printed"][k].append(int(it) if it is not None else 0)

        def span(its):
            its = sorted(its)
            return (its[0], its[-1])

        def declared(lab, sc, words):
            head = f"{lab} at {scale_labels[sc]}:"
            seg = conds.find(head)
            if seg < 0:
                return None
            end = conds.find(". ", seg)
            seg_text = conds[seg:end if end > 0 else seg + 800]
            m = re.search(rf"{re.escape(words)} \((\d+)(?: to (\d+))?", seg_text)
            if not m:
                return None
            return (int(m.group(1)), int(m.group(2) or m.group(1)))

        n_ok = 0
        for k in sorted(set(hits["all"]) | set(hits["printed"])):
            lab, sc, words = k
            where = f"{tid}/censored/{lab}/{sc}/{words}"
            page = declared(*k)
            pr = span(hits["printed"][k]) if hits["printed"].get(k) else None
            al = span(hits["all"][k]) if hits["all"].get(k) else None
            if page is None and pr is None:
                # only a rep of the class the table does not print hit its budget (a strict rep in a cell that has relaxed reps):
                # no declaration is the right page (exporter fix fix/exporter-printed-class, 2026-11-14). The old exporter declared it
                # and takes the "declared span reads reps the printed median does not" branch below, so that finding is not hidden.
                continue
            if page is None:
                res.diff(where, "declared span", "(no sentence)", {"printed": pr, "all": al}, "censored flag in the CSV, no declaration under the table")
            elif page == pr:
                n_ok += 1
            else:
                res.diff(where, "declared span", list(page), {"printed reps": pr, "all reps": al},
                         "declared span reads reps the printed median does not (strict class)" if page == al
                         else "declared span matches neither the printed nor the lane-wide reps")
        res.verified += n_ok
        res.kind["declared censored spans"] += n_ok
        words_total = {p: len(hits[p]) for p in hits}
        m = re.search(r"\b(\w+) query cells? on this table stopped", conds)
        if words_total["all"] or m:
            lead = m.group(1) if m else None
            lead_n = (NUMBER_WORDS.index(lead.lower()) if lead and lead.lower() in NUMBER_WORDS
                      else int(lead.replace(",", "")) if lead and lead.replace(",", "").isdigit() else None)
            if lead_n == words_total["printed"]:
                res.verified += 1
                res.kind["declared censored spans"] += 1
            else:
                res.diff(f"{tid}/censored/lead-count", "N query cells", lead_n, words_total,
                         "the sentence counts censored query cells over " + ("all reps" if lead_n == words_total["all"] else "neither row set"))


# ---------------------------------------------------------------- multimodel coverage
def verify_multimodel(res, payload):
    tabs = {t["title"]: t for t in payload["tables"]}
    mm = next((t for t in payload["tables"] if t["id"] == "multimodel"), None)
    if not mm:
        return
    for e in mm["entries"]:
        fam = e["backend"]
        for col, cell in e["metrics"].items():
            t = tabs.get(col)
            where = f"multimodel/{fam}/{col}"
            if t is None:
                res.unmapped.append((where, "column names no table title"))
                continue
            ents = [x for x in t["entries"] if MM_ALIAS.get(re.sub(r"\s*\(.*$", "", x["backend"]),
                                                              re.sub(r"\s*\(.*$", "", x["backend"])) == fam]
            numeric = [x for x in ents if not x.get("outcome") and any("median" in v for v in x["metrics"].values())]
            text = cell["text"]
            if text == "measured":
                ok = bool(numeric)
            elif text == "no arm":
                ok = not ents
            else:
                ok = bool(ents) or bool(t.get("declared_absences"))
            if ok:
                res.verified += 1
                res.kind["multimodel coverage words"] += 1
            else:
                res.diff(where, "text", text, f"{len(ents)} entries, {len(numeric)} numeric", "coverage word contradicts the tables")


# ---------------------------------------------------------------- coverage CSV -> payload
def coverage(res, payload, R):
    seen = set()
    for t in payload["tables"]:
        if t["id"] in TABLES:
            lane, wl = TABLES[t["id"]]
            for e in t["entries"]:
                seen.add((lane, e["backend_key"], e["scale"], e.get("build") or ""))
    miss = Counter()
    for (lane, backend, scale, wl), rs in R.by_cell.items():
        for b in sorted({r.get("engine_backend") or "" for r in rs}):
            if (lane, backend, scale, b) not in seen:
                miss[(lane, backend, scale, b)] += sum(1 for r in rs if (r.get("engine_backend") or "") == b)
    for k, n in sorted(miss.items()):
        res.not_verified.append((f"CSV cell {k}", f"{n} CSV rows with no payload entry (not printed, or withheld by a rule)"))


# ---------------------------------------------------------------- the dense vector table: cells come from overlay files, not freeze rows
# Rules read from export_web._dense_overlay_entries (the source, not an import): per overlay file mp_<arm>[_native]_b<k>.json = one build; passes[0] carries
# the build (build_s, ingest_s, index_s) and the COLD query pass (p50, p99); passes[1:] are the warm passes (p50, p99, recall_at_10). A cell is the median,
# min, max and n over the files (cold, build) or over the files' warm passes (warm, recall). Peak memory and disk are read from the campaign rows of the same
# arm, scale and build (runs.jsonl: newest row per workload and rep, no error, an unsettled disk reading skipped), in GiB; the overlay's own peak is the fallback.
L3D_VERIFIED = ("cold p50 ms", "cold p99 ms", "warm p50 ms", "warm p99 ms", "recall@10", "ingest+index total s", "ingest s", "index s",
                "ingest+index vectors/s", "peak memory GiB", "disk GiB")
L3D_NOT_VERIFIED = "l3d metric with no independent recomputation yet (sweep, mutation phase or text cell of the overlay arms)"
L3D_N_DOCS = {"deep10m": 9_990_000, "small": 1_000_000}


def l3d_overlay_files(dirs):
    """[(scale, backend, quantization, build, passes)] read from the overlay directories (dense_mp5_<pin>, dense_mp5_small_<pin>)."""
    import glob
    import os
    out = []
    for d in dirs:
        scale = "small" if "small" in os.path.basename(os.path.normpath(d)) else "deep10m"
        for fp in sorted(glob.glob(os.path.join(d, "mp_*_b*.json"))):
            try:
                passes = json.load(open(fp))
            except (OSError, ValueError):
                continue
            if not isinstance(passes, list) or len(passes) < 2 or not isinstance(passes[0], dict):
                continue
            p0 = passes[0]
            out.append((scale, p0.get("backend"), str(p0.get("quantization") or "").lower(), p0.get("engine_backend") or "", passes))
    return out


def l3d_campaign_values(runlog, backend, scale, build, field, divisor, disk):
    newest = {}
    for r in runlog or []:
        if r.get("backend") != backend or r.get("scale") != scale or r.get("error") or r.get("lane") not in ("l3d", "l3s") or r.get("rc", 0) not in (0, None):
            continue
        if build and (r.get("engine_backend") or "") != build:
            continue
        if disk and str(r.get("server_disk_settled")) == "False":
            continue
        k = (r.get("workload"), r.get("rep"))
        if k not in newest or str(r.get("ts_utc")) > str(newest[k].get("ts_utc")):
            newest[k] = r
    return [num(r.get(field)) / divisor for r in newest.values() if num(r.get(field)) is not None]


def verify_l3d(res, t, dirs, runlog):
    files = l3d_overlay_files(dirs)
    for e in t["entries"]:
        where = f"l3d/{e['backend']}/{e['scale']}"
        key, build, scale = e.get("backend_key"), e.get("build") or "", e["scale"]
        mine = [f for f in files if f[0] == scale and f[1] == key and f[3] == build
                and (not e.get("is_arcadedb") or (f[2] or "fp32") == str(e.get("precision") or "fp32").lower())]
        for header, cell in e.get("metrics", {}).items():
            if header not in L3D_VERIFIED or "median" not in cell or not mine and header not in ("peak memory GiB", "disk GiB"):
                res.not_verified.append((f"{where} / {header}", L3D_NOT_VERIFIED if mine or header not in L3D_VERIFIED else "no overlay files for this entry (a lane-row cell of a failed or served arm)"))
                continue
            p0s = [f[4][0] for f in mine]; warm = [p for f in mine for p in f[4][1:]]
            if header == "cold p50 ms": vals = [num(p.get("p50")) for p in p0s]
            elif header == "cold p99 ms": vals = [num(p.get("p99")) for p in p0s]
            elif header == "warm p50 ms": vals = [num(p.get("p50")) for p in warm]
            elif header == "warm p99 ms": vals = [num(p.get("p99")) for p in warm]
            elif header == "recall@10": vals = [num(p.get("recall_at_10")) for p in warm]
            elif header == "ingest+index total s": vals = [num(p.get("build_s")) for p in p0s]
            elif header == "ingest s": vals = [num(p.get("ingest_s")) for p in p0s]
            elif header == "index s": vals = [num(p.get("index_s")) for p in p0s]
            elif header == "ingest+index vectors/s":
                vals = [L3D_N_DOCS[scale] / b for b in (num(p.get("build_s")) for p in p0s) if b]
            elif header == "peak memory GiB":
                vals = l3d_campaign_values(runlog, key, scale, build, "peak_owned_mib_sum", 1024.0, False) or \
                    [v / 1024.0 for v in (num(p.get("peak_owned_mib_sum", p.get("peak_anon_mib_sum"))) for p in p0s) if v is not None]
            else:
                vals = l3d_campaign_values(runlog, key, scale, build, "disk_data_mb", 1024.0, True)
            vals = [v for v in vals if v is not None]
            compare_stat(res, f"{where} / {header}", header, cell, vals, digits=1 if header.endswith("vectors/s") else 4)
            if "median" in cell and vals:
                res.kind["l3d cells recomputed from the overlay files and the campaign rows"] += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--payload", required=True)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--runs-log", help="runs.jsonl of the harness (for outcome cells: OOM and time caps)")
    ap.add_argument("--report", help="write the full result as JSON")
    ap.add_argument("--overlay-dir", action="append", default=[], help="a dense overlay directory of the landing (dense_mp5_<pin>, dense_mp5_small_<pin>); needed for the l3d table")
    a = ap.parse_args()
    try:
        payload = json.load(open(a.payload))
        R = Rows(a.csv)
        runlog = None
        if a.runs_log:
            runlog = [json.loads(line) for line in open(a.runs_log) if line.strip()]
    except (OSError, ValueError) as exc:
        print(f"cannot read an input: {exc}", file=sys.stderr)
        return 2
    res = Result()
    label_maps = defaultdict(dict)      # lane -> display label -> csv backend key
    e2_scale_labels = {}
    for t in payload["tables"]:
        if t["id"] in TABLES:
            lane = TABLES[t["id"]][0]
            for e in t["entries"]:
                label_maps[lane][e["backend"]] = e["backend_key"]
                if lane == "e2":
                    e2_scale_labels[e["scale_label"]] = e["scale"]
    ncells_payload = 0
    for t in payload["tables"]:
        for e in t["entries"]:
            ncells_payload += sum(1 for v in e["metrics"].values() if "median" in v)
        if t["id"] in TABLES:
            verify_table(res, t, R, runlog)
        elif t["id"] == "durability":
            verify_durability(res, t, R, label_maps, e2_scale_labels)
        elif t["id"] == "l3d" and a.overlay_dir:
            verify_l3d(res, t, a.overlay_dir, runlog)
        elif t["id"] == "l3d":
            res.unmapped.append(("table l3d", "the dense table is read from overlay files: pass --overlay-dir (the landing's overlay directories)"))
        elif t["id"] != "multimodel":
            res.unmapped.append((f"table {t['id']}", "table is not in the verifier's table map"))
    verify_censored_sentences(res, payload, R)
    verify_multimodel(res, payload)
    coverage(res, payload, R)
    n_median_cells = ncells_payload
    print(f"payload: {a.payload}  sha256 {sha256_file(a.payload)}")
    print(f"csv:     {a.csv}  sha256 {sha256_file(a.csv)}  rows {len(R.rows)}")
    print(f"payload cells that print a median: {n_median_cells}")
    print(f"verified independently (median, min, max, n recomputed from the rep rows; text cells and declared labels checked): {res.verified}")
    for k, n in sorted(res.kind.items()):
        print(f"    {n:5d}  {k}")
    print(f"  numeric values equal to round(x, 4)/round(x, 2): {res.exact4}; within the rounding half-unit but not identical: {res.tolerance}")
    print(f"  displayed strings re-derived with the page's formatStat port: {res.display_checked}")
    print(f"differences: {len(res.diffs)}")
    for d in res.diffs[:60]:
        print(f"  DIFF {d['cell']} [{d['field']}] page={d['page']} recomputed={d['recomputed']} :: {d['diagnosis']}")
    print(f"could not map (failures): {len(res.unmapped)}")
    for w, why in res.unmapped[:60]:
        print(f"  UNMAPPED {w} :: {why}")
    reasons = Counter(why.split(":")[0][:90] for _, why in res.not_verified)
    print(f"declared, not independently verified (not failures): {len(res.not_verified)}")
    for why, n in reasons.most_common():
        print(f"  {n:4d} x {why}")
    if a.report:
        with open(a.report, "w") as fh:
            json.dump({"payload_sha256": sha256_file(a.payload), "csv_sha256": sha256_file(a.csv),
                       "median_cells": n_median_cells, "verified": res.verified, "exact_round": res.exact4,
                       "tolerance": res.tolerance, "display_checked": res.display_checked, "diffs": res.diffs,
                       "unmapped": res.unmapped, "not_verified": res.not_verified}, fh, indent=1, sort_keys=True)
    return 1 if (res.diffs or res.unmapped) else 0


if __name__ == "__main__":
    sys.exit(main())
