"""The cells of the text-search lane (design 3.7: query classes T01 to T09, the load by the bulk path) as data, and the executor of one run.

A cell is (backend, lane, scale, workload, durability class), the key format of the table lanes (`table_core.cell_id`). The scale is the dataset (`beir_nq_small`,
`beir_hotpotqa_large`, `cohere_text`). The workload is the class and the configuration of the design (3.7, "Two configurations per engine"): `T02.aligned`,
`T02.vendor`, `bulk-load.aligned`. Lanes:

  text_search_query   T01 to T08, read only, no class (`-`); the figure is the latency of the class, the relevance classes also carry nDCG@10 and recall@100
  text_search_load    `bulk-load` (the engine's documented bulk path, named on the row; the path takes no class, the engine is configured `bounded` and read back): the
               initial load with the index build counted in (design 3.0, "One load path for the initial load")
  text_search_write   `insert-batch` (documents added in batches, the index current afterwards) and `T09` (one document inserted, then the time until it is searchable),
               each in the class `bounded` (design 3.0). `T10` (the text of one loaded document changed) and `T11` (one loaded
               document deleted), one transaction each, `bounded`, for the backends of `CHANGE_BACKENDS` (mmdbbench#897). `T09`, the smallest write operation, also runs once more at the small size in the class `strict`: the check
               cell `T09.aligned@strict`, in the mixed pass beside its `@bounded` twin. An engine flagged `stricter` has only the one cell.

The logical definitions below are the design page's own words; a definition the page leaves open is marked `question` and is listed in PREREG-text-search-lane.md.
"""

import json
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import text_search_data as data  # noqa: E402
import table_cells as tcells  # noqa: E402
import client_runner  # noqa: E402
import table_core as core  # noqa: E402

EXP = os.path.dirname(HERE)
if EXP not in sys.path:
    sys.path.insert(0, EXP)
import bounded_class as bc  # noqa: E402
import hostjob  # noqa: E402
import humemdb_engine  # noqa: E402
import memory_peak  # noqa: E402

HARNESS = "text_search_lane/1"
LANE_QUERY, LANE_LOAD, LANE_WRITE = "text_search_query", "text_search_load", "text_search_write"
LOAD_BULK, INSERT_BATCH, T09 = "bulk-load", "insert-batch", "T09"
T10, T11 = "T10", "T11"  # change the text of a loaded document, delete a loaded document (mmdbbench#897)
CHANGES = [T10, T11]
# the backends of the pass (TX_BACKENDS of the kit), the ones whose engine classes have `update_one` and `delete_one`: no other backend is scheduled for T10 and T11
CHANGE_BACKENDS = frozenset(
    "arcadedb_embedded arcadedb_embedded_native arcadedb_server arcadedb_server_native arangodb surrealdb_embedded surrealdb humemdb humemdb_server sqlite elasticsearch".split()
)
BOUNDED, STRICT = bc.BOUNDED, bc.STRICT  # the class of every timed write, and the check cell's class (design 3.0)
CHECK_CELL = T09  # the smallest write operation of the lane
CHECK_REPS = 3  # repetitions of the check cell under the `solo` command
CAPABILITIES = ["bm25_params", "analyzer_choice", "fusion"]

