"""The cells of the key-value lane (design 3.9: YCSB 0.17.0 workloads A to F) as data, and the executor of one run.

A cell is (backend, lane, scale, workload, durability class), the key format of the table lanes (`table_core.cell_id`). The workload part carries the registered
client count: `A.8clients` is workload A with 8 clients. Workload C only reads and has no durability class (`-`); the other five write and run in the class
`bounded` (design 3.0), and workload A at its smallest client count runs once more at `strict`: the check cell (`key_value_durability`). An engine flagged `stricter`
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
import types

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bisect  # noqa: E402

from client_runner import (  # noqa: E402
    import_numpy,
    LATENCY_NOTE,
    MODES as CLIENT_MODES,
    P99_MIN_OPS,
    ClientError,
    PeerFailed,
    announce,
    collect,
    percentile,
    pipes,
    wait_at,
    watch_parent as _watch_parent,
    _Window,
)
import key_value_data as data  # noqa: E402
import key_value_durability as kd  # noqa: E402
import table_cells as tcells  # noqa: E402
import hostjob  # noqa: E402

HARNESS = "key_value_lane/1"
LANE = "key_value"
SCALE = "ycsb_small"

# The client counts of the registration. PLACEHOLDER: the design leaves them open (8.2, question 2) and the numbers here are not registered. They are a
# parameter of every command (`--clients`), never a constant of a cell.
# The timed design runs all six workloads of YCSB (amendment of 2026-12-25, #993) at 1, 2, and 4 clients (amendment of 2026-12-31, #1065). Fewer workloads and every client count stay available (`--workloads`, `--clients`). `ALL_CLIENT_COUNTS` are the counts of the 26.12 pass.
ALL_CLIENT_COUNTS = (1, 8, 32)
CLIENT_COUNTS = (1, 2, 4)
TIMED_WORKLOADS = tuple(data.RUN_ORDER)
# What a run checks after the clock has stopped. A record costs about 150 microseconds to check in pure Python, so the checks that YCSB does not do at all are
# bounded: YCSB's `verifyRow` covers every read and every read-modify-write (all of them are kept and checked here, `VERIFY_EVERY = 1`; the answers are held in
# memory until the phase ends), but not scans. A scan result is checked for its keys (exactly, for one client) and for its first and last record in full.
VERIFY_EVERY = 1
# The client mode (design 8.2, question 2, decided: processes). A client is a process started with the `spawn` method, with its own engine session and its own
# slice of the trace. `threads` stays as an opt-in (`KV_CLIENT_MODE=threads`, `--client-mode threads`) for tests and for looking at the harness; with threads the
# GIL is handed between the clients, so the numbers measure the harness as well and are not used for registered numbers.
CLIENT_MODE_ENV = "KV_CLIENT_MODE"
# The time limit of a run (humemai/mmdbbench#788, registered in PREREG-key-value-lane.md before any timed run of the next pass). The timed phase ends after
# `TIMED_LIMIT_S` seconds or when its operations are done, whichever comes first, and the warm-up ends after `WARM_LIMIT_S` seconds or its operations. One
# deadline per phase is shared by every client: it is `start + limit`, where `start` is the clock of the first client let through the gate of the phase.
# The environment variables change the limits for a smoke or a test (read in the parent; the clients get the values as arguments).
TIMED_LIMIT_S = 60.0  # the window of every other test (docs/decisions.md, 2026-12-31)
WARM_LIMIT_S = 10.0
TIMED_LIMIT_ENV = "KV_TIMED_LIMIT_S"
WARM_LIMIT_ENV = "KV_WARM_LIMIT_S"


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


def limits():
    """(warm limit, timed limit) in seconds: the registered values, or the environment's (a smoke or a test)."""

    def one(name, default):
        v = os.environ.get(name)
        if v is None or v == "":
            return default
        x = float(v)
        if x <= 0:
            raise ValueError(f"{name} must be a positive number of seconds, got {v}")
        return x

    return one(WARM_LIMIT_ENV, WARM_LIMIT_S), one(TIMED_LIMIT_ENV, TIMED_LIMIT_S)


