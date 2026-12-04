"""The cells of the key-value lane (design 3.9: YCSB 0.17.0 workloads A to F) as data, and the executor of one run.

A cell is (backend, lane, scale, workload, durability class), the key format of the table lanes (`tl_core.cell_id`). The workload part carries the registered
client count: `A.c8` is workload A with 8 clients. Workload C only reads and has no durability class (`-`); the other five write and run at `relaxed` and
`strict`. Every run starts from a fresh copy of the loaded store and replays one recorded trace (`kv_data`), so a cell does not depend on the cells run before.
"""
import os
import statistics
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "tablelanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bisect  # noqa: E402

import kv_data as data  # noqa: E402
import tl_cells as tcells  # noqa: E402

HARNESS = "kvlane/1"
LANE = "kv"
SCALE = "ycsb_small"

# The client counts of the registration. PLACEHOLDER: the design leaves them open (8.2, question 2) and the numbers here are not registered. They are a
# parameter of every command (`--clients`), never a constant of a cell.
CLIENT_COUNTS = (1, 8, 32)
# What a run checks after the clock has stopped. A record costs about 150 microseconds to check in pure Python, so the checks that YCSB does not do at all are
# bounded: YCSB's `verifyRow` covers every read and every read-modify-write (all of them are kept and checked here, `VERIFY_EVERY = 1`; the answers are held in
# memory until the phase ends), but not scans. A scan result is checked for its keys (exactly, for one client) and for its first and last record in full.
VERIFY_EVERY = 1
CLIENT_MODE = "threads"       # in-process clients are threads, one session each (8.2, question 2 asks threads or processes; not decided)

# id, name, mix as the design table states it, distribution, tier, logical queries of the design table it covers
CELLS = [
    ("A", "update heavy", "read 0.5, update 0.5", "zipfian", "A, D", (1, 2)),
    ("B", "read mostly", "read 0.95, update 0.05", "zipfian", "A, D", (1, 2)),
    ("C", "read only", "read 1", "zipfian", "A, D", (1,)),
    ("D", "read latest", "read 0.95, insert 0.05", "latest", "A, D", (1, 3)),
    ("E", "short ranges", "scan 0.95, insert 0.05, scans of up to 100 records, uniform length", "zipfian", "A, D", (3, 4)),
    ("F", "read-modify-write", "read 0.5, read-modify-write 0.5", "zipfian", "A, D", (1, 5)),
]
BY_ID = {c[0]: dict(zip(("id", "name", "mix", "distribution", "tier", "queries"), c)) for c in CELLS}
WRITE_WORKLOADS = {"A", "B", "D", "E", "F"}
KINDS_OF = {w: [k for k in data.OP_ORDER if data.WORKLOADS[w].get(k, 0) > 0] for w in data.WORKLOADS}


def workload_name(letter, clients):
    return f"{letter}.c{clients}"


def split_workload(name):
    letter, _, c = name.partition(".c")
    return letter, int(c)


def cell_list(backends, scale=SCALE, clients=CLIENT_COUNTS, durabilities=("relaxed", "strict")):
    out = []
    for b in backends:
        for w in data.RUN_ORDER:
            for c in clients:
                for d in (durabilities if w in WRITE_WORKLOADS else ("-",)):
                    out.append({"backend": b, "lane": LANE, "scale": scale, "workload": workload_name(w, c), "durability_class": d})
    return out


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
    return {"form": ", ".join(f"{k}:{e['form']}" for k, e in entries.items()), "kinds": {k: e["form"] for k, e in entries.items()},
            "outcome": "rewrite" if any(e["outcome"] == "rewrite" for e in entries.values()) else "answered"}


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
        allowed = lambda f: self.oracle.allowed(kn, data.FIELDS.index(f))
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
            if n != len(want) or khash != hash(tuple(want)):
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


def summarize_scan(res):
    """What is kept of a scan result: its length, a hash of its keys in order, whether they ascend, and its first and last record."""
    keys = [k for k, _ in res]
    return (len(res), hash(tuple(keys)), keys == sorted(keys), res[0] if res else None, res[-1] if res else None)