# id, lane, kind, name, logical definition (design 3.7), how the answer is compared, evidence, question (None when the page is complete)
CELLS = [
    (
        "T01",
        LANE_QUERY,
        "read",
        "single term, top 10",
        "one term, top 10 by BM25, per document-frequency decile",
        "aligned: the match set equals the expected set; the top 10 is not compared",
        "measured (shape only, web search), designed",
        "the decile cut is over the distinct tokens with at least 2 documents; terms per decile is a placeholder",
    ),
    (
        "T02",
        LANE_QUERY,
        "read",
        "multi-term OR, top 10 (the BEIR queries)",
        "the 200 judged BEIR queries of the fixed scored sample (all of them when fewer) as an OR of their distinct tokens, top 10 by BM25",
        "scored: nDCG@10 and recall@100 from a top-100 run, by our own function; the OR count and set on a sample of the queries (aligned)",
        "code, designed",
        "the timed figure is the top-10 request; the run file for the scores comes from an untimed top-100 pass",
    ),
    (
        "T03",
        LANE_QUERY,
        "read",
        "multi-term AND",
        "two terms, both required, top 10",
        "aligned: the match set equals the expected set",
        "designed",
        "the pair is two tokens of one corpus passage in deciles 4 to 9 (the design gives no rule)",
    ),
    (
        "T04",
        LANE_QUERY,
        "read",
        "phrase",
        "two adjacent terms in order, top 10",
        "aligned: the match set equals the expected set",
        "designed",
        "a phrase is two adjacent tokens of one corpus passage (the design gives no length)",
    ),
    (
        "T05",
        LANE_QUERY,
        "read",
        "top 10 with the exact total hit count",
        "two terms OR, top 10 and the exact number of matching documents",
        "aligned: the total equals the expected total",
        "designed",
        "the terms are two tokens of one passage in deciles 6 to 10, so that the count is large",
    ),
    (
        "T06",
        LANE_QUERY,
        "read",
        "filtered text query",
        "one term and the synthetic attribute below a bound, top 10",
        "aligned: the match set equals the expected set",
        "code, designed",
        "the attribute is a stand-in for the vector lane's `share_key` (a seeded 0 to 99 per id, labelled synthetic) and the bound is a placeholder",
    ),
    (
        "T07",
        LANE_QUERY,
        "read",
        "prefix of 3 letters",
        "the first 3 characters of a token, as a prefix on analyzed terms, top 10",
        "aligned: the match set equals the expected set",
        "designed, weak",
        "the prefix is taken from a token of 4 or more characters of one passage",
    ),
    (
        "T08",
        LANE_QUERY,
        "read",
        "hybrid",
        "the T02 sample of 200 judged queries (all of them when fewer): BM25 top 60 and vector top 60, fused by reciprocal rank fusion with k 60 in the client, top 10",
        "scored: nDCG@10 and recall@100; the vector side equals brute force on a sample",
        "code",
        "needs the published BGE-base-en-v1.5 vectors (not in this task) and an adapter with a vector top-k; otherwise `cannot express`",
    ),
    (
        LOAD_BULK,
        LANE_LOAD,
        "write",
        "load, bulk",
        "load the corpus through the engine's documented bulk path, the index build counted in the time",
        "state: document count and an order-independent digest equal the oracle's",
        "designed",
        "the path of each engine is named on its row",
    ),
    (
        INSERT_BATCH,
        LANE_WRITE,
        "write",
        "insert in batches, index current",
        "insert new passages in batches, so that they are searchable when the call returns or after a rebuild",
        "state: count is before plus inserted and every inserted marker is found once",
        "designed",
        "the new passages are copies of seeded corpus passages with a new id and a marker token (the scored corpus is never altered)",
    ),
    (
        T09,
        LANE_WRITE,
        "write",
        "insert, then time until searchable",
        "insert one passage, then poll for its marker until a search returns it",
        "state: as insert-batch; the time is the insert plus the wait",
        "designed, design only",
        "the design says design only until a harness exists; this is the logic, never timed here",
    ),
    (
        T10,
        LANE_WRITE,
        "write",
        "change the text of a document",
        "replace the text of one loaded passage, by its id, in one transaction",
        "state: the new marker finds exactly that document, the old word no longer finds it, the count is unchanged",
        "designed",
        "the passages and their new text are seeded (`data.change_docs`); the time is the operation alone, not the wait until the change is searchable",
    ),
    (
        T11,
        LANE_WRITE,
        "write",
        "delete a document",
        "delete one loaded passage, by its id, in one transaction",
        "state: a search for a rare word of the passage no longer returns the id, the count is before minus deleted",
        "designed",
        "the time is the operation alone, not the wait until the delete is searchable",
    ),
]
BY_ID = {
    c[0]: dict(zip(("id", "lane", "kind", "name", "logical", "compare", "evidence", "question"), c)) for c in CELLS
}
QUERY_CLASSES = [c for c in data.CLASS_OPS]
LOAD = [LOAD_BULK]
WRITE = [INSERT_BATCH, T09, T10, T11]
WRITES = set(LOAD + WRITE)


def workload_name(cls, config):
    return f"{cls}.{config}"


def split_workload(name):
    cls, _, cfg = client_runner.split(name)[0].rpartition(".")
    return cls, cfg


def design_row(backend):
    return data.ENGINE_DESIGN_ROW.get(backend)


def check_cell_applies(backend, scale):
    """The `strict` check cell: at the small size of the check dataset, for an engine that has a setting that loosens the commit (`stricter` has only one cell)."""
    return scale == data.CHECK_SCALE and bc.has_check_cell(design_row(backend))


def is_check_cell(cell):
    """A cell or a row of the `strict` class."""
    return cell.get("durability_class") == STRICT


def write_classes(backend):
    """The write classes of a backend: T10 and T11 only for `CHANGE_BACKENDS`."""
    return [w for w in WRITE if w not in CHANGES or backend in CHANGE_BACKENDS]


def cell_list(backends, scale, configs=data.CONFIGS):
    out = []
    for b in backends:
        for cfg in configs:
            classes = data.classes_of(data.BY_SCALE[scale], cfg)
            for c in classes:
                one = {
                    "backend": b,
                    "lane": LANE_QUERY,
                    "scale": scale,
                    "workload": workload_name(c, cfg),
                    "durability_class": "-",
                }
                out.append(one)
                out += [  # every search also runs for throughput, at each client count (#1065)
                    {**one, "workload": client_runner.with_clients(one["workload"], n)}
                    for n in client_runner.CLIENT_COUNTS
                ]
            out.append(
                {
                    "backend": b,
                    "lane": LANE_LOAD,
                    "scale": scale,
                    "workload": workload_name(LOAD_BULK, cfg),
                    "durability_class": "-",
                }
            )
            for w in write_classes(b):
                out.append(
                    {
                        "backend": b,
                        "lane": LANE_WRITE,
                        "scale": scale,
                        "workload": workload_name(w, cfg),
                        "durability_class": BOUNDED,
                    }
                )
            if cfg == data.CONFIGS[0] and check_cell_applies(b, scale):
                out.append(
                    {
                        "backend": b,
                        "lane": LANE_WRITE,
                        "scale": scale,
                        "workload": workload_name(CHECK_CELL, cfg),
                        "durability_class": STRICT,
                    }
                )
    return out


def is_write(cell):
    return split_workload(cell["workload"])[0] in WRITES


def is_load(cell):
    return split_workload(cell["workload"])[0] in LOAD


def forms_of(eng, cls):
    return eng.forms_of(cls)


def hybrid(eng, b):
    """Query class T08 in the client: BM25 top `pool` from the engine, vector top `pool` from the engine, fused by `data.rrf` (design 3.7, "Fusion")."""
    bm = eng.q_or({"op": "or", "terms": b["terms"], "k": b["pool"]})["ids"]
    vt = eng.vector_top(eng.qvecs[b["qvec"]], b["pool"])
    return {"ids": data.rrf([bm, vt], b["rrf_k"], b["k"]), "total": None, "bm25": bm, "vector": vt}