def workload_name(letter, clients):
    return f"{letter}.{clients}clients"


def split_workload(name):
    letter, _, c = name.partition(".")
    assert c.endswith("clients"), name
    return letter, int(c[: -len("clients")])


def cell_list(backends, scale=SCALE, clients=CLIENT_COUNTS, workloads=TIMED_WORKLOADS):
    """Every cell of the study: the workloads (default all six, A to F; `workloads` picks fewer) at every client count, the write ones in `bounded`, then the check cell `A@strict` at the smallest client count for every engine
    that has a strict setting of its own (an engine flagged `stricter` has the one cell)."""
    out = []
    for b in backends:
        for w in [x for x in data.RUN_ORDER if x in workloads]:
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
    """The strict check cell. The mixed pass runs it like every other cell (design 3.0)."""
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

    def verify(self, trace, held, done=None):
        """`held`: [(position, answer)] of the timed operations whose answers were kept: the record of a read or read-modify-write, the summary of a scan.
        `done`: a byte per trace position, 1 for an operation that was acknowledged (None: all of them). A run that stopped at its time limit never ran the rest
        of the trace, so only the acknowledged operations move the state that the answers are compared with."""
        by = dict(held)
        live = list(self.oracle.sorted_initial) if self.single else None
        cur = {}
        names = self.oracle.names
        for i in range(len(trace)):
            if done is not None and not done[i]:
                continue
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


def build_plans(trace, oracle, ins_pos, clients):
    """Split the trace by client: position i goes to client i % clients, in trace order. Each client gets its warm-up and its timed positions as tuples
    `(position, op, key, field or scan length, version, position of the insert it depends on or -1)`; the key names are looked up here, so that a client holds
    only its own slice."""
    names, warm = oracle.names, trace.header["warm"]
    plans = [{"warm": [], "timed": [], "warm_n": warm} for _ in range(clients)]
    for i in range(len(trace)):
        op, kn, arg, ver = trace.op(i)
        dep = -1 if op == data.INSERT else ins_pos.get(kn, -1)
        plans[i % clients]["warm" if i < warm else "timed"].append((i, op, names[kn], arg, ver, dep))
    return plans


class PeerStopped(Exception):
    """Another client went over the cap: this one stops at its next operation (#728)."""


def replay(ops, call, acked, seed, lat, keep, stop=None, deadline=None, done=None, info=None, settled_below=None):
    """Run the operations of one client. Returns its active seconds: the span minus the time spent outside the clock (building a payload, waiting until the
    insert that an operation depends on is acknowledged, and keeping an answer). `lat` ({kind: array of seconds}) and `keep` ([(position, answer)]) are None in
    the warm-up.

    `deadline` is a `time.monotonic()` reading shared by every client of the phase (None: no limit). It is checked before every operation and inside the wait for
    an insert; a client that reaches it stops with the operations it has done, never in the middle of one, and `info["stopped"]` says so. No client leaves a peer
    waiting: every peer has the same deadline, and its wait for an insert ends at it. `done` (a bytearray with a byte per trace position) gets a 1 for each
    acknowledged operation. `settled_below`: the positions under it will never run again (the warm-up is over), so an operation that depends on an insert of
    that range which was not acknowledged is skipped (`info["skipped"]`), not waited for."""
    perf, mono = time.perf_counter, time.monotonic
    t_begin, excl = perf(), 0.0
    for i, op, key, arg, ver, dep in ops:
        if stop is not None and stop.is_set():
            raise PeerStopped("another client went over the cap")
        if deadline is not None and mono() >= deadline:
            info["stopped"] = True
            break
        tp = perf()
        if dep >= 0:
            if settled_below is not None and dep < settled_below and not acked[dep]:
                info["skipped"] = info.get("skipped", 0) + 1
                continue
            late = False
            while not acked[dep]:
                if stop is not None and stop.is_set():
                    raise PeerStopped("another client went over the cap")
                if deadline is not None and mono() >= deadline:
                    late = True
                    break
                time.sleep(0)
            if not late and deadline is not None and mono() >= deadline:
                late = True  # the insert was acknowledged after the deadline: the operation is not started
            if late:
                info["stopped"] = True
                excl += perf() - tp  # the last wait is outside the clock, like every other wait
                break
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
        if done is not None:
            done[i] = 1
        if info is not None:
            info["n"] = info.get("n", 0) + 1
            if deadline is not None and mono() > deadline:
                info["after"] = info.get("after", 0) + 1  # it started inside the window, so it counts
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