def run_phase(sessions, trace, rng, forms, oracle, acked, ins_pos, seed, lat, held):
    """Replay trace positions `rng` with one thread per session. Returns the wall seconds of the span: throughput is operations over the longest active time of
    a client. A thread takes the next position from a shared counter, waits (outside the clock) until the insert an operation depends on is acknowledged, and
    builds its payload before the clock starts; the time spent on those two is subtracted from its span. When `held` is a list, the answers of reads,
    read-modify-writes (every `VERIFY_EVERY`-th) and scans are kept in it for `Check.verify`."""
    pos = iter(range(rng.start, rng.stop))
    nxt = lambda: next(pos, None)
    barrier = threading.Barrier(len(sessions))
    spans, errors, lock = [0.0] * len(sessions), [], threading.Lock()
    perf = time.perf_counter
    names = oracle.names

    def worker(t):
        s, excl, mine, keep = sessions[t], 0.0, {k: [] for k in data.OP_NAMES.values()}, []
        call = {k: getattr(s, forms[k]) for k in forms}
        barrier.wait()
        t_begin = perf()
        try:
            while True:
                i = nxt()
                if i is None:
                    break
                op, kn, arg, ver = trace.op(i)
                tp = perf()
                key = names[kn]
                dep = ins_pos.get(kn)
                if dep is not None and op != data.INSERT:
                    while not acked[dep]:
                        time.sleep(0)
                kind = data.OP_NAMES[op]
                if op == data.INSERT:
                    payload = dict(zip(data.FIELDS, data.record_values(key)))
                elif op in (data.UPDATE, data.RMW):
                    f = data.FIELDS[arg]
                    payload = data.value(key, f, ver, seed)
                t0 = perf()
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
                mine[kind].append(t1 - t0)
                if op == data.INSERT:
                    acked[i] = 1
                if held is not None:
                    if op == data.SCAN:
                        keep.append((i, summarize_scan(res)))
                    elif (op == data.READ or op == data.RMW) and i % VERIFY_EVERY == 0:
                        keep.append((i, res))
                excl += t0 - tp
        except Exception as e:
            errors.append(e)
            acked_all(acked)
        spans[t] = (perf() - t_begin) - excl
        with lock:
            for k, v in mine.items():
                lat[k].extend(v)
            if held is not None:
                held.extend(keep)

    threads = [threading.Thread(target=worker, args=(t,)) for t in range(len(sessions))]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    if errors:
        raise errors[0]
    return max(spans)


def acked_all(acked):
    """A client that failed releases the others that wait for an insert it would have made."""
    for j in range(len(acked)):
        acked[j] = 1


def percentile(xs, q):
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else None


def run_workload(eng, cell, forms, trace, oracle, seed, row):
    letter, clients = split_workload(cell["workload"])
    warm, n = trace.header["warm"], len(trace)
    check = Check(oracle, clients == 1)
    held = []
    sessions = [eng.session() for _ in range(clients)]
    acked = bytearray(n)
    ins_pos = data.insert_positions(trace)
    kinds = forms["kinds"]
    lat_warm = {k: [] for k in data.OP_NAMES.values()}
    lat = {k: [] for k in data.OP_NAMES.values()}
    try:
        run_phase(sessions, trace, range(0, warm), kinds, oracle, acked, ins_pos, seed, lat_warm, None)
        wall = run_phase(sessions, trace, range(warm, n), kinds, oracle, acked, ins_pos, seed, lat, held)
    finally:
        for s in sessions:
            s.close()
    check.verify(trace, held)
    ok_run, bad = not check.bad, list(check.bad)
    ok_state, note_state = oracle.check_state(eng.rows(), clients == 1)
    allv = sorted(x for v in lat.values() for x in v)
    per = {k: {"n": len(v), "median_ms": statistics.median(v) * 1000, "p95_ms": percentile(sorted(v), 0.95) * 1000, "p99_ms": percentile(sorted(v), 0.99) * 1000}
           for k, v in lat.items() if v}
    med = statistics.median(allv) * 1000
    tput = len(allv) / wall if wall > 0 else None
    note = "; ".join(bad[:3]) + ("" if ok_state else ("; " if bad else "") + "state: " + note_state)
    row.update({"clients": clients, "client_mode": CLIENT_MODE if clients > 1 else "single", "ops": len(allv), "warm_ops": warm, "median_ms": med,
                "p95_ms": percentile(allv, 0.95) * 1000, "p99_ms": percentile(allv, 0.99) * 1000, "total_s": wall, "ops_per_s": tput, "per_op": per,
                "verified_records": check.verified, "answer_ok": bool(ok_run and ok_state), "answer_note": note,
                "metrics": {"median_ms": med, "ops_per_s": tput}})
    return row


def execute(cell, eng, store, run_dir, forms, trace, oracle, claim_cpus, emit, seed=data.SEED):
    """Run one cell once; `emit(row, hard)` receives the finished row. `forms` is {kind: entry} as `qualify` wrote it."""
    letter, clients = split_workload(cell["workload"])

    def body(row, on_cap):
        row["exec_t0"] = time.time()
        row["scan"] = False
        f = workload_forms(forms, letter)
        if not f.get("form"):
            row.update({"outcome": f.get("outcome", "not run"), "error": f.get("error", "no form was qualified"), "tried": f.get("tried"), "metrics": {}})
            return
        row.update({"form": f["form"], "form_outcome": f["outcome"], "trace_sha256": trace.header.get("sha256"), "distribution": trace.header["distribution"]})
        run_workload(eng, cell, f, trace, oracle, seed, row)
        row["outcome"] = f["outcome"] if row["answer_ok"] else "wrong"

    return tcells.run_envelope(cell, eng, store, run_dir, claim_cpus, emit, is_write(cell), body, harness=HARNESS)


# ---------------------------------------------------------------- qualify: pick the form of each operation, untimed

QUAL_VERSION = 10 ** 9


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
                key = data.key_name(recordcount + 10 ** 6 + k)
                fn(key, dict(zip(data.FIELDS, data.record_values(key))))
                r = sess.read(key)
                ok, note = bool(r) and data.check_record(key, r)[0], ""
            elif kind == "scan":
                start = data.key_name(2)
                res = fn(start, 5)
                keys = [x for x, _ in res]
                ok = len(res) == 5 and keys == sorted(keys) and keys[0] == start and all(data.check_record(x, rec, seed)[0] for x, rec in res)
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
