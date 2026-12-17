"""The cells of the key-value lane (design 3.9: YCSB 0.17.0 workloads A to F) as data, and the executor of one run.

A cell is (backend, lane, scale, workload, durability class), the key format of the table lanes (`table_core.cell_id`). The workload part carries the registered
client count: `A.8clients` is workload A with 8 clients. Workload C only reads and has no durability class (`-`); the other five write and run in the class
`bounded` (design 3.0), and workload A at its smallest client count runs once more at `strict`, solo and n=3: the check cell (`key_value_durability`). An engine flagged `stricter`
(DuckDB) has the `bounded` cells only. Every run starts from a fresh copy of the loaded store and replays one recorded trace (`key_value_data`), so a cell does not depend on the cells run before.
"""

import array
import hashlib
import multiprocessing
import os
import queue
import resource
import statistics
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bisect  # noqa: E402

import key_value_data as data  # noqa: E402
import key_value_durability as kd  # noqa: E402
import table_cells as tcells  # noqa: E402
import hostjob  # noqa: E402

HARNESS = "key_value_lane/1"
LANE = "key_value"
SCALE = "ycsb_small"

# The client counts of the registration. PLACEHOLDER: the design leaves them open (8.2, question 2) and the numbers here are not registered. They are a
# parameter of every command (`--clients`), never a constant of a cell.
CLIENT_COUNTS = (1, 8, 32)
# What a run checks after the clock has stopped. A record costs about 150 microseconds to check in pure Python, so the checks that YCSB does not do at all are
# bounded: YCSB's `verifyRow` covers every read and every read-modify-write (all of them are kept and checked here, `VERIFY_EVERY = 1`; the answers are held in
# memory until the phase ends), but not scans. A scan result is checked for its keys (exactly, for one client) and for its first and last record in full.
VERIFY_EVERY = 1
# The client mode (design 8.2, question 2, decided: processes). A client is a process started with the `spawn` method, with its own engine session and its own
# slice of the trace. `threads` stays as an opt-in (`KV_CLIENT_MODE=threads`, `--client-mode threads`) for tests and for looking at the harness; with threads the
# GIL is handed between the clients, so the numbers measure the harness as well and are not used for registered numbers.
CLIENT_MODES = ("processes", "threads")
CLIENT_MODE_ENV = "KV_CLIENT_MODE"


def client_mode():
    m = os.environ.get(CLIENT_MODE_ENV) or CLIENT_MODES[0]
    if m not in CLIENT_MODES:
        raise ValueError(f"{CLIENT_MODE_ENV}={m!r}: the client mode is one of {', '.join(CLIENT_MODES)}")
    return m


def mode_of(eng):
    """The client mode of a run on this engine object: the engine's own (`CLIENT_MODE`, set by the DuckDB-only `duckdb_threads` row set) or the global one."""
    return getattr(eng, "CLIENT_MODE", None) or client_mode()


# id, name, mix as the design table states it, distribution, evidence, logical queries of the design table it covers
CELLS = [
    ("A", "update heavy", "read 0.5, update 0.5", "zipfian", "measured, designed", (1, 2)),
    ("B", "read mostly", "read 0.95, update 0.05", "zipfian", "measured, designed", (1, 2)),
    ("C", "read only", "read 1", "zipfian", "measured, designed", (1,)),
    ("D", "read latest", "read 0.95, insert 0.05", "latest", "measured, designed", (1, 3)),
    (
        "E",
        "short ranges",
        "scan 0.95, insert 0.05, scans of up to 100 records, uniform length",
        "zipfian",
        "measured, designed",
        (3, 4),
    ),
    ("F", "read-modify-write", "read 0.5, read-modify-write 0.5", "zipfian", "measured, designed", (1, 5)),
]
BY_ID = {c[0]: dict(zip(("id", "name", "mix", "distribution", "evidence", "queries"), c)) for c in CELLS}
WRITE_WORKLOADS = {"A", "B", "D", "E", "F"}
KINDS_OF = {w: [k for k in data.OP_ORDER if data.WORKLOADS[w].get(k, 0) > 0] for w in data.WORKLOADS}


