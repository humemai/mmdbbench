"""The cells of the graph lanes (design 3.5) as data, and the executor of one run.

Two lanes share one kit and one set of data files (`graph_data`): graph OLTP (`graph_oltp`: point reads and short expansions, latency) and graph OLAP
(`graph_olap`: whole-graph counts and aggregations, time to answer). A cell is (backend, lane, scale, workload, durability class), the key format of the table
lanes (`table_core.cell_id`). The read cells have no durability class (`-`). The write cells of graph OLTP (`graph_writes`, G10 to G14, #896) run in the class
`bounded`, and G12 also once at `strict` for an engine that has a relaxed setting to compare with (the check cell).

The ids `G01` to `G09` are ours and sequential inside the lanes (docs/naming.md). Each cell is a SHAPE of a suite query, written in the logical words of
design 3.5 and run on the lane's five tables; the `suite` field names the suite ids the shape stands for once the pinned LDBC files are loaded (#340). None of G01 to
G14 is an LDBC SNB or LSQB query, and no figure of this kit is called an LDBC benchmark result. LSQB Q1 to Q9 itself (`LSQB1` to `LSQB9`, `graph_lsqb`) runs only on
an LSQB data root, which has its own schema and store.
"""

import os
import statistics
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bounded_class as bc  # noqa: E402

import graph_data as data  # noqa: E402
import graph_writes as writes  # noqa: E402
import table_cells as tcells  # noqa: E402
import table_core as core  # noqa: E402
import client_runner  # noqa: E402
import hostjob  # noqa: E402
import humemdb_engine  # noqa: E402
import memory_peak  # noqa: E402
import snb_data as sd  # noqa: E402

HARNESS = "graph_lanes/1"
LANE_OLTP, LANE_OLAP = "graph_oltp", "graph_olap"

# id, lane, name, logical definition, suite shape, evidence (design 3.5 table), parameters, oracle method
CELLS = [
    (
        "G01",
        LANE_OLTP,
        "friends of a person",
        "one person and its neighbours (1 hop): friend and friendship date, newest first, then id",
        "Interactive v1 IS3",
        "survey (neighbour lookup), measured (read share)",
        "person",
        "friends_of",
    ),
    (
        "G02",
        LANE_OLTP,
        "named persons within 3 hops",
        "the persons within 3 hops of a person with a given first name: id and distance, nearest first, then id, 20 at most",
        "Interactive v1 IC1",
        "designed",
        "person_name",
        "friends_within_3_named",
    ),
    (
        "G03",
        LANE_OLTP,
        "shortest path length",
        f"the length of the shortest path between two persons over friendships, searched to {data.MAX_DEPTH} hops, -1 when there is none",
        "Interactive v1 IC13",
        "survey",
        "pair",
        "shortest_path_length",
    ),
    (
        "G04",
        LANE_OLTP,
        "reachable within 4 hops",
        "how many persons are reachable from a person within 4 hops, the person excluded (a bounded variable-length pattern)",
        "none; IC1 is the nearest (design 8.2, question 5)",
        "survey, designed",
        "person",
        "reachable_within_4",
    ),
    (
        "G05",
        LANE_OLTP,
        "messages of the friends",
        "the 10 friends of a person with the most messages: friend and message count, most first, then id",
        "Interactive v1 IC3 to IC9 (aggregation over neighbours)",
        "designed",
        "person",
        "friend_message_counts",
    ),
    (
        "G06",
        LANE_OLAP,
        "triangles",
        "the number of triangles of the friendship graph (each counted once)",
        "LSQB Q1 to Q9 (a cyclic pattern)",
        "survey, designed",
        "none",
        "triangle_count",
    ),
    (
        "G07",
        LANE_OLAP,
        "two-hop paths",
        "the number of paths a-b-c over friendships with a different from c (a chain pattern)",
        "LSQB Q1 to Q9 (a chain pattern)",
        "survey, designed",
        "none",
        "two_hop_paths",
    ),
    (
        "G08",
        LANE_OLAP,
        "tag co-occurrence",
        "the 10 pairs of tags that occur together on the most messages: tag, tag, messages, most first, then the tags",
        "BI (aggregation over a pattern)",
        "designed",
        "none",
        "tag_cooccurrence_top",
    ),
    (
        "G09",
        LANE_OLAP,
        "messages per city",
        "per city: the persons that live there and the messages they wrote, by city",
        "BI (aggregation over the whole graph)",
        "designed",
        "none",
        "messages_per_city",
    ),
]
BY_ID = {c[0]: dict(zip(("id", "lane", "name", "logical", "suite", "evidence", "params", "oracle"), c)) for c in CELLS}
QUERIES = [c[0] for c in CELLS]
OLTP = [q for q in QUERIES if BY_ID[q]["lane"] == LANE_OLTP]
OLAP = [q for q in QUERIES if BY_ID[q]["lane"] == LANE_OLAP]
WRITES = set(writes.IDS)
for q_ in writes.IDS:
    BY_ID[q_] = {**writes.BY_ID[q_], "lane": LANE_OLTP}