def call_form(eng, form, b):
    return hybrid(eng, b) if form == "hybrid" else getattr(eng, form)(b)


def percentile(xs, q):
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else None


# ---------------------------------------------------------------- the checks of a query cell (after the clock has stopped)


def check_results(config, binds, results, exp):
    """The problems of one pass of answers (a cold pass or one timed repetition), read from the answers alone: no query is made. The same rules as `check_sets` applies
    to the last pass; the earlier passes get this part, so a wrong answer in any of them makes the run wrong (#878)."""
    aligned = config == "aligned"
    bad = []
    for i, (b, r) in enumerate(zip(binds, results)):
        ids = r["ids"]
        if len(set(ids)) != len(ids) or len(ids) > b["k"]:
            bad.append(f"{b['op']} {b['terms']}: {len(ids)} ids, {len(set(ids))} distinct, k {b['k']}")
            continue
        e = exp[i] if i < len(exp) else None
        if e is None:
            continue
        if not aligned and not ids and e.get("alone", e["total"]) and not data.only_stop_words(b["terms"]):
            # a vendor configuration may find fewer documents than the aligned one, never none when a document holds the terms as words of their own (only a query of stop
            # words may be empty). A term that is only a part of a longer word (`foo` in `foo_bar`) may be in no term of the engine's own analyzer: `alone` is 0 then
            bad.append(
                f"{b['op']} {b['terms']}: no id returned, the aligned configuration finds {e['total']} documents"
            )
            continue
        if aligned:
            if len(ids) != min(b["k"], e["total"]):
                bad.append(f"{b['op']} {b['terms']}: {len(ids)} ids returned, {min(b['k'], e['total'])} expected")
            elif e["ids"] is not None and not set(ids) <= set(e["ids"]):
                bad.append(f"{b['op']} {b['terms']}: a returned id is not in the expected set")
            elif b["op"] == "count" and r["total"] != e["total"]:
                bad.append(f"{b['terms']}: total {r['total']}, expected {e['total']}")
    return bad


def check_whole_sets(eng, cls, binds, exp, sample, form, tried, cap_s):
    """(note, number compared): the whole match set of each of the first `sample` bindings against the expected set, by hash. Run by `qualify`, once per engine,
    configuration and store, never by a timed run (mmdbbench#922: the fetches of one NQ cell took over 10 minutes). Each fetch has the limit of a whole cell."""
    bad, n = [], 0
    for b, e in zip(binds[:sample], exp[:sample]):
        core.arm_query(cls, form, eng, tried, cap_s=cap_s)
        if data.set_sha(eng.match_all(b)) != e["sha256"]:
            bad.append(f"{b['op']} {b['terms']}: the match set differs from the expected set")
        core.disarm_query()
        n += 1
    return "; ".join(bad[:3]), n


def needs_sets(cls, config):
    """Whether a class has whole sets to compare: the term classes of the aligned configuration."""
    return config == "aligned" and cls in QUERY_CLASSES and cls != "T08"


def sets_stale(rec, cls, config, ds, store):
    """True when a forms entry that has a form does not carry the whole-set check of this store and these params, so `qualify` must do the class again."""
    if not rec.get("form") or not needs_sets(cls, config) or not ds["expected"].get(cls):
        return False
    try:
        now = data.sets_sha256(store, rec["form"], ds["bindings"][cls], ds["expected"][cls])
    except FileNotFoundError:
        return True
    return (rec.get("sets") or {}).get("sha256") != now


def check_sets(eng, cls, config, binds, results, exp):
    """(ok, note, extra). Aligned configuration: the design's rules, exact counts equal to the expected ones (the whole sets are compared by `qualify`) (scores and order are never compared, so any order among equal scores
    passes). Vendor idiom: the answer must be well formed (distinct ids, at most k) and not empty when the aligned total is above 0 (except a query of stop words only, and terms that are only parts of longer words, see `check_results`); the agreement of
    the counts with the aligned expectation is reported (`count_agreement`), not judged."""
    aligned = config == "aligned"
    bad, agree, n = check_results(config, binds, results, exp), 0, 0
    for i, b in enumerate(binds[: len(exp)]):
        total = eng.count_hits(b)
        n += 1
        agree += total == exp[i]["total"]
        if aligned and total != exp[i]["total"]:
            bad.append(f"{b['op']} {b['terms']}: {total} matching documents, expected {exp[i]['total']}")
    extra = {"count_agreement": (agree / n) if n else None, "bindings_checked": n}
    return (not bad), "; ".join(bad[:3]), extra


VECTOR_RECALL_FLOOR = 0.9  # an engine that searches an approximate index (`VECTOR_TARGET` set) passes the sample when its mean recall against brute force is at least this (0.05 below the target of 0.95, as INV6 of the lifecycle lane)
VECTOR_CHECK_SAMPLE = 50  # the queries of that sample for an approximate engine: on 10, one or two hard queries decide the outcome (mmdbbench#928); an exact engine keeps the profile's sample


def check_hybrid(b, r, matched):
    """The problems of one T08 answer: each side returned something (BM25 may not only where no passage matches lexically, `matched` False) and at most the
    pool, without repeats, and the list is the fusion of the two."""
    bm, vt = r["bm25"], r["vector"]
    for side, got, may_be_empty in (("BM25", bm, not matched), ("vector", vt, False)):
        if len(set(got)) != len(got) or len(got) > b["pool"] or not (got or may_be_empty):
            return [
                f"query {b['qid']}: the {side} side returned {len(got)} ids, {len(set(got))} distinct, pool {b['pool']}"
            ]
    if r["ids"] != data.rrf([bm, vt], b["rrf_k"], b["k"]):
        return [f"query {b['qid']}: the returned list is not the fusion of its two sides"]
    return []


