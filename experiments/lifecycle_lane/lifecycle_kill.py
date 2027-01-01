"""The worker handle, the kill driver and the restart-and-continue loop (design 3.11, "Kill and continue").

The fault is SIGKILL of the worker process that holds the embedded engine, sent from outside at a seeded point inside one of five windows of the churn: a batch
insert, an update, a delete batch, the maintenance command, and a checkpoint (the vector index build where the engine has one). The harness keeps the model and the
acknowledgement log; after every restart it checks INV1 to INV8 and continues with the unacknowledged operations reissued. It kills only the pid of a worker it started.

A served engine is killed the way the design says (3.11): `docker kill --signal KILL` of the container the harness started (`lifecycle_served.ServedContainer`), then the
same container is started again on the same data directory and a new worker reconnects. The old worker holds only a dead connection: it is ended with its own SIGKILL
after the container is gone, which is housekeeping, not the fault.
"""

import json
import os
import random
import select
import signal
import statistics
import subprocess
import sys
import time
from dataclasses import dataclass

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import lifecycle_data as data  # noqa: E402
import lifecycle_engines as engines  # noqa: E402
import lifecycle_oracle as oracle  # noqa: E402
import one_container  # noqa: E402
import time_limits  # noqa: E402  (lifecycle_engines puts experiments/ on the path)
import lifecycle_served as served_mod  # noqa: E402
import table_cells as tcells  # noqa: E402

WORKER = os.path.join(HERE, "lifecycle_worker.py")
OP_TIMEOUT_S = 600  # the harness's own wait for a worker's reply: far above the clients' wait (`lifecycle_engines.CLIENT_WAIT_S`, 330 s), so a client gives up first; either way an operation past the cap of 300 s is `over cap` (`timed_reply`)
LATE_REPLY_S = 2.0  # after a container was killed, the seconds to look for the reply of the operation that was in flight: one that finished before the server died is already in the pipe


def open_wait_s(create):
    """How long the harness waits for the worker's `open`. The first one sets the schema up and waits for its indexes, so only the limit of the cell, from outside, ends it. A
    reopen waits longer than the engine's own `CONNECT_WAIT_S`, so that the engine's error comes first."""
    return time_limits.INDEX_WAIT_S if create else time_limits.CLIENT_WAIT_S


class CellBudget(Exception):
    """The cell passed its time budget (#740): `reached` says how far it got. Raised between two operations, never inside one (an operation has `OP_TIMEOUT_S`)."""

    def __init__(self, reached):
        super().__init__("the cell passed its time budget")
        self.reached = reached


class WorkerDied(RuntimeError):
    pass


class OpFailed(RuntimeError):
    """The engine answered an operation with an error, inside the cap."""


def _held_to_the_cap(get_reply, what):
    with tcells.capped_op():
        rep = get_reply()
        if rep is None:
            raise TimeoutError(f"no answer to {what}")
        if not rep.get("ok"):
            raise OpFailed(f"{what} failed: {rep.get('error', rep)}")
    return rep


def timed_reply(w, what, timeout=OP_TIMEOUT_S):
    """The reply of the operation just sent to worker `w`, held to the cap of one operation (`table_core.CAP_S`, 300 s): a success, an error or no answer after the cap is `table_cells.OpOverCap`
    (the cell's row is `over cap`), whatever the engine's client waits; an error inside the cap is `OpFailed` (#879)."""
    return _held_to_the_cap(lambda: w.recv(timeout), f"{what} in {timeout} s")


def timed_call(w, msg, what, timeout=OP_TIMEOUT_S):
    """`timed_reply` of a worker that is sent `msg` first."""
    return _held_to_the_cap(lambda: w.call(msg, timeout), what)


at_perf = served_mod.at_perf  # a `time.time()` reading as a `time.perf_counter()` reading, to set the container's own times and the answer times of a worker against the harness's clock


