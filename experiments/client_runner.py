"""Several clients at the same time, the part every lane shares (mmdbbench#898).

The key-value lane brought the client machinery; what is not about its traces lives here (the client modes, the parent watch, the collection of the clients'
results, the percentile) and it imports it from here. The other lanes run their short operations through `run`: every client opens its own session, runs its
warm-up, waits until every client has done the same, then runs its operations one after the other (a closed loop). Throughput is the completed operations over the wall clock from
the first client's start to the last client's end; latency is the service time of one operation, retries included. The answers are kept and given back, and the
lane checks them after the clock has stopped.

A session is any object with `op(x) -> answer` and `close()`, and optionally `is_conflict(exc) -> bool` for a write that the engine refused because another client
was writing (retried inside the clock, at most `MAX_RETRIES` times per operation, counted). `opener` is `(factory, kwargs)`: the factory must be a module-level
function so that a `spawn`ed process can import it. In the `threads` mode the kwargs may hold a live engine object.
"""

import array
import contextlib
import functools
import multiprocessing
import os
import pickle
import queue
import re
import threading
import time
import types
from multiprocessing import connection

import memory_peak

# The throughput cells of the table, document and text lanes run at these counts through this module, one client included, so that they are like for like
# (#1065); the count ends their workload id (`point_read.1clients`). The CPU and memory of a test do not grow with the count.
CLIENT_COUNTS = (1, 2, 4)
_SUFFIX = re.compile(r"\.(\d+)clients$")
MODES = ("processes", "threads")
# A write that keeps being refused is an error of the cell, not a longer wait. The back-off doubles from 1 ms up to 100 ms.
MAX_DISTINCT = 64  # distinct answers of one operation that are kept for the check after the clock; a read with more is not checked, so no figure
MAX_RETRIES = 200
BACKOFF_S, BACKOFF_MAX_S = 0.001, 0.1
# A short operation takes microseconds, so one pass over a lane's operation list would be over before eight clients had all started. Each client instead goes
# round its own part of the list until this much time has passed (and at least once), the same for every engine. `MMDB_CLIENTS_RUN_S` changes it for a smoke.
RUN_S = 60.0  # docs/decisions.md, 2026-12-31
WARMUP_S = 10.0  # at least this long, and at least one pass of the client's share; never longer than the window, so a smoke stays short
RUN_ENV = "MMDB_CLIENTS_RUN_S"

LATENCY_NOTE = (
    "service time in a closed loop: each client sends its next operation after the answer to the last, so the latency is the time the engine took to answer and holds no queueing time; "
    "the throughput is what that many clients got through, not a rate the engine was offered"
)
EMBEDDED_CORES_NOTE = "the clients and the engine are in one application and share the cell's cores and memory limit"
SERVED_CORES_NOTE = "the client processes and the server run in one container and share its CPU quota and memory limit"


def with_clients(workload, clients):
    """The workload id of the cell of `workload` with that many clients."""
    return f"{workload}.{clients}clients"


def counted(workload):
    """Whether the workload id names a number of clients: such a cell runs through `run`, at 1 client as at 4."""
    return bool(_SUFFIX.search(workload))


def split(workload):
    """(workload without the client suffix, number of clients) of a cell's workload id."""
    m = _SUFFIX.search(workload)
    return (workload[: m.start()], int(m[1])) if m else (workload, 1)


def announce(row, clients, mode):
    """Put the client count and mode on the row and publish it again, before any client starts: the driver completes the published row when it ends a run that
    hangs, and the row of such a run has to say how its clients ran."""
    import table_core

    row.update(clients=clients, client_mode=mode)
    table_core.publish_cap_row(row)


def percentile(xs, q):
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else None


P99_MIN_OPS = 1000  # a 99th percentile of fewer operations is the maximum or close to it


def tail_fields(times_ms):
    """`p95_ms` and `p99_ms` of a cell's timed operations; no p99 under `P99_MIN_OPS` operations."""
    xs = sorted(times_ms)
    return {"p95_ms": percentile(xs, 0.95), "p99_ms": percentile(xs, 0.99) if len(xs) >= P99_MIN_OPS else None}


class WrongAnswer(Exception):
    """A session got an answer that cannot be right, such as no row for a key that must exist. It is the database's result, not a failure of the harness."""


class ClientError(RuntimeError):
    """A client failed; the text names the first failure (`Type: message`)."""