def check_vectors(eng, binds, qvecs, ids, matrix, sample, answered=None):
    """The vector side equals brute force on a sample: exactly for an engine that scans, and by recall for one that searches an approximate index at its calibrated breadth (design 3.7).
    `answered` is {position in `binds`: the vector lists the clients got}; without it, this connection is asked. The recall is the mean over the sampled
    queries: each weighs the same, however many different lists the clients got for it."""
    bad, recalls = [], []
    approx = getattr(eng, "VECTOR_TARGET", None) is not None
    checked = binds[: VECTOR_CHECK_SAMPLE if approx else sample]
    if approx:  # one pass over the matrix for all of them; the pool is the same for every binding
        wants = (
            data.cosine_tops([qvecs[b["qvec"]] for b in checked], matrix, ids, checked[0]["pool"]) if checked else []
        )
    else:
        wants = [data.cosine_top(qvecs[b["qvec"]], matrix, ids, b["pool"]) for b in checked]
    for i, (b, exact) in enumerate(zip(checked, wants)):
        want = set(exact)
        tops = answered[i] if answered is not None else [eng.vector_top(qvecs[b["qvec"]], b["pool"])]
        variants = {tuple(top) for top in tops}  # the warm-up and the window repeat the same lists
        for top in variants:
            if not approx and set(top) != want:
                bad.append(f"query {b['qid']}: the vector top {b['pool']} differs from brute force")
        if want and variants:
            recalls.append(sum(len(want & set(top)) for top in variants) / (len(want) * len(variants)))
    if approx:
        eng.sample_recall = sum(recalls) / len(recalls) if recalls else None
        if eng.sample_recall is not None and eng.sample_recall < VECTOR_RECALL_FLOOR:
            bad.append(
                f"the recall of the vector top {binds[0]['pool']} against brute force is {eng.sample_recall:.3f} on {len(checked)} queries, below {VECTOR_RECALL_FLOOR}"
            )
    return not bad, "; ".join(bad[:3])


# ---------------------------------------------------------------- the query cells


def sample_ids(binds, ds):
    """The question ids of the scored sample, in file order: those of the bindings of the class. The identity recorded when the data was prepared must equal that
    of the bindings, so a sample that changed between `prepare` and the run is an error and never a quiet comparison of two samples."""
    ids = [b["qid"] for b in binds]
    want = (ds.get("scored_sample") or {}).get("sha256")
    if want is not None and data.sample_sha256(ids) != want:
        raise RuntimeError("the scored sample of the bindings is not the one recorded by prepare (params.json)")
    return ids


def sample_fields(binds, ds):
    """The identity of the scored sample, on the row of every T02 and T08 cell: its size, the SHA-256 of its question ids and the number of judged questions of the dataset."""
    ids = sample_ids(binds, ds)
    return {
        "scored_sample_n": len(ids),
        "scored_sample_sha256": data.sample_sha256(ids),
        "judged_queries_total": (ds.get("scored_sample") or {}).get("judged_total", ds.get("judged_queries")),
    }


def run_query(eng, cell, form, ds, row, on_cap, run_dir=None, runs_dir=None, cap_s=core.CAP_S, w=core.W_TIMED):
    """One cold execution of every binding (the warm-up; answers kept, median printed as `cold_ms`), then W timed executions of every binding; the figure is the
    median over all timed executions, with p95 and p99. The answers of the last timed pass are checked after the clock has stopped, and the relevance classes
    get a top-100 pass for the run file."""
    cls, config = split_workload(cell["workload"])
    binds, exp = ds["bindings"][cls], ds["expected"].get(cls, [])

    def one(b):
        with tcells.Watchdog(cap_s, lambda: on_cap and on_cap(time.perf_counter())):
            memory_peak.call_mark("start")
            t0 = time.perf_counter()
            r = call_form(eng, form, b)
            dt = time.perf_counter() - t0
            memory_peak.call_mark("end")
            return r, dt

    clients = client_runner.split(cell["workload"])[1]
    if client_runner.counted(cell["workload"]):
        return run_query_clients(eng, cls, config, form, ds, binds, exp, clients, row, on_cap)
    prepare = getattr(eng, "before_timed", None)
    if prepare:
        with tcells.Watchdog(
            cap_s, lambda: on_cap and on_cap(time.perf_counter())
        ):  # a stalled hook ends in the over-cap row like a stalled query
            prepare(
                binds
            )  # untimed: whatever the engine must learn about itself before a query is timed (the fresh engine of `run-one` has no qualification state)
    cold, cold_res = [], []
    for b in binds:
        r, dt = one(b)
        cold.append(dt)
        cold_res.append(r)
    memory_peak.count_calls()  # the cold pass is over: the timed executions are the CPU figure
    humemdb_engine.watch(eng)
    reps = 1 if max(cold) > core.COLD_REDUCE_S else w
    times, last, earlier = (
        [],
        [],
        [cold_res],
    )  # the cold answers and every repetition but the last are checked too (#878)
    for _ in range(reps):
        if last:
            earlier.append(last)
        last = []
        for b in binds:
            r, dt = one(b)
            times.append(dt * 1000)
            last.append(r)
    humemdb_engine.stop(eng, row)
    allt = sorted(times)
    row.update(
        {
            "iters": len(times),
            "bindings": len(binds),
            "w_reduced": reps != w,
            "cold_ms": statistics.median(cold) * 1000,
            "median_ms": statistics.median(times),
            "p50_ms": percentile(allt, 0.50),
            "p95_ms": percentile(allt, 0.95),
            "p99_ms": percentile(allt, 0.99),
            "min_ms": allt[0],
            "max_ms": allt[-1],
            "result_size_median": statistics.median(len(r["ids"]) for r in last),
            "hit_count_median": (
                statistics.median(r["total"] for r in last) if all(r["total"] is not None for r in last) else None
            ),
            "metrics": {"median_ms": statistics.median(times)},
        }
    )
    if cls == "T08":
        ok, note = check_vectors(eng, binds, eng.qvecs, eng.vec_ids, eng.vec_matrix, ds["profile_params"]["sample"])
        extra = {}
    else:
        ok, note, extra = check_sets(eng, cls, config, binds, last, exp)
        if ok:
            for pass_ in earlier:
                bad = check_results(config, binds, pass_, exp)
                if bad:
                    ok, note = False, "; ".join(bad[:3])
                    break
    row.update(extra)
    if cls in ("T02", "T08"):
        qrels = data.read_qrels(os.path.join(ds["dir"], data.QRELS))
        qrels = {
            q: qrels[q] for q in sample_ids(binds, ds)
        }  # the scores use exactly the sample that was timed (mmdbbench#857)
        run = {b["qid"]: call_form(eng, form, dict(b, k=100))["ids"] for b in binds}
        sc = data.evaluate(run, qrels)
        row.update(
            {
                "ndcg_cut_10": sc["ndcg_cut_10"],
                "recall_100": sc["recall_100"],
                "judged_queries": sc["queries"],
                "queries_run": len(run),
            }
        )
        if runs_dir:
            os.makedirs(runs_dir, exist_ok=True)
            path = os.path.join(runs_dir, core.cell_id(row).replace("/", "_").replace("@", "_") + ".run")
            if not os.path.exists(path):
                data.write_trec_run(path + ".tmp", run, f"{eng.name}-{config}")
                os.replace(path + ".tmp", path)
            row["trec_run_sha256"] = core.sha256_file(path)
    row.update({"answer_ok": bool(ok), "answer_note": note})
    return row


