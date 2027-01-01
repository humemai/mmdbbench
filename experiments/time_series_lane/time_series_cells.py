"""The cells of the time-series lane (design 3.8: TSBS `devops`, the 15 query types whole, and the load) as data, and the executor of one run.

A cell is (backend, lane, scale, workload, durability class), the key format of the table lanes (`table_core.cell_id`). The workload of a query cell is the TSBS
id (`single-groupby-1-1-1`, ...). The load is one workload (design 3.0, "One load path for the initial load"):

  bulk-load   the engine's documented bulk path, once, with the engine configured in its class explicitly (the setting is read back onto the row)

The other write cell is `append` (humemai/mmdbbench#908): the next readings in small transactions on the loaded store, class `bounded` only.

The load (the ingest) is registered in the class `bounded` (design 3.0) and, at the small size, once more in the class
`strict`: the check cell `bulk-load@strict`, in the mixed pass beside its `@bounded` twin. An engine flagged `stricter` has only the one cell.
Queries have no class (`-`). The logical definitions below are the design page's own words; a definition the page leaves open is marked `question` and is
listed in the pull request, not decided silently.
"""

import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bounded_class as bc  # noqa: E402

import time_series_data as data  # noqa: E402
import table_cells as tcells  # noqa: E402
import table_core as core  # noqa: E402
import client_runner  # noqa: E402
import hostjob  # noqa: E402
import humemdb_engine  # noqa: E402
import memory_peak  # noqa: E402

