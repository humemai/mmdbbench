"""Gap triage 2026-10-10: ArcadeDB against the best comparator, per comparable cell.

READ-ONLY. Reads benchmarks/experiments/results/runs.jsonl (and, as a labelled
overlay, the scratch copy of the tier-1 26.10.1 rows) and writes cells.tsv and
cells.json next to this script. Run:

    cd /tmp && uv run --no-project python <this file>

Method, reusing the repo's own logic and not inventing a metric:

* Row selection is make_paper_tables.load_canonical() itself (October instrument,
  rc==0, serial cpuset 0-11, reps 1..5, latest row per lane/scale/workload/backend/
  rep/durability class, corpus and recall guards). It is called once per ArcadeDB
  pin because the pre-release guard admits one commit at a time. Its side effects
  (the withheld-recall sidecar, the lane-registration import of runner) are
  switched off here so nothing outside this directory is written.
* The metric list per lane is export_web.OCT_TABLE_METRICS (the October page
  columns). export_web cannot be imported without numpy and the harness, so the
  column list is copied below with its line reference; the rate callables are
  re-implemented as in export_web._rate. The first column of each lane/workload
  is the table's headline (the code comment says "the headline query is the FIRST
  one in each list").
* Durability class is part of the cell. A write column (export_web.DURABILITY_WRITES)
  is compared relaxed-with-relaxed and strict-with-strict; every other column is
  compared in the relaxed class only (the strict arm re-runs the same reads).
* OFF_PAGE_ARMS (postgres_tuned, the nocompact ablation) are dropped.
* ArcadeDB arms (embedded, server, and each precision arm) are separate rows, as
  on the page, each compared with every comparator. Median over reps on both sides.
* Orientation: ratio > 1 means ArcadeDB is worse. Latency and time columns: arcadedb
  / best comparator. Rate columns: best comparator / arcadedb.
"""
import collections
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", "benchmarks", "experiments"))
OLD_PIN = "417314c18"   # October campaign pin (26.10.1.dev0 / 26.10.1-SNAPSHOT)
NEW_PIN = "d36b4ca3a"   # official 26.10.1 re-pin
# Tier-1 26.10.1 rows that mini produced but runs.jsonl does not hold yet.
# Used only as a labelled overlay, never mixed into the canonical numbers.
OVERLAY = os.path.expanduser("~/build-scratch/rows-26101-20261007/runs_page_d36b4ca3a.jsonl")

os.environ["BENCH_INSTRUMENT"] = "2026-10"
import tempfile  # noqa: E402
os.environ["BENCH_PAPER_DIR"] = tempfile.mkdtemp(prefix="gap-triage-paper-")   # make_paper_tables creates it on import
sys.path.insert(0, EXP)
import make_paper_tables as mpt  # noqa: E402

mpt._write_withheld_recall = lambda: None
mpt._assert_lanes_registered = lambda: None
os.rmdir(os.environ["BENCH_PAPER_DIR"])


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def rate(counts, secs):
    def fn(r):
        n = sum((num(r.get(f)) or 0) for f in counts)
        t = num(r.get(secs))
        return (n / t) if (n and t) else None
    return fn