def run_query_clients(eng, cls, config, form, ds, binds, exp, clients, row, on_cap=None):
    """The same bindings with several clients at the same time: each client warms on its share and goes round it for the run time. Every distinct answer is
    checked against the expected sets (T08: the vector side against brute force) after the clock."""
    prepare = getattr(eng, "before_timed", None)
    if prepare:
        with tcells.Watchdog(core.CAP_S, lambda: on_cap and on_cap(time.perf_counter())):
            prepare(binds)  # untimed, and before the clients take their state from this engine
    mode, opener = client_runner.form_opener(eng, "text_search_engines", form, cls, False, call=call_form)
    client_runner.announce(row, clients, mode)
    if cls == "T08" and mode == "processes":  # the query vectors are the client's input, not connection state
        opener[1]["state"]["qvecs"] = (
            eng.qvecs
        )  # not the corpus matrix: no form reads it, and each copy would count in the cell's memory
    try:
        many = client_runner.run_reads(opener, [(b,) for b in binds], mode, clients)
    except tcells.OpOverCap:
        if on_cap:
            on_cap(time.perf_counter())  # the lane's own over-cap row
        raise
    last = [None] * len(binds)
    bad, extra, vectors = [], {}, {}
    answers = many["answers"] + many["warm_answers"]  # the cold answers of the clients are answers too
    matched = {}  # T08: {position: whether any passage matches lexically}, looked up only where BM25 returned nothing
    if cls == "T08":
        silent = sorted({i for i, r in answers if not r["bm25"]})
        if silent:
            found = data.lexical_matches(
                data.hybrid_view(ds)["corpus"], [binds[i]["terms"] for i in silent], config == "aligned"
            )
            matched = dict(zip(silent, found))
    for i, r in answers:
        if cls == "T08":
            bad += check_hybrid(binds[i], r, matched.get(i, True))
            vectors.setdefault(i, []).append(r["vector"])
        elif last[i] is not None:
            bad += check_results(config, [binds[i]], [r], exp[i : i + 1])
        if last[i] is None:
            last[i] = r
    if cls == "T08":
        ok, note = check_vectors(
            eng, binds, eng.qvecs, eng.vec_ids, eng.vec_matrix, ds["profile_params"]["sample"], answered=vectors
        )
    else:
        ok, note, extra = check_sets(eng, cls, config, binds, last, exp)
    if ok and bad:
        ok, note = False, "; ".join(bad[:3])
    row.update(extra)
    row.update({"bindings": len(binds), **client_runner.row_fields(many, mode, eng.klass == "in-process", ok, note)})
    return row


# ---------------------------------------------------------------- the load


