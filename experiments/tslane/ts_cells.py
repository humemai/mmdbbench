"""The cells of the time-series lane (design 3.8: TSBS `devops`, the 15 query types whole, and the load) as data, and the executor of one run.

A cell is (backend, lane, scale, workload, durability class), the key format of the table lanes (`tl_core.cell_id`). The workload of a query cell is the TSBS
id (`single-groupby-1-1-1`, ...). The load is two workloads that are never merged (design 3.0, "Ingest modes for the initial load"):

  ingest-bulk   the engine's documented bulk path, once, in the setting that path uses (read back onto the row; the row says the path takes no class)
  ingest-txn    batches through the normal write path, at both durability classes (`relaxed` and `strict`), the class read back from the engine onto the row

Queries have no class (`-`). The logical definitions below are the design page's own words; a definition the page leaves open is marked `question` and is
listed in the pull request, not decided silently.
"""
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "tablelanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import ts_data as data  # noqa: E402
import tl_cells as tcells  # noqa: E402
import tl_core as core  # noqa: E402

HARNESS = "tslane/1"
LANE_QUERY, LANE_INGEST = "ts_query", "ts_ingest"
INGEST_CAP_S = 3600        # one load; the cap of a query execution is the shared 300 s (core.CAP_S). Equal for every engine; a decision to confirm (PREREG section 11)
BULK, TXN = "ingest-bulk", "ingest-txn"
MODES = {BULK: "bulk", TXN: "transactional"}
TIER = {1: "A (recency), D (the query)", 2: "A (shape), D", 3: "D", 4: "A (breadth), D", 5: "D", 6: "D, design only"}
LOGICAL = {   # design 3.8 table, one row per TSBS id, in the TSBS words
    "single-groupby-1-1-1": "maximum of 1 cpu reading per minute for 1 random host over 1 hour",
    "single-groupby-1-1-12": "maximum of 1 cpu reading per minute for 1 random host over 12 hours",
    "single-groupby-1-8-1": "maximum of 1 cpu reading per minute for 8 random hosts over 1 hour",
    "single-groupby-5-1-1": "maximum of 5 cpu readings per minute for 1 random host over 1 hour",
    "single-groupby-5-1-12": "maximum of 5 cpu readings per minute for 1 random host over 12 hours",
    "single-groupby-5-8-1": "maximum of 5 cpu readings per minute for 8 random hosts over 1 hour",
    "cpu-max-all-1": "maximum of all 10 cpu readings per hour for 1 random host over 8 hours",
    "cpu-max-all-8": "maximum of all 10 cpu readings per hour for 8 random hosts over 8 hours",
    "double-groupby-1": "average of 1 cpu reading per host and hour over all hosts for 24 hours",
    "double-groupby-5": "average of 5 cpu readings per host and hour over all hosts for 24 hours",
    "double-groupby-all": "average of all 10 cpu readings per host and hour over all hosts for 24 hours",
    "high-cpu-all": "all cpu readings with usage_user above 90 over all hosts in a 12 hour window",
    "high-cpu-1": "all cpu readings with usage_user above 90 of 1 random host in a 12 hour window",
    "lastpoint": "the last cpu reading of each host",
    "groupby-orderby-limit": "the last 5 per-minute maxima of usage_user over all hosts before a random end time",
}
COMPARE = {"ordered": "rows in order; raw readings and times exact, averages within a relative 1e-8", "set": "rows by their key columns; readings exact, averages within a relative 1e-8"}
# what the design leaves open or leaves to the generator, decided here and listed in the pull request
QUESTIONS = {
    "single-groupby-1-1-1": "the window start is a multiple of the log interval after the start of the data; the readings are a seeded choice of the 10 cpu readings; buckets are epoch-aligned minutes",
    "high-cpu-all": "the answer columns are hostname, time and the 10 cpu readings (the tag columns other than hostname are not part of the answer); the order is not part of the answer",
    "lastpoint": "the answer columns are hostname, time and the 10 cpu readings; the order is not part of the answer; there is one binding (the query has no parameters)",
    "groupby-orderby-limit": "the end time is a seeded multiple of the log interval at least 5 buckets after the start of the data",
    "double-groupby-1": "the 24 hour window is the whole of the small size (one day); the order within a bucket is not part of the answer",
}

CELLS = []
for _q, _s in data.QUERIES.items():
    CELLS.append((_q, LANE_QUERY, "read", _q, LOGICAL[_q], COMPARE[_s["compare"]], TIER[_s["group"]], QUESTIONS.get(_q)))