def phase_deadline(clock, slot, limit):
    """The shared deadline of a phase: the clock of the first client that reads it, plus the limit (None: no limit). `clock` is an array of doubles shared by the
    clients (one slot per phase, 0.0 until the first client sets it). It has no lock: a client killed inside one would leave the others waiting (#999), and two
    clients that arrive together write readings that are microseconds apart."""
    if clock is None or limit is None:
        return None
    if clock[slot] == 0.0:
        clock[slot] = time.monotonic()
    return clock[slot] + limit


class StopFlag:
    """`is_set` and `set` of an event for client processes, without its lock: every client calls `is_set` before each operation, and one that is killed inside
    `multiprocessing.Event.is_set` leaves all the others waiting (#999)."""

    def __init__(self, ctx):
        self.raw = ctx.RawValue("b", 0)

    def is_set(self):
        return bool(self.raw.value)

    def set(self):
        self.raw.value = 1


def client_main(
    t,
    plan,
    open_session,
    start,
    go,
    release,
    failed,
    acked,
    seed,
    kinds,
    keep_answers,
    out,
    stop=None,
    done=None,
    clock=None,
    limits_s=(None, None),
):
    """`start`, `go` and `release` are semaphores that the parent opens (`client_runner._Window`): the client says `open` when its session is open and waits
    for `start`, says `ready` after the warm-up and waits for `go`, and says `done` after its last operation and waits for `release`.

    One client: open its own session, replay the warm-up, replay the timed positions, and put its result on `out`: `(t, payload)`
    with the active seconds, the latencies per operation kind (arrays of seconds) and the kept answers, or `{"error": text}`."""
    sess = None
    tcells.core.set_slot_index(
        t + 1
    )  # this client's entry of the cap file: the driver ends the run if an operation of this client passes the cap (#725)
    try:
        sess = open_session()
        call = {k: getattr(sess, kinds[k]) for k in kinds}
        out.put(("open", t))
        wait_at(start, failed)  # every session is open
        warm_info, info = {}, {}
        replay(
            plan["warm"],
            call,
            acked,
            seed,
            None,
            None,
            stop,
            phase_deadline(clock, 0, limits_s[0]),
            done,
            warm_info,
        )
        out.put(("ready", t))
        wait_at(go, failed)  # the warm-up is over for every client and the parent has marked the start, then the clock
        lat, keep = {k: array.array("d") for k in data.OP_NAMES.values()}, ([] if keep_answers else None)
        t_first = (
            time.monotonic()
        )  # the wall clock of the timed phase (`CLOCK_MONOTONIC` is shared by the processes of one host)
        span = replay(
            plan["timed"],
            call,
            acked,
            seed,
            lat,
            keep,
            stop,
            phase_deadline(clock, 1, limits_s[1]),
            done,
            info,
            settled_below=plan.get("warm_n"),
        )
        t_last = time.monotonic()
        out.put(("done", sum(len(v) for v in lat.values())))
        release.acquire()  # the parent marks the end first: nothing below is in the CPU figure
        out.put(
            (
                t,
                {
                    "span": span,
                    "t_first": t_first,
                    "t_last": t_last,
                    "lat": lat,
                    "held": keep or [],
                    "stopped": bool(info.get("stopped")),
                    "skipped": info.get("skipped", 0),
                    "after": info.get("after", 0),
                    "warm_done": warm_info.get("n", 0),
                    "warm_stopped": bool(warm_info.get("stopped")),
                },
            )
        )
    except BaseException as e:
        if stop is not None and isinstance(e, tcells.OpOverCap):
            stop.set()  # the peers stop at their next operation, close their sessions and release their waits
        acked_all(acked)
        out.put(
            (
                t,
                {
                    "error": f"{type(e).__name__}: {e}"[:500],
                    "secondary": isinstance(e, (PeerFailed, PeerStopped)),
                    "over_cap": isinstance(e, tcells.OpOverCap),
                    "at": time.monotonic(),
                },
            )
        )
    finally:
        if sess is not None:
            sess.close()