def run_load(eng, cell, ds, run_dir, row, emit):
    """One load into an empty database. The documents are read and prepared before the clock (as the time-series lane's load, and for a bulk path that reads a
    file, that file). The clock covers the bulk path and the index build. After it: the count and digest against the oracle's."""
    prep = data.prep_docs(ds["corpus"])
    rows = eng.prepare_rows(prep, run_dir)
    cap = core.load_cap_s(cell["scale"])  # by size, equal for every engine
    row["exec_t0"] = time.time()

    def fire(now):
        row.update(
            {
                "outcome": "over cap",
                "cap_s": cap,
                "error": f"the load passed the cap of {cap} s; the run was stopped",
                "valid": True,
                "metrics": {},
                "lower_bound_s": cap,
            }
        )
        emit(row, hard=True)

    with tcells.Watchdog(cap, lambda: fire(time.perf_counter()), extra={"lower_bound_s": cap}):
        t0 = time.perf_counter()
        info = eng.ingest_rows(rows, run_dir)
        dt = time.perf_counter() - t0
    dig = eng.digest()
    want = ds["digest"]
    ok = dig == want
    row.update(
        {
            "docs": len(prep),
            "ingest_path": info["path"],
            "load_s": info["load_s"],
            "index_build_s": info["index_build_s"],
            "build_s": dt,
            "docs_per_s": len(prep) / dt if dt > 0 else None,
            "answer_ok": bool(ok),
            "answer_note": "" if ok else f"count and digest {dig} differ from the oracle's {want}",
            "metrics": {"build_s": dt},
            "median_ms": dt * 1000,
            "load_durability": info["load_durability"],
            "durability_readback": eng.durability_readback(),
        }
    )
    row["durability_note"] = (
        f"the bulk path takes no durability class: the engine was configured `{eng.durability}`, the setting read back in `load_durability`"
    )
    return row


# ---------------------------------------------------------------- the write cells


def insert_ops(cls, ds):
    docs = ds["insert_docs"]
    pp = ds["profile_params"]
    if cls == INSERT_BATCH:
        b = pp["insert_batch"]
        return [docs[i : i + b] for i in range(0, len(docs), b)]
    return docs[: pp["t09_ops"]]


def visible(eng, docs):
    eng.settle()  # outside the clock: an engine with a refresh interval makes its acknowledged writes searchable (T09 polls instead)
    return [d["id"] for d in docs if eng.count_hits({"op": "and", "terms": [d["marker"]]}) != 1]


def finds(eng, word):
    return eng.match_all({"op": "and", "terms": [word.lower()]})


def change_ops(ds):
    """The operations of T10 and T11: as many as T09's, of loaded documents (the last ones of the list are for `qualify`)."""
    return ds["change_docs"][: ds["profile_params"]["t09_ops"]]


def unchanged(eng, cls, docs):
    """The ids of the documents whose change (T10) or delete (T11) a search does not show. Outside the clock, after `settle`."""
    eng.settle()
    return [
        d["id"]
        for d in docs
        if d["id"] in finds(eng, d["old"]) or (cls == T10 and finds(eng, d["marker"]) != [d["id"]])
    ]


def run_change(eng, cell, form, ds, row, on_cap, cap_s=core.CAP_S):
    """T10 and T11: one operation on one loaded document is one transaction, one client; warm-up and timed count as T09."""
    cls, _ = split_workload(cell["workload"])
    ops = change_ops(ds)
    w = data.warm_of(len(ops))
    warm, timed = ops[:w], ops[w:]
    before = eng.count()
    fn = getattr(eng, form)
    for x in warm:
        fn(x)
    lat = []
    memory_peak.window_mark("start")
    t_all = time.perf_counter()
    for x in timed:
        with tcells.Watchdog(cap_s, lambda: on_cap and on_cap(time.perf_counter())):
            t0 = time.perf_counter()
            fn(x)
            lat.append((time.perf_counter() - t0) * 1000)
    wall = time.perf_counter() - t_all
    memory_peak.window_mark("end", len(timed))
    bad = unchanged(eng, cls, ops)
    n_after = eng.count()
    want = before - len(ops) if cls == T11 else before
    ok = not bad and n_after == want
    ls = sorted(lat)
    med = statistics.median(lat)
    row.update(
        {
            "ops": len(timed),
            "warm_ops": len(warm),
            "docs_changed": len(ops),
            "median_ms": med,
            "p95_ms": percentile(ls, 0.95),
            "p99_ms": percentile(ls, 0.99),
            "total_s": wall,
            "change_searchable": eng.CHANGE_SEARCHABLE,
            "answer_ok": bool(ok),
            "answer_note": "" if ok else f"{len(bad)} changes not shown by a search; count {n_after}, expected {want}",
            "metrics": {"median_ms": med},
        }
    )
    return row


def run_insert(eng, cell, form, ds, row, on_cap, cap_s=core.CAP_S):
    cls, _ = split_workload(cell["workload"])
    ops = insert_ops(cls, ds)
    w = data.warm_of(len(ops)) if len(ops) > 1 else 0
    warm, timed = ops[:w], ops[w:]
    before = eng.count()
    fn = getattr(eng, form)
    for x in warm:
        fn(x)
    lat = []
    memory_peak.window_mark("start")
    t_all = time.perf_counter()
    for x in timed:
        with tcells.Watchdog(cap_s, lambda: on_cap and on_cap(time.perf_counter())):
            t0 = time.perf_counter()
            fn(x)
            lat.append((time.perf_counter() - t0) * 1000)
    wall = time.perf_counter() - t_all
    memory_peak.window_mark("end", len(timed))
    flat = [d for x in warm + timed for d in (x if cls == INSERT_BATCH else [x])]
    missing = visible(eng, flat)
    n_after = eng.count()
    ok = not missing and n_after == before + len(flat)
    ls = sorted(lat)
    docs_timed = sum(len(x) if cls == INSERT_BATCH else 1 for x in timed)
    med = statistics.median(lat)
    row.update(
        {
            "ops": len(timed),
            "warm_ops": len(warm),
            "docs_inserted": len(flat),
            "median_ms": med,
            "p95_ms": percentile(ls, 0.95),
            "p99_ms": percentile(ls, 0.99),
            "total_s": wall,
            "docs_per_s": docs_timed / wall if wall > 0 else None,
            "answer_ok": bool(ok),
            "answer_note": ""
            if ok
            else f"{len(missing)} inserted documents not found once; count {n_after} (before {before}, inserted {len(flat)})",
            "metrics": {"median_ms": med, "ops_per_s": docs_timed / wall}
            if cls == INSERT_BATCH and wall > 0
            else {"median_ms": med},
        }
    )
    return row