# kind: lat (lower is better), rate (higher is better), res (resource, informational)
# (field, label, kind, is_headline_for_its_workload). export_web.py OCT_TABLE_METRICS, lines 1540-1700.
DOC_RATE = rate(("n_lineitem", "n_part"), "build_s")
GRAPH_RATE = rate(("n_persons_ingested", "n_edges_ingested"), "build_s")
E2_RATE = rate(("n_products", "n_edges"), "build_s")
METRICS = {
    ("l1tpc", "oltp"): [
        ("neworder_p50_ms", "new-order p50 ms", "lat", True), ("neworder_p99_ms", "new-order p99 ms", "lat", False),
        ("payment_p50_ms", "payment p50 ms", "lat", False),
        ("crud_insert_p50_ms", "insert p50 ms", "lat", False), ("crud_read_p50_ms", "read p50 ms", "lat", False),
        ("crud_update_p50_ms", "update p50 ms", "lat", False), ("crud_delete_p50_ms", "delete p50 ms", "lat", False),
        ("oltp_ops_per_s", "OLTP ops/s", "rate", False),
        ("cold_first_query_ms", "cold first query ms", "lat", False),
        (DOC_RATE, "ingest documents/s", "rate", False), ("build_s", "ingest total s", "lat", False),
        ("ingest_s", "ingest s", "lat", False), ("index_s", "index s", "lat", False),
        ("peak_anon_mib_sum", "peak memory MiB", "res", False)],
    ("l1tpc", "olap"): [
        ("q1_ms", "Q1 p50 ms", "lat", True), ("q1_p99_ms", "Q1 p99 ms", "lat", False),
        ("q6_ms", "Q6 p50 ms", "lat", False), ("top_parts_ms", "top parts p50 ms", "lat", False),
        ("ship_mode_ms", "ship mode p50 ms", "lat", False), ("by_month_ms", "by month p50 ms", "lat", False),
        ("cold_first_query_ms", "cold first query ms", "lat", False),
        (DOC_RATE, "ingest documents/s", "rate", False), ("build_s", "ingest total s", "lat", False),
        ("ingest_s", "ingest s", "lat", False), ("index_s", "index s", "lat", False),
        ("peak_anon_mib_sum", "peak memory MiB", "res", False)],
    ("l2", "oltp"): [
        ("point_p50_ms", "point p50 ms", "lat", True), ("point_p99_ms", "point p99 ms", "lat", False),
        ("hop1_p50_ms", "1-hop p50 ms", "lat", False), ("hop2_p50_ms", "2-hop p50 ms", "lat", False),
        ("hop3f_p50_ms", "3-hop filtered p50 ms", "lat", False),
        ("write_p50_ms", "insert p50 ms", "lat", False), ("update_p50_ms", "update p50 ms", "lat", False),
        ("delete_p50_ms", "delete p50 ms", "lat", False),
        ("cold_first_query_ms", "cold first query ms", "lat", False),
        (GRAPH_RATE, "ingest vertices+edges/s", "rate", False), ("build_s", "ingest total s", "lat", False),
        ("peak_anon_mib_sum", "peak memory MiB", "res", False)],
    ("l2", "olap"): [
        ("friend_age_by_city_p50_ms", "average friend age p50 ms", "lat", True),
        ("same_city_edges_p50_ms", "friends in same city p50 ms", "lat", False),
        ("top_degree_p50_ms", "most friends p50 ms", "lat", False),
        ("degree_dist_p50_ms", "degree distribution p50 ms", "lat", False),
        ("triangles_p50_ms", "triangle count p50 ms", "lat", False)]
        + [("lsqb_q%d_p50_ms" % i, "LSQB Q%d p50 ms" % i, "lat", False) for i in range(1, 10)],
    ("e2", "hybrid"): [
        ("hybrid_p50_ms", "transaction p50 ms", "lat", True), ("hybrid_p99_ms", "transaction p99 ms", "lat", False),
        ("retrieval_p50_ms", "retrieval p50 ms", "lat", False), ("filtered_p50_ms", "graph-filtered search p50 ms", "lat", False),
        (E2_RATE, "ingest+index vertices+edges/s", "rate", False), ("build_s", "ingest+index total s", "lat", False),
        ("ingest_s", "ingest s", "lat", False), ("index_s", "index s", "lat", False),
        ("peak_anon_mib_sum", "peak memory MiB", "res", False)],
    ("l3d", "search"): [
        ("query_p50_ms", "cold p50 ms", "lat", True), ("query_p99_ms", "cold p99 ms", "lat", False),
        ("mutate_insert_query_p50_ms", "after insert p50 ms", "lat", False),
        ("mutate_delete_query_p50_ms", "after delete p50 ms", "lat", False),
        ("mutate_insert_per_op_ms", "insert into index ms/vector", "lat", False),
        ("mutate_delete_per_op_ms", "delete from index ms/vector", "lat", False),
        ("ingest_s", "ingest s", "lat", False), ("index_s", "index s", "lat", False),
        ("build_docs_per_s", "ingest+index vectors/s", "rate", False), ("build_s", "ingest+index total s", "lat", False),
        ("peak_anon_mib_sum", "peak memory MiB", "res", False)],
    ("l3s", "search"): [
        ("query_p50_ms", "p50 ms", "lat", True), ("query_p99_ms", "p99 ms", "lat", False),
        ("build_docs_per_s", "ingest+index vectors/s", "rate", False), ("build_s", "ingest+index total s", "lat", False),
        ("peak_anon_mib_sum", "peak memory MiB", "res", False)],
    ("l4", "ingest"): [
        (("q_last_unbounded_ms", "q_last_ms"), "newest reading p50 ms", "lat", True),
        ("q_last_p99_ms", "newest reading p99 ms", "lat", False),
        ("q_global_ms", "12h aggregate p50 ms", "lat", False), ("q_groupby_ms", "per-host hourly p50 ms", "lat", False),
        ("q_high_ms", "high-usage p50 ms", "lat", False), ("q_orderlimit_ms", "grouped, ordered, limited p50 ms", "lat", False),
        ("cold_first_query_ms", "cold first query ms", "lat", False),
        ("ingest_pts_per_s", "ingest points/s", "rate", False), ("ingest_s", "ingest total s", "lat", False),
        ("load_s", "ingest s", "lat", False), ("index_s", "index s", "lat", False),
        ("peak_anon_mib_sum", "peak memory MiB", "res", False)],
}
# export_web.LIFECYCLE_PAGE_SCENARIOS / LIFECYCLE_SCENARIO_LABELS: one session timer per scenario, per situation
for _sit in ("empty", "doc", "doc_idx10", "graph", "graph_gav", "vector", "sparse", "ts"):
    METRICS[("lifecycle", _sit)] = [
        ("clean_session_ms", "open and close ms", "lat", True), ("read_session_ms", "one query ms", "lat", False),
        ("write_own_session_ms", "one write ms", "lat", False),
        ("write_own_read_session_ms", "write, then query ms", "lat", False)]
# export_web.DURABILITY_WRITES: the columns that commit a write, compared per class.
WRITE_FIELDS = {"neworder_p50_ms", "payment_p50_ms", "crud_insert_p50_ms", "crud_update_p50_ms",
                "crud_delete_p50_ms", "crud_read_p50_ms", "write_p50_ms", "update_p50_ms", "delete_p50_ms",
                "hybrid_p50_ms"}
# export_web.OFF_PAGE_ARMS
OFF_PAGE = {"postgres_tuned", "arcadedb_sparse_embedded_nocompact"}
# export_web.DENSE_PRECISION / SPARSE_PRECISION, only to label recall-sensitive cells
PRECISION = {"arcadedb_dense_embedded": "fp32", "arcadedb_dense_server": "fp32",
             "arcadedb_dense_embedded_int8": "int8", "arcadedb_dense_server_int8": "int8",
             "lancedb_dense": "int8", "qdrant_dense_int8": "int8", "milvus_dense_int8": "int8",
             "sqlite_vec_dense_int8": "int8", "arcadedb_sparse_embedded": "int8",
             "arcadedb_sparse_server": "int8", "arcadedb_sparse_embedded_fp32": "fp32",
             "arcadedb_sparse_server_fp32": "fp32"}


def field_value(r, f):
    if callable(f):
        return f(r)
    if isinstance(f, tuple):
        for g in f:
            v = num(r.get(g))
            if v is not None:
                return v
        return None
    return num(r.get(f))


def fid(f):
    if callable(f):
        return "rate"
    return "|".join(f) if isinstance(f, tuple) else f


def is_arc(r):
    return r["backend"].startswith("arcadedb")


