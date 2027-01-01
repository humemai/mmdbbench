"""The cells of the cross-model lane (design 3.10) as data, the grading of an answer, and the executor of one run.

A cell is (backend, lane, scale, workload, durability class), the key format of the table lanes (`table_core.cell_id`). The workload is the operation id of docs/naming.md:

  CM01 vector top-10, then the record fields of the hits           CM06 read a paper and its references, update a counter and a validity field, one transaction
  CM02 vector top-10 restricted by a year range (exact candidates) CM07 vector top-10, one hop, `views = views + 1` on each touched paper, one transaction
  CM03 vector top-10, then the papers each hit cites (1 hop)       CM08 insert a paper with its vector and its edges, one transaction
  CM04 vector top-10, 2 hops, year at least Y, the 10 most cited   CM09 delete a paper, its vector and its edges, one transaction, then check it is gone
  CM11 2 hops from a given paper, then the 10 nearest by vector (exact)
  CM12 vector top-100, one hop, the distinct cited papers counted by court
  CM05 text and vector fused: parked until the text lane runs      CM10 atomicity trial, 40 trials, torn count (untimed: run by `qualify`, no timed cell)

The third step of CM06 and CM07 is "a record update" (a document, a table row, or a node's properties; humemai/mmdbbench#47): what each engine provides natively
for it is in PREREG-cross-model-lane.md, section 3, and every adapter declares it in `MODELS`.

CM06 to CM09 write, so they are registered in the class `bounded` (design 3.0) and CM06, the lane's smallest write operation, once more in the class `strict` as the check
cell, in the mixed pass like every other cell. The class of a cell is one constant here (`WRITE_CLASS`).
"""

import contextlib
import math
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

import cross_model_data as data  # noqa: E402
import table_cells as tcells  # noqa: E402
import table_core as core  # noqa: E402
import cross_model_effort as ceff  # noqa: E402
import client_runner  # noqa: E402
import hostjob  # noqa: E402
import humemdb_engine  # noqa: E402
import memory_peak  # noqa: E402

HARNESS = "cross_model_lane/1"
LANE_READ, LANE_WRITE = "cross_model_read", "cross_model_write"
WRITE_CLASS = bc.BOUNDED  # design 3.0 and 3.10 (decided 2026-12-08, PREREG section 11)
CHECK_REPS = 3
QUALIFY_BINDINGS = 3  # `qualify` checks this many bindings of every operation
LOGICAL = {
    "CM01": "vector top-10 for a query vector, then fetch title, year, court and citation count of the hits",
    "CM02": "vector top-10 restricted by a record attribute (a year range), exact candidate set",
    "CM03": "vector top-10, then the papers each hit cites (1 hop), with attributes",
    "CM04": "vector top-10, then 2 hops, keep year at least Y, return the 10 most cited",
    "CM11": "the papers within 2 citation hops of a given paper, ranked by vector distance, the 10 nearest (exact)",
    "CM12": "vector top-100, one hop, then the distinct cited papers counted by court",
    "CM06": "read a paper and its references, then update one counter and one validity field, in one transaction",
    "CM07": "vector top-10, one hop, `views = views + 1` on each touched paper, in one transaction",
    "CM08": "insert a paper with its vector and its edges in one transaction",
    "CM09": "delete a paper, its vector and its edges in one transaction, then check that CM01 and CM03 never return it",
    "CM10": "atomicity trial: inject a failure between the record write and the vector write, 40 trials, count torn state",
}
EVIDENCE = {
    "CM01": "code",
    "CM02": "code",
    "CM03": "code",
    "CM04": "code (pattern), designed (filter and order)",
    "CM11": "designed",
    "CM12": "designed",
    "CM06": "code",
    "CM07": "designed",
    "CM08": "code",
    "CM09": "code (delete), designed (check)",
    "CM10": "designed",
}
PARKED = {"CM05": "text and vector fused by reciprocal rank fusion: parked until the text lane runs (design 3.10)"}
READS, WRITES = list(data.READ_OPS), list(data.WRITE_OPS)
OPS = READS + WRITES
TRIAL = "CM10"
CHECK_OP = "CM06"
CHECK_SCALES = tuple(f"caselaw_{p}" for p in ("small", "smoke", "micro"))  # the small size and the two test profiles
ENGINE_DESIGN_ROW = {
    "sqlite": "sqlite",
    "duckdb": "duckdb",
    "humemdb": "humemdb",
    "humemdb_server": "humemdb",
    "postgresql": "postgresql",
    "arangodb": "arangodb",
    "arcadedb_embedded": "arcadedb",
    "arcadedb_server": "arcadedb",
    "arcadedb_embedded_native": "arcadedb",
    "arcadedb_server_native": "arcadedb",
    "mongodb": "mongodb",
    "neo4j": "neo4j",
    "ladybugdb": "ladybugdb",
    "surrealdb_embedded": "surrealdb_embedded",
    "surrealdb_server": "surrealdb_served",
    "composed_qdrant_neo4j_sqlite": None,
}