def process_entry(
    t,
    plan,
    spec,
    start,
    go,
    release,
    failed,
    acked,
    seed,
    kinds,
    keep_answers,
    out,
    parent_pid,
    stop,
    done,
    clock,
    limits_s,
):
    threading.Thread(target=_watch_parent, args=(parent_pid,), daemon=True).start()
    factory, kwargs = spec
    client_main(
        t,
        plan,
        lambda: factory(**kwargs),
        start,
        go,
        release,
        failed,
        acked,
        seed,
        kinds,
        keep_answers,
        out,
        stop,
        done,
        clock,
        limits_s,
    )


def acked_all(acked):
    """A client that failed releases the others that wait for an insert it would have made."""
    for j in range(len(acked)):
        acked[j] = 1


def run_clients(eng, plans, n, kinds, seed, keep_answers, mode, limits_s=(None, None)):
    """Start one client per plan, in a process (the registered mode) or a thread, collect their results after they finish. Returns (wall seconds, {kind:
    latencies}, held answers, extra): the wall is the longest active time of a client. `limits_s` is (warm limit, timed limit) in seconds, None for no limit.
    `extra` is {"done": a byte per trace position, 1 for an acknowledged operation, "per_client": the timed operations each client completed, "warm_done": the
    warm-up operations completed, "limit_hit": a client stopped at the deadline of the timed phase, "warm_limit_hit": the same for the warm-up, "skipped":
    timed operations not run because the insert they depend on was never acknowledged}."""
    clients = len(plans)
    if clients > tcells.core.CAP_CLIENTS:
        raise ValueError(
            f"{clients} clients: the cap file has entries for at most {tcells.core.CAP_CLIENTS} clients; run with --clients "
            f"{tcells.core.CAP_CLIENTS} or fewer, or raise _SLOTS in table_lanes/table_core.py"
        )
    if mode == "threads":
        import_numpy()
        acked, out, stop = bytearray(n), queue.Queue(), threading.Event()
        done, clock = bytearray(n), [0.0, 0.0]
        start, go, release = (threading.Semaphore(0) for _ in range(3))
        failed = types.SimpleNamespace(value=0)
        workers = [
            threading.Thread(
                target=client_main,
                args=(
                    t,
                    plans[t],
                    eng.session,
                    start,
                    go,
                    release,
                    failed,
                    acked,
                    seed,
                    kinds,
                    keep_answers,
                    out,
                    stop,
                    done,
                    clock,
                    limits_s,
                ),
            )
            for t in range(clients)
        ]
    else:
        ctx = multiprocessing.get_context("spawn")
        acked, out, stop = ctx.RawArray("b", n), pipes(ctx, clients), StopFlag(ctx)
        done, clock = ctx.RawArray("b", n), ctx.RawArray("d", 2)
        start, go, release = (ctx.Semaphore(0) for _ in range(3))
        failed = ctx.RawValue("b", 0)
        spec = eng.client_spec()
        workers = [
            ctx.Process(
                target=process_entry,
                args=(
                    t,
                    plans[t],
                    spec,
                    start,
                    go,
                    release,
                    failed,
                    acked,
                    seed,
                    kinds,
                    keep_answers,
                    out[t][1],
                    os.getpid(),
                    stop,
                    done,
                    clock,
                    limits_s,
                ),
                daemon=True,
            )
            for t in range(clients)
        ]
    window = _Window(
        clients, mode, start, go, release, failed
    )  # the meter's timed window: from the end of the warm-up to the last client's end

    def gone():  # a client that died releases the ones waiting for it
        window.fail()
        acked_all(acked)

    results = collect(workers, out, gone, window.note)
    errors = [r for r in results.values() if "error" in r]
    if errors:
        over = next((r for r in errors if r.get("over_cap")), None)
        if (
            over is not None
        ):  # a client over the cap makes the cell `over cap`, whatever an ordinary failure of another client came first (#728)
            raise tcells.OpOverCap(over["error"])
        errors.sort(
            key=lambda r: r.get("at", float("inf"))
        )  # the parent may read two pipes out of the order of the failures
        first = next((r for r in errors if not r["secondary"]), errors[0])
        raise ClientError(first["error"])
    lat = {k: array.array("d") for k in data.OP_NAMES.values()}
    held = []
    for r in results.values():
        for k, v in r["lat"].items():
            lat[k].extend(v)
        held.extend(r["held"])
    extra = {
        "wall_s": max(r["t_last"] for r in results.values()) - min(r["t_first"] for r in results.values()),
        "done": bytearray(done),
        "per_client": [sum(len(v) for v in results[t]["lat"].values()) for t in range(clients)],
        "warm_done": sum(r["warm_done"] for r in results.values()),
        "limit_hit": any(r["stopped"] for r in results.values()),
        "warm_limit_hit": any(r["warm_stopped"] for r in results.values()),
        "skipped": sum(r["skipped"] for r in results.values()),
        "ops_after_window": sum(r["after"] for r in results.values()),
    }
    return max(r["span"] for r in results.values()), lat, held, extra