def workload_name(letter, clients):
    return f"{letter}.{clients}clients"


def split_workload(name):
    letter, _, c = name.partition(".")
    assert c.endswith("clients"), name
    return letter, int(c[: -len("clients")])


def cell_list(backends, scale=SCALE, clients=CLIENT_COUNTS):
    """Every cell of the study: the six workloads at every client count, the write ones in `bounded`, then the check cell `A@strict` at the smallest client count for every engine
    that has a strict setting of its own (an engine flagged `stricter` has the one cell)."""
    out = []
    for b in backends:
        for w in data.RUN_ORDER:
            for c in clients:
                out.append(
                    {
                        "backend": b,
                        "lane": LANE,
                        "scale": scale,
                        "workload": workload_name(w, c),
                        "durability_class": kd.DEFAULT_CLASS if w in WRITE_WORKLOADS else "-",
                    }
                )
        if kd.CHECK_CLASS in kd.classes_of(b):
            out.append(
                {
                    "backend": b,
                    "lane": LANE,
                    "scale": scale,
                    "workload": workload_name(kd.CHECK_WORKLOAD, kd.check_clients(clients)),
                    "durability_class": kd.CHECK_CLASS,
                }
            )
    return out


def is_check(cell):
    """The strict check cell: solo, n=3, not part of the parallel pass."""
    return cell.get("durability_class") == kd.CHECK_CLASS


def is_write(cell):
    return split_workload(cell["workload"])[0] in WRITE_WORKLOADS


def workload_forms(forms, letter):
    """The forms entry of a workload from the entries of its operations: all must have a form. `forms` is {kind: entry} as `qualify` wrote it."""
    entries = {k: forms.get(k) for k in KINDS_OF[letter]}
    for k, e in entries.items():
        if e is None:
            return {}
        if not e.get("form"):
            return dict(e, error=f"{k}: {e.get('error')}")
    return {
        "form": ", ".join(f"{k}:{e['form']}" for k, e in entries.items()),
        "kinds": {k: e["form"] for k, e in entries.items()},
        "outcome": "rewrite" if any(e["outcome"] == "rewrite" for e in entries.values()) else "answered",
    }


# ---------------------------------------------------------------- what one run does


class Check:
    """The answers of one run, checked after the clock has stopped (design 3.9: data integrity before the time counts). The clients only hold what they got
    back (`held`); checking in the clients would take the GIL from the clients that are being timed. The check replays the trace in order, so a single client
    is compared with the state the table had at that position (versions written so far, keys inserted so far)."""

    def __init__(self, oracle, single):
        self.oracle, self.single = oracle, single
        self.bad = []
        self.verified = 0

    def fail(self, i, why):
        if len(self.bad) < 5:
            self.bad.append(f"op {i}: {why}")

    def record(self, i, key, kn, rec, cur):
        if rec is None:
            return self.fail(i, f"{key} was not found")

        def allowed(f):
            return self.oracle.allowed(kn, data.FIELDS.index(f))

        last = (lambda f: cur.get((kn, data.FIELDS.index(f)), 0)) if self.single else None
        ok, why = data.check_record(key, rec, self.oracle.seed, allowed, last)
        self.verified += 1
        if not ok:
            self.fail(i, f"{key}: {why}")

    def scan(self, i, start, length, held, live, cur):
        n, khash, asc, first, last = held
        if not asc or n > length or (n and first[0] < start):
            return self.fail(i, f"scan from {start}: keys not ascending, below the start or more than {length}")
        if self.single:
            want = self.oracle.scan_expected(live, start, length)
            if n != len(want) or khash != keys_hash(want):
                return self.fail(i, f"scan from {start}: {n} keys differ from the {len(want)} the table holds")
        else:
            ini = self.oracle.sorted_initial
            floor = min(length, len(ini) - bisect.bisect_left(ini, start))
            if n < floor:
                return self.fail(i, f"scan from {start}: {n} keys, at least {floor} exist")
        for k, rec in ((first, last) if n > 1 else (first,)) if n else ():
            if k not in self.oracle.index:
                return self.fail(i, f"scan returned {k}, not a key of the trace")
            self.record(i, k, self.oracle.index[k], rec, cur)

    def verify(self, trace, held):
        """`held`: [(position, answer)] of the timed operations whose answers were kept: the record of a read or read-modify-write, the summary of a scan."""
        by = dict(held)
        live = list(self.oracle.sorted_initial) if self.single else None
        cur = {}
        names = self.oracle.names
        for i in range(len(trace)):
            op, kn, arg, ver = trace.op(i)
            h = by.get(i)
            if h is not None:
                if op == data.SCAN:
                    self.scan(i, names[kn], arg, h, live, cur)
                else:
                    self.record(i, names[kn], kn, h, cur)
            if self.single:
                if op == data.UPDATE or op == data.RMW:
                    cur[(kn, arg)] = ver
                elif op == data.INSERT:
                    bisect.insort(live, names[kn])