def load():
    """Canonical rows per ArcadeDB pin. load_canonical keeps the LATEST row per key, so the other pin's
    ArcadeDB rows are removed from the log it reads first (BENCH_RUNS_JSONL); otherwise the re-pin rows
    would supersede reps 1-3 of the dev-pin rows and then be dropped, leaving n=2."""
    src = os.path.join(EXP, "results", "runs.jsonl")
    by_pin = {}
    tmp = tempfile.mkdtemp(prefix="gap-triage-log-")
    for pin in (OLD_PIN, NEW_PIN):
        p = os.path.join(tmp, "runs_%s.jsonl" % pin)
        with open(src) as fi, open(p, "w") as fo:
            for l in fi:
                r = json.loads(l)
                if is_arc(r) and str(r.get("engine_commit") or "")[:9] not in ("", pin) and str(r.get("instrument") or "") == "2026-10":
                    continue
                fo.write(l)
        os.environ["BENCH_RUNS_JSONL"] = p
        mpt._PINNED_COMMIT = pin
        by_pin[pin] = mpt.load_canonical()
    comps = [r for r in by_pin[NEW_PIN] if not is_arc(r) and r["backend"] not in OFF_PAGE]
    arc = {pin: [r for r in by_pin[pin] if is_arc(r) and r["backend"] not in OFF_PAGE
                 and str(r.get("engine_commit") or "")[:9] == pin and r["lane"] in {k[0] for k in METRICS}]
           for pin in (OLD_PIN, NEW_PIN)}
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)   # the filtered log copies are only needed while load_canonical reads them
    overlay = []
    if os.path.exists(OVERLAY):
        best = {}
        for l in open(OVERLAY):
            r = json.loads(l)
            if not is_arc(r) or r["backend"] in OFF_PAGE or r.get("rc") != 0:
                continue
            if str(r.get("instrument") or "") != "2026-10" or str(r.get("cpuset")) not in ("0-11", "None"):
                continue
            if str(r.get("engine_commit") or "")[:9] != NEW_PIN or not isinstance(r.get("rep"), int) or not 1 <= r["rep"] <= 5:
                continue
            if r["scale"] not in mpt.PAPER_SCALES.get(r["lane"], []) and r["scale"] != mpt.OCTOBER_LARGE_SCALES.get(r["lane"]):
                continue
            k = (r["lane"], r["scale"], r.get("n_docs"), r.get("workload"), r["backend"], r.get("gav") is not False,
                 r["rep"], r.get("durability_class") or "relaxed")
            if k not in best or r["ts_utc"] > best[k]["ts_utc"]:
                best[k] = r
        overlay = list(best.values())
    return arc, comps, overlay


def med_cells(rows, lane, workload, scale, cls, metric, direction=None):
    """{backend: (median, min, max, n, rows)} for one (lane, scale, workload, class, metric).
    direction: for the graph lane, only rows asking the same KNOWS question (the `knows_direction` stamp,
    empty for the directed text of the October campaign, "undirected" from the re-pin) are compared."""
    f = metric[0]
    d = collections.defaultdict(list)
    rr = collections.defaultdict(list)
    for r in rows:
        if (r["lane"], r["scale"], r["workload"]) != (lane, scale, workload):
            continue
        if (r.get("durability_class") or "relaxed") != cls:
            continue
        if direction is not None and (r.get("knows_direction") or "") != direction:
            continue
        v = field_value(r, f)
        if v is None:
            continue
        # a build-family timer of 0 means "this engine builds nothing here", not "instant"
        if isinstance(f, str) and f in ("index_s", "ingest_s", "load_s", "build_s") and v <= 0:
            continue
        # an index timer under 50 ms is an engine that builds no index here (DuckDB 0.01 s), not a fast index
        if f == "index_s" and v < 0.05:
            continue
        d[r["backend"]].append(v)
        rr[r["backend"]].append(r)
    return {b: (statistics.median(v), min(v), max(v), len(v), rr[b]) for b, v in d.items()}


def one(vals):
    return sorted({str(x) for x in vals if x not in (None, "")})


RECALL_FIELDS = {"query_p50_ms", "query_p99_ms", "mutate_insert_query_p50_ms", "mutate_delete_query_p50_ms"}
WATCH = ("tpch_q1", "oltp_warmup", "read_warmup", "knows_direction", "lsqb_text", "sparse_result", "dense_id_index",
         "columnar_insert", "sparse_warmup_queries", "cpu_dma_latency_us", "arcadedb_add_hierarchy", "es_prune")


# ---------------------------------------------------------------------------------------------------------------
# Classification. The evidence text names issues, PRs and decisions; every number in the generated table is
# computed from the rows above. (a) tracked upstream, (b) probably fixed on main after the pin, (c) explained by
# configuration, category or a declared decision, (d) unexplained.
PR = "merged after the d36b4ca3a pin"
Q_OLAP = {"Q1 p50 ms", "Q1 p99 ms", "Q6 p50 ms", "top parts p50 ms", "ship mode p50 ms", "by month p50 ms"}
WRITES = {"new-order p50 ms", "new-order p99 ms", "payment p50 ms", "insert p50 ms", "read p50 ms", "update p50 ms",
          "delete p50 ms", "OLTP ops/s"}