LSQB = [
    f"LSQB{i}" for i in range(1, 10)
]  # the nine LSQB cells, only on an LSQB data root (`graph_lsqb`): never in the default cell list
for q_ in LSQB:
    BY_ID[q_] = {
        "id": q_,
        "lane": LANE_OLAP,
        "name": f"LSQB Q{q_[4:]}",
        "suite": f"LSQB Q{q_[4:]}",
        "params": "none",
    }
SNB_READS = sd.READS  # IC1 to IC14 and IS1 to IS7, only on an SNB data root (`graph_snb`), as INS1 to INS8 are
for q_ in sd.IDS:
    BY_ID[q_] = {
        "id": q_,
        "lane": LANE_OLTP,
        "name": f"LDBC SNB {q_}",
        "suite": f"LDBC SNB {q_}",
        "params": "published",
    }
WRITES |= set(sd.INS)
BI = [f"BI{i}" for i in range(1, 21)]  # LDBC SNB BI, only on an SNB BI data root (`graph_snb_bi`)
for q_ in BI:
    BY_ID[q_] = {
        "id": q_,
        "lane": LANE_OLAP,
        "name": f"LDBC SNB {q_}",
        "suite": f"LDBC SNB BI Q{q_[2:]}",
        "params": "published",
    }
ALL = (
    QUERIES + writes.IDS
)  # every cell of the two lanes; `QUERIES` are the reads, which have a binding and an expected answer


def scale_name(profile, suite="lanes"):
    return f"{ {'lsqb': 'lsqb', 'snb_bi': 'snbbi'}.get(suite, 'snb') }_{profile}"


def cell_list(backends, scale):
    """Every read cell per engine, then its write cells at `bounded` and the check cell at `strict`. An engine class without write operations has none; the
    `_nogav` arms of ArcadeDB have none either, because every ArcadeDB write cell already runs without the view (PREREG, #896)."""
    import graph_engines as ge  # here, not at the top: the engine modules import what imports this one

    out = []
    lsqb = scale.startswith("lsqb_")
    bi = scale.startswith("snbbi_")
    for b in backends:
        if scale.startswith("snbiv1_"):  # the reads, and the updates in the class `bounded`
            out += [
                {
                    "backend": b,
                    "lane": LANE_OLTP,
                    "scale": scale,
                    "workload": q,
                    "durability_class": bc.BOUNDED if q in sd.INS else bc.NO_CLASS,
                }
                for q in sd.IDS
            ]
            continue
        out += [
            {"backend": b, "lane": BY_ID[q]["lane"], "scale": scale, "workload": q, "durability_class": bc.NO_CLASS}
            for q in (LSQB if lsqb else BI if bi else QUERIES)
        ]
        if lsqb or bi:  # read-only
            continue
        cls = ge.ENGINES.get(b)
        if cls is None or not hasattr(cls, "w_add") or b.endswith("_nogav"):
            continue
        for q in writes.IDS:
            classes = [bc.BOUNDED]
            if q == writes.CHECK_WORKLOAD and cls.has_check_cell() and not scale.endswith("_large"):
                classes.append(bc.STRICT)
            out += [
                {"backend": b, "lane": LANE_OLTP, "scale": scale, "workload": q, "durability_class": c} for c in classes
            ]
    return out


def is_check_cell(cell):
    """The `strict` check cell of the lane (`graph_writes.CHECK_WORKLOAD`)."""
    return cell.get("durability_class") == bc.STRICT


def is_write(cell):
    return cell["workload"] in WRITES


def forms_of(eng, wl):
    return eng.FORMS.get(wl, ["sql"])


def call(eng, form, qid, binding):
    return getattr(eng, form)(qid, binding)


# ---------------------------------------------------------------- the queries