def scale_name(profile):
    return f"caselaw_{profile}"


COMPOSED = (
    "composed_qdrant_neo4j_sqlite",
)  # no row of 6.6 of their own: the check cell is the SQLite member's (NORMAL against FULL, PREREG section 3)


def check_cell_applies(backend, scale):
    key = ENGINE_DESIGN_ROW.get(backend)
    return scale in CHECK_SCALES and (backend in COMPOSED or (key is not None and bc.has_check_cell(key)))


def is_check_cell(cell):
    return cell.get("durability_class") == bc.STRICT


def is_write(cell):
    return cell["workload"] in WRITES


def cell_list(backends, scale):
    out = []
    for b in backends:
        for w in READS:
            one = {"backend": b, "lane": LANE_READ, "scale": scale, "workload": w, "durability_class": "-"}
            out += [one] + [{**one, "workload": client_runner.with_clients(w, n)} for n in client_runner.CLIENT_COUNTS]
        for w in WRITES:
            out.append(
                {"backend": b, "lane": LANE_WRITE, "scale": scale, "workload": w, "durability_class": WRITE_CLASS}
            )
        if check_cell_applies(b, scale):
            out.append(
                {"backend": b, "lane": LANE_WRITE, "scale": scale, "workload": CHECK_OP, "durability_class": bc.STRICT}
            )
    return out


# ---------------------------------------------------------------- grading


class Grader:
    """Checks an answer against the oracle (design 3.10, the answers table). The exact top-k of every vector step (k is 10, and 100 for CM12) is in the golden file; the rest (the records, the
    hop, the filter, the post-state) is recomputed by the harness from the ids the engine returned, from the corpus read once, lazily (it is not needed when the engine
    returned the exact seeds and the golden rows are enough, but the stand-in is small and the real corpus has its own reader, PREREG section 11)."""

    def __init__(self, data_root, params, golden):
        self.root, self.params, self.golden = data_root, params, golden
        self._corpus = None

    @property
    def corpus(self):
        if self._corpus is None:
            self._corpus = data.open_corpus(self.root)
        return self._corpus

    def seeds_ok(self, op, i, seeds):
        """(ok, recall, note) of ONE binding: k distinct ids that exist, each satisfying the filter of CM02. `ok` never depends on the recall: the floor is judged once per
        operation on the mean over its bindings (`ceff.judge`, amendment of 2026-12-19, second), so a single binding under it still passes here and its recall is returned.
        CM11 has no approximate step: every id is in the reach of the start case, and the inner product at each rank is that of the expected id within `data.CM11_EPS`."""
        b, exact = self.params[op][i], self.golden[op][i]["exact"]
        if len(seeds) != len(set(seeds)):
            return False, 0.0, "a seed is returned twice"
        if len(seeds) != len(exact):
            return (
                False,
                len(set(seeds) & set(exact)) / max(len(exact), 1),
                f"{len(seeds)} seeds, expected {len(exact)}",
            )
        rec = self.corpus.rec
        for s in seeds:
            if s not in rec:
                return False, 0.0, f"seed {s} does not exist"
            if op == "CM02" and not b["year"][0] <= rec[s][1] <= b["year"][1]:
                return False, 0.0, f"seed {s} is outside the year range"
        if op == "CM11":
            return self._nearest_of_reach(b, list(seeds), list(exact))
        return True, len(set(seeds) & set(exact)) / len(exact), ""

    def _nearest_of_reach(self, b, seeds, exact):
        """The verdict of CM11 on the right number of distinct ids: the one place where its order and its ties are judged. A right answer has recall 1."""
        c = self.corpus
        q = [float(x) for x in b["q"]]

        def score(i):
            return data.ip(q, [float(x) for x in c.vec[i]])

        reach = c.reach(b["id"])
        wrong = any(s not in reach for s in seeds) or any(
            abs(score(s) - score(e)) > data.CM11_EPS for s, e in zip(seeds, exact)
        )
        if wrong:
            return False, len(set(seeds) & set(exact)) / max(len(exact), 1), f"got {seeds}, expected {exact}"
        return True, 1.0, ""

    def expected_rows(self, op, i, seeds):
        c, b = self.corpus, self.params[op][i]
        if op in ("CM01", "CM02", "CM11"):
            return c.cm01(seeds)
        if op == "CM03":
            return c.cm03(seeds)
        if op == "CM04":
            return c.cm04(seeds, b["year_min"])
        if op == "CM12":
            return c.cm12(seeds)
        raise ValueError(op)

    def read(self, op, i, got):
        """(ok, recall, note) of one read answer {"seeds", "rows"}; `ok` is the structure and the rows, the recall is for the operation's mean."""
        ok, recall, note = self.seeds_ok(op, i, list(got["seeds"]))
        if not ok:
            return False, recall, note
        want = _canon(self.expected_rows(op, i, list(got["seeds"])))
        have = _canon(got["rows"])
        if op == "CM12":  # courts with the same count come in the database's own string order, which is not graded
            counts = [r[1] for r in have]
            if counts != sorted(counts, reverse=True):
                return False, recall, "the rows are not ordered by their count"
            have = sorted(have, key=lambda r: (-r[1], r[0]))
        if have != want:
            return (
                False,
                recall,
                f"rows differ from the expected rows of the returned seeds (got {len(have)}, expected {len(want)})",
            )
        return True, recall, ""