class WorkerProc:
    """One worker process. The pipes are read with `os.read`, so a timeout is exact and nothing sits in a Python buffer."""

    def __init__(self, engine, path, durability, seed, dim, env=None, nice=None, taskset=None, stderr_path=None):
        cmd = [
            sys.executable,
            "-I",
            WORKER,
            "--engine",
            engine,
            "--path",
            path,
            "--durability",
            durability,
            "--seed",
            str(seed),
            "--dim",
            str(dim),
        ]
        cmd = one_container.placed(cmd, nice=nice, taskset=taskset)
        self.err = open(stderr_path or os.devnull, "ab")
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.err,
            env={**os.environ, **(env or {})},
            start_new_session=True,
        )
        self.pid = self.proc.pid
        self.buf = b""

    def send(self, msg):
        self.proc.stdin.write((json.dumps(msg) + "\n").encode())
        self.proc.stdin.flush()

    def recv(self, timeout=None):
        """The next reply, or None if none came within `timeout` seconds. Raises WorkerDied on end of file."""
        end = None if timeout is None else time.monotonic() + timeout
        fd = self.proc.stdout.fileno()
        while b"\n" not in self.buf:
            left = None if end is None else max(0.0, end - time.monotonic())
            r, _, _ = select.select([fd], [], [], left)
            if not r:
                return None
            chunk = os.read(fd, 1 << 20)
            if not chunk:
                raise WorkerDied("the worker closed its pipe")
            self.buf += chunk
        line, _, self.buf = self.buf.partition(b"\n")
        return json.loads(line)

    def call(self, msg, timeout=OP_TIMEOUT_S):
        self.send(msg)
        rep = self.recv(timeout)
        if rep is None:
            raise TimeoutError(f"no answer to {msg['cmd']} in {timeout} s")
        return rep

    def kill9(self):
        """SIGKILL of the pid this object started, then reap it."""
        if self.proc.poll() is None:
            os.kill(self.pid, signal.SIGKILL)
        self.proc.wait()
        self.err.close()

    def stop(self):
        """A clean stop: the engine's close, then the process ends. Returns the seconds it took."""
        t = time.perf_counter()
        try:
            self.call({"cmd": "close"}, 300)
        except (WorkerDied, BrokenPipeError, TimeoutError):
            pass
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        self.proc.wait(timeout=300)
        self.err.close()
        return time.perf_counter() - t

    def alive(self):
        return self.proc.poll() is None


# ---------------------------------------------------------------- the kill points


@dataclass(frozen=True)
class KillPoint:
    window: str
    op_no: int
    frac: float  # the SIGKILL goes out `frac` times the expected duration of the operation after it was sent: inside it, or just after its acknowledgement


def plan_kills(sched, n_kills, seed=data.SEED, not_sent=()):
    """`n_kills` seeded points spread evenly over the five windows (10 kills: two per window). A window with fewer operations than its share gets them all and the
    shortfall is returned, so that the count of kills is never padded. The operations of the kinds `not_sent` reach no engine (`LifeEngine.NOT_SENT`), so no kill is planned in one. Returns (points sorted by operation number, {window: shortfall})."""
    rng = random.Random(f"{seed}/lifecycle_lane/kills")
    kinds = {w: [o["n"] for o in sched.ops if data.WINDOW_OF.get(o["k"]) == w] for w in data.WINDOWS}
    quota = {
        w: n_kills // len(data.WINDOWS) + (1 if i < n_kills % len(data.WINDOWS) else 0)
        for i, w in enumerate(data.WINDOWS)
    }
    pts, short = [], {}
    for w in data.WINDOWS:
        ops = kinds[w]
        take = min(quota[w], len(ops))
        drawn = [KillPoint(w, n, round(rng.random() * 0.9, 4)) for n in rng.sample(ops, take)]
        # dropped after the draw, so that every other window has the points of an engine that is sent everything
        kept = [k for k in drawn if not any(data.WINDOW_OF.get(kind) == w for kind in not_sent)]
        if len(kept) < quota[w]:
            short[w] = quota[w] - len(kept)
        pts += kept
    return sorted(pts, key=lambda k: k.op_no), short


# ---------------------------------------------------------------- one life with kills


def state_of(rep):
    if "pairs" not in rep:  # the worker answered ok: false with the engine's error text; name it, do not KeyError
        raise RuntimeError(f"engine state read failed after the kill: {rep.get('error', rep)}")
    return {i: v for i, v in rep["pairs"]}


def worker_env(cls, mem_gb, env=None):
    """The added environment of a worker of an in-process engine: `env` and the cell's memory cap (`LIFELANE_MEM_GB`), by which the engine sizes itself (ArcadeDB's heap, SurrealDB's query memory).
    A served engine's cap is on its container, so its worker gets `env` unchanged."""
    if cls.served or not mem_gb:
        return env
    return {**(env or {}), "LIFELANE_MEM_GB": str(mem_gb)}