# The scheme of the point cells G01 to G05 (PREREG-graph-lanes.md, amendment of 2026-12-22), one rule for every engine: untimed warm-up executions of `params["warm"]` distinct
# bindings, then one timed execution of each of the next `K` distinct bindings in the order of the file (the table lanes' point queries: 1,000 timed, 10 percent more untimed).
# The same bindings in the same order for every engine; an engine that is slow stops at the budget of the phase, and the row says how many ran. The two budgets and the
# time of the open and the checks sum to less than the 3,600 s the cell may take.
WARM_BUDGET_S = 600
TIMED_BUDGET_S = 1800
# A whole-graph cell with many bindings (SNB BI): with one execution over each budget at the cap, the two phases still end inside the 3,600 s of the cell
OLAP_COLD_BUDGET_S = 1200
OLAP_TIMED_BUDGET_S = 1500


def run_point_query(eng, cell, form, params, golden, row, on_cap, cap_s=core.CAP_S, clock=time.perf_counter):
    q = cell["workload"]
    binds, exp = params[q], golden[q]
    n_warm = min(int((params.get("warm") or {}).get(q, 0)), max(len(binds) - 1, 0))
    all_ok, first_ok, cold_s = True, True, None

    def one(b, e, first=False):
        nonlocal all_ok, first_ok
        with tcells.Watchdog(cap_s, lambda: on_cap and on_cap(time.perf_counter())):
            memory_peak.call_mark("start")
            t0 = clock()
            r = call(eng, form, q, b)
            dt = clock() - t0
            memory_peak.call_mark("end")
        ok = getattr(eng, "equal", data.equal)(r, e)
        all_ok &= ok
        if first:
            first_ok = ok
        return dt, len(r)

    spent = 0.0
    done_warm = 0
    for i, (b, e) in enumerate(zip(binds[:n_warm], exp[:n_warm])):
        dt, _ = one(b, e, first=i == 0)
        cold_s = dt if i == 0 else cold_s
        spent += dt
        done_warm += 1
        if spent >= WARM_BUDGET_S:
            break
    times, rows_n, spent = [], [], 0.0
    memory_peak.count_calls()  # the warm-up is over: the timed executions are the CPU figure
    humemdb_engine.watch(eng)
    for i, (b, e) in enumerate(zip(binds[n_warm:], exp[n_warm:])):
        dt, n = one(b, e, first=(n_warm == 0 and i == 0))
        if cold_s is None:
            cold_s = dt
        times.append(dt * 1000)
        rows_n.append(n)
        spent += dt
        if spent >= TIMED_BUDGET_S:
            break
    humemdb_engine.stop(eng, row)
    available = len(binds) - n_warm
    row.update(
        {
            "iters": len(times),
            "bindings": len(times),
            "bindings_available": available,
            "warm_ops": done_warm,
            "warm_bindings": n_warm,
            "budget_reached": len(times) < available,
            "w_reduced": len(times) < available,
            "cold_ms": cold_s * 1000 if cold_s is not None else None,
            "answer_ok": bool(
                all_ok
            ),  # every execution, warm-up included, answered right (not only the last repetition)
            "answer_cold_ok": bool(first_ok),
            "answer_rows": rows_n[:20],
            "metrics": {"median_ms": statistics.median(times)},
            "median_ms": statistics.median(times),
            **client_runner.tail_fields(times),
            "min_ms": min(times),
            "max_ms": max(times),
        }
    )
    return row