def classify(lane, scale, wl, cls, label, g):
    """Return (code, evidence) for one group of arm rows. g = list of dicts with arm, src, ratio, ratio_peer, vs_median."""
    srcs = {x["src"] for x in g}
    if lane == "l1tpc" and wl == "olap":
        if label in Q_OLAP and scale == "tpch1":
            return "b", ("GROUP BY / aggregate rewrite #9527 with #9526 and #9530 (closes #9496), %s; verified in "
                         "repros/verify-9527-20261009. DuckDB is a columnar category engine and ArcadeDB's rank against the "
                         "median comparator is in the table. The comparators ran the pre-re-pin partial Q1 text (no tpch_q1 "
                         "stamp on their rows)." % PR)
        if label in Q_OLAP and scale == "tpch10":
            return "b", ("Latest = dev-pin rows only. At 26.10.1 both arms FAIL this workload (rc=1, 'Query heap budget "
                         "exceeded', see failures.tsv): #9402 closed, fixed by #9415 (merged 2026-10-07, after the pin); "
                         "declared not comparable at 26.10.1 (DECISIONS #175, #272). #9527 removes the SF10 top-parts refusal "
                         "(repros/verify-9527-20261009).")
        if label.startswith("cold"):
            return "c", ("Cold column = first query after open, declared (DECISIONS #89). JVM class loading and JIT against "
                         "native engines; no JIT-free comparison exists. Not investigated beyond that (candidate 4).")
        if label.startswith("index"):
            return "a", ("CREATE INDEX on a populated type is record-at-a-time: #9291 (closed by #9299, merged 2026-10-06, 26.11.1, "
                         "which adds an opt-in sorted build; the default build is unchanged, so the lane's default CREATE INDEX "
                         "keeps this cost). Where the best comparator is SurrealDB the ratio is meaningless (it defines its "
                         "index before the first row, index_before_load); the vs-median and rank columns are the fair reading.")
        if label.startswith("ingest"):
            return "b+c", ("Document load: #8660 fixed by #8677 (merged 2026-09-29, in 26.10.1, not in the dev pin), so the "
                           "old-pin and 26.10.1 columns differ for the same arm. The rest is bulk-load category (DuckDB "
                           "appender, PostgreSQL COPY); remaining client-side bridge cost is in repros/perf-docs-ingest-20261004. "
                           "Index build: unchanged pin to main, lead too thin (same summary); #9291 closed.")
    if lane == "l1tpc" and wl == "oltp":
        if cls == "strict":
            return "c", ("Strict class = txWalFlush=1, matched by effect to SQLite synchronous=FULL (DECISIONS #147); the "
                         "commit is disk-wait bound (repros/perf-commit-20261008). PostgreSQL and SQLite sit near the best; "
                         "the other fsync-per-commit engines in the comparator list sit near ArcadeDB. Weak candidate 3.")
        if label.startswith("cold"):
            return "c", "Cold column, declared (DECISIONS #89); JVM first-operation cost (candidate 4)."
        if label.startswith("index"):
            return "a", "#9291 / #9299 (opt-in sorted CREATE INDEX build, 26.11.1); see the document analytics row."
        if label.startswith("ingest"):
            return "b+c", ("Same as the document analytics load: #8660 fixed by #8677 (in 26.10.1), bulk-load category "
                           "(DuckDB appender, PostgreSQL COPY).")
        if label in WRITES or label == "new-order p99 ms":
            return "c", ("Relaxed class: embedded arm vs SQLite, an in-process C library (an in-process comparison is a declared "
                         "category, see the DECISIONS entry on the SciPy in-process measurement); served arm vs PostgreSQL: the "
                         "served call path is mostly our Python client (repros/perf-served-point-20261008, #9165 answered). "
                         "The relaxed commit gap against the October median is gone at 26.10.1 (repros/perf-commit-20261008); "
                         "#9483 is closed by #9515 (%s)." % PR)
    if lane == "l2" and wl == "oltp":
        if "hop" in label:
            return "c", ("The re-pin asks the KNOWS questions in both directions (knows_direction=undirected on the rows "
                         "and on the comparators compared here), which enumerates far more paths than the October directed "
                         "text; repros/perf-3hop-undirected-20261008: not an engine defect, same plan, lower cost per path. "
                         "ArcadeDB ranks better than the median comparator.")
        if label.startswith("cold"):
            return "c", ("Cold column, declared (DECISIONS #89); JVM first-query cost, similar at both pins (old and latest columns of cells.tsv). Neo4j "
                         "(also JVM) is the only comparator in the same range (candidate 4).")
        if label.startswith("ingest"):
            return "c", "Bulk load from files (LadybugDB COPY) is a category lead; ArcadeDB is second of the table."
        if "p99" in label:
            return "c", ("Sub-millisecond tail of the served arm: includes idle-state wake-up (WORKLIST METHODOLOGY "
                         "2026-10-08, DECISIONS #177), and the lean client path (repros/perf-served-point-20261008).")
        return "b+c", ("Served write/update/delete: HTTP call per operation (client path, #9165) plus the commit walk #9483, "
                       "closed by #9515 (%s). The embedded arm is within 2.5x of the best." % PR)
    if lane == "e2":
        return "c", ("Cross-model: ArcadeDB leads the relaxed headline transaction (rank column of the e2 transaction row in cells.tsv); the >2x cells are secondary columns "
                     "(retrieval/graph-filtered search, build) against a PostgreSQL+AGE or ArangoDB arm with a different "
                     "index. Not a finding.")
    if lane == "l3d":
        if label.startswith("cold"):
            return "c", ("Cold pass = first timed pass after 20 untimed warm-ups on a freshly built 10M graph. The warm "
                         "multipass rows of the same arms (warm_dense.tsv, dev pin) are within 2x of the best comparator of the same topology; the declared "
                         "cold/warm split is on the page.")
        if label.startswith("delete from index"):
            return "c", ("Harness: Article.vid has no index, so each 200-id DELETE is a full scan; repros/perf-dense-delete-20261008 "
                         "(a UNIQUE_HASH index on vid removes the scans); DECISIONS #178, BENCH_DENSE_ID_INDEX default off, comparators re-run at "
                         "26.11.1. Not an engine bug.")
        if "insert" in label or "after" in label:
            return "c", ("Mutation columns: comparators such as LanceDB/Chroma append without updating an ANN graph; "
                         "ArcadeDB is better than the median comparator on the per-vector cost.")
        return "c", ("Ingest/index: the best comparators here either build no ANN index (sqlite-vec, brute force) or only "
                     "write files (LanceDB ingest), so the ratio is a category difference; the ANN-building comparators "
                     "are the peers (rank and median columns). Graph build cost is #5577 (closed). Served arm sends the vectors "
                     "as SQL text over HTTP.")
    if lane == "l3s":
        if label in ("p50 ms", "p99 ms"):
            return "a+b+c", ("#9482 (queries just under the partitioning threshold run serially, sets the p99), fixed by "
                             "#9500 (%s). The tiny/small p99 is mostly JIT warm-up (DECISIONS #177: untimed warm-up at the "
                             "26.11.1 re-measure). The pgvector/Qdrant rows answer at lower recall; the recall-matched "
                             "ratio is in the table." % PR)
        return "c", "Ingest+index: about the median comparator (vs median column); the best is Qdrant/Milvus."
    if lane == "l4":
        if "per-host hourly" in label:
            return "a+b", "#9489 (GROUP BY tag + timeBucket skips the push-down) fixed by #9503 (%s); repros/perf-ts-ts1000-20261008." % PR
        if label == "high-usage p50 ms":
            return "c+d?", ("Embedded: bindings to_list conversion (fixed by PR #286, repros/perf-ts-ts1000-20261008) but the "
                            "scan itself is row-at-a-time (that hunt's summary, section 5, 'not drafted'). "
                            "Columnar engines (DuckDB, QuestDB) are the best; the rank and median columns show how far ArcadeDB is "
                            "from the middle. Candidate 1.")
        if label.startswith("newest reading"):
            return "c", ("Point lookup of the newest row: in-process SQLite B-tree is the best; ArcadeDB ranks mid-table "
                         "(rank column). #8179/#5414/#8574 closed.")
        if label.startswith("12h aggregate") or label.startswith("grouped"):
            return "b", ("Document-type arms: GROUP BY over the window, improved between the dev pin and 26.10.1 (old vs "
                         "latest ratio) and again by #9527 (%s). The ts_doc embedded ts1000 arm has no 26.10.1 row (OOM, see "
                         "failures.tsv)." % PR)
        if label.startswith("cold"):
            return "c", ("Cold column, declared (DECISIONS #89). ts_native_server ts1000 shows 2 of 3 reps at 1.68 s against "
                         "70 ms on the third and about 70 ms at the dev pin; n=3, cannot tell (candidate 2).")
        if label.startswith("ingest"):
            return "c", ("Document-type arms load through db.insert_many (our bindings, DocumentBatcher glue) against DuckDB's "
                         "appender; the ts1000 embedded document arm is the OOM in failures.tsv (ours, WORKLIST 2026-10-08).")
    if lane == "lifecycle":
        return "c", ("Fixed open/close floor of the JVM engine at an empty or tiny database; at larger sizes ArcadeDB is "
                     "faster (ratio column below 1 in cells.tsv). Single comparator (SurrealDB embedded).")
    return "d", "no rule matched"