def run_workload(eng, cell, forms, trace, oracle, seed, row):
    letter, clients = split_workload(cell["workload"])
    n = len(trace)
    mode = mode_of(eng)
    warm_limit, timed_limit = limits()
    plans = build_plans(trace, oracle, data.insert_positions(trace), clients)
    kids0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    announce(row, clients, mode)
    eng.release_for_clients(mode)
    try:
        wall, lat, held, extra = run_clients(eng, plans, n, forms["kinds"], seed, True, mode, (warm_limit, timed_limit))
    finally:
        eng.reclaim_after_clients(mode)
    kids = resource.getrusage(resource.RUSAGE_CHILDREN)
    row["children_cpu_s"] = (kids.ru_utime + kids.ru_stime) - (kids0.ru_utime + kids0.ru_stime)
    row["children_maxrss_mib"] = kids.ru_maxrss / 1024.0
    warm = trace.header["warm"]
    # What was acknowledged is what the checks count: a run that stopped at its limit never ran the rest of the trace (#788). The answers that were kept are
    # checked against the writes that were acknowledged, and the state of the table is the loaded records plus the acknowledged inserts.
    done = extra["done"]
    stopped = extra["limit_hit"] or extra["warm_limit_hit"]
    oracle = oracle.restricted(done) if stopped or extra["skipped"] else oracle
    check = Check(oracle, clients == 1)
    check.verify(trace, held, done if stopped or extra["skipped"] else None)
    ok_run, bad = not check.bad, list(check.bad)
    ok_state, note_state = oracle.check_state(eng.rows(), clients == 1)
    allv = sorted(x for v in lat.values() for x in v)
    per = {
        k: {
            "n": len(v),
            "median_ms": statistics.median(v) * 1000,
            "p95_ms": percentile(sorted(v), 0.95) * 1000,
            "p99_ms": percentile(sorted(v), 0.99) * 1000 if len(v) >= P99_MIN_OPS else None,
        }
        for k, v in lat.items()
        if v
    }
    ops = len(allv)
    med = statistics.median(allv) * 1000 if allv else None
    tput = ops / wall if wall > 0 and ops else None
    # `ops_per_s` divides by the longest active time of a client (what the clients spent inside their operations: payload building, waiting for an insert and keeping an answer are out). With more
    # clients than CPUs the time a client waits for a CPU in those parts is out too, so it can exceed the throughput of the wall clock; the wall figure is recorded beside it (#879).
    wall_timed = extra.get("wall_s")
    tput_wall = ops / wall_timed if wall_timed and wall_timed > 0 and ops else None
    note = "; ".join(bad[:3]) + ("" if ok_state else ("; " if bad else "") + "state: " + note_state)
    row.update(
        {
            "clients": clients,
            "client_mode": mode,
            "ops": ops,
            "warm_ops": warm,
            "median_ms": med,
            "p95_ms": percentile(allv, 0.95) * 1000 if allv else None,
            "p99_ms": percentile(allv, 0.99) * 1000 if ops >= P99_MIN_OPS else None,
            "total_s": wall,
            "ops_per_s": tput,
            "timed_wall_s": wall_timed,
            "ops_per_s_wall": tput_wall,
            "latency_is": LATENCY_NOTE,
            "per_op": per,
            "verified_records": check.verified,
            "answer_ok": bool(ok_run and ok_state),
            "answer_note": note,
            "metrics": {"ops_per_s": tput} if allv else {},
            # the time limit (#788): what was set, what was done, and what ended the run
            "time_limit_s": timed_limit,
            "warm_limit_s": warm_limit,
            "ops_planned": n - warm,
            "ops_completed": ops,
            "ops_completed_per_client": extra["per_client"],
            "warm_ops_completed": extra["warm_done"],
            "ended_by": "limit" if extra["limit_hit"] else "count",
            "warm_ended_by": "limit" if extra["warm_limit_hit"] else "count",
            "skipped_ops": extra["skipped"],
            "ops_after_window": extra["ops_after_window"],
        }
    )
    return row