def _canon(rows):
    """Rows as lists of plain values; CM01, CM02 in seed order, the rest as the oracle orders them."""
    return [list(r) for r in rows]


def post_state_problems(eng, op, grader, results):
    """The post-state of a write cell after all its operations: every touched record changed once and nothing else changed (state digest of the touched ids and the
    totals of the tables against the oracle's own copy with the same operations applied)."""
    corpus0 = grader.corpus
    exp = corpus0.copy()
    touched = set()
    bs = grader.params[op]
    for b, r in zip(bs, results):
        if op == "CM06":
            exp.apply_cm06(b)
            touched.add(b["id"])
        elif op == "CM07":
            touched |= set(exp.touched_cm07(r["seeds"]))
            exp.apply_cm07(r["seeds"])
        elif op == "CM08":
            exp.apply_cm08(b)
            touched |= {b["id"], *b["refs"]}
        elif op == "CM09":
            touched |= {b["id"], *corpus0.out.get(b["id"], []), *corpus0.inn.get(b["id"], [])}
            exp.apply_cm09(b)
    probs = []
    got_state, want_state = eng.state_of(sorted(touched)), exp.state_of(sorted(touched))
    bad = [k for k in want_state if _norm(got_state.get(k)) != _norm(want_state[k])]
    if bad:
        probs.append(
            f"state of {len(bad)} touched ids differs (first {bad[0]}: got {got_state.get(bad[0])}, expected {want_state[bad[0]]})"
        )
    gt, wt = eng.totals(), exp.totals()
    if gt != wt:
        probs.append(f"totals differ: got {gt}, expected {wt}")
    quiet = getattr(
        eng, "unclocked", contextlib.nullcontext
    )  # a composed stack times its operations and their glue share: the validation reads are neither (#335)
    if op == "CM09":
        for b in bs:
            gone = []
            v = corpus0.vec[b["id"]]
            with quiet():
                top = eng.cm01({"q": v})
                hop = eng.cm03({"q": v})
            gone.append(b["id"] not in top["seeds"])
            gone.append(all(row[1] != b["id"] for row in hop["rows"]) and b["id"] not in {x[0] for x in hop["rows"]})
            if not all(gone):
                probs.append(f"deleted id {b['id']} is still returned by CM01 or CM03")
    if op == "CM08":
        for b in bs:
            with quiet():
                seeds = eng.cm01({"q": b["vector"]})["seeds"]
            if b["id"] not in seeds:
                probs.append(f"inserted id {b['id']} is not returned by CM01 for its own vector")
    return probs