def short_arm(b):
    return b.replace("arcadedb_", "").replace("graph_", "").replace("dense_", "").replace("sparse_", "")


def report(out, fails):
    groups = collections.OrderedDict()
    for r in out:
        m = r[r["latest"]]
        groups.setdefault((r["lane"], r["scale"], r["workload"], r["cls"], r["metric"], r["headline"]), []).append(
            dict(arm=short_arm(r["arm"]), src=r["latest"], n=m["n"], ratio=m["ratio"], ratio_peer=m["ratio_peer"],
                 ratio_rm=m.get("ratio_rm"), vs_median=m["vs_median"], rank=m["rank"], of=m["n_cmp"] + 1,
                 best=m["best"]["backend"], best_n=m["best"]["n"],
                 old=r["old"]["ratio"] if "old" in r else None,
                 proto=m["proto"], lo=m["lo"], hi=m["hi"]))
    rows = []
    for (lane, scale, wl, cls, label, head), g in groups.items():
        if max(x["ratio"] for x in g) <= 2:
            continue
        code, ev = classify(lane, scale, wl, cls, label, g)
        rows.append((lane, scale, wl, cls, label, head, g, code, ev))
    rng = lambda xs: ("%.2f" % xs[0] if len(xs) == 1 or abs(xs[0] - xs[-1]) < 0.005 else "%.2f-%.2f" % (min(xs), max(xs)))

    def cellfmt(x):
        v = x["ratio"]
        return "%s %s%.2f" % (x["arm"], "" if v > 2 else "(<2) ", v)
    with open(os.path.join(HERE, "gaps_table.md"), "w") as fh:
        fh.write("| cell (lane scale workload class column) | ArcadeDB arm: ratio vs best (src, n reps) | best comparator (n) | vs peer topology | recall-matched | vs median, rank | same-campaign (dev pin) ratio | class |\n")
        fh.write("|---|---|---|---|---|---|---|---|\n")
        for lane, scale, wl, cls, label, head, g, code, ev in rows:
            arms = "; ".join("%s %.2f (%s, n%d)" % (x["arm"], x["ratio"], x["src"][:3], x["n"]) for x in g)
            peer = "; ".join("%.2f" % x["ratio_peer"] for x in g if x["ratio_peer"] is not None) or "-"
            rm = "; ".join("%.2f" % x["ratio_rm"] for x in g if x["ratio_rm"] is not None) or "-"
            med = "%s, rank %s" % (rng(sorted(x["vs_median"] for x in g)), "/".join(sorted({"%d of %d" % (x["rank"], x["of"]) for x in g})))
            old = "; ".join("%.2f" % x["old"] for x in g if x["old"] is not None) or "-"
            best = "/".join(sorted({"%s (n%d)" % (x["best"].replace("_graph", "").replace("_dense", "").replace("_sparse", ""), x["best_n"]) for x in g}))
            fh.write("| %s %s %s %s %s%s | %s | %s | %s | %s | %s | %s | %s |\n" % (
                lane, scale, wl[:4], cls[:3], label, " (H)" if head else "", arms, best, peer, rm, med, old, code))
    with open(os.path.join(HERE, "gaps_evidence.tsv"), "w") as fh:
        fh.write("lane\tscale\tworkload\tclass\tcolumn\theadline\tmax_ratio_vs_best\tcode\tevidence\n")
        for lane, scale, wl, cls, label, head, g, code, ev in rows:
            fh.write("\t".join([lane, scale, wl, cls, label, str(int(head)), "%.2f" % max(x["ratio"] for x in g), code, ev]) + "\n")
    fam = collections.OrderedDict()
    for lane, scale, wl, cls, label, head, g, code, ev in rows:
        fam.setdefault((code, ev), []).append((lane, scale, wl, cls, label, head, g))
    with open(os.path.join(HERE, "family_table.md"), "w") as fh:
        fh.write("| class | lanes and scales | columns | groups | arms >2x | ratio vs best (min-max of the worst arm per group) | headline cells | evidence |\n|---|---|---|---|---|---|---|---|\n")
        for (code, ev), items in sorted(fam.items(), key=lambda kv: (kv[0][0], -len(kv[1]))):
            worst = [max(x["ratio"] for x in it[6]) for it in items]
            narms = sum(1 for it in items for x in it[6] if x["ratio"] > 2)
            ls = sorted({"%s %s" % (it[0], it[1]) for it in items})
            cols = sorted({it[4] for it in items})
            heads = [it for it in items if it[5]]
            fh.write("| %s | %s | %s | %d | %d | %.2f-%.2f | %s | %s |\n" % (
                code, ", ".join(ls), "; ".join(cols[:6]) + (" ..." if len(cols) > 6 else ""), len(items), narms, min(worst), max(worst),
                "; ".join("%s %s %s (%.2f)" % (h[0], h[1], h[4], max(x["ratio"] for x in h[6])) for h in heads) or "-", ev))
    cnt = collections.Counter(r[7] for r in rows)
    print("groups >2x:", len(rows), dict(cnt))
    # cells that were >2x at the dev pin and are not at the latest source
    closed = []
    for (lane, scale, wl, cls, label, head), g in groups.items():
        if max(x["ratio"] for x in g) <= 2 and any((x["old"] or 0) > 2 for x in g):
            closed.append((lane, scale, wl, cls, label, ["%s old %.2f latest %.2f" % (x["arm"], x["old"] or 0, x["ratio"]) for x in g]))
    with open(os.path.join(HERE, "closed_since_dev_pin.tsv"), "w") as fh:
        for c in closed:
            fh.write("\t".join(list(c[:5]) + ["; ".join(c[5])]) + "\n")
    print("closed at latest pin:", len(closed))
    # failures
    with open(os.path.join(HERE, "failures.tsv"), "w") as fh:
        fh.write("source\tlane\tscale\tworkload\tbackend\tcommit\trc\toom\tclass\tcount\ttail_of_error\n")
        for k, v in sorted(fails.items()):
            fh.write("\t".join(str(x) for x in list(k[:9]) + [v, k[9]]) + "\n")