def keys_hash(keys):
    """A hash of a list of keys that is the same in every process (the built-in `hash` of a string differs between processes)."""
    return hashlib.blake2b("\n".join(keys).encode(), digest_size=8).digest()


def summarize_scan(res):
    """What is kept of a scan result: its length, a hash of its keys in order, whether they ascend, and its first and last record."""
    keys = [k for k, _ in res]
    return (len(res), keys_hash(keys), keys == sorted(keys), res[0] if res else None, res[-1] if res else None)


class ClientError(RuntimeError):
    """A client failed; the text names the first failure (`Type: message`) and which client it was."""


def build_plans(trace, oracle, ins_pos, clients):
    """Split the trace by client: position i goes to client i % clients, in trace order. Each client gets its warm-up and its timed positions as tuples
    `(position, op, key, field or scan length, version, position of the insert it depends on or -1)`; the key names are looked up here, so that a client holds
    only its own slice."""
    names, warm = oracle.names, trace.header["warm"]
    plans = [{"warm": [], "timed": []} for _ in range(clients)]
    for i in range(len(trace)):
        op, kn, arg, ver = trace.op(i)
        dep = -1 if op == data.INSERT else ins_pos.get(kn, -1)
        plans[i % clients]["warm" if i < warm else "timed"].append((i, op, names[kn], arg, ver, dep))
    return plans


class PeerStopped(Exception):
    """Another client went over the cap: this one stops at its next operation (#728)."""


def replay(ops, call, acked, seed, lat, keep, stop=None):
    """Run the operations of one client. Returns its active seconds: the span minus the time spent outside the clock (building a payload, waiting until the
    insert that an operation depends on is acknowledged, and keeping an answer). `lat` ({kind: array of seconds}) and `keep` ([(position, answer)]) are None in
    the warm-up."""
    perf = time.perf_counter
    t_begin, excl = perf(), 0.0
    for i, op, key, arg, ver, dep in ops:
        if stop is not None and stop.is_set():
            raise PeerStopped("another client went over the cap")
        tp = perf()
        if dep >= 0:
            while not acked[dep]:
                if stop is not None and stop.is_set():
                    raise PeerStopped("another client went over the cap")
                time.sleep(0)
            if (
                stop is not None and stop.is_set()
            ):  # the wait can end because the client that went over the cap released it (#732)
                raise PeerStopped("another client went over the cap")
        kind = data.OP_NAMES[op]
        if op == data.INSERT:
            payload = dict(zip(data.FIELDS, data.record_values(key)))
        elif op == data.UPDATE or op == data.RMW:
            f = data.FIELDS[arg]
            payload = data.value(key, f, ver, seed)
        t0 = perf()
        with (
            tcells.capped_op() as t
        ):  # the client's own reply wait is longer than the cap (#726): a late answer or a late failure is over cap, not a sample
            if op == data.READ:
                res = call[kind](key)
            elif op == data.UPDATE:
                call[kind](key, {f: payload})
            elif op == data.INSERT:
                call[kind](key, payload)
            elif op == data.SCAN:
                res = call[kind](key, arg)
            else:
                res = call[kind](key, f, payload)
        t1 = perf()
        if op == data.INSERT:
            acked[i] = 1
        if lat is not None:
            lat[kind].append(t.seconds)
        if keep is not None:
            if op == data.SCAN:
                keep.append((i, summarize_scan(res)))
            elif (op == data.READ or op == data.RMW) and i % VERIFY_EVERY == 0:
                keep.append((i, res))
        excl += t0 - tp
        if keep is not None:
            excl += perf() - t1
    return (perf() - t_begin) - excl