class PeerFailed(Exception):
    """Another client failed or died before the timed part: this one ends at the gate it waits at."""


def wait_at(gate, failed):
    """Wait for the parent's permit. `failed.value` is set when the parent gave it because a client is gone (`_Window.fail`)."""
    gate.acquire()
    if failed.value:
        raise PeerFailed("another client failed before the timed part")


def watch_parent(pid):
    """A client process ends with the run that started it (the run is stopped hard by the cap watchdog, which skips the exit of its children)."""
    while True:
        time.sleep(0.5)
        if os.getppid() != pid:
            os._exit(1)


class Outbox:
    """The writing end of one client process's own pipe. `put` sends in the calling thread. A `multiprocessing.Queue` sends from a feeder thread under a lock
    that all clients share, so a client killed in that moment left the others unable to send anything (#999)."""

    def __init__(self, conn):
        self.conn = conn

    def put(self, message):
        self.conn.send(message)


def pipes(ctx, clients):
    """One (reading end, `Outbox`) per client process: what `collect` reads."""
    ends = [ctx.Pipe(duplex=False) for _ in range(clients)]
    return [(reader, Outbox(writer)) for reader, writer in ends]


def _take(message, results, on_note):
    """One message of a client: a result (client, payload), or a note (kind, value) that goes to `on_note`."""
    t, payload = message
    if isinstance(t, str):
        on_note(t, payload)
        return
    results[t] = payload
    if isinstance(payload, dict) and "error" in payload:
        on_note("error", t)  # the others wait for this client


def _gone(t, worker):
    return {
        "error": f"client {t} ended without a result (exit code {getattr(worker, 'exitcode', None)})",
        "secondary": False,
        "at": time.monotonic(),
    }


def collect(workers, out, on_gone=lambda: None, on_note=lambda kind, payload: None):
    """Start the workers and return {client: payload}. `out` is the queue of clients that are threads, or the `pipes` of clients that are processes. It is read
    before any join: a client with a large answer blocks until the parent has read it. A worker that ended without a result gets an `error` payload, and
    `on_gone` releases whoever waits for it. A message whose first item is a string is not a result: it goes to `on_note`."""
    if isinstance(out, list):
        return _collect_pipes(workers, out, on_gone, on_note)
    clients = len(workers)
    for w in workers:
        w.start()
    results = {}
    while len(results) < clients:
        try:
            _take(out.get(timeout=1), results, on_note)
            continue
        except queue.Empty:
            pass
        gone = [t for t, w in enumerate(workers) if t not in results and not w.is_alive()]
        if gone:
            try:  # a result put just before the exit may still be on its way
                _take(out.get(timeout=2), results, on_note)
            except queue.Empty:
                for t in gone:
                    results[t] = _gone(t, workers[t])
                on_gone()
    for w in workers:
        w.join()
    return results


def _collect_pipes(workers, ends, on_gone, on_note):
    """`collect` for processes: the parent waits on the pipes and on the processes together."""
    for w, (_, box) in zip(workers, ends):
        w.start()
        box.conn.close()  # the client holds the only writing end, so its death is the end of its pipe
    results = {}
    while len(results) < len(workers):
        waiting = [t for t in range(len(workers)) if t not in results]
        connection.wait([ends[t][0] for t in waiting] + [workers[t].sentinel for t in waiting])
        gone = []
        for t in waiting:
            reader = ends[t][0]
            ended = not workers[
                t
            ].is_alive()  # asked before the reading: what it sent before it ended is then in the pipe
            try:
                while t not in results and reader.poll():
                    _take(reader.recv(), results, on_note)
            except (EOFError, OSError):  # the end of the pipe, or a message that the kill cut off
                ended = True
            if ended and t not in results:
                gone.append(t)
        for t in gone:
            workers[t].join(5)  # for the exit code
            results[t] = _gone(t, workers[t])
        if gone:
            on_gone()
    for w in workers:
        w.join()
    return results


def _op_guard(cap):
    """The cap of one operation of the table kit (`table_cells.capped_op`), or a plain timer."""
    if cap:
        import table_cells

        return table_cells.capped_op
    return _timer


def _pilot_guard():
    """The outside limit of one operation when a multi-client pilot runs it (`pilot_limit`); the lanes have their own supervisors."""
    if "MMDB_PILOT_ROOT" not in os.environ:
        return contextlib.nullcontext()
    import pilot_limit

    return pilot_limit.limit(query="operation")