HARNESS = "time_series_lane/1"
LANE_QUERY, LANE_INGEST = "time_series_query", "time_series_load"
LANE_WRITE = "time_series_write"
APPEND = "append"
APPEND_BUDGET_S = 60  # of timed work; the number of steps is at most the profile's `append_steps`, 1,000 at every size
# the engines of the pass (config.env TS_BACKENDS): the ones whose class has a write form; no other engine is scheduled for the cell
APPEND_ENGINES = (
    "arcadedb_embedded",
    "arcadedb_embedded_native",
    "arcadedb_server",
    "arcadedb_server_native",
    "arangodb",
    "surrealdb_embedded",
    "surrealdb_server",
    "humemdb",
    "humemdb_server",
    "sqlite",
    "duckdb",
    "timescaledb",
)
BULK = "bulk-load"
TIER = {
    1: "measured (recency), designed (the query)",
    2: "measured (shape), designed",
    3: "designed",
    4: "measured (breadth), designed",
    5: "designed",
    6: "designed, design only",
}
LOGICAL = {  # design 3.8 table, one row per TSBS id, in the TSBS words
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
COMPARE = {
    "ordered": "rows in order; raw readings and times exact, averages within a relative 1e-8",
    "set": "rows by their key columns; readings exact, averages within a relative 1e-8",
}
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
    CELLS.append(
        (_q, LANE_QUERY, "read", _q, LOGICAL[_q], COMPARE[_s["compare"]], TIER[_s["group"]], QUESTIONS.get(_q))
    )
CELLS += [
    (
        BULK,
        LANE_INGEST,
        "write",
        "load, bulk",
        "load the generated data through the engine's documented bulk path, indexes included in the time",
        "state: row count and an order-independent row hash per table equal the manifest's",
        "designed",
        "the path of each engine is named on its row; the read cells run on this state",
    ),
    (
        APPEND,
        LANE_WRITE,
        "write",
        "append, one time step per transaction",
        "add the readings of all hosts at the next time step, for every measurement, one step after another on the loaded store",
        "state: the row count per table, and the newest point of each host equals the last one added",
        "designed",
        "the form of each engine is named on its row",
    ),
]
BY_ID = {
    c[0]: dict(zip(("id", "lane", "kind", "name", "logical", "compare", "evidence", "question"), c)) for c in CELLS
}
QUERIES = data.QUERY_IDS
INGEST = [BULK]
WRITES = {BULK, APPEND}


def scale_name(profile):
    return f"devops_{profile}"


CHECK_REPS = 3  # repetitions of the `strict` check cell under the `solo` command
CHECK_SCALES = tuple(
    scale_name(p) for p in ("small", "smoke", "micro")
)  # the small size and the two test profiles; a large profile has no check cell


def check_cell_applies(backend, scale):
    """The `strict` check cell: at the small size, for an engine that has a setting that loosens the commit (a `stricter` engine has only the one cell)."""
    return scale in CHECK_SCALES and bc.has_check_cell(data.ENGINE_DESIGN_ROW.get(backend))


def is_check_cell(cell):
    """A cell or a row of the `strict` class."""
    return cell.get("durability_class") == bc.STRICT


def with_client_cells(cell):
    """A query or append cell, and the same with each client count (`client_runner.CLIENT_COUNTS`, #1065) for throughput. A load runs with no client count."""
    return [cell] + [
        {**cell, "workload": client_runner.with_clients(cell["workload"], n)} for n in client_runner.CLIENT_COUNTS
    ]


def base_workload(cell):
    """The query or write of a cell without the client count of its workload id (`lastpoint.4clients` is `lastpoint`): forms, bindings and answers are by it."""
    return client_runner.split(cell["workload"])[0]


def cell_list(backends, scale):
    out = []
    for b in backends:
        for w in QUERIES:
            out += with_client_cells(
                {"backend": b, "lane": LANE_QUERY, "scale": scale, "workload": w, "durability_class": "-"}
            )
        out.append(
            {"backend": b, "lane": LANE_INGEST, "scale": scale, "workload": BULK, "durability_class": bc.BOUNDED}
        )
        if check_cell_applies(b, scale):
            out.append(
                {"backend": b, "lane": LANE_INGEST, "scale": scale, "workload": BULK, "durability_class": bc.STRICT}
            )
        if b in APPEND_ENGINES:
            out += with_client_cells(
                {"backend": b, "lane": LANE_WRITE, "scale": scale, "workload": APPEND, "durability_class": bc.BOUNDED}
            )
    return out


def is_write(cell):
    return base_workload(cell) in WRITES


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
            memory_peak.call_mark("start")
            t0 = time.perf_counter()
            r = call(eng, form, q, b)
            dt = time.perf_counter() - t0
            memory_peak.call_mark("end")
            return r, dt

    def ok(r, e):
        return data.equal(r, e, spec["compare"], spec["key"])

    cold, ok_cold = [], True
    for b, e in zip(binds, exp):
        r, dt = one(b)
        cold.append(dt)
        ok_cold &= ok(r, e)
    memory_peak.count_calls()  # the cold pass is over: the timed executions are the CPU figure
    humemdb_engine.watch(eng)
    reps = 1 if max(cold) > core.COLD_REDUCE_S else w
    times, ok_last, rows_n = [], True, []
    for _ in range(reps):
        res = []
        for b in binds:
            r, dt = one(b)
            times.append(dt * 1000)
            res.append(r)
        ok_last &= all(ok(r, e) for r, e in zip(res, exp))  # every timed repetition, not the last (#878)
        rows_n = [len(r) for r in res]
    humemdb_engine.stop(eng, row)
    row.update(
        {
            "iters": len(times),
            "bindings": len(binds),
            "w_reduced": reps != w,
            "cold_ms": statistics.median(cold) * 1000,
            "answer_ok": bool(ok_last and ok_cold),  # the cold answer and every timed repetition (#878)
            "answer_cold_ok": bool(ok_cold),
            "answer_rows": rows_n,
            "metrics": {"median_ms": statistics.median(times)},
            "median_ms": statistics.median(times),
            **client_runner.tail_fields(times),
            "min_ms": min(times),
            "max_ms": max(times),
        }
    )
    return row


def run_query_clients(eng, cell, form, params, golden, row, on_cap):
    """A query with several clients at the same time: its bindings are dealt to the clients in turn, each client warms up on its share and goes round it for the
    run time, and every distinct answer is checked after the clock."""
    q, clients = client_runner.split(cell["workload"])
    spec = data.QUERIES[q]
    binds, exp = params[q], golden[q]
    eng.client_count = clients  # DuckDB divides the memory of the cell between client processes
    mode, opener = client_runner.form_opener(eng, "time_series_engines", form, q, False, call=call)
    client_runner.announce(row, clients, mode)
    try:
        many = client_runner.run_reads(opener, [(q, b) for b in binds], mode, clients)
    except tcells.OpOverCap:
        if on_cap:
            on_cap(time.perf_counter())  # the lane's own over-cap row
        raise
    got = many["warm_answers"] + many["answers"]
    bad = sorted({i for i, r in got if not data.equal(r, exp[i], spec["compare"], spec["key"])})
    note = f"the answers of {len(bad)} bindings differ from the expected result, first {bad[0]}" if bad else ""
    row.update(
        {
            "bindings": len(binds),
            "bindings_checked": len({i for i, _ in got}),
            "warm_ops": many["warm_ops"],
            **client_runner.row_fields(many, mode, eng.klass == "in-process", not bad, note),
        }
    )
    return row


# ---------------------------------------------------------------- the load


def run_ingest(eng, cell, params, run_dir, files, profile, row, emit):
    """One load into an empty database. The file is read and batched before the clock (as the 26.12 lane), so are the schema and, for a bulk path that reads
    a file, that file. The clock covers the inserts or the bulk path and the index build. After it: the counts of the tables against the manifest."""
    batch = data.PROFILES[profile]["batch_points"]
    prep = data.prepare_batches(files, batch)
    schema, batches, counts = prep
    os.makedirs(run_dir, exist_ok=True)
    row["bulk_prepare_s"] = eng.bulk_prepare(prep, run_dir)
    eng.create_schema(schema, with_indexes=False)
    cap = core.load_cap_s(scale_name(profile))  # by size, equal for every engine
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
        info = eng.ingest(prep, run_dir)
        dt = time.perf_counter() - t0
    got = eng.counts()
    want = {m: t["rows"] for m, t in params["tables"].items()}
    ok = got == want
    n = sum(counts.values())
    row.update(
        {
            "points": n,
            "batches": info.get("batches"),
            "ingest_path": info.get("path"),
            "index_build_s": info.get("index_build_s"),
            "ingest_s": dt,
            "points_per_s": n / dt if dt > 0 else None,
            "answer_ok": bool(ok),
            "answer_note": "" if ok else f"table counts {got} differ from the manifest's {want}",
            "metrics": {"ingest_s": dt},
            "median_ms": dt * 1000,
            "durability_readback": eng.durability_readback(),
            "durability_flag": eng.class_flag(),
        }
    )
    row["durability_note"] = (
        f"the bulk path commits as its documented form does (`ingest_path`). The class asked for is `{eng.durability}`; the setting the engine ran in is "
        "read back in `durability_readback`, and `durability_flag` says when it is stricter"
    )
    return row


def check_appended(eng, schema, params, done):
    """The state after an append, against the load and the steps that were added (`done`, in time order): the count of every table and the newest point of every
    host, compared by value. Returns what differs."""
    got = eng.counts()
    want = {m: t["rows"] + sum(len(s[m]) for s in done) for m, t in params["tables"].items()}
    bad = [] if got == want else [f"table counts {got}, wanted {want}"]
    for m, rows in done[-1].items():
        newest = eng.newest(m, rows[0][len(schema.m[m][0])])
        if data.rows_digest(newest) != data.rows_digest(rows):
            bad.append(
                f"{m}: the newest points differ from the last step added ({len(newest)} rows, wanted {len(rows)})"
            )
    return bad


def run_append_clients(eng, clients, params, files, profile, row, on_cap):
    """The append with several clients at the same time: the next time steps are dealt to the clients in turn, so each step is added once and commits may finish
    out of time order. The warm-up steps are the file's first `append_warm`; the window ends after the run time or when the steps are used up. A step that the
    engine refuses as a write conflict is sent again; an engine whose step is not atomic says no conflict, so no half of a step is sent twice."""
    schema, steps = data.read_steps(files)
    w = data.PROFILES[profile]["append_warm"]
    if len(steps) <= w:
        raise ValueError(f"the append file has {len(steps)} time steps and the warm-up alone takes {w}")
    eng.schema = schema
    eng.client_count = clients
    mode, opener = client_runner.form_opener(eng, "time_series_engines", "append_step", APPEND, True)
    client_runner.announce(row, clients, mode)
    try:
        many = client_runner.run(
            opener,
            [(s,) for s in steps[:w]],
            [(s,) for s in steps[w:]],
            mode,
            cap=True,
            clients=clients,
            one_pass=False,
            once=True,
        )
    except tcells.OpOverCap:
        if on_cap:
            on_cap(time.perf_counter())
        raise
    added = [s for s, n in zip(steps[w:], many["runs"]) if n]
    bad = check_appended(eng, schema, params, steps[:w] + added)
    points = sum(len(r) for s in added for r in s.values())
    fields = client_runner.row_fields(many, mode, eng.klass == "in-process", not bad, "; ".join(bad)[:600])
    row.update(
        {
            "warm_ops": many["warm_ops"],
            "points_per_step": points // len(added) if added else None,
            "steps_used_up": len(added) == len(steps) - w,
            "append_form": eng.APPEND_FORM,
            "append_atomic": eng.APPEND_ATOMIC,
            "durability_readback": eng.durability_readback(),
            **fields,
        }
    )
    if bad:
        row["metrics"] = {}
        for k in ("median_ms", "p95_ms", "p99_ms", "total_s", "ops_per_s"):
            row.pop(k, None)
    else:
        row["points_per_s"] = points / many["wall_s"] if many["wall_s"] > 0 else None
    return row


def run_append(eng, params, files, profile, row, on_cap, cap_s=core.CAP_S, budget_s=APPEND_BUDGET_S):
    """The next time steps on a copy of the loaded store, one transaction each, one client. The file is read before the clock; the first `append_warm` steps are
    not timed; the timed part ends with the file's steps or after `budget_s`. After the clock: the count of every table and the newest point of every host,
    compared by value. A failed check is `wrong` and the row carries no time."""
    schema, steps = data.read_steps(files)
    w = data.PROFILES[profile]["append_warm"]
    if len(steps) <= w:
        raise ValueError(f"the append file has {len(steps)} time steps and the warm-up alone takes {w}")
    eng.schema = schema

    def one(x):
        with tcells.Watchdog(cap_s, lambda: on_cap and on_cap(time.perf_counter())):
            t0 = time.perf_counter()
            eng.append_step(x)
            return (time.perf_counter() - t0) * 1000

    for x in steps[:w]:
        one(x)
    lat = []
    memory_peak.window_mark("start")  # the timed steps only, as the other timed loops (#901)
    t_all = time.perf_counter()
    for x in steps[w:]:
        lat.append(one(x))
        if time.perf_counter() - t_all >= budget_s:
            break
    wall = time.perf_counter() - t_all
    memory_peak.window_mark("end", len(lat))
    done = steps[: w + len(lat)]
    bad = check_appended(eng, schema, params, done)
    points = sum(len(r) for s in done[w:] for r in s.values())
    row.update(
        {
            "ops": len(lat),
            "warm_ops": w,
            "points_per_step": points // len(lat),
            "append_form": eng.APPEND_FORM,
            "append_atomic": eng.APPEND_ATOMIC,
            "durability_readback": eng.durability_readback(),
            "answer_ok": not bad,
            "answer_note": "; ".join(bad)[:600],
            "metrics": {},
        }
    )
    if not bad:
        ls = sorted(lat)
        med = statistics.median(lat)
        row.update(
            {
                "median_ms": med,
                **client_runner.tail_fields(ls),
                "total_s": wall,
                "points_per_s": points / wall,
                "metrics": {"median_ms": med},
            }
        )
    return row


def execute(cell, eng, store, run_dir, forms, params, golden, files, profile, claim_cpus, emit, append_files=()):
    """Run one cell once; `emit(row, hard)` receives the finished row (also from the watchdog with an over-cap row)."""
    emit = hostjob.emit_with_cell_fields(emit, None)  # the cell's cores and CPU quota on every row (mmdbbench#754)
    wl, clients = client_runner.split(cell["workload"])
    counted = client_runner.counted(cell["workload"])
    if cell["durability_class"] != bc.NO_CLASS and cell["durability_class"] != eng.durability:
        raise ValueError(
            f"the cell {core.cell_id(cell)} is in the class {cell['durability_class']!r} and its engine was opened in {eng.durability!r}"
        )
    eng.fresh = wl in INGEST  # `append` runs on a copy of the loaded store
    eng.fields = params["cpu_fields"]

    def body(row, on_cap):
        row["generator_kind"] = params.get("generator", {}).get("kind")
        row["scan"] = wl in eng.SCAN_CELLS
        if wl == APPEND:
            if not append_files:
                row.update({"outcome": "not run", "error": "the data root has no append file", "metrics": {}})
                return
            row.update({"exec_t0": time.time(), "load_path": "bulk"})
            if counted:
                run_append_clients(eng, clients, params, append_files, profile, row, on_cap)
            else:
                run_append(eng, params, append_files, profile, row, on_cap)
            row["outcome"] = "answered" if row["answer_ok"] else "wrong"
            return
        if is_write(cell):
            run_ingest(eng, cell, params, run_dir, files, profile, row, emit)
            row["outcome"] = "answered" if row["answer_ok"] else "wrong"
            return
        row["exec_t0"] = time.time()
        f = forms.get(wl, {})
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
        row.update({"form": f["form"], "form_outcome": f["outcome"], "load_path": "bulk"})
        if counted:
            run_query_clients(eng, cell, f["form"], params, golden, row, on_cap)
        else:
            run_query(eng, cell, f["form"], params, golden, row, on_cap)
        row["outcome"] = f["outcome"] if row["answer_ok"] else "wrong"

    return tcells.run_limited(cell, eng, store, run_dir, claim_cpus, emit, is_write(cell), body, harness=HARNESS)


# ---------------------------------------------------------------- qualify: pick the form of each query, untimed


def qualify_query(eng, q, params, golden, classify):
    """Try the engine's forms of one query in order on the first binding; the first with a right answer wins (`answered` for the first form, `rewrite` for
    a later one). Returns {"form", "outcome"} or {"outcome", "error", "tried"}. `classify(exc)` names an error (`syntax` or `error`)."""
    spec = data.QUERIES[q]
    tried, kinds, last = [], set(), None
    for k, form in enumerate(forms_of(eng, q)):
        try:
            core.arm_query(q, form, eng, tried)  # the cap of one query, seen from outside the process (#846)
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
            status = core.stopped_outcome(fallback="error")
            tried.append({"form": form, "status": status, "error": err})
            if status == "out of memory":  # its server is gone, or a process of its own was killed: the query ends here
                return {"outcome": status, "error": err, "tried": tried}
            kinds.add(classify(e))
            last = err
        finally:
            core.disarm_query()
    outcome = "wrong" if "wrong" in kinds else ("cannot express" if kinds == {"syntax"} else "error")
    return {"outcome": outcome, "error": last, "tried": tried}


def qualify_load(make_engine, files, profile, tables, work_dir):
    """The state of the bulk load is the manifest's (design 3.0, "One load path"): load into a fresh database by the documented bulk path, then compare per
    table the count and the order-independent row hash with the manifest's. Untimed; returns {"digests", "equal_to_manifest"}."""
    prep = data.prepare_batches(files, data.PROFILES[profile]["batch_points"])
    eng = make_engine(bc.DEFAULT_CLASS)
    eng.fresh = True
    d = os.path.join(work_dir, "load-check")
    eng.open(None, d, True)
    try:
        eng.bulk_prepare(prep, d)
        eng.create_schema(prep[0], with_indexes=False)
        eng.ingest(prep, d)
        dig = eng.state_digests()
    finally:
        eng.close()
    return {
        "digests": dig,
        "equal_to_manifest": dig == {m: {"rows": t["rows"], "row_hash": t["row_hash"]} for m, t in tables.items()},
    }