def run_life(
    sched,
    engine,
    durability,
    root,
    kills,
    seed=data.SEED,
    dim=16,
    env=None,
    nice=None,
    taskset=None,
    log=lambda *_: None,
    model=None,
    expect=None,
    delay_floor_s=0.0,
    cpus=None,
    mem_gb=None,
    vector_check=None,
    inv5_rule=oracle.INV5_RULE_ORIGINAL,
    deadline=None,
    inv2_rule=oracle.INV2_RULE_ORIGINAL,
):
    """Run the schedule on one engine in one class and kill the engine at `kills` (a list of KillPoint): the worker process for an embedded engine, the container for a served
    one (`cpus` and `mem_gb` are its cpuset and memory cap). Returns {"kills": [...], "final": {...}, "completed": bool}.
    `vector_check(worker, state)` runs INV6 after each restart for an engine with a vector part (None: INV6 does not apply).
    `inv5_rule` is the INV5 rule of the registration in force (`oracle.INV5_RULES`; the original one unless the run is judged under the amendment of 2026-12-12).
    `inv2_rule` is the INV2 rule, chosen the same way (`oracle.INV2_RULES`).
    `deadline` (time.monotonic seconds, None: no budget) ends the life between two operations with `CellBudget` (#740).
    `expect` is the settings dict to check at open (the class as read back). The data directory is `root/store`, the acknowledgement log `root/ack.log`."""
    model = model or data.Model(sched)
    ops, n_ops = sched.ops, len(sched.ops)
    store, ackpath = os.path.join(root, "store"), os.path.join(root, "ack.log")
    os.makedirs(root, exist_ok=True)
    log_ = oracle.AckLog(ackpath)
    cls = engines.engine_class(engine)
    env = worker_env(cls, mem_gb, env)
    box = served_mod.box(engine, cls, durability, store, cpus, mem_gb) if cls.served else None
    if box is not None:
        env = {**(env or {}), **served_mod.box_env(box)}

    def spawn(create):
        # the worker process starts first: its own start-up is the harness's work, so the database's recovery clock (`db_t0`) starts when `docker start` has returned
        w = WorkerProc(
            engine,
            store,
            durability,
            seed,
            dim,
            env=env,
            nice=nice,
            taskset=taskset,
            stderr_path=os.path.join(root, "worker.err"),
        )
        started = False
        try:
            if box is not None and not box.running():
                started = True
                if not box.created:
                    box.start()
                else:
                    box.restart()
        except BaseException:
            w.kill9()
            raise
        try:
            rep = w.call({"cmd": "open", "create": create}, open_wait_s(create))
        except Exception as e:
            w.kill9()
            return None, {"ok": False, "error": f"{type(e).__name__}: {e}"}
        if started:
            rep["db_t0"], rep["docker_start_s"], rep["start_lead_s"] = (
                box.started_at,
                box.last_start_s,
                box.start_lead_s,
            )
        elif box is None and rep.get("t_open"):
            rep["db_t0"] = at_perf(rep["t_open"])  # an embedded engine: the moment the worker began `open`
        if not rep.get("ok"):
            w.kill9()
            return (
                None,
                rep,
            )  # the engine did not open: INV1 fails with its error (the worker is gone, so nothing is sent to it)
        return w, rep

    w = None
    try:
        w, info = spawn(True)
    except BaseException:
        # `docker run` or the open raised: the container may exist already, and the `finally` below is not reached yet
        if box is not None:
            box.remove()
        log_.close()
        raise
    if w is None or not info.get("ok"):
        if box is not None:
            box.remove()  # the engine did not open on the first start: the container is still ours to remove
        log_.close()
        return {"kills": [], "completed": False, "error": info.get("error"), "info": info}
    by_op = {k.op_no: k for k in kills}
    est, out, nxt, completed = {}, [], 0, True
    ack_t = {}  # operation number -> when the harness read its acknowledgement (perf_counter), for the age of a lost operation at a kill
    window = engines.window_spec(engine) if durability == "bounded" else None
    try:
        while nxt < n_ops:
            if deadline is not None and time.monotonic() > deadline:
                raise CellBudget({"op_no": nxt, "ops_total": n_ops, "kills_done": len(out)})
            op = ops[nxt]
            kp = by_op.pop(nxt, None)
            w.send({"cmd": "op", "op": op})
            if kp is None:
                rep = timed_reply(w, f"operation {nxt}")
                log_.ack(nxt)
                ack_t[nxt] = at_perf(rep["t_done"]) if "t_done" in rep else time.perf_counter()
                est.setdefault(op["k"], []).append(rep["s"])
                nxt += 1
                continue
            base = statistics.median(est[op["k"]]) if est.get(op["k"]) else 0.002
            delay = max(
                delay_floor_s, kp.frac * base
            )  # the floor is for tests that need the kill to land inside a slow operation; a study leaves it 0
            rep = w.recv(delay)
            if rep is not None and rep.get("ok"):
                log_.ack(nxt)
                ack_t[nxt] = at_perf(rep["t_done"]) if "t_done" in rep else time.perf_counter()
                landed, issued = "after acknowledgement", nxt + 1
            elif rep is None:
                landed, issued = "in flight", nxt + 1
            else:
                raise RuntimeError(f"operation {nxt} failed: {rep}")
            t_kill, docker_kill_s = time.perf_counter(), 0.0
            if box is not None:
                box.kill()  # the fault: SIGKILL of the server, from outside
                docker_kill_s = box.last_kill["docker_s"]
                # The moment of the fault is the container's own end time, not the moment the `docker kill` command was sent: a short operation is often finished before the server dies. The
                # reply of an operation that was in flight is looked for now, and one that came back acknowledged is acknowledged (#879).
                if box.last_kill.get("finished_at"):
                    t_kill = at_perf(box.last_kill["finished_at"])
                if landed == "in flight":
                    late = w.recv(LATE_REPLY_S)
                    if late is not None and late.get("ok"):
                        log_.ack(nxt)
                        ack_t[nxt] = at_perf(late["t_done"]) if "t_done" in late else t_kill
                        landed = "after acknowledgement"
            w.kill9()
            acked = oracle.acked_count(ackpath)
            w, info = spawn(False)
            opened = {
                "ok": bool(w) and info.get("ok", False),
                "s": info.get("open_s"),
                "manual": False,
                "error": info.get("error"),
            }
            row = {
                "kill": len(out) + 1,
                "window": kp.window,
                "op_no": nxt,
                "op_kind": op["k"],
                "frac": kp.frac,
                "landed": landed,
                "delay_s": delay,
                "issued": issued,
                "acked": acked,
            }
            if w is None:
                row.update(
                    {"invariants": check_failed_open(opened), "recovery_s": None, "reopen_s": None, "continued": False}
                )
                out.append(row)
                completed = False
                break
            first = w.call({"cmd": "answer", "ids": []}, 300)
            # One rule: from the start of the database's own process (a served engine: the container's `State.StartedAt`), or of the `open` call when it runs inside the worker (an embedded
            # engine), to the first answer. The Docker commands are a field of their own (`docker_s`), so is the time from the kill to the start of `open` (`worker_start_s`), and nothing of the harness
            # (interpreter, imports, probe, compaction, checksum) is inside (#879).
            row["recovery_s"] = time.perf_counter() - (info.get("db_t0") or t_kill)
            row["worker_start_s"] = None if box is not None or not info.get("db_t0") else info["db_t0"] - t_kill
            row["start_lead_s"] = info.get("start_lead_s")
            row["docker_kill_s"], row["docker_start_s"] = docker_kill_s, info.get("docker_start_s")
            row["docker_s"] = docker_kill_s + (info.get("docker_start_s") or 0.0)
            row["kill_clock"] = (
                "SIGKILL of the server's processes"
                if isinstance(box, served_mod.ChildBox)
                else "container end time (State.FinishedAt)"
                if box is not None
                else "SIGKILL of the worker"
            )
            row["reopen_s"] = info.get("open_s")
            t_v = time.monotonic()
            st = w.call({"cmd": "state"}, 600)
            native = w.call({"cmd": "integrity"}, 600)
            if deadline is not None:
                deadline += (
                    time.monotonic() - t_v
                )  # the checks after a kill are untimed: they do not use up the budget of the cell
            if not native.get("ok"):
                raise RuntimeError(f"the integrity check failed after the kill: {native.get('error')}")
            ages = {j: (t_kill - t) * 1000.0 for j, t in ack_t.items()}
            vec = vector_check(w, state_of(st)) if vector_check and info.get("has_vector") else None
            inv = oracle.check_invariants(
                model,
                state_of(st),
                st["bad"],
                st["ledger"],
                acked,
                issued,
                durability,
                opened,
                native=native,
                vector=vec,
                window=window,
                ack_ages_ms=ages,
                no_txn=cls.NO_TXN,
                inv5_rule=inv5_rule,
                inv2_rule=inv2_rule,
            )
            if expect is not None:
                row["settings_ok"] = all(str(info.get("settings", {}).get(k)) == str(v) for k, v in expect.items())
            row.update(
                {
                    "invariants": inv["invariants"],
                    "diagnosis": inv["diagnosis"],
                    "failures": oracle.failures(inv),
                    "first_answer_count": first.get("count"),
                }
            )
            p = inv["diagnosis"]["prefix"]
            row["continued"] = p is not None
            if cls.NO_TXN:
                # the tear is counted (INV4 `torn`); the ledger is then restored to the model, so that the next kill is judged on its own and the final state can equal the model
                row["torn"] = inv["invariants"]["INV4"]["torn"]
                if p is not None and not inv["invariants"]["INV4"]["ledger_ok"]:
                    a_p = model.ledger_a(p)
                    rep = w.call({"cmd": "set_ledger", "a": a_p, "b": data.LEDGER_TOTAL - a_p}, 300)
                    if not rep.get("ok"):
                        raise RuntimeError(f"the ledger could not be restored after the tear: {rep.get('error')}")
            out.append(row)
            log(
                f"kill {row['kill']} {kp.window} op {nxt} {landed}: prefix {p} lost {inv['invariants']['INV2']['lost_writes']}{age_note(inv['invariants']['INV2'])} failures {row['failures']}"
            )
            if p is None:
                completed = False
                break
            log_.restart(p)
            nxt = p
        final = None
        if completed:
            st = w.call({"cmd": "state"}, 600)
            want = model.after(n_ops)
            final = {
                "state_equal": state_of(st) == want,
                "bad_rows": len(st["bad"]),
                "ledger_ok": tuple(st["ledger"]) == (model.ledger_a(n_ops), data.LEDGER_TOTAL - model.ledger_a(n_ops)),
                "rows": len(st["pairs"]),
            }
        return {"kills": out, "final": final, "completed": completed, "unplaced": sorted(by_op), "info": info}
    finally:
        try:
            if w is not None:
                w.kill9() if w.alive() and not completed else w.stop()
        finally:
            if box is not None:
                box.remove()  # whatever the worker teardown did, the container goes
            log_.close()