def client_main(t, plan, open_session, barrier, acked, seed, kinds, keep_answers, out, stop=None):
    """One client: open its own session, replay the warm-up, wait at the barrier, replay the timed positions, and put its result on `out`: `(t, payload)`
    with the active seconds, the latencies per operation kind (arrays of seconds) and the kept answers, or `{"error": text}`."""
    sess = None
    released = False  # past the last barrier: every peer has been let through, so there is nothing left to abort
    tcells.core.set_slot_index(
        t + 1
    )  # this client's entry of the cap file: the driver ends the run if an operation of this client passes the cap (#725)
    try:
        sess = open_session()
        call = {k: getattr(sess, kinds[k]) for k in kinds}
        barrier.wait()  # every session is open
        replay(plan["warm"], call, acked, seed, None, None, stop)
        barrier.wait()  # the warm-up is over for every client, then the clock
        released = True
        lat, keep = {k: array.array("d") for k in data.OP_NAMES.values()}, ([] if keep_answers else None)
        span = replay(plan["timed"], call, acked, seed, lat, keep, stop)
        out.put((t, {"span": span, "lat": lat, "held": keep or []}))
    except BaseException as e:
        if stop is not None and isinstance(e, tcells.OpOverCap):
            stop.set()  # the peers stop at their next operation, close their sessions and release their waits
        acked_all(acked)
        if not released:
            # Only a failure before the last barrier releases peers that wait there. After it, an abort could only break a peer that was let through
            # but has not woken yet: that peer would end with BrokenBarrierError before its first operation and the over-cap one would never run (#739).
            try:
                barrier.abort()
            except Exception:
                pass
        out.put(
            (
                t,
                {
                    "error": f"{type(e).__name__}: {e}"[:500],
                    "secondary": isinstance(e, (threading.BrokenBarrierError, PeerStopped)),
                    "over_cap": isinstance(e, tcells.OpOverCap),
                },
            )
        )
    finally:
        if sess is not None:
            sess.close()


def _watch_parent(pid):
    """A client process ends with the run that started it (the run is stopped hard by the cap watchdog, which skips the exit of its children)."""
    while True:
        time.sleep(0.5)
        if os.getppid() != pid:
            os._exit(1)


def process_entry(t, plan, spec, barrier, acked, seed, kinds, keep_answers, out, parent_pid, stop):
    threading.Thread(target=_watch_parent, args=(parent_pid,), daemon=True).start()
    factory, kwargs = spec
    client_main(t, plan, lambda: factory(**kwargs), barrier, acked, seed, kinds, keep_answers, out, stop)


def acked_all(acked):
    """A client that failed releases the others that wait for an insert it would have made."""
    for j in range(len(acked)):
        acked[j] = 1