# ---------------------------------------------------------------- one run


def execute(cell, eng, store, run_dir, forms, ds, claim_cpus, emit, runs_dir=None):
    """Run one cell once; `emit(row, hard)` receives the finished row (also from the watchdog with an over-cap row). `ds` is the dataset's entry of params.json
    plus the paths `dir`, `corpus` and the vector files."""
    emit = hostjob.emit_with_cell_fields(emit, None)  # the cell's cores and CPU quota on every row (mmdbbench#754)
    cls, config = split_workload(cell["workload"])
    if cell["durability_class"] != bc.NO_CLASS and cell["durability_class"] != eng.durability:
        raise ValueError(
            f"the cell {core.cell_id(cell)} is in the class {cell['durability_class']!r} and its engine was opened in {eng.durability!r}"
        )
    eng.fresh = is_load(cell)
    if cls == "T08" and hasattr(eng, "preset_vector_effort"):
        eng.preset_vector_effort(store)  # before the open: a server then starts with it

    def body(row, on_cap):
        row["scored"] = bool(data.DATASETS[data.BY_SCALE[cell["scale"]]]["scored"])
        if is_load(cell):
            run_load(eng, cell, ds, run_dir, row, emit)
            row["outcome"] = "answered" if row["answer_ok"] else "wrong"
            return
        row["exec_t0"] = time.time()
        if cls in (
            "T02",
            "T08",
        ):  # before anything can fail: every row of the two classes says which sample it stands for
            row.update(sample_fields(ds["bindings"][cls], ds))
        if cls == "T08" and ds.get("hybrid"):  # and which passages its store holds
            row.update({"hybrid_" + k: ds["hybrid"][k] for k in data.SET_FIELDS})
        f = forms.get(cls, {})
        if not f.get("form"):
            row.update(
                {
                    "outcome": f.get("outcome", "not run"),
                    "error": f.get("error", "no form was qualified"),
                    "tried": f.get("tried"),
                    "metrics": {},
                }
            )
            return
        row.update({"form": f["form"], "form_outcome": f["outcome"], "load_mode": "bulk"})
        if needs_sets(
            cls, config
        ):  # the whole sets were compared by `qualify`: on this store and these params, or not at all
            if sets_stale(f, cls, config, ds, store):
                row.update(
                    {
                        "outcome": "error",
                        "error": "the whole match sets of this class were not compared on this store with these params: run `qualify` again",
                        "metrics": {},
                    }
                )
                return
            sets = f.get("sets") or {}
            row.update(
                {
                    "sets_checked": sets.get("n", 0),
                    "sets_checked_in": "qualify",
                    "sets_checked_sha256": sets.get("sha256"),
                }
            )
        else:
            row["sets_checked"] = 0
        if cls in ("T02", "T08"):
            core.publish_cap_row(
                row
            )  # untimed, once: the row that the driver completes if it ends the cell at its limit
        if cls in CHANGES:
            run_change(eng, cell, f["form"], ds, row, on_cap)
        elif cls in WRITE:
            run_insert(eng, cell, f["form"], ds, row, on_cap)
        else:
            if cls == "T08":
                try:
                    attach_vectors(eng, ds, store)
                except data.VectorsMissing as e:
                    row.update({"outcome": "not run", "error": str(e), "metrics": {}})
                    return
            run_query(eng, cell, f["form"], ds, row, on_cap, run_dir, runs_dir)
        row["outcome"] = f["outcome"] if row["answer_ok"] else "wrong"

    if is_load(cell) or is_write(
        cell
    ):  # the load has its own limit (core.load_cap_s) and the write cells stay as they are
        return tcells.run_envelope(cell, eng, store, run_dir, claim_cpus, emit, is_write(cell), body, harness=HARNESS)
    return tcells.run_limited(cell, eng, store, run_dir, claim_cpus, emit, False, body, harness=HARNESS)


def attach_vectors(eng, ds, store):
    """The cell's side of T08: read the vectors (numpy, for the check and the query vectors) and take the store as the load built it (`adopt_vectors`). The vectors, their index and
    the search effort are part of the store and are never built, loaded into the engine or chosen here. Without the vectors (no converted files in the data root, or a store
    loaded without them) the cell is `not run` with the reason, never `cannot express`. The ids and the matrix are those of the T08 set (`data.hybrid_view`); a store
    that was built from another set is refused."""
    if not eng.has_vectors():
        eng.vector_top(
            [0.0] * 8, 1
        )  # an adapter that knows why its engine has no vector search says it here (`NotImplementedError` with its reason)
        raise NotImplementedError(
            "this adapter has no vector index: the engine's documented language has no vector top-k here"
        )
    if (
        not ds.get("vectors")
        or not os.path.exists(ds["vectors"]["corpus"])
        or not os.path.exists(ds["vectors"]["queries"])
    ):
        raise data.VectorsMissing(
            "the data root has no converted vector files (`vectors/corpus.f32` and `vectors/queries.f32`, PREREG section 2) for the hybrid class: the BGE-base-en-v1.5 vectors are not converted yet"
        )
    ds = data.hybrid_view(ds)
    want = ds["vectors"].get("passage_set")
    state = os.path.join(store, data.VECTORS_VERSION_FILE)
    if want and os.path.exists(state):  # a store without the file is `not run`, said by `adopt_vectors`
        with open(state) as fh:
            built = json.load(fh).get("passage_set")
        if built != want:
            raise RuntimeError(
                f"the hybrid store was built from another passage set ({built}) than this study's ({want})"
            )
    dim = ds["vectors"]["dim"]
    ids = [i for _, i, _, _ in data.iter_corpus(ds["corpus"])]
    matrix = data.read_f32(ds["vectors"]["corpus"], dim, np=True)
    if want and (len(ids), data.sample_sha256(ids), len(matrix)) != (
        want["passages"],
        want["ids_sha256"],
        want["passages"],
    ):
        raise RuntimeError("the files of the passage set are not the ones that params.json records")
    eng.qvecs = data.read_f32(ds["vectors"]["queries"], dim, np=True)
    eng.adopt_vectors(ids, matrix, store)