def cell_table(arc, comps, overlay, lane, scale, wl, label, cls="relaxed"):
    """Markdown rows for one cell: every ArcadeDB arm (latest source) and every comparator, median [min-max], n."""
    metric = [m for m in METRICS[(lane, wl)] if m[1] == label][0]
    lines = []
    for name, rows in (("ArcadeDB 26.10.1 tier 1 (official)", overlay), ("ArcadeDB 26.10.1 (log)", arc[NEW_PIN]),
                       ("ArcadeDB dev pin 417314c18", arc[OLD_PIN]), ("comparator", comps)):
        c = med_cells(rows, lane, workload=wl, scale=scale, cls=cls, metric=metric,
                      direction=None)
        for b, v in sorted(c.items(), key=lambda kv: kv[1][0]):
            lines.append("| %s | %s | %.4g | %.4g-%.4g | %d |" % (name, b, v[0], v[1], v[2], v[3]))
    return lines


def draft_tables(arc, comps, overlay):
    with open(os.path.join(HERE, "draft_tables.md"), "w") as fh:
        for lane, scale, wl, label, cls in (
                ("l4", "ts100", "ingest", "high-usage p50 ms", "relaxed"), ("l4", "ts1000", "ingest", "high-usage p50 ms", "relaxed"),
                ("l1tpc", "tpch1", "oltp", "new-order p50 ms", "strict"), ("l1tpc", "tpch1", "oltp", "insert p50 ms", "strict"),
                ("l2", "sf1", "oltp", "update p50 ms", "strict"),
                ("l4", "ts1000", "ingest", "cold first query ms", "relaxed"), ("l2", "sf1", "oltp", "cold first query ms", "relaxed"),
                ("l1tpc", "tpch1", "oltp", "cold first query ms", "relaxed")):
            fh.write("\n### %s %s %s, %s, %s class\n\n| source | backend | median ms | range | reps |\n|---|---|---|---|---|\n" % (lane, scale, wl, label, cls))
            fh.write("\n".join(cell_table(arc, comps, overlay, lane, scale, wl, label, cls)) + "\n")
        # high-usage: rows returned and time per candidate row. Candidate rows = hosts x 4,320 samples in the 12 h
        # window (the lane's samples are 10 s apart: see res_q_high_sample in the rows); hosts = the number in the scale name.
        fh.write("\n### high-usage: rows returned and time per candidate row (assumes 4,320 samples per host in the window)\n\n"
                 "| scale | backend | source | rows returned | n_points | median ms | ns per candidate row |\n|---|---|---|---|---|---|---|\n")
        for scale in ("ts100", "ts1000"):
            hosts = int(scale[2:])
            cand = hosts * 4320
            metric = [m for m in METRICS[("l4", "ingest")] if m[1] == "high-usage p50 ms"][0] if False else ("q_high_ms", "", "lat", False)
            for tag, rows in (("tier 1", overlay), ("comparator", comps)):
                c = med_cells(rows, "l4", "ingest", scale, "relaxed", metric)
                for b, v in sorted(c.items(), key=lambda kv: kv[1][0]):
                    rr = [r for r in v[4] if r.get("q_high_rows") is not None]
                    fh.write("| %s | %s | %s | %s | %s | %.4g | %.1f |\n" % (
                        scale, b, tag, statistics.median([r["q_high_rows"] for r in rr]) if rr else "", v[4][0].get("n_points", ""),
                        v[0], v[0] * 1e6 / cand))
        # per-rep cold values of the served native TS arm
        fh.write("\n### per-rep cold first query ms, l4 ts1000, served native TS arm\n\n| source | rep | cold first query ms | cold newest-reading ms | ts utc |\n|---|---|---|---|---|\n")
        for tag, rows in (("tier 1 (official 26.10.1)", overlay), ("dev pin 417314c18", arc[OLD_PIN])):
            for r in sorted((r for r in rows if r["backend"] == "arcadedb_ts_native_server" and r["scale"] == "ts1000"), key=lambda r: r["rep"]):
                fh.write("| %s | %d | %.4g | %s | %s |\n" % (tag, r["rep"], r["cold_first_query_ms"], r.get("cold_q_last_ms"), r["ts_utc"][:16]))