def _norm(x):
    import json

    return json.loads(json.dumps(x, sort_keys=True))


# ---------------------------------------------------------------- the executor


def forms_of(eng, op):
    return eng.FORMS.get(op, [op.lower()])


def call(eng, method, binding):
    return getattr(eng, method)(binding)


def run_reads(eng, cell, method, params, grader, row, on_cap, cap_s=core.CAP_S, w=core.W_TIMED):
    """One cold execution of every binding (answers checked, median printed as `cold_ms`), then W timed executions of every binding; the figure is the median over all."""
    op = cell["workload"]
    binds = params[op]

    def one(b):
        with tcells.Watchdog(cap_s, lambda: on_cap and on_cap(time.perf_counter())):
            memory_peak.call_mark("start")
            t0 = time.perf_counter()
            r = call(eng, method, b)
            dt = time.perf_counter() - t0
            memory_peak.call_mark("end")
            return r, dt

    cold, ok_cold, recalls = [], True, []
    pass_recalls = []  # the recall of every binding in each pass (the cold pass first): each binding counts once per pass
    for i, b in enumerate(binds):
        r, dt = one(b)
        cold.append(dt)
        ok, recall, note = grader.read(op, i, r)
        ok_cold &= ok
        recalls.append(recall)
        if not ok:
            row.setdefault("answer_note", note)
    pass_recalls.append(recalls)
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
        ok_last &= all(
            grader.read(op, i, r)[0] for i, r in enumerate(res)
        )  # every timed repetition, not the last (#878)
        pass_recalls.append([grader.seeds_ok(op, i, list(r["seeds"]))[1] for i, r in enumerate(res)])
        rows_n = [len(r["rows"]) for r in res]
    humemdb_engine.stop(eng, row)
    ok_recall, mean_recall, worst_recall, recall_note = ceff.judge_passes(pass_recalls)
    if not ok_recall:
        row["answer_note"] = "; ".join(x for x in (row.get("answer_note"), recall_note) if x)
    row.update(
        {
            "iters": len(times),
            "bindings": len(binds),
            "w_reduced": reps != w,
            "cold_ms": statistics.median(cold) * 1000,
            "answer_ok": bool(ok_last and ok_cold and ok_recall),
            "answer_cold_ok": bool(ok_cold),
            "answer_rows": rows_n,
            "recall_k": data.op_k(op),  # the k of `recall10` and of the two fields under it: 100 for CM12
            "recall10": mean_recall,  # the mean over the bindings, each counted once per pass, then averaged over the passes: what the floor judges
            "recall10_min": worst_recall,  # the worst single binding in any pass, shown beside it
            "recall10_passes": [round(math.fsum(p_) / len(p_), 6) for p_ in pass_recalls],
            "metrics": {"median_ms": statistics.median(times)},
            "median_ms": statistics.median(times),
            **client_runner.tail_fields(times),
            "min_ms": min(times),
            "max_ms": max(times),
        }
    )
    return row


class ReadSession:
    """One client of a cross-model read: an engine object with its own connection."""

    def __init__(self, eng, method):
        self.eng, self.method = eng, method

    def op(self, binding):
        return call(self.eng, self.method, binding)

    def start(self):
        clock = getattr(self.eng, "clock", None)  # the composed stack: the glue of the warm-up is not counted
        if clock is not None:
            clock.total = clock.inside = 0.0

    def stats(self):
        clock = getattr(self.eng, "clock", None)
        return {"total": clock.total, "inside": clock.inside} if clock is not None else None

    def close(self):
        self.eng.client_close()


def process_client(backend, ctor, state, method, effort):
    import cross_model_engines as ce  # by name: a class that `arcadedb_build.variant` makes cannot be pickled

    eng = ce.ENGINES[backend](**ctor)
    eng.__dict__.update(state)
    eng.client_connect(False)
    ceff.apply(eng, effort)  # a session setting belongs to the connection
    return ReadSession(eng, method)


