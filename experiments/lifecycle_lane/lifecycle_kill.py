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
import lifecycle_served as served_mod  # noqa: E402

WORKER = os.path.join(HERE, "lifecycle_worker.py")
OP_TIMEOUT_S = 600


class WorkerDied(RuntimeError):
    pass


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
        if taskset:
            cmd = ["taskset", "-c", taskset] + cmd
        if nice is not None:
            cmd = ["nice", "-n", str(nice)] + cmd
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


def plan_kills(sched, n_kills, seed=data.SEED):
    """`n_kills` seeded points spread evenly over the five windows (10 kills: two per window). A window with fewer operations than its share gets them all and the
    shortfall is returned, so that the count of kills is never padded. Returns (points sorted by operation number, {window: shortfall})."""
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
        if take < quota[w]:
            short[w] = quota[w] - take
        pts += [KillPoint(w, n, round(rng.random() * 0.9, 4)) for n in rng.sample(ops, take)]
    return sorted(pts, key=lambda k: k.op_no), short


# ---------------------------------------------------------------- one life with kills


def state_of(rep):
    if "pairs" not in rep:  # the worker answered ok: false with the engine's error text; name it, do not KeyError
        raise RuntimeError(f"engine state read failed after the kill: {rep.get('error', rep)}")
    return {i: v for i, v in rep["pairs"]}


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
):
    """Run the schedule on one engine in one class and kill the engine at `kills` (a list of KillPoint): the worker process for an embedded engine, the container for a served
    one (`cpus` and `mem_gb` are its cpuset and memory cap). Returns {"kills": [...], "final": {...}, "completed": bool}.
    `vector_check(worker, state)` runs INV6 after each restart for an engine with a vector part (None: INV6 does not apply).
    `expect` is the settings dict to check at open (the class as read back). The data directory is `root/store`, the acknowledgement log `root/ack.log`."""
    model = model or data.Model(sched)
    ops, n_ops = sched.ops, len(sched.ops)
    store, ackpath = os.path.join(root, "store"), os.path.join(root, "ack.log")
    os.makedirs(root, exist_ok=True)
    log_ = oracle.AckLog(ackpath)
    cls = engines.engine_class(engine)
    box = (
        served_mod.ServedContainer(engine, cls.container(durability, mem_gb), store, cpus, mem_gb)
        if cls.served
        else None
    )
    if box is not None:
        env = {**(env or {}), served_mod.ENDPOINT_ENV: box.endpoint}

    def spawn(create):
        if box is not None and not box.running():
            if not box.created:
                box.start()
            else:
                box.restart()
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
        try:
            rep = w.call({"cmd": "open", "create": create}, 300)
        except Exception as e:
            w.kill9()
            return None, {"ok": False, "error": f"{type(e).__name__}: {e}"}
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
            op = ops[nxt]
            kp = by_op.pop(nxt, None)
            w.send({"cmd": "op", "op": op})
            if kp is None:
                rep = w.recv(OP_TIMEOUT_S)
                if rep is None or not rep.get("ok"):
                    raise RuntimeError(f"operation {nxt} failed: {rep}")
                log_.ack(nxt)
                ack_t[nxt] = time.perf_counter()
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
                ack_t[nxt] = time.perf_counter()
                landed, issued = "after acknowledgement", nxt + 1
            elif rep is None:
                landed, issued = "in flight", nxt + 1
            else:
                raise RuntimeError(f"operation {nxt} failed: {rep}")
            t_kill = time.perf_counter()
            pre_sample = _diag_sql(box) if box is not None and os.environ.get("LIFE_DIAG_DIR") else None
            if box is not None:
                box.kill()  # the fault: SIGKILL of the container, from outside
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
            row["recovery_s"] = time.perf_counter() - t_kill
            row["reopen_s"] = info.get("open_s")
            st = w.call({"cmd": "state"}, 600)
            native = w.call({"cmd": "integrity"}, 600)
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
            if os.environ.get("LIFE_DIAG_DIR"):
                _diag_write(row, model, ops, st, state_of(st), acked, issued, ack_t, t_kill, pre_sample, _diag_sql(box) if box is not None else None)
            out.append(row)
            log(
                f"kill {row['kill']} {kp.window} op {nxt} {landed}: prefix {p} lost {inv['invariants']['INV2']['lost_writes']} failures {row['failures']}"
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


def _diag_sql(box):
    """Diagnostics for humemai/mmdbbench#657 only: the translog and sequence-number stats of the two tables, read over CrateDB's HTTP endpoint (None for another engine or on any error)."""
    import urllib.request

    try:
        body = json.dumps(
            {"stmt": "SELECT table_name, translog_stats, seq_no_stats, num_docs FROM sys.shards WHERE table_name IN ('cases', 'ledger')"}
        ).encode()
        req = urllib.request.Request(f"http://{box.endpoint}/_sql", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=1.0) as r:
            return {"wall": time.time(), "rows": json.loads(r.read()).get("rows")}
    except Exception as e:  # diagnostics never fail a run
        return {"wall": time.time(), "error": f"{type(e).__name__}: {e}"}


def _diag_write(row, model, ops, st, state, acked, issued, ack_t, t_kill, pre, post):
    """Diagnostics for #657: per kill, the operations of the last 2 s with their acknowledgement age, what of each operation is present after the restart, the ids lost and returned. Written as JSON."""
    try:
        def eff_status(j):
            eff = model.effect(j)
            if not eff:
                return "no effect"
            have = sum(1 for i, v in eff.items() if (state.get(i) == v if v is not None else i not in state))
            return "present" if have == len(eff) else ("absent" if have == 0 else f"partly {have}/{len(eff)}")

        def brief(j):
            o = ops[j]
            return {k: o[k] for k in ("n", "k", "id", "lo", "hi", "ver", "cutoff") if k in o}

        lo = max(0, min(acked, issued) - 80)
        last = []
        for j in range(lo, issued):
            age = (t_kill - ack_t[j]) * 1000.0 if j in ack_t else None
            last.append({**brief(j), "age_ms": age, "acked": j in ack_t, "after_restart": eff_status(j)})
        last = [x for x in last if x["age_ms"] is None or x["age_ms"] <= 2500 or x["after_restart"] != "present"]
        want_a, want_i = model.after(acked), dict(model.after(issued))
        want_a = {i: v for i, v in model.after(acked).items()}
        missing = sorted(i for i in want_a if i not in state)
        extra = sorted(i for i in state if i not in want_a)
        stale = sorted(i for i, v in want_a.items() if i in state and state[i] != v)
        rec = {
            "kill": row["kill"], "window": row["window"], "op_no": row["op_no"], "op_kind": row["op_kind"], "landed": row["landed"],
            "acked": acked, "issued": issued, "prefix": row.get("diagnosis", {}).get("prefix"), "failures": row.get("failures"),
            "inv2": row["invariants"].get("INV2"), "inv5": row["invariants"].get("INV5"), "kill_wall": time.time(),
            "pre_kill_sample": pre, "post_restart_sample": post,
            "missing": {"n": len(missing), "ids": missing[:60]}, "extra": {"n": len(extra), "ids": extra[:60]},
            "stale": {"n": len(stale), "ids": stale[:60]}, "ops_last": last,
            "returned_deleted": [i for i in extra if i not in want_i][:60],
        }
        d = os.environ["LIFE_DIAG_DIR"]
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, f"kill-{os.getpid()}-{row['kill']}-{int(time.time()*1000)}.json"), "w") as fh:
            json.dump(rec, fh, indent=1, default=str)
    except Exception as e:  # diagnostics never fail a run
        print(f"[diag657] {type(e).__name__}: {e}", file=sys.stderr, flush=True)


def check_failed_open(opened):
    return {
        "INV1": {
            "status": "fail",
            "open_s": opened.get("s"),
            "note": "needs manual step: " + str(opened.get("error", ""))[:200],
        }
    }


def summary(kill_rows, klass=None, no_txn=False):
    """The sentence the page may print: what the kills showed, never `durable` (a process kill cannot show the fsync difference, design 3.11). At `bounded` the count lost is
    printed even when it fits the window, so that a window that was used is never written as 'no loss'."""
    n = len(kill_rows)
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
            return f"{','.join(fails)} failed in {n} kills; lost acknowledged writes: {lost}{tail}"
        return (
            f"{lost} acknowledged writes lost in {n} kills, each loss the last operations before its kill and within the disclosed window where the harness can check it{tail}"
            if klass == "bounded" and lost
            else f"no loss in {n} kills{tail}"
        )
    if fails:
        return f"{','.join(fails)} failed in {n} kills; lost acknowledged writes: {lost}"
    if klass == "bounded" and lost:
        return f"{lost} acknowledged writes lost in {n} kills, each loss the last operations before its kill and within the disclosed window where the harness can check it"
    return f"no loss in {n} kills"