def warm_dense():
    """Warm passes of the dense multipass overlay (dev pin 417314c18): median p50 per pass and arm, deep10m."""
    d = os.path.join(EXP, "results", "dense_mp5_417314c18")
    out = []
    for arm in ("fp32", "int8", "arcsrv", "arcsrv_int8", "chroma", "qdrant", "milvus", "duckvss", "lancedb",
                "qdrant_int8", "milvus_int8", "pgvector"):
        by = collections.defaultdict(list)
        rec = []
        for f in sorted(os.listdir(d)):
            if f.startswith("mp_%s_b" % arm) and f.endswith(".json"):
                for r in json.load(open(os.path.join(d, f))):
                    by[r["rep"]].append(r["p50"])
                    if r.get("recall_at_10") is not None:
                        rec.append(r["recall_at_10"])
        if by:
            out.append((arm, {p: statistics.median(v) for p, v in sorted(by.items())}, statistics.median(rec) if rec else None))
    with open(os.path.join(HERE, "warm_dense.tsv"), "w") as fh:
        fh.write("arm\tpass1_cold_p50\tpass2\tpass3\tpass4\tpass5_warm_p50\trecall_at_10\n")
        for arm, p, rec in out:
            fh.write("%s\t%s\t%s\n" % (arm, "\t".join("%.4g" % p[i] for i in sorted(p)), rec))


def stats_of(s):
    rs = s[4]
    rec = [x for x in (num(r.get("recall_at_10")) for r in rs) if x is not None]
    return dict(val=s[0], lo=s[1], hi=s[2], n=s[3],
                mem_cap="/".join(one((r.get("server_mem_cap") or r.get("mem_cap")) for r in rs)),   # server container cap for served arms
                host="/".join(one(r.get("bench_host") for r in rs)),
                engine="/".join(one(r.get("engine_version") for r in rs)),
                commits="/".join(sorted({str(r.get("engine_commit") or "")[:9] for r in rs})),
                firstts=min(r["ts_utc"] for r in rs)[:10], lastts=max(r["ts_utc"] for r in rs)[:10],
                recall=statistics.median(rec) if rec else None,
                topology=rs[0].get("topology"),
                stamps={k for k in WATCH if any(r.get(k) not in (None, "", False) for r in rs)})


def ratio_of(low, mine, ref):
    if low:
        return mine / ref if ref else float("inf")
    return ref / mine if mine else float("inf")