def run_query(eng, cell, form, params, golden, row, on_cap, cap_s=core.CAP_S, w=core.W_TIMED):
    """A point cell (G01 to G05): `run_point_query`. A whole-graph cell: one cold execution of its binding (answer checked, printed as `cold_ms`), then W timed executions
    of it (the table lanes' OLAP run); the figure is the median of the timed executions, and every one of them must answer right."""
    q = cell["workload"]
    if q in sd.INS:
        import graph_snb as snb_run  # here, not at the top: it imports the engine modules, which import this one

        return snb_run.run_update(eng, cell, params, row, cap_s, TIMED_BUDGET_S)
    if q in WRITES:
        return writes.run_write(eng, cell, params, golden, row, cap_s, WARM_BUDGET_S, TIMED_BUDGET_S)
    if BY_ID[q]["lane"] == LANE_OLTP:
        return run_point_query(eng, cell, form, params, golden, row, on_cap, cap_s)
    binds, exp = params[q], golden[q]
    equal = getattr(eng, "equal", data.equal)  # SNB BI answers are not rows of integers

    def one(b):
        with tcells.Watchdog(cap_s, lambda: on_cap and on_cap(time.perf_counter())):
            memory_peak.call_mark("start")
            t0 = time.perf_counter()
            r = call(eng, form, q, b)
            dt = time.perf_counter() - t0
            memory_peak.call_mark("end")
            return r, dt

    # The same rule for every database: every binding once cold, in the order of the file, then the timed executions, repetition by repetition over the same
    # bindings. Each phase stops after the execution that reaches its budget, so a slow cell records what ran instead of being lost at the limit of the cell.
    cold, ok_cold = [], True
    for b, e in zip(binds, exp):
        r, dt = one(b)
        cold.append(dt)
        ok_cold &= equal(r, e)
        if sum(cold) >= OLAP_COLD_BUDGET_S:
            break
    memory_peak.count_calls()  # the cold pass is over: the timed executions are the CPU figure
    humemdb_engine.watch(eng)
    reps = 1 if max(cold) > core.COLD_REDUCE_S else w
    order = list(zip(binds, exp))[: len(cold)]
    times, ok_all, rows_n, spent = [], bool(ok_cold), {}, 0.0
    for k in range(reps * len(order)):
        i = k % len(order)
        r, dt = one(order[i][0])
        times.append(dt * 1000)
        ok_all &= equal(r, order[i][1])
        rows_n[i] = len(r)
        spent += dt
        if spent >= OLAP_TIMED_BUDGET_S:
            break
    humemdb_engine.stop(eng, row)
    budget_reached = len(cold) < len(binds) or len(times) < reps * len(order)
    row.update(
        {
            "iters": len(times),
            "bindings": len(rows_n),
            "bindings_available": len(binds),
            "cold_bindings": len(cold),
            "repetitions": len(times) // len(order),  # complete repetitions over the cold bindings
            "budget_reached": budget_reached,
            "w_reduced": reps != w or budget_reached,
            "cold_ms": statistics.median(cold) * 1000,
            "answer_ok": bool(ok_all),
            "answer_cold_ok": bool(ok_cold),
            "answer_rows": [rows_n[i] for i in sorted(rows_n)],
            "metrics": {"median_ms": statistics.median(times)},
            "median_ms": statistics.median(times),
            **client_runner.tail_fields(times),
            "min_ms": min(times),
            "max_ms": max(times),
        }
    )
    return row


def execute(cell, eng, store, run_dir, forms, params, golden, claim_cpus, emit):
    """Run one cell once; `emit(row, hard)` receives the finished row (also from the watchdog with an over-cap row)."""
    emit = hostjob.emit_with_cell_fields(emit, None)  # the cell's cores and CPU quota on every row (mmdbbench#754)
    wl = cell["workload"]
    if cell["durability_class"] != bc.NO_CLASS and cell["durability_class"] != eng.durability:
        raise ValueError(
            f"the cell {core.cell_id(cell)} is in the class {cell['durability_class']!r} and its engine was opened in {eng.durability!r}"
        )

    view_off = is_write(cell) and getattr(eng, "ARM", None) == "on"
    if view_off:
        eng.ARM = "off"

    def body(row, on_cap):
        row["generator_kind"] = params.get("generator", {}).get("kind")
        row["suite_shape"] = BY_ID[wl]["suite"]
        row["analytics_option"] = eng.analytics_arm()
        if view_off:
            row["analytics_note"] = (
                "write cell: the Graph Analytical View is not built (`UPDATE MODE OFF` does not follow writes)"
            )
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
        row.update({"form": f["form"], "form_outcome": f["outcome"]})
        if f.get("why"):
            row["form_why"] = f["why"]
        run_query(eng, cell, f["form"], params, golden, row, on_cap)
        row["outcome"] = f["outcome"] if row["answer_ok"] else "wrong"

    return tcells.run_limited(cell, eng, store, run_dir, claim_cpus, emit, is_write(cell), body, harness=HARNESS)


# ---------------------------------------------------------------- qualify: pick the form of each cell, untimed


CAPPED_EXIT = 3  # exit code of a qualify process ended at the cap
NO_CHECKPOINT_EXIT = 4  # the cap fired but its checkpoint is not confirmed: the caller must not restart
CHECKPOINT_WRITTEN = threading.Event()  # set by the cap callback once the checkpoint is on disk
CAP_GRACE_S = 5  # how long the main thread waits for a cap callback that has started