# ---------------------------------------------------------------- qualify: pick the form of each class, untimed


def qualify_class(eng, cls, ds, classify, store=None):
    """Try the engine's forms of one class in order on the first binding (a query class) or on documents outside the timed set (a write cell); the first with a
    right answer wins (`answered` for the first form, `rewrite` for a later one). Returns {"form", "outcome"} or {"outcome", "error", "tried"}.
    A term class of the aligned configuration then has the whole sets of its sample compared (`check_whole_sets`): a set that differs refuses the class (`wrong`, no form);
    the record of the comparison (`sets`) carries a hash of the store's load and the params.
    `classify(exc)` names an error (`syntax` or `error`)."""
    config = eng.config
    tried, kinds, last = [], set(), None
    for k, form in enumerate(forms_of(eng, cls)):
        try:
            core.arm_query(cls, form, eng, tried)  # the cap of one query, seen from outside the process (#846)
            if form != "hybrid" and not hasattr(eng, form):
                raise NotImplementedError(f"the engine class has no form {form}")
            if cls in CHANGES:
                x = ds["change_docs"][-1 - k - 3 * CHANGES.index(cls)]  # loaded documents outside the timed ones
                eng.settle()
                had = x["id"] in finds(eng, x["old"])  # else the check after the change would prove nothing
                getattr(eng, form)(x)
                ok, note = had and not unchanged(eng, cls, [x]), "" if had else "the old word did not find the document"
            elif cls in WRITE:
                docs = ds["insert_docs"]
                x = docs[
                    -1 - k - 3 * WRITE.index(cls)
                ]  # a document of its own per class, so that a marker is in the qualify copy once
                getattr(eng, form)([x] if cls == INSERT_BATCH else x)
                ok, note = not visible(eng, [x]), ""
            else:
                b = ds["bindings"][cls][0]
                if cls == "T08":
                    attach_vectors(eng, ds, store)
                r = call_form(eng, form, b)
                ok, note = len(set(r["ids"])) == len(r["ids"]) <= b["k"], f"{len(r['ids'])} ids"
                e = ds["expected"].get(cls, [])
                if ok and config == "aligned" and e and cls != "T08":
                    ok = eng.count_hits(b) == e[0]["total"]
                    note += f", {eng.count_hits(b)} matching documents"
            tried.append({"form": form, "status": "ok" if ok else "wrong", "note": note})
            if ok:
                won = {"form": form, "outcome": "answered" if k == 0 else "rewrite", "tried": tried}
                if needs_sets(cls, config) and ds["expected"].get(cls):
                    binds, exp = ds["bindings"][cls], ds["expected"][cls]
                    bad, n = check_whole_sets(
                        eng,
                        cls,
                        binds,
                        exp,
                        ds["profile_params"]["sample"],
                        form,
                        tried,
                        core.cell_limit_s(ds["scale"]),
                    )
                    if bad:
                        tried[-1].update({"status": "wrong", "note": bad})
                        return {"outcome": "wrong", "error": bad, "tried": tried}
                    won["sets"] = {"n": n, "sha256": data.sets_sha256(store, form, binds, exp)}
                return won
            kinds.add("wrong")
        except data.VectorsMissing as e:
            tried.append({"form": form, "status": "not run", "error": str(e)[:400]})
            kinds.add("not run")
            last = str(e)[:400]
        except NotImplementedError as e:
            tried.append({"form": form, "status": "error", "error": f"{type(e).__name__}: {e}"[:400]})
            kinds.add("syntax")
            last = str(e)[:400]
        except Exception as e:
            err = f"{type(e).__name__}: {e}"[:500]
            status = core.stopped_outcome(fallback="error")
            tried.append({"form": form, "status": status, "error": err})
            if status == "out of memory":  # its server is gone, or a process of its own was killed: the query ends here
                return {"outcome": status, "error": err, "tried": tried}
            kinds.add(classify(e))
            last = err
        finally:
            core.disarm_query()
    outcome = (
        "wrong"
        if "wrong" in kinds
        else ("not run" if kinds == {"not run"} else ("cannot express" if kinds == {"syntax"} else "error"))
    )
    return {"outcome": outcome, "error": last, "tried": tried}


def capability_rows(eng):
    """One entry per capability: status works, cannot or error with the statement tried (never timed)."""
    out = {}
    for cap in CAPABILITIES:
        try:
            out[cap] = {"status": "works", "statement": getattr(eng, "cap_" + cap)()}
        except NotImplementedError as e:
            out[cap] = {"status": "cannot", "error": str(e)[:400]}
        except Exception as e:
            out[cap] = {
                "status": "error" if not eng.is_syntax_error(e) else "cannot",
                "error": f"{type(e).__name__}: {e}"[:400],
            }
    return out