def main():
    arc, comps, overlay = load()
    out = []
    keys = collections.OrderedDict()
    for r in comps + arc[OLD_PIN] + arc[NEW_PIN] + overlay:
        keys[(r["lane"], r["workload"], r["scale"])] = 1
    for (lane, workload, scale) in sorted(keys):
        if (lane, workload) not in METRICS:
            continue
        for metric in METRICS[(lane, workload)]:
            f, label, kind, head = metric
            if kind == "res":
                continue
            low = kind == "lat"
            for cls in ("relaxed", "strict"):
                if cls == "strict" and not (isinstance(f, str) and f in WRITE_FIELDS):
                    continue
                srcs = {"old": med_cells(arc[OLD_PIN], lane, workload, scale, cls, metric),
                        "new": med_cells(arc[NEW_PIN], lane, workload, scale, cls, metric),
                        "overlay": med_cells(overlay, lane, workload, scale, cls, metric)}

                def pick(group):
                    # the best comparator among those with >= 3 reps, else any
                    good = {b: v for b, v in group.items() if v["n"] >= 3} or group
                    if not good:
                        return None
                    b = (min if low else max)(good, key=lambda x: good[x]["val"])
                    return b, good[b]
                for arm in sorted(set().union(*[set(x) for x in srcs.values()])):
                    row = dict(lane=lane, scale=scale, workload=workload, cls=cls, metric=label, field=fid(f),
                               headline=head, kind=kind, arm=arm)
                    for tag in ("old", "new", "overlay"):
                        s = srcs[tag].get(arm)
                        if not s:
                            continue
                        mine = stats_of(s)
                        dirn = None
                        if lane == "l2":
                            dirn = s[4][0].get("knows_direction") or ""
                        C = med_cells(comps, lane, workload, scale, cls, metric, dirn)
                        if not C:
                            continue
                        cst = {b: stats_of(v) for b, v in C.items()}
                        bo = pick(cst)
                        bp = pick({b: v for b, v in cst.items() if v["topology"] == mine["topology"]})
                        # search latency is only comparable at comparable recall: the comparators that answer
                        # at no more than 0.05 below this arm's recall
                        br = None
                        if isinstance(f, str) and f in RECALL_FIELDS and mine["recall"] is not None:
                            br = pick({b: v for b, v in cst.items()
                                       if v["recall"] is not None and v["recall"] >= mine["recall"] - 0.05})
                        cv = sorted(v["val"] for v in cst.values())
                        med = statistics.median(cv)
                        mine.update(ratio=ratio_of(low, mine["val"], bo[1]["val"]),
                                    ratio_peer=ratio_of(low, mine["val"], bp[1]["val"]) if bp else None,
                                    vs_median=ratio_of(low, mine["val"], med),
                                    rank=1 + sum(1 for x in cv if (x < mine["val"] if low else x > mine["val"])),
                                    n_cmp=len(cst), cmp_median=med,
                                    best_rm=dict(backend=br[0], **br[1]) if br else None,
                                    ratio_rm=ratio_of(low, mine["val"], br[1]["val"]) if br else None,
                                    best=dict(backend=bo[0], **bo[1]),
                                    peer=dict(backend=bp[0], **bp[1]) if bp else None,
                                    proto=sorted(mine["stamps"] ^ bo[1]["stamps"]), direction=dirn,
                                    allcmp=sorted(((b, v["val"], v["n"]) for b, v in cst.items()), key=lambda x: x[1], reverse=not low))
                        row[tag] = mine
                    if not any(t in row for t in ("old", "new", "overlay")):
                        continue
                    row["latest"] = "new" if "new" in row else "overlay" if "overlay" in row else "old"
                    out.append(row)
    # raw failures of ArcadeDB rows in the October campaign (rc != 0, error, OOM): the log, then the overlay
    fails = collections.Counter()
    for label, path in (("runs.jsonl", os.path.join(EXP, "results", "runs.jsonl")), ("overlay", OVERLAY)):
        if not os.path.exists(path):
            continue
        for l in open(path):
            r = json.loads(l)
            if str(r.get("instrument") or "") != "2026-10" or not is_arc(r) or r["backend"] in OFF_PAGE:
                continue
            if r.get("rc") != 0 or r.get("error") or r.get("oom_killed"):
                fails[(label, r["lane"], r["scale"], r["workload"], r["backend"], str(r.get("engine_commit"))[:9], r.get("rc"),
                       bool(r.get("oom_killed")), (r.get("durability_class") or ""), str(r.get("error"))[-90:].replace("\n", " "))] += 1
    # arms that ran a workload where comparators have a value but the arm has none (censored or absent column)
    missing = []
    present = collections.defaultdict(set)
    for tag, rows in (("old", arc[OLD_PIN]), ("new", arc[NEW_PIN]), ("overlay", overlay)):
        for r in rows:
            present[(r["lane"], r["workload"], r["scale"], r["backend"])].add(tag)
    have = {(r["lane"], r["workload"], r["scale"], r["field"], r["cls"], r["arm"]) for r in out}
    cmp_has = {(r["lane"], r["workload"], r["scale"], r["field"], r["cls"]) for r in out}
    for (lane, workload, scale, arm), tags in sorted(present.items()):
        if (lane, workload) not in METRICS:
            continue
        for f, label, kind, head in METRICS[(lane, workload)]:
            if kind == "res":
                continue
            k = (lane, workload, scale, fid(f), "relaxed")
            if k in cmp_has and k + (arm,) not in have:
                missing.append([lane, workload, scale, arm, label])
    json.dump(dict(cells=out, missing=missing, fails=[list(k) + [v] for k, v in fails.items()]),
              open(os.path.join(HERE, "cells.json"), "w"), indent=1, default=str)
    cols = ["lane", "scale", "workload", "class", "metric", "headline", "arm", "latest_src", "arc_val", "arc_n", "arc_range",
            "best_cmp", "best_val", "best_n", "ratio_vs_best", "peer_cmp", "peer_val", "ratio_vs_peer",
            "cmp_median", "ratio_vs_median", "rank", "of", "old_val", "old_n", "old_ratio", "new_val", "new_n", "new_ratio",
            "overlay_val", "overlay_n", "overlay_ratio", "arc_recall", "best_recall", "arc_mem_cap", "best_mem_cap",
            "best_versions", "protocol_stamp_mismatch", "arc_dates", "best_dates",
            "best_recall_matched_cmp", "best_recall_matched_val", "ratio_vs_best_recall_matched", "all_comparators_best_first"]
    fmt = lambda x: "" if x is None else ("%.5g" % x if isinstance(x, float) else str(x))
    with open(os.path.join(HERE, "cells.tsv"), "w") as fh:
        fh.write("\t".join(cols) + "\n")
        for r in out:
            m = r[r["latest"]]
            g = lambda t, k: r[t][k] if t in r else None
            pe = m["peer"]
            b = m["best"]
            fh.write("\t".join(fmt(x) for x in [
                r["lane"], r["scale"], r["workload"], r["cls"], r["metric"], int(r["headline"]), r["arm"], r["latest"],
                m["val"], m["n"], "%.4g-%.4g" % (m["lo"], m["hi"]),
                b["backend"], b["val"], b["n"], m["ratio"],
                pe["backend"] if pe else None, pe["val"] if pe else None, m["ratio_peer"],
                m["cmp_median"], m["vs_median"], m["rank"], m["n_cmp"] + 1,
                g("old", "val"), g("old", "n"), g("old", "ratio"), g("new", "val"), g("new", "n"), g("new", "ratio"),
                g("overlay", "val"), g("overlay", "n"), g("overlay", "ratio"),
                m["recall"], b["recall"], m["mem_cap"], b["mem_cap"], b["engine"], ",".join(m["proto"]),
                m["firstts"] + ".." + m["lastts"], b["firstts"] + ".." + b["lastts"],
                m["best_rm"]["backend"] if m["best_rm"] else None, m["best_rm"]["val"] if m["best_rm"] else None,
                m["ratio_rm"], "; ".join("%s=%.4g(n%d)" % (n, v, k) for n, v, k in m["allcmp"])]) + "\n")
    print(len(out), "cells;", len(missing), "missing-value cells;", sum(fails.values()), "raw ArcadeDB failure rows")
    print("canonical ArcadeDB rows: old pin %d, new pin %d, overlay %d; comparator rows %d"
          % (len(arc[OLD_PIN]), len(arc[NEW_PIN]), len(overlay), len(comps)))
    for k, v in sorted(fails.items()):
        print("FAIL", v, k)
    for m in missing:
        print("MISSING", m)
    report(out, fails)
    warm_dense()
    draft_tables(arc, comps, overlay)


if __name__ == "__main__":
    main()