def thread_client(engine, method):
    return ReadSession(engine.client_thread_copy(), method)


def run_read_clients(eng, cell, method, params, grader, row, effort):
    """A read with several clients at the same time. The bindings are dealt to the clients in turn, each client goes round its part for the run time, and every
    distinct answer is graded after the clock, with the recall floor of the one-client cell."""
    op, clients = client_runner.split(cell["workload"])
    binds = params[op]
    mode = eng.client_mode(False)
    if mode == "threads":
        opener = (thread_client, {"engine": eng, "method": method})
    else:
        ctor = {"cpus": eng.cpus, "mem_gb": eng.mem_gb, "durability": eng.durability}
        state = client_runner.picklable_state(eng)
        opener = (
            process_client,
            {"backend": eng.name, "ctor": ctor, "state": state, "method": method, "effort": effort},
        )
    client_runner.announce(row, clients, mode)
    many = client_runner.run_reads(opener, binds, mode, clients)
    if many[
        "client_stats"
    ]:  # the row's glue fields are read from the cell's clock (`run_stats`): give it the clients' sums
        eng.clock.total = sum(s["total"] for s in many["client_stats"])
        eng.clock.inside = sum(s["inside"] for s in many["client_stats"])
    notes, passes, checked, worst_recall = [], [], set(), 1.0
    for answers in (many["warm_answers"], many["answers"]):  # the warm-up is one pass, the window another
        got = {}
        for i, r in answers:
            ok, recall, note = grader.read(op, i, r)
            got.setdefault(i, []).append(recall)
            worst_recall = min(worst_recall, recall)
            if not ok:
                notes.append(note)
        # a binding with several distinct answers counts once per pass, with their mean
        passes.append([math.fsum(got[i]) / len(got[i]) for i in sorted(got)])
        checked.update(got)
    ok_recall, mean_recall, _, recall_note = ceff.judge_passes(passes)
    if not ok_recall:
        notes.append(recall_note)
    row.update(
        {
            "bindings": len(binds),
            "bindings_checked": len(checked),  # a slow operation may not reach every binding inside the window
            "warm_ops": many["warm_ops"],
            "recall_k": data.op_k(op),
            "recall10": mean_recall,
            "recall10_min": worst_recall,
            **client_runner.row_fields(many, mode, eng.klass == "in-process", not notes, "; ".join(notes[:3])[:400]),
        }
    )
    return row


def run_writes(eng, cell, method, params, grader, row, on_cap, cap_s=core.CAP_S):
    """Every binding once, each in its own transaction (a write changes the state: no repeat), then the post-state check. Counts of committed, rolled back and error."""
    op = cell["workload"]
    times, results, committed, rolled_back, errors = [], [], 0, 0, 0
    for b in params[op]:
        with tcells.Watchdog(cap_s, lambda: on_cap and on_cap(time.perf_counter())):
            memory_peak.window_mark("start")
            t0 = time.perf_counter()
            try:
                r = call(eng, method, b)
                committed += 1
            except Exception as e:  # noqa: BLE001
                errors += 1
                row.setdefault("error", f"{type(e).__name__}: {e}"[:300])
                r = None
            dt = time.perf_counter() - t0
            memory_peak.window_mark("end", 1)
        if r is not None:
            times.append(dt * 1000)
            results.append(r)
    probs = (
        post_state_problems(eng, op, grader, results)
        if committed == len(params[op])
        else [f"{errors} of {len(params[op])} operations failed"]
    )
    recall10 = recall10_min = None
    if op == "CM07":
        recalls = []
        for i, r in enumerate(results):
            ok, recall, note = grader.seeds_ok("CM07", i, list(r["seeds"]))
            recalls.append(recall)
            if not ok:
                probs.append(f"CM07 seeds of binding {i}: {note}")
        if recalls and committed == len(params[op]):
            # each binding once (a write does not repeat); the exact top-10 of the golden file is of the loaded corpus and CM07 changes only the view counters, never a vector,
            # so an earlier write of the same run does not move the exact answer of a later binding
            ok_r, recall10, recall10_min, note_r = ceff.judge(recalls)
            if not ok_r:
                probs.append(f"CM07 {note_r}")
    if op == "CM06":
        for b, r in zip(params[op], results):
            c = grader.corpus
            if r["paper"] != [b["id"], *c.rec[b["id"]]] or sorted(r["refs"]) != sorted(c.out.get(b["id"], [])):
                probs.append(f"the read of paper {b['id']} is not the corpus's")
                break
    row.update(
        {
            "iters": len(times),
            "bindings": len(params[op]),
            "committed": committed,
            "rolled_back": rolled_back,
            "txn_errors": errors,
            "answer_ok": not probs,
            "answer_note": "; ".join(probs)[:400],
            "recall10": recall10,
            "recall10_min": recall10_min,
            "metrics": {"median_ms": statistics.median(times)} if times else {},
            "median_ms": statistics.median(times) if times else None,
            **client_runner.tail_fields(times),
            "min_ms": min(times) if times else None,
            "max_ms": max(times) if times else None,
        }
    )
    return row