def check_failed_open(opened):
    return {
        "INV1": {
            "status": "fail",
            "open_s": opened.get("s"),
            "note": "needs manual step: " + str(opened.get("error", ""))[:200],
        }
    }


def age_note(inv2):
    """The oldest lost age of one kill for the log line, and the flag."""
    age = inv2.get("lost_age_ms_max")
    if not inv2.get("lost_writes") or age is None:
        return ""
    flag = f", {oracle.OLDER_THAN_WINDOW}" if inv2.get("older_than_window") else ""
    return f" (oldest {age:.0f} ms{flag})"


def oldest_lost(kill_rows):
    """(age in ms of the oldest lost acknowledged write over the kills, or None; the window [kind, value] of a kill flagged older than it, or None)."""
    inv2 = [k["invariants"].get("INV2", {}) for k in kill_rows]
    ages = [v["lost_age_ms_max"] for v in inv2 if v.get("lost_writes") and v.get("lost_age_ms_max") is not None]
    flagged = next((v["window"] for v in inv2 if v.get("older_than_window")), None)
    return (max(ages) if ages else None), flagged


def summary(kill_rows, klass=None, no_txn=False):
    """The sentence the page may print: what the kills showed, never `durable` (a process kill cannot show the fsync difference, design 3.11). At `bounded` the count lost is
    printed even when it fits the window, so that a window that was used is never written as 'no loss'. The age of the oldest lost write is printed wherever it is known."""
    n = len(kill_rows)
    age, flagged = oldest_lost(kill_rows)
    aged = "" if age is None else f" (oldest lost write acknowledged {age:.0f} ms before its kill)"
    if flagged:
        aged += f"; {oracle.OLDER_THAN_WINDOW} of {flagged[1]} ms"
    within = (
        "each loss the last operations before its kill"
        if flagged
        else "each loss the last operations before its kill and within the disclosed window where the harness can check it"
    )
    lost = sum(
        (k["invariants"].get("INV2", {}).get("lost_writes") or 0) for k in kill_rows if "INV2" in k["invariants"]
    )
    fails = sorted(
        {f for k in kill_rows for f in k.get("failures", [])}
        | {"INV1" for k in kill_rows if k["invariants"].get("INV1", {}).get("status") == "fail"}
    )
    if no_txn:
        torn = sum(k.get("torn") or 0 for k in kill_rows)
        tail = f"; torn in {sum(1 for k in kill_rows if k.get('torn'))} of {n} kills ({torn} torn parts): no multi-statement transaction"
        if fails:
            return f"{','.join(fails)} failed in {n} kills; lost acknowledged writes: {lost}{aged}{tail}"
        return (
            f"{lost} acknowledged writes lost in {n} kills, {within}{aged}{tail}"
            if klass == "bounded" and lost
            else f"no loss in {n} kills{tail}"
        )
    if fails:
        return f"{','.join(fails)} failed in {n} kills; lost acknowledged writes: {lost}{aged}"
    if klass == "bounded" and lost:
        return f"{lost} acknowledged writes lost in {n} kills, {within}{aged}"
    return f"no loss in {n} kills"