def execute(cell, eng, store, run_dir, forms, trace, oracle, claim_cpus, emit, seed=data.SEED):
    """Run one cell once; `emit(row, hard)` receives the finished row. `forms` is {kind: entry} as `qualify` wrote it."""
    emit = hostjob.emit_with_cell_fields(emit, None)  # the cell's cores and CPU quota on every row (mmdbbench#754)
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
        if not row["ops_completed"]:
            row["outcome"] = "not finished"
            row["error"] = f"no timed operation was completed within the limit of {row['time_limit_s']:g} s"
        else:
            row["outcome"] = f["outcome"] if row["answer_ok"] else "wrong"

    return tcells.run_limited(cell, eng, store, run_dir, claim_cpus, emit, is_write(cell), body, harness=HARNESS)


# ---------------------------------------------------------------- qualify: pick the form of each operation, untimed

QUAL_VERSION = 10**9


def qualify_kind(eng, kind, recordcount, classify, seed=data.SEED):
    """Try the engine's forms of one operation in order on records outside the timed trace (a qualify copy of the store); the first with a right answer wins.
    Returns the forms entry: {"form", "outcome", "tried"} or {"outcome", "error", "tried"}. `classify(exc)` names an error (`syntax` or `error`)."""
    tried, kinds, last = [], set(), None
    for k, form in enumerate(eng.forms_of(kind)):
        sess = None
        try:
            tcells.core.arm_query(kind, form, eng, tried)  # the cap of one query, seen from outside the process (#846)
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
            status = tcells.core.stopped_outcome(fallback="error")
            tried.append({"form": form, "status": status, "error": err})
            if status == "out of memory":  # its server is gone, or a process of its own was killed: the query ends here
                return {"outcome": status, "error": err, "tried": tried}
            kinds.add(classify(e))
            last = err
        finally:
            tcells.core.disarm_query()
            if sess is not None:
                sess.close()
    outcome = "wrong" if "wrong" in kinds else ("cannot express" if kinds == {"syntax"} else "error")
    return {"outcome": outcome, "error": last, "tried": tried}