def qualify_query(eng, q, params, golden, classify, cap_s=core.CAP_S, on_cap=None, prior=(), track=None):
    """Try the engine's forms of one cell in order on the first binding; the first with a right answer wins (`answered` for the first form, `rewrite` for a
    later one). Returns {"form", "outcome"} or {"outcome", "error", "tried"}. `classify(exc)` names an error (`syntax` or `error`).

    One form runs under the cap of one execution (`cap_s`, the shared 300 s of PREREG section 6), with the watchdog of the timed path. A form that passes it
    is `over cap`: the engine cannot be asked to stop, so `on_cap(tried)` receives the forms tried so far with the over-cap one last and ends the process
    (the caller restarts it: the engine is reopened, and `prior` carries the forms already tried, so the next form of the cell goes on).

    The watchdog is a thread, and an embedded engine that holds the GIL for the whole query starves it. So `track(form, tried)` is called before each form and
    `track(None, None)` when it ends: the parent of the qualify child reads that record and ends the child at the cap itself (#721)."""
    tried, kinds, last = [dict(t) for t in prior], set(), None
    for t in tried:
        kinds.add(
            {"wrong": "wrong", "over cap": "over cap", "out of memory": "out of memory"}.get(t["status"], "error")
        )
    for k, form in enumerate(forms_of(eng, q)):
        if any(t["form"] == form for t in tried):
            continue
        try:
            if not hasattr(eng, form):
                raise NotImplementedError(f"the engine class has no form {form}")
            ok, nrows = True, 0
            for bi in range(
                min(data.QUALIFY_BINDINGS, len(params[q]))
            ):  # at least three bindings per cell, each under the cap of one execution
                gate = threading.Lock()  # the execution's end and the cap both take it: exactly one wins, so the cap never ends the process while a result is written

                def fire(form=form, gate=gate):
                    if gate.acquire(blocking=False) and on_cap:
                        on_cap(tried + [{"form": form, "status": "over cap"}])

                def done(gate=gate):
                    if not gate.acquire(
                        blocking=False
                    ):  # the cap won and is ending the process; a callback that does not finish in time is ended here
                        confirmed = CHECKPOINT_WRITTEN.wait(CAP_GRACE_S)
                        os._exit(CAPPED_EXIT if confirmed else NO_CHECKPOINT_EXIT)

                if track:
                    track(form, list(tried))
                with tcells.Watchdog(cap_s, fire):
                    try:
                        r = call(eng, form, q, params[q][bi])
                    finally:
                        done()
                        if track:
                            track(None, None)
                nrows += len(r)
                ok &= getattr(eng, "equal", data.equal)(r, golden[q][bi])
                if not ok:
                    break
            tried.append({"form": form, "status": "ok" if ok else "wrong", "rows": nrows})
            if ok:
                why = getattr(eng, "rewrite_of", lambda _: None)(q)  # SNB BI: a text of the engine's own, and why
                rewrite = why or k > 0 or form in getattr(eng, "REWRITE_FORMS", ())
                out = {"form": form, "outcome": "rewrite" if rewrite else "answered", "tried": tried}
                why = why or getattr(eng, "note_of", lambda _: None)(q)
                return {**out, "why": why} if why else out
            kinds.add("wrong")
        except NotImplementedError as e:
            tried.append({"form": form, "status": "error", "error": f"{type(e).__name__}: {e}"[:400]})
            kinds.add("syntax")
            last = str(e)[:400]
        except Exception as e:
            err = f"{type(e).__name__}: {e}"[:500]
            status = core.stopped_outcome(fallback="error")
            tried.append({"form": form, "status": status, "error": err})
            if status == "out of memory":
                if on_cap and getattr(
                    eng, "cname", None
                ):  # a dead server: the engine is reopened for the next form, as at the cap
                    on_cap(tried)
                kinds.add(status)
            else:
                kinds.add(classify(e))
            last = err
    if "wrong" in kinds:
        outcome = "wrong"
    elif "out of memory" in kinds:  # a form was stopped with its server killed for memory (#952)
        outcome, last = "out of memory", "the server was killed for memory"
    elif "over cap" in kinds:
        outcome, last = "over cap", f"a form passed the cap of {cap_s} s"
    else:
        outcome = "cannot express" if kinds == {"syntax"} else "error"
    return {"outcome": outcome, "error": last, "tried": tried}