def execute(cell, eng, store, run_dir, forms, params, grader, claim_cpus, emit):
    """Run one cell once; `emit(row, hard)` receives the finished row (also from the watchdog with an over-cap row)."""
    emit = hostjob.emit_with_cell_fields(emit, None)  # the cell's cores and CPU quota on every row (mmdbbench#754)
    op = client_runner.split(cell["workload"])[0]  # a client count shares the form and the bindings of its operation
    if cell["durability_class"] != bc.NO_CLASS and cell["durability_class"] != eng.durability:
        raise ValueError(
            f"the cell {core.cell_id(cell)} is in the class {cell['durability_class']!r} and its engine was opened in {eng.durability!r}"
        )
    eng.dim = params["dim"]
    if hasattr(eng, "preset_effort"):  # an engine that takes its effort at the open gets it before the cell's own open
        eng.preset_effort(forms.get(op, {}).get("effort"))

    def body(row, on_cap):
        row["generator_kind"] = params.get("generator", {}).get("kind")
        if "split_sha256" in params:
            row["split_sha256"] = params["split_sha256"]
        row["exec_t0"] = time.time()
        f = forms.get(op, {})
        if not f.get("method"):
            row.update(
                {
                    "outcome": f.get("outcome", "not run"),
                    "error": f.get("error", "no form was qualified"),
                    "tried": f.get("tried"),
                    "metrics": {},
                }
            )
            return
        row.update(
            {
                "form": f["form"],
                "method": f["method"],
                "form_outcome": f["outcome"],
                "models": getattr(eng, "MODELS", None),
            }
        )
        if ceff.needs_effort(eng, op) and not f.get("effort"):
            row.update(
                {
                    "outcome": "not run",
                    "error": "the form has no recorded search effort: run qualify again",
                    "metrics": {},
                }
            )
            return
        if is_write(cell) and getattr(eng, "ROUND_TRIPS", None):
            row["write_round_trips"] = eng.ROUND_TRIPS.get(
                op
            )  # the statements or requests of one operation, next to the `txn` label (#883)
        if (
            op == "CM02"
        ):  # which vector step the filtered cell ran: the documented filtered index form or the exact form (#883)
            row["cm02_path"] = (
                "exact"
                if f["method"] == getattr(eng, "CM02_EXACT", None) or not hasattr(eng, "CM02_EXACT")
                else "index"
            )
            row["cm02_note"] = (f.get("effort") or {}).get("note") or getattr(eng, "CM02_NOTE", None)
        if f.get("effort") is not None:  # the effort `qualify` chose, set and read back before the timed passes
            got = ceff.apply(eng, f["effort"])
            row["effort"] = {**f["effort"], "readback_at_run": got}
        if client_runner.counted(cell["workload"]):
            run_read_clients(eng, cell, f["method"], params, grader, row, f.get("effort"))
        else:
            (run_writes if is_write(cell) else run_reads)(eng, cell, f["method"], params, grader, row, on_cap)
        row["outcome"] = f["outcome"] if row["answer_ok"] else "wrong"

    return tcells.run_limited(cell, eng, store, run_dir, claim_cpus, emit, is_write(cell), body, harness=HARNESS)


# ---------------------------------------------------------------- qualify: pick the form of each operation, untimed