def run_clients(eng, plans, n, kinds, seed, keep_answers, mode):
    """Start one client per plan, in a process (the registered mode) or a thread, collect their results after they finish. Returns (wall seconds, {kind:
    latencies}, held answers): the wall is the longest active time of a client."""
    clients = len(plans)
    if clients > tcells.core.CAP_CLIENTS:
        raise ValueError(
            f"{clients} clients: the cap file has entries for at most {tcells.core.CAP_CLIENTS} clients; run with --clients "
            f"{tcells.core.CAP_CLIENTS} or fewer, or raise _SLOTS in table_lanes/table_core.py"
        )
    if mode == "threads":
        acked, barrier, out, stop = bytearray(n), threading.Barrier(clients), queue.Queue(), threading.Event()
        workers = [
            threading.Thread(
                target=client_main,
                args=(t, plans[t], eng.session, barrier, acked, seed, kinds, keep_answers, out, stop),
            )
            for t in range(clients)
        ]
    else:
        ctx = multiprocessing.get_context("spawn")
        acked, barrier, out, stop = ctx.RawArray("b", n), ctx.Barrier(clients), ctx.Queue(), ctx.Event()
        spec = eng.client_spec()
        workers = [
            ctx.Process(
                target=process_entry,
                args=(t, plans[t], spec, barrier, acked, seed, kinds, keep_answers, out, os.getpid(), stop),
                daemon=True,
            )
            for t in range(clients)
        ]
    for w in workers:
        w.start()
    results = {}
    while len(results) < clients:  # read before join: a client with a large answer blocks until the parent has read it
        try:
            t, payload = out.get(timeout=1)
            results[t] = payload
            continue
        except queue.Empty:
            pass
        gone = [t for t, w in enumerate(workers) if t not in results and not w.is_alive()]
        if gone:
            try:  # a result put just before the exit may still be on its way
                t, payload = out.get(timeout=2)
                results[t] = payload
            except queue.Empty:
                for t in gone:
                    results[t] = {
                        "error": f"client {t} ended without a result (exit code {getattr(workers[t], 'exitcode', None)})",
                        "secondary": False,
                    }
                acked_all(acked)
    for w in workers:
        w.join()
    errors = [r for r in results.values() if "error" in r]
    if errors:
        over = next((r for r in errors if r.get("over_cap")), None)
        if (
            over is not None
        ):  # a client over the cap makes the cell `over cap`, whatever an ordinary failure of another client came first (#728)
            raise tcells.OpOverCap(over["error"])
        first = next((r for r in errors if not r["secondary"]), errors[0])
        raise ClientError(first["error"])
    lat = {k: array.array("d") for k in data.OP_NAMES.values()}
    held = []
    for r in results.values():
        for k, v in r["lat"].items():
            lat[k].extend(v)
        held.extend(r["held"])
    return max(r["span"] for r in results.values()), lat, held


def percentile(xs, q):
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else None


def run_workload(eng, cell, forms, trace, oracle, seed, row):
    letter, clients = split_workload(cell["workload"])
    n = len(trace)
    mode = mode_of(eng)
    check = Check(oracle, clients == 1)
    plans = build_plans(trace, oracle, data.insert_positions(trace), clients)
    kids0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    eng.release_for_clients(mode)
    try:
        wall, lat, held = run_clients(eng, plans, n, forms["kinds"], seed, True, mode)
    finally:
        eng.reclaim_after_clients(mode)
    kids = resource.getrusage(resource.RUSAGE_CHILDREN)
    row["children_cpu_s"] = (kids.ru_utime + kids.ru_stime) - (kids0.ru_utime + kids0.ru_stime)
    row["children_maxrss_mib"] = kids.ru_maxrss / 1024.0
    warm = trace.header["warm"]
    check.verify(trace, held)
    ok_run, bad = not check.bad, list(check.bad)
    ok_state, note_state = oracle.check_state(eng.rows(), clients == 1)
    allv = sorted(x for v in lat.values() for x in v)
    per = {
        k: {
            "n": len(v),
            "median_ms": statistics.median(v) * 1000,
            "p95_ms": percentile(sorted(v), 0.95) * 1000,
            "p99_ms": percentile(sorted(v), 0.99) * 1000,
        }
        for k, v in lat.items()
        if v
    }
    med = statistics.median(allv) * 1000
    tput = len(allv) / wall if wall > 0 else None
    note = "; ".join(bad[:3]) + ("" if ok_state else ("; " if bad else "") + "state: " + note_state)
    row.update(
        {
            "clients": clients,
            "client_mode": mode,
            "ops": len(allv),
            "warm_ops": warm,
            "median_ms": med,
            "p95_ms": percentile(allv, 0.95) * 1000,
            "p99_ms": percentile(allv, 0.99) * 1000,
            "total_s": wall,
            "ops_per_s": tput,
            "per_op": per,
            "verified_records": check.verified,
            "answer_ok": bool(ok_run and ok_state),
            "answer_note": note,
            "metrics": {"median_ms": med, "ops_per_s": tput},
        }
    )
    return row