class _Timed:
    seconds = 0.0


@contextlib.contextmanager
def _timer():
    t = _Timed()
    t0 = time.perf_counter()
    yield t
    t.seconds = time.perf_counter() - t0


def _one(session, x):
    """Run one operation, retrying a write conflict. Returns (answer, retries)."""
    conflict = getattr(session, "is_conflict", None)
    delay, retries = BACKOFF_S, 0
    while True:
        try:
            return session.op(x), retries
        except Exception as e:
            if conflict is None or retries >= MAX_RETRIES or not conflict(e):
                raise
        retries += 1
        time.sleep(delay)
        delay = min(delay * 2, BACKOFF_MAX_S)


def _client(
    t,
    opener,
    warm,
    timed,
    start,
    go,
    release,
    failed,
    out,
    cap,
    deadline,
    run_s,
    variants,
    keep_all,
    one_pass,
    interrupted=None,
    once=False,
    warm_rounds=False,
):
    session = None
    try:
        if cap:
            import table_core

            table_core.set_slot_index(t + 1)  # this client's entry of the cap file (#725)
        guard = _op_guard(cap)
        factory, kwargs = opener
        session = factory(**kwargs)
        same = getattr(session, "same", None) or _same
        out.put(("open", t))
        wait_at(start, failed)  # every session is open
        # the warm-up: one pass of the client's share, then round again until `WARMUP_S` has passed (`run_s=0`, a fixed list of transactions: one pass)
        warmed, warm_other, warm_ops = [], {}, 0
        unchecked = 0  # answers that differ from every kept one once `MAX_DISTINCT` are kept
        every, warm_every = [], []  # `keep_all`: [(position in the client's share, answer)] of every operation
        warm_end = time.monotonic() + min(WARMUP_S, run_s)
        while warm and (warm_ops < len(warm) or (not once and time.monotonic() < warm_end)):
            if interrupted is not None and interrupted.is_set():
                raise PeerFailed("warm-up interrupted")
            k = warm_ops % len(warm)
            with guard(), _pilot_guard():
                x = warm[k]
                if variants:  # the first version, or with `warm_rounds` the next one at each round of the warm-up
                    x = x[(warm_ops // len(warm)) % len(x) if warm_rounds else 0]
                answer = _one(session, x)[0]
            if keep_all:
                warm_every.append((k, answer))
            elif warm_ops < len(warm):
                warmed.append(answer)
            else:
                unchecked += _keep(
                    warmed[k], warm_other, k, answer, same
                )  # a later pass that answers differently is checked too
            warm_ops += 1
        out.put(("ready", t))
        wait_at(go, failed)  # the warm-up is over for every client and the parent has marked the start, then the clock
        if hasattr(session, "start"):
            session.start()
        lat, first, other, retries = array.array("d"), {}, {}, 0
        t_first = time.monotonic()  # CLOCK_MONOTONIC is shared by the processes of one host
        i, n = 0, len(timed)
        late = 0  # operations that finished after the end of the window (they started inside it and count)
        # `deadline` is the one end of the window of all clients: a client that wakes late starts no operation after it (a first pass that is owed runs whole)
        while n and (not once or i < n) and ((one_pass and i < n) or time.monotonic() < deadline.value):
            if interrupted is not None and interrupted.is_set():
                raise PeerFailed("driver interrupted")
            k = i % n
            x = (
                timed[k][(i // n) % len(timed[k])] if variants else timed[k]
            )  # the next version of a write at each round
            with guard() as tm, _pilot_guard():
                answer, r = _one(session, x)
            ended = time.monotonic()  # before the bookkeeping, which is no part of the operation
            lat.append(tm.seconds)
            retries += r
            late += run_s > 0 and ended > deadline.value  # `run_s=0`: a fixed pass, no window
            # the distinct answers of an operation are kept, up to MAX_DISTINCT: enough to check them without holding millions of rows
            if keep_all:
                every.append((k, answer))
            elif k not in first:
                first[k] = answer
            else:
                unchecked += _keep(first[k], other, k, answer, same)
            i += 1
        t_last = time.monotonic()
        stats = session.stats() if hasattr(session, "stats") else None  # the session's own totals of the timed part
        out.put(("done", len(lat)))
        release.acquire()  # the parent marks the end first: nothing below is in the CPU figure or beside another client's clock
        finish = getattr(session, "finish", None)
        if (
            finish is not None
        ):  # turn a reply into what the lane compares (and what can leave the process), after the clock
            first = {k: finish(v) for k, v in first.items()}
            other = {k: [finish(v) for v in vs] for k, vs in other.items()}
            warmed = [finish(v) for v in warmed]
            warm_other = {k: [finish(v) for v in vs] for k, vs in warm_other.items()}
            every = [(k, finish(v)) for k, v in every]
            warm_every = [(k, finish(v)) for k, v in warm_every]
        result = {
            "t_first": t_first,
            "t_last": t_last,
            "lat": lat,
            "first": first,
            "other": other,
            "warmed": warmed,
            "warm_other": warm_other,
            "unchecked": unchecked,
            "warm_ops": warm_ops,
            "every": every,
            "warm_every": warm_every,
            "stats": stats,
            "late": late,
        }
        out.put((t, {**result, "retries": retries}))
    except BaseException as e:
        out.put(
            (
                t,
                {
                    "error": f"{type(e).__name__}: {e}"[:500],
                    "secondary": isinstance(e, PeerFailed),
                    "over_cap": type(e).__name__ == "OpOverCap",
                    "wrong_answer": type(e).__name__ == "WrongAnswer",
                },
            )
        )
    finally:
        if session is not None:
            session.close()


def _same(a, b):
    try:
        return bool(a == b)
    except ValueError:  # arrays
        return repr(a) == repr(b)


def _keep(first, other, k, answer, same=_same):
    """Keep `answer` of operation `k` in `other[k]` when it differs from `first` and from those kept. Returns 1 when it differs but there is no room left."""
    if same(first, answer) or any(same(a, answer) for a in other.get(k, ())):
        return 0
    seen = other.setdefault(k, [])
    if len(seen) >= MAX_DISTINCT - 1:
        return 1
    seen.append(answer)
    return 0


def _process_entry(parent_pid, *args):
    threading.Thread(target=watch_parent, args=(parent_pid,), daemon=True).start()
    _client(*args)


class _Window:
    """The gates of the clients and their timed window, seen from the parent: it releases them when every session is open and again when every one has warmed up,
    and marks the cell's meter (#901) from that second release to the last client's end, with the operations of all clients together. The meter reads the client scope's `cpu.stat`, which holds the client processes; without a scope its
    fallback (`getrusage` of this process) does not see them while they live, so clients that are processes then get no CPU figure."""

    def __init__(self, clients, mode, start, go, release, failed, deadline=None, run_s=0.0):
        self.deadline, self.run_s = deadline, run_s  # None: a lane whose clients run a fixed list under its own limits
        self.clients, self.start, self.go, self.release, self.abort = clients, start, go, release, failed
        meter = memory_peak.METER
        self.marked = meter is not None and (mode == "threads" or bool(meter.client_dir))
        if self.marked and mode != "threads":
            meter.live_children = True
        self.opened, self.ready, self.done, self.ops, self.failed = 0, 0, 0, 0, False

    def note(self, kind, value):
        if kind == "open":
            self.opened += 1
            if self.opened == self.clients and not self.failed:
                self._open(self.start)
        elif kind == "ready":
            self.ready += 1
            if self.ready == self.clients and not self.failed:
                if self.marked:
                    memory_peak.window_mark("start")
                if self.deadline is not None:  # CLOCK_MONOTONIC is shared by the processes of one host
                    self.deadline.value = time.monotonic() + self.run_s
                self._open(self.go)
        elif kind == "done":
            self.done, self.ops = self.done + 1, self.ops + value
            if self.done == self.clients:
                if self.marked:
                    memory_peak.window_mark("end", self.ops)
                self._open(self.release)
        elif kind == "error":
            self.fail()

    def fail(self):
        """A client is gone or failed: no figure, and nobody waits for it."""
        self.failed = True
        if self.ready < self.clients:  # `go` was not opened: whoever waits at `start` or `go` ends there
            self.abort.value = (
                1  # not later: a client let through `go` but not yet awake still runs, as the over-cap one must (#739)
            )
        self._open(self.start)
        self._open(self.go)
        self._open(self.release)

    def _open(self, gate):
        """One permit per client. A gate is a semaphore, not an event or a barrier: `multiprocessing.Event.set()` and `Barrier.abort()` wait until every
        sleeper has woken up, so they never return when the kernel has killed a client that slept on it (memory limit)."""
        for _ in range(self.clients):
            gate.release()


def run_seconds():
    v = os.environ.get(RUN_ENV)
    return float(v) if v else RUN_S


def deal(items, clients):
    """Item i goes to client i % clients, in order."""
    return [list(items[t::clients]) for t in range(clients)]


# The attributes of an open engine that are its connections (each client makes its own) or large data a client has no use for.
_NOT_STATE = {
    "cx", "db", "cl", "es", "client", "sysdb", "coll", "col", "handles", "sess", "sid", "txn", "driver", "sqlite3", "psycopg", "humemdb",
    "duckdb", "vec_ids", "vec_matrix", "qvecs",
}  # fmt: skip


def picklable_state(eng):
    """What a client process needs to be the same engine object as the open one, without its connections: every attribute that can be sent to it."""
    out = {}
    for k, v in eng.__dict__.items():
        if k in _NOT_STATE:
            continue
        try:
            pickle.dumps(v)
        except Exception:  # noqa: BLE001 - a lock, a socket, a module: it belongs to the parent
            continue
        out[k] = v
    return out


# ---------------------------------------------------------------- the engine classes that share the table lanes' connect protocol
# An engine class says `client_mode(writes)`, and gives `client_state()` and `client_connect(writes)` for a process, or `client_thread_copy()` for a thread
# (table_engines.Engine).


class FormSession:
    """One client of a lane that calls a form of the engine by name on prepared arguments (document, text). `call(eng, form, *args)`, a module-level function,
    replaces the lookup by name for a lane with forms that are not methods of the engine."""

    def __init__(self, eng, form, workload=None, call=None):
        self.eng, self.form, self.workload, self.call = eng, form, workload, call
        # an engine whose rows may come in any order, or whose averages differ in their last digits, says when two answers are the same one
        same = getattr(eng, "same_answer", None)
        if same:
            self.same = functools.partial(same, workload)

    def op(self, args):
        if self.call:
            return self.call(self.eng, self.form, *args)
        return getattr(self.eng, self.form)(*args)

    def finish(self, answer):
        normalize = getattr(self.eng, "normalize", None)
        return normalize(self.workload, answer) if normalize else answer

    def is_conflict(self, exc):
        check = getattr(self.eng, "is_conflict", None)
        return bool(check) and check(exc)

    def close(self):
        self.eng.client_close()


def process_form_client(module, backend, ctor, state, writes, form, workload, call=None):
    import importlib

    eng = importlib.import_module(module).ENGINES[backend](**ctor)
    eng.__dict__.update(state)
    eng.client_connect(writes)
    return FormSession(eng, form, workload, call)


def thread_form_client(engine, form, workload, call=None):
    return FormSession(engine.client_thread_copy(), form, workload, call)


def form_opener(eng, module, form, workload, writes, call=None):
    """(client mode, opener) for `run` on an engine object of a lane."""
    mode = eng.client_mode(writes)
    if mode == "threads":
        return mode, (thread_form_client, {"engine": eng, "form": form, "workload": workload, "call": call})
    ctor = {"cpus": eng.cpus, "mem_gb": eng.mem_gb, "durability": eng.durability}
    kwargs = {"module": module, "backend": eng.name, "ctor": ctor, "state": eng.client_state()}
    return mode, (process_form_client, {**kwargs, "writes": writes, "form": form, "workload": workload, "call": call})


def import_numpy():
    """Import NumPy, where installed, before client threads start. A package that imports it on first use (`arcadedb`, through `_lazy_numpy`) takes a
    NumPy that another thread is still importing from `sys.modules`, and the client fails with "partially initialized module 'numpy'"."""
    with contextlib.suppress(ImportError):
        import numpy  # noqa: F401


def run(
    opener,
    warm,
    timed,
    mode="processes",
    cap=False,
    *,
    clients,
    run_s=None,
    variants=False,
    keep_all=False,
    one_pass=True,
    reads=False,
    once=False,
    warm_rounds=False,
):
    """`warm` and `timed` are the lane's own operation lists; they are dealt to the clients in turn. Returns a dict: `ops`, `wall_s`, `ops_per_s`, `median_ms`,
    `p99_ms` (None under 1,000 operations), `retries`, `per_client`, `answers` ([(position in `timed`, answer)]: every operation that ran, once, and once more
    where a later run of it answered differently), `warm_answers` ([(position in `warm`, answer)]) and `runs` (how often each timed operation ran). With
    `variants`, an operation is a sequence of argument lists and each round of a client takes the next one, so that a repeated write changes the record again
    (an identical update is a no-op in several engines); warm-up takes the first, or with `warm_rounds` the next one at each of its own rounds
    (an insert whose versions are new records; `warm_runs` says how often each warm-up operation ran). With `keep_all`, `answers` and `warm_answers` hold the answer of every run of
    every operation (a lane that counts what the database did). Without `one_pass`, the window ends at its time even where a client has not been through its
    share (a share that is a long stream and not a list of cases that must all be answered).

    With `reads`, the lane checks the answers themselves: no measured operation starts after the window (the warm-up still goes through the whole share, so
    every operation has an answer), and an operation with more than `MAX_DISTINCT` different answers is a `ClientError`, since not all of them can be checked.

    With `once`, an operation runs at most once (an append that must not be repeated): the warm-up is the warm list, and the window ends at its time or when
    every client is through its share."""
    one_pass = one_pass and not reads and not once
    run_s = run_seconds() if run_s is None else run_s
    if mode not in MODES:
        raise ValueError(f"client mode {mode!r}: one of {', '.join(MODES)}")
    warm_parts, parts = deal(warm, clients), deal(timed, clients)
    if mode == "threads":
        import_numpy()
        out = queue.Queue()
        start, go, release = (threading.Semaphore(0) for _ in range(3))
        failed = types.SimpleNamespace(value=0)
        deadline = types.SimpleNamespace(value=0.0)
        interrupted = threading.Event()
        workers = [
            threading.Thread(
                target=_client,
                args=(
                    t,
                    opener,
                    warm_parts[t],
                    parts[t],
                    start,
                    go,
                    release,
                    failed,
                    out,
                    cap,
                    deadline,
                    run_s,
                    variants,
                    keep_all,
                    one_pass,
                ),
                kwargs={"interrupted": interrupted, "once": once, "warm_rounds": warm_rounds},
            )
            for t in range(clients)
        ]
    else:
        ctx = multiprocessing.get_context("spawn")
        out = pipes(ctx, clients)
        start, go, release = (ctx.Semaphore(0) for _ in range(3))
        failed = ctx.RawValue("b", 0)
        deadline = ctx.RawValue("d", 0.0)
        workers = [
            ctx.Process(
                target=_process_entry,
                args=(
                    os.getpid(),
                    t,
                    opener,
                    warm_parts[t],
                    parts[t],
                    start,
                    go,
                    release,
                    failed,
                    out[t][1],
                    cap,
                    deadline,
                    run_s,
                    variants,
                    keep_all,
                    one_pass,
                    None,  # interrupted: threads only
                    once,
                    warm_rounds,
                ),
                daemon=True,
            )
            for t in range(clients)
        ]
    window = _Window(clients, mode, start, go, release, failed, deadline, run_s)
    try:
        results = collect(workers, out, window.fail, window.note)
    except BaseException:
        # A signal can interrupt the parent while clients wait at any of the three gates.
        # Stop between operations and close thread cursors before the caller closes the shared store.
        if mode == "threads":
            interrupted.set()
            window.fail()
            for worker in workers:
                if worker.ident is not None:
                    worker.join()
        raise
    errors = [results[t] for t in sorted(results) if "error" in results[t]]
    if errors:
        over = next((r for r in errors if r.get("over_cap")), None)
        if over is not None:
            import table_cells

            raise table_cells.OpOverCap(over["error"])
        wrong = next((r for r in errors if r.get("wrong_answer")), None)
        if wrong is not None:
            raise WrongAnswer(wrong["error"])
        raise ClientError(next((r for r in errors if not r["secondary"]), errors[0])["error"])
    unchecked = sum(r["unchecked"] for r in results.values())
    if reads and unchecked:
        raise ClientError(
            f"{unchecked} answers could not be checked: more than {MAX_DISTINCT} different answers to one operation"
        )
    answers = [(t + k * clients, a) for t in range(clients) for k, a in results[t]["first"].items()]
    answers += [(t + k * clients, a) for t in range(clients) for k, vs in results[t]["other"].items() for a in vs]
    warm_answers = [(t + k * clients, a) for t in range(clients) for k, a in enumerate(results[t]["warmed"])]
    warm_answers += [
        (t + k * clients, a) for t in range(clients) for k, vs in results[t]["warm_other"].items() for a in vs
    ]
    if keep_all:
        answers = [(t + k * clients, a) for t in range(clients) for k, a in results[t]["every"]]
        warm_answers = [(t + k * clients, a) for t in range(clients) for k, a in results[t]["warm_every"]]
    runs = [0] * len(timed)
    for t in range(clients):
        done, size = len(results[t]["lat"]), len(parts[t])
        for k in range(size):
            runs[t + k * clients] = (done - k + size - 1) // size
    warm_runs = [0] * len(warm)
    for t in range(clients):
        done, size = results[t]["warm_ops"], len(warm_parts[t])
        for k in range(size):
            warm_runs[t + k * clients] = (done - k + size - 1) // size
    lat = _merged([r["lat"] for r in results.values()])  # in seconds, sorted
    wall = max(r["t_last"] for r in results.values()) - min(r["t_first"] for r in results.values())
    ops = len(lat)
    return {
        "clients": clients,
        "warm_ops": sum(
            r["warm_ops"] for r in results.values()
        ),  # every warm-up operation: a write lane counts them in the final state
        "ops": ops,
        "ops_after_window": sum(r["late"] for r in results.values()),
        "wall_s": wall,
        "ops_per_s": ops / wall if wall > 0 else None,
        "median_ms": (lat[(ops - 1) // 2] + lat[ops // 2]) * 500 if ops else None,
        "p95_ms": percentile(lat, 0.95) * 1000 if ops else None,
        "p99_ms": percentile(lat, 0.99) * 1000 if ops >= P99_MIN_OPS else None,
        "retries": sum(r["retries"] for r in results.values()),
        "per_client": [len(results[t]["lat"]) for t in range(clients)],
        # A common driver interval includes waiting and scheduling. It does not show simultaneous execution.
        "client_windows_overlap": (
            max(r["t_first"] for r in results.values()) < min(r["t_last"] for r in results.values())
            if clients > 1
            else None
        ),
        "answers": answers,
        "warm_answers": warm_answers,
        "runs": runs,
        "warm_runs": warm_runs,
        "client_stats": [results[t]["stats"] for t in range(clients) if results[t]["stats"]],
    }


def run_reads(opener, args, mode, clients):
    """Read-only operations with several clients, under the limit of one operation: each client warms on its share and then goes round it. With fewer operations
    than clients (an analytical query has one, or a few), the list is repeated so that every client has one. The answers come back as
    [(position in `args`, answer)] in `answers` and `warm_answers`."""
    n = len(args)
    dealt = args if n >= clients else args * clients
    got = run(opener, dealt, dealt, mode, cap=True, clients=clients, reads=True)
    for k in ("answers", "warm_answers"):
        got[k] = [(i % n, a) for i, a in got[k]]
    return got


def _merged(parts):
    """The latencies of all clients as one sorted array of 8 bytes each. A long window has tens of millions of them on a fast engine, and a list of Python
    floats of that size would be several GB inside the cell's memory limit."""
    out = array.array("d")
    for p in parts:
        out.extend(p)
    try:
        import numpy
    except ImportError:
        return array.array("d", sorted(out))
    numpy.frombuffer(out, dtype=numpy.float64).sort()  # in place
    return out


def row_fields(result, mode, embedded, answer_ok, note=""):
    """The fields of a several-client row."""
    r = result
    return {
        "clients": r["clients"],
        "client_mode": mode,
        "ops": r["ops"],
        "ops_after_window": r["ops_after_window"],
        "median_ms": r["median_ms"],
        "p95_ms": r["p95_ms"],
        "p99_ms": r["p99_ms"],
        "total_s": r["wall_s"],
        "run_limit_s": run_seconds(),
        "ops_per_s": r["ops_per_s"],
        "latency_is": LATENCY_NOTE,
        "write_retries": r["retries"],
        "ops_completed_per_client": r["per_client"],
        "clients_note": EMBEDDED_CORES_NOTE if embedded else SERVED_CORES_NOTE,
        "answer_ok": bool(answer_ok),
        "answer_note": note,
        "metrics": {
            "ops_per_s": r["ops_per_s"]
        },  # the figure of a timed client cell: latency stays on the row, out of the spread rule
    }