CELLS += [
    (BULK, LANE_INGEST, "write", "load, bulk", "load the generated data through the engine's documented bulk path, indexes included in the time",
     "state: row count and an order-independent row hash per table equal the manifest's", "D", "the path of each engine is named on its row; the read cells run on this state"),
    (TXN, LANE_INGEST, "write", "load, transactional", "load the same data in transactions of 10,000 points through the normal write path, indexes maintained",
     "state: the same count and hash per table", "D", "the batch size is TSBS's loader default; the indexes exist before the load (maintained by each insert) so that their cost is inside the time"),
]
BY_ID = {c[0]: dict(zip(("id", "lane", "kind", "name", "logical", "compare", "tier", "question"), c)) for c in CELLS}
QUERIES = data.QUERY_IDS
INGEST = [BULK, TXN]
WRITES = set(INGEST)


def scale_name(profile):
    return f"devops_{profile}"


def cell_list(backends, scale, durabilities=("relaxed", "strict")):
    out = []
    for b in backends:
        for w in QUERIES:
            out.append({"backend": b, "lane": LANE_QUERY, "scale": scale, "workload": w, "durability_class": "-"})
        out.append({"backend": b, "lane": LANE_INGEST, "scale": scale, "workload": BULK, "durability_class": "-"})
        for d in durabilities:
            out.append({"backend": b, "lane": LANE_INGEST, "scale": scale, "workload": TXN, "durability_class": d})
    return out


def is_write(cell):
    return cell["workload"] in WRITES


def forms_of(eng, wl):
    return eng.FORMS.get(wl, ["sql"])


def call(eng, form, qid, binding):
    return getattr(eng, form)(qid, binding)


# ---------------------------------------------------------------- the queries

def run_query(eng, cell, form, params, golden, row, on_cap, cap_s=core.CAP_S, w=core.W_TIMED):
    """One cold execution of every binding (answers checked, median printed as `cold_ms`), then W timed executions of every binding; the figure is the
    median over all timed executions (the table lanes' OLAP run)."""
    q = cell["workload"]
    spec = data.QUERIES[q]
    binds, exp = params[q], golden[q]

    def one(b):
        with tcells.Watchdog(cap_s, lambda: on_cap and on_cap(time.perf_counter())):
            t0 = time.perf_counter()
            r = call(eng, form, q, b)
            return r, time.perf_counter() - t0

    def ok(r, e):
        return data.equal(r, e, spec["compare"], spec["key"])

    cold, ok_cold = [], True
    for b, e in zip(binds, exp):
        r, dt = one(b)
        cold.append(dt)
        ok_cold &= ok(r, e)
    reps = 1 if max(cold) > core.COLD_REDUCE_S else w
    times, ok_last, rows_n = [], True, []
    for _ in range(reps):
        res = []
        for b in binds:
            r, dt = one(b)
            times.append(dt * 1000)
            res.append(r)
        ok_last = all(ok(r, e) for r, e in zip(res, exp))
        rows_n = [len(r) for r in res]
    row.update({"iters": len(times), "bindings": len(binds), "w_reduced": reps != w, "cold_ms": statistics.median(cold) * 1000, "answer_ok": bool(ok_last),
                "answer_cold_ok": bool(ok_cold), "answer_rows": rows_n, "metrics": {"median_ms": statistics.median(times)}, "median_ms": statistics.median(times),
                "min_ms": min(times), "max_ms": max(times)})
    return row


# ---------------------------------------------------------------- the load

def run_ingest(eng, cell, params, run_dir, files, profile, row, emit):
    """One load into an empty database. The file is read and batched before the clock (as the 26.12 lane), so are the schema and, for a bulk path that reads
    a file, that file. The clock covers the inserts or the bulk path and the index build. After it: the counts of the tables against the manifest."""
    mode = MODES[cell["workload"]]
    batch = data.PROFILES[profile]["batch_points"]
    prep = data.prepare_batches(files, batch)
    schema, batches, counts = prep
    os.makedirs(run_dir, exist_ok=True)
    row["bulk_prepare_s"] = eng.bulk_prepare(prep, run_dir) if mode == "bulk" else 0.0
    eng.create_schema(schema, with_indexes=(mode == "transactional"))
    row["exec_t0"] = time.time()

    def fire(now):
        row.update({"outcome": "over cap", "cap_s": INGEST_CAP_S, "error": f"the load passed the cap of {INGEST_CAP_S} s; the run was stopped", "valid": True, "metrics": {},
                    "lower_bound_s": INGEST_CAP_S})
        emit(row, hard=True)

    with tcells.Watchdog(INGEST_CAP_S, lambda: fire(time.perf_counter())):
        t0 = time.perf_counter()
        info = eng.ingest(prep, mode, run_dir)
        dt = time.perf_counter() - t0
    got = eng.counts()
    want = {m: t["rows"] for m, t in params["tables"].items()}
    ok = got == want
    n = sum(counts.values())
    row.update({"ingest_mode": mode, "points": n, "batch_points": batch if mode == "transactional" else None, "batches": info.get("batches"), "ingest_path": info.get("path"),
                "index_build_s": info.get("index_build_s"), "ingest_s": dt, "points_per_s": n / dt if dt > 0 else None, "answer_ok": bool(ok),
                "answer_note": "" if ok else f"table counts {got} differ from the manifest's {want}", "metrics": {"ingest_s": dt}, "median_ms": dt * 1000,
                "durability_readback": eng.durability_readback(), "durability_flag": eng.class_flag()})
    if mode == "bulk":
        row["durability_note"] = "the bulk path takes no durability class: it ran in the engine's relaxed setting, read back in `durability_readback`"
    return row