def execute(cell, eng, store, run_dir, forms, trace, oracle, claim_cpus, emit, seed=data.SEED):
    """Run one cell once; `emit(row, hard)` receives the finished row. `forms` is {kind: entry} as `qualify` wrote it."""
    emit = hostjob.emit_with_cell_fields(
        emit, claim_cpus
    )  # the cell's cores and CPU quota on every row (mmdbbench#754)
    letter, clients = split_workload(cell["workload"])

    def body(row, on_cap):
        row["exec_t0"] = time.time()
        row["scan"] = False
        if mode_of(eng) == "processes" and clients > 1 and is_write(cell) and not eng.MULTI_PROCESS_WRITERS:
            row.update(
                {
                    "outcome": "cannot express",
                    "error": f"{eng.name} allows one process to write to a database file, so {clients} writing clients in "
                    "separate processes cannot be run; the cell is not run in the client mode of the registration (a separate row set, "
                    f"{eng.name}_threads, runs the clients as threads of one process)",
                    "metrics": {},
                    "clients": clients,
                    "client_mode": mode_of(eng),
                }
            )
            return
        f = workload_forms(forms, letter)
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
        row.update(
            {
                "form": f["form"],
                "form_outcome": f["outcome"],
                "trace_sha256": trace.header.get("sha256"),
                "distribution": trace.header["distribution"],
            }
        )
        run_workload(eng, cell, f, trace, oracle, seed, row)
        row["outcome"] = f["outcome"] if row["answer_ok"] else "wrong"

    return tcells.run_envelope(cell, eng, store, run_dir, claim_cpus, emit, is_write(cell), body, harness=HARNESS)


# ---------------------------------------------------------------- qualify: pick the form of each operation, untimed

QUAL_VERSION = 10**9


def qualify_kind(eng, kind, recordcount, classify, seed=data.SEED):
    """Try the engine's forms of one operation in order on records outside the timed trace (a qualify copy of the store); the first with a right answer wins.
    Returns the forms entry: {"form", "outcome", "tried"} or {"outcome", "error", "tried"}. `classify(exc)` names an error (`syntax` or `error`)."""
    tried, kinds, last = [], set(), None
    for k, form in enumerate(eng.forms_of(kind)):
        sess = None
        try:
            sess = eng.session()
            if not hasattr(sess, form):
                raise NotImplementedError(f"the session class has no form {form}")
            fn = getattr(sess, form)
            f = data.FIELDS[3]
            if kind == "read":
                key = data.key_name(0)
                r = fn(key)
                ok, note = data.check_record(key, r or {})[0], ""
            elif kind == "update":
                key, v = data.key_name(1), data.value(data.key_name(1), f, QUAL_VERSION + k, seed)
                fn(key, {f: v})
                r = sess.read(key)
                ok, note = bool(r) and r[f] == v, ""
            elif kind == "insert":
                key = data.key_name(recordcount + 10**6 + k)
                fn(key, dict(zip(data.FIELDS, data.record_values(key))))
                r = sess.read(key)
                ok, note = bool(r) and data.check_record(key, r)[0], ""
            elif kind == "scan":
                start = data.key_name(2)
                res = fn(start, 5)
                keys = [x for x, _ in res]
                ok = (
                    len(res) == 5
                    and keys == sorted(keys)
                    and keys[0] == start
                    and all(data.check_record(x, rec, seed)[0] for x, rec in res)
                )
                note = f"{len(res)} records"
            else:
                key, v = data.key_name(3), data.value(data.key_name(3), f, QUAL_VERSION + k, seed)
                rec = fn(key, f, v)
                r = sess.read(key)
                ok, note = bool(rec) and data.check_record(key, rec)[0] and bool(r) and r[f] == v, ""
            tried.append({"form": form, "status": "ok" if ok else "wrong", "note": note})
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
        finally:
            if sess is not None:
                sess.close()
    outcome = "wrong" if "wrong" in kinds else ("cannot express" if kinds == {"syntax"} else "error")
    return {"outcome": outcome, "error": last, "tried": tried}