def qualify_op(eng, op, params, grader, classify, open_writable=None, methods=None):
    """Try the engine's forms of one operation in order on the first binding; the first with a right answer wins (`answered` for the first form, `rewrite` for a later
    one). A write operation runs on a writable copy that `open_writable()` returns (already opened) and is judged by its post-state. Returns {"form", "method", "outcome"}
    or {"outcome", "error", "tried"}; `form` is the printed property of the cell (`one`, `txn`, `glue`)."""
    tried, kinds, last = [], set(), None
    n_check = min(
        QUALIFY_BINDINGS, len(params[op])
    )  # at least three bindings per operation, each answered right (#883)
    first = {**params, op: params[op][:n_check]}
    for k, method in enumerate(methods or forms_of(eng, op)):
        e = eng if op in READS else open_writable()
        try:
            core.arm_query(op, method, e, tried)  # the cap of one query, seen from outside the process (#846)
            if not hasattr(e, method):
                raise NotImplementedError(f"the engine class has no form {method}")
            e.dim = params["dim"]
            if op in READS:
                ok, note = True, ""
                for i in range(n_check):
                    r = call(e, method, params[op][i])
                    ok_i, recall, note_i = grader.read(op, i, r)
                    if not ok_i:
                        ok, note = False, f"binding {i}: {note_i}"
                        break
            else:
                res = [call(e, method, params[op][i]) for i in range(n_check)]
                g1 = Grader(grader.root, first, grader.golden)
                g1._corpus = grader.corpus
                probs = post_state_problems(e, op, g1, res)
                ok, note = not probs, "; ".join(probs)
                if ok and op == "CM06":
                    for i, r_ in enumerate(res):
                        if r_["paper"] != [params[op][i]["id"], *grader.corpus.rec[params[op][i]["id"]]]:
                            ok, note = False, "the read of the paper is not the corpus's"
                            break
            tried.append({"form": method, "status": "ok" if ok else "wrong", "note": note})
            if ok:
                return {
                    "form": getattr(eng, "KIND_OF", {}).get(method, eng.KIND[op]),
                    "method": method,
                    "outcome": "answered" if k == 0 else "rewrite",
                    "tried": tried,
                }
            kinds.add("wrong")
            last = note
        except NotImplementedError as ex:
            tried.append({"form": method, "status": "error", "error": f"{type(ex).__name__}: {ex}"[:400]})
            kinds.add("syntax")
            last = str(ex)[:400]
        except Exception as ex:  # noqa: BLE001
            err = f"{type(ex).__name__}: {ex}"[:500]
            status = core.stopped_outcome(fallback="error")
            tried.append({"form": method, "status": status, "error": err})
            if status == "out of memory":  # its server is gone, or a process of its own was killed: the query ends here
                return {"outcome": status, "error": err, "tried": tried}
            kinds.add(classify(ex))
            last = err
        finally:
            core.disarm_query()
            if op in WRITES:
                e.close()
    outcome = "wrong" if "wrong" in kinds else ("cannot express" if kinds == {"syntax"} else "error")
    return {"outcome": outcome, "error": last, "tried": tried}


def qualify_trial(eng_factory, params):
    """CM10: `trials` times, an engine inserts the record, fails before the vector write, and the state is read: a record or a vector left behind is torn. Untimed, a count.
    An engine with one transaction over both models rolls back and counts 0; the outcome is `answered` whatever the count (the count is the finding), `error` when the trial
    itself cannot run."""
    eng = eng_factory()
    try:
        core.arm_query(TRIAL, "trial_atomicity", eng, deadline=False)
        n = params["CM10"]["trials"]
        torn = eng.trial_atomicity(n, params["CM10"]["id0"], params["dim"])
        return {
            "outcome": "answered",
            "form": eng.KIND[TRIAL],
            "method": "trial_atomicity",
            "trials": n,
            "torn": int(torn),
            "torn_state": "none" if torn == 0 else "record without vector",
        }
    except NotImplementedError as ex:
        return {"outcome": "cannot express", "error": str(ex)[:400]}
    except Exception as ex:
        if core.stopped_outcome(fallback="error") != "out of memory":
            raise
        return {"outcome": "out of memory", "error": f"{type(ex).__name__}: {ex}"[:400]}
    finally:
        eng.close()