def execute(cell, eng, store, run_dir, forms, params, golden, files, profile, claim_cpus, emit):
    """Run one cell once; `emit(row, hard)` receives the finished row (also from the watchdog with an over-cap row)."""
    wl = cell["workload"]
    eng.fresh = is_write(cell)
    eng.fields = params["cpu_fields"]

    def body(row, on_cap):
        row["generator_kind"] = params.get("generator", {}).get("kind")
        row["scan"] = wl in eng.SCAN_CELLS
        if is_write(cell):
            run_ingest(eng, cell, params, run_dir, files, profile, row, emit)
            row["outcome"] = "answered" if row["answer_ok"] else "wrong"
            return
        row["exec_t0"] = time.time()
        f = forms.get(wl, {})
        if not f.get("form"):
            row.update({"outcome": f.get("outcome", "not run"), "error": f.get("error", "no form was qualified"), "tried": f.get("tried"), "metrics": {}})
            return
        row.update({"form": f["form"], "form_outcome": f["outcome"], "load_mode": "bulk"})
        run_query(eng, cell, f["form"], params, golden, row, on_cap)
        row["outcome"] = f["outcome"] if row["answer_ok"] else "wrong"

    return tcells.run_envelope(cell, eng, store, run_dir, claim_cpus, emit, is_write(cell), body, harness=HARNESS)


# ---------------------------------------------------------------- qualify: pick the form of each query, untimed

def qualify_query(eng, q, params, golden, classify):
    """Try the engine's forms of one query in order on the first binding; the first with a right answer wins (`answered` for the first form, `rewrite` for
    a later one). Returns {"form", "outcome"} or {"outcome", "error", "tried"}. `classify(exc)` names an error (`syntax` or `error`)."""
    spec = data.QUERIES[q]
    tried, kinds, last = [], set(), None
    for k, form in enumerate(forms_of(eng, q)):
        try:
            if not hasattr(eng, form):
                raise NotImplementedError(f"the engine class has no form {form}")
            r = call(eng, form, q, params[q][0])
            ok = data.equal(r, golden[q][0], spec["compare"], spec["key"])
            tried.append({"form": form, "status": "ok" if ok else "wrong", "rows": len(r)})
            if ok:
                return {"form": form, "outcome": "answered" if k == 0 else "rewrite", "tried": tried}
            kinds.add("wrong")
        except NotImplementedError as e:
            tried.append({"form": form, "status": "error", "error": f"{type(e).__name__}: {e}"[:400]})
            kinds.add("syntax")
            last = str(e)[:400]
        except Exception as e:
            err = f"{type(e).__name__}: {e}"[:500]
            tried.append({"form": form, "status": "error", "error": err})
            kinds.add(classify(e))
            last = err
    outcome = "wrong" if "wrong" in kinds else ("cannot express" if kinds == {"syntax"} else "error")
    return {"outcome": outcome, "error": last, "tried": tried}


def qualify_modes(make_engine, files, profile, tables, work_dir):
    """The state of the two ingest modes is the same (design 3.0): load into a fresh database in each mode, then compare per table the count and the
    order-independent row hash with the manifest's. Untimed; returns {mode: {"digests", "equal"}, "modes_equal"}."""
    prep = data.prepare_batches(files, data.PROFILES[profile]["batch_points"])
    out = {}
    for mode in ("bulk", "transactional"):
        eng = make_engine("strict" if mode == "transactional" else "relaxed")
        eng.fresh = True
        d = os.path.join(work_dir, "modes-" + mode)
        eng.open(None, d, True)
        try:
            if mode == "bulk":
                eng.bulk_prepare(prep, d)
            eng.create_schema(prep[0], with_indexes=(mode == "transactional"))
            eng.ingest(prep, mode, d)
            dig = eng.state_digests()
        finally:
            eng.close()
        out[mode] = {"digests": dig, "equal_to_manifest": dig == {m: {"rows": t["rows"], "row_hash": t["row_hash"]} for m, t in tables.items()}}
    out["modes_equal"] = out["bulk"]["digests"] == out["transactional"]["digests"]
    return out
