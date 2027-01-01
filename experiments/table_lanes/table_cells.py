"""Cells and the executor of one run (one fresh process: the child of the drivers).

A cell is (backend, lane, scale, workload, durability class). `execute` opens the engine on a stored load, runs the cell as PREREG sections 5 and
6 say, checks the answer from the timed execution's own rows and returns one row of the results schema. It never retries and never edits.
"""

import contextlib
import glob
import json
import os
import resource
import statistics
import sys
import threading
import time

import table_core as core
import table_engines as engines  # puts experiments/ on sys.path
import table_native as nat
import table_tpcc as tpcc
import table_tpch as tpch
import hostjob  # noqa: E402
import cell_budget  # noqa: E402
import humemdb_copy  # noqa: E402
import humemdb_engine  # noqa: E402
import memory_peak  # noqa: E402
import one_container  # noqa: E402
import pagecache  # noqa: E402
import row_provenance  # noqa: E402

import bounded_class as bc  # noqa: E402
import client_runner  # noqa: E402
import table_clients  # noqa: E402

LANE_OLAP, LANE_OLTP = "table_olap", "table_oltp"
OLAP = [f"q{n:02d}" for n in range(1, 23)]
OLTP_READ = ["point_read"]
OLTP_WRITE = ["insert", "update", "delete", "read_modify_write", "tpch_rf1", "tpch_rf2"]


# The lane's smallest write operation also runs once at `strict`, at the small size only, beside its `bounded` twin (design 3.0, the check cell).
CHECK_WORKLOAD = "read_modify_write"


def cell_list(backends, scale, tpcc_warehouses=0):
    """Every cell of the study for the given engines. Reads and analytics have no durability class (`-`); writes run in the one class, `bounded`, and the check
    workload also at `strict` for an engine that has a relaxed setting to compare with (an engine that is stricter than the class has only the one cell)."""
    cells = []
    for b in backends:
        for w in OLAP:
            one = {"backend": b, "lane": LANE_OLAP, "scale": scale, "workload": w, "durability_class": "-"}
            cells += [one] + [
                {**one, "workload": client_runner.with_clients(w, n)} for n in client_runner.CLIENT_COUNTS
            ]
        for w in OLTP_READ:
            one = {"backend": b, "lane": LANE_OLTP, "scale": scale, "workload": w, "durability_class": "-"}
            cells += [{**one, "workload": client_runner.with_clients(w, n)} for n in client_runner.CLIENT_COUNTS]
        for w in OLTP_WRITE:
            one = {
                "backend": b,
                "lane": LANE_OLTP,
                "scale": scale,
                "workload": w,
                "durability_class": engines.CLASS_BOUNDED,
            }
            if w != CHECK_WORKLOAD:
                cells.append(one)
                continue
            cells += [{**one, "workload": client_runner.with_clients(w, n)} for n in client_runner.CLIENT_COUNTS]
            if has_check_cell(b, scale):  # beside its one-client `bounded` twin
                cells.append(
                    {
                        "backend": b,
                        "lane": LANE_OLTP,
                        "scale": scale,
                        "workload": client_runner.with_clients(w, 1),
                        "durability_class": engines.CLASS_STRICT,
                    }
                )
        if tpcc_warehouses and b in engines.ENGINES and engines.ENGINES[b].TPCC:
            for n in tpcc.CLIENT_COUNTS:
                cells.append(
                    {
                        "backend": b,
                        "lane": LANE_OLTP,
                        "scale": tpcc.scale_of(tpcc_warehouses),
                        "tpcc_warehouses": tpcc_warehouses,
                        "workload": tpcc.workload_of(n),
                        "durability_class": engines.CLASS_BOUNDED,
                    }
                )
    return cells


# The count of durability calls against commits (design 3.0), untimed: a child process commits `n` single rows under a tracer. In-process engines only;
# a served engine is counted on the server side by the durability audit (docs/durability-audit.md).
SYNC_CHILD = """
import json, sys, time
sys.path[:0] = {paths!r}
import table_engines as te
e = te.ENGINES[{backend!r}](cpus={cpus!r}, mem_gb=1, durability={cls!r})
e.probe_open({run_dir!r})
t0 = time.time()
for i in range({n}):
    e.probe_commit(i)
t1 = time.time()
print(json.dumps({{"t0": t0, "t1": t1}}))
e.close()
"""


READ_CHILD = """
import json, sys
sys.path[:0] = {paths!r}
import table_engines as te
e = te.ENGINES[{backend!r}](cpus={cpus!r}, mem_gb=1, durability={cls!r})
e.probe_open({run_dir!r})
ok, bad = e.settings_ok()
print(json.dumps({{"settings_ok": ok, "differs": {{k: [str(x) for x in v] for k, v in bad.items()}}, "row_fields": e.durability_fields()}}, default=str))
e.close()
"""


def durability_check(backend, cpus, work, commits=300, log=print):
    """Per class of the engine (`bounded`, and `strict` when it has a check cell): the setting read back from the opened engine, and the durability calls per
    commit counted under `strace` against the rule of that class. Untimed. Each step is a process of its own (a JVM takes its settings once). Returns
    {class: {...}}, or {"status": "not run", "reason"} for an engine that is not in-process."""
    import shutil
    import subprocess

    cls_of = engines.ENGINES[backend]
    paths = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
    out = {}
    for cls in [bc.BOUNDED] + ([bc.STRICT] if cls_of.has_check_cell() else []):
        base = os.path.join(work, "run", f"dur-{backend}-{cls}")
        shutil.rmtree(base, ignore_errors=True)
        r = subprocess.run(
            one_container.placed(
                [
                    sys.executable,
                    "-I",
                    "-c",
                    READ_CHILD.format(paths=paths, backend=backend, cpus=cpus, cls=cls, run_dir=base + "-read"),
                ],
                nice=19,
            ),
            capture_output=True,
            text=True,
        )
        lines = [ln for ln in r.stdout.splitlines() if ln.startswith("{")]
        if r.returncode or not lines:
            if "NotImplementedError" in r.stderr:
                return {
                    "status": "not run",
                    "reason": f"{backend} is a served engine: its calls are counted on the server side by the durability audit (docs/durability-audit.md), not under this tracer",
                }
            return {"status": "not run", "reason": ("the read-back child failed: " + r.stderr[-400:]).strip()}
        got = json.loads(lines[-1])
        counted = bc.count_sync_calls(
            SYNC_CHILD.format(paths=paths, backend=backend, cpus=cpus, cls=cls, run_dir=base + "-traced", n=commits),
            commits,
            base + "-trace",
            cpus=cpus,
        )
        check = (
            bc.sync_check_for(cls_of.DESIGN_ROW, cls, counted["calls"], counted["commits"])
            if "calls" in counted
            else {"class": cls, **counted}
        )
        out[cls] = dict(got, sync_count=counted, sync_check=check)
        log(
            backend,
            cls,
            "settings read back",
            "ok" if got["settings_ok"] else f"DIFFER {got['differs']}",
            "|",
            check["status"],
            check.get("calls_per_commit", ""),
            check.get("reason", ""),
        )
        for d in ("-read", "-traced", "-trace"):
            shutil.rmtree(base + d, ignore_errors=True)
    return out


def has_check_cell(backend, scale):
    """The check cell is small size only, and only for an engine class that is registered and has a relaxed setting."""
    return backend in engines.ENGINES and engines.ENGINES[backend].has_check_cell() and not scale.endswith("_large")


def is_write(cell):
    """A cell works on its own copy of the store when it writes, and Q15 does: it creates and drops a view."""
    return (
        cell["lane"] == LANE_OLTP
        and (client_runner.split(cell["workload"])[0] in OLTP_WRITE or tpcc.is_tpcc(cell["workload"]))
    ) or (cell["lane"] == LANE_OLAP and client_runner.split(cell["workload"])[0] == "q15")


def family(cell):
    return f"{cell['lane']}/{cell['backend']}"


# ---------------------------------------------------------------- host covariates (best effort, never fatal)


def _cpu_busy(ids=None):
    """{cpu: busy jiffies} from /proc/stat."""
    out = {}
    try:
        for ln in open("/proc/stat"):
            if ln.startswith("cpu") and ln[3].isdigit():
                f = ln.split()
                v = [int(x) for x in f[1:9]]
                out[int(f[0][3:])] = sum(v) - v[3] - v[4]
    except OSError:
        pass
    return out


def parse_cpus(spec):
    out = set()
    for part in str(spec).split(","):
        a, _, b = part.partition("-")
        out.update(range(int(a), int(b or a) + 1))
    return out


def package_temp_c():
    try:
        for d in glob.glob("/sys/class/hwmon/hwmon*"):
            if open(d + "/name").read().strip() == "coretemp":
                for lab in glob.glob(d + "/temp*_label"):
                    if "Package" in open(lab).read():
                        return int(open(lab.replace("_label", "_input")).read()) / 1000.0
    except OSError:
        pass
    return None


def throttle_ms():
    try:
        return int(open("/sys/devices/system/cpu/cpu0/thermal_throttle/package_throttle_total_time_ms").read())
    except (OSError, ValueError):
        return None


def _proc_busy():
    """{pid: (comm, utime + stime jiffies, cpu the process last ran on)} from /proc/<pid>/stat."""
    out = {}
    try:
        names = os.listdir("/proc")
    except OSError:
        return out
    for d in names:
        if not d.isdigit():
            continue
        try:
            head, _, rest = open(f"/proc/{d}/stat").read().rpartition(")")
            f = rest.split()
            out[int(d)] = (head.partition("(")[2], int(f[11]) + int(f[12]), int(f[36]))
        except (OSError, ValueError, IndexError):
            continue
    return out


def top_foreign(before, after, claim, hz, dt, n=3):
    """The n process names that used most CPU between two snapshots while last running outside the claim: [[name, cores], ...]. A process that
    ended inside the interval is not seen. Observation only: it decides nothing (PREREG-pass-3 section 5)."""
    use = {}
    for pid, (comm, ticks, cpu) in after.items():
        if cpu in claim:
            continue
        d = ticks - (before[pid][1] if pid in before else 0)
        if d > 0:
            use[comm] = use.get(comm, 0) + d
    return [[c, round(v / hz / max(dt, 1e-6), 2)] for c, v in sorted(use.items(), key=lambda kv: -kv[1])[:n]]


class Cov:
    """Foreign CPU outside the claim, temperature and throttle, sampled while a run lasts."""

    def __init__(self, claim_cpus):
        self.claim = parse_cpus(claim_cpus)
        self.stop = threading.Event()
        self.foreign = []  # (time, busy cores outside the claim) of every second: the window of the timed part is cut in `end` (#878)
        self.temps = []
        self.snap = None
        self.top = []

    def start(self):
        self.t0, self.temp0, self.thr0 = time.time(), package_temp_c(), throttle_ms()
        self.prev, self.prev_t = _cpu_busy(), time.time()
        self.th = threading.Thread(target=self._loop, daemon=True)
        self.th.start()

    def _loop(self):
        hz = os.sysconf("SC_CLK_TCK")
        while not self.stop.wait(1.0):
            cur, now = _cpu_busy(), time.time()
            dt = max(now - self.prev_t, 1e-6)
            self.foreign.append(
                (now, sum(cur.get(c, 0) - self.prev.get(c, 0) for c in cur if c not in self.claim) / hz / dt)
            )
            if (
                self.snap is not None
            ):  # the second after a sample above the registered limit: who used the cpus outside the claim
                t_snap, snap = self.snap
                self.top.append((t_snap, top_foreign(snap, _proc_busy(), self.claim, hz, now - t_snap)))
                self.snap = None
            elif self.foreign[-1][1] > core.FOREIGN_CORES and len(self.top) < 20:
                self.snap = (now, _proc_busy())
            self.prev, self.prev_t = cur, now
            t = package_temp_c()
            if t is not None:
                self.temps.append(t)

    def end(self, timed_from=None, timed_to=None):
        """The covariates of the run. `timed_from` (the time the timed part started, the row's `exec_t0`) cuts the foreign load to the timed part: the engine's open, the
        copy of its volume and its helper containers come before it and are not what the figure is measured over (#878). None (a run with no timed part) keeps every sample."""
        self.stop.set()
        self.th.join(2)
        thr1, temp1 = throttle_ms(), package_temp_c()
        samples = [
            v
            for t, v in self.foreign
            if (timed_from is None or t >= timed_from) and (timed_to is None or t <= timed_to)
        ]
        top = [
            x for t, x in self.top if (timed_from is None or t >= timed_from) and (timed_to is None or t <= timed_to)
        ]
        return {
            "foreign_cores_mean": statistics.mean(samples) if samples else None,
            "foreign_cores_max": max(samples) if samples else None,
            "foreign_window": "timed part" if timed_from is not None else "whole run",
            "foreign_top": top or None,
            "temp_start_c": self.temp0,
            "temp_end_c": temp1,
            "temp_max_c": max(self.temps) if self.temps else temp1,
            "throttle_ms": None if thr1 is None or self.thr0 is None else thr1 - self.thr0,
        }


# ---------------------------------------------------------------- OLAP


def reference(n, answers_dir, ref_dir):
    p = os.path.join(answers_dir or "", f"q{n}.out")
    if answers_dir and os.path.exists(p):
        return tpch.answer(answers_dir, n), "kit"
    p = os.path.join(ref_dir or "", f"q{n}.json")
    if ref_dir and os.path.exists(p):
        return json.load(open(p)), "duckdb"
    return None, None


def full_reference(n, ref_dir):
    """The full-precision rows of query `n` (DuckDB's answer on the same data, written at its qualify), or None when this work folder has none."""
    p = os.path.join(ref_dir or "", f"q{n}.json")
    return json.load(open(p)) if ref_dir and os.path.exists(p) else None


def check_answer(rows, ref, n=None, full=None):
    """The answer against the reference. With the query number the order of the rows is checked on the query's ORDER BY columns, and its ratio and average columns against the
    full-precision reference when there is one (humemai/mmdbbench#880)."""
    if ref is None:
        return None, "no reference"
    return core.rows_equal(
        [list(r) for r in rows],
        ref,
        order_cols=tpch.ORDER_COLUMNS.get(n, ()) if n is not None else None,
        full=full,
        ratio_cols=tpch.RATIO_COLUMNS.get(n, ()) if n is not None else (),
    )


class OpOverCap(Exception):
    """One operation took longer than the cap. The cap is enforced here, at the operation boundary, whatever the client's own reply wait is (#726)."""


def check_op(seconds, cap_s=None):
    """Raise OpOverCap when one operation took longer than the cap (`core.CAP_S`)."""
    cap_s = core.CAP_S if cap_s is None else cap_s
    if seconds > cap_s:
        raise OpOverCap(f"one operation took {seconds:.0f} s, past the cap of {cap_s} s")


class _Elapsed:
    """The one duration of an operation: what `capped_op` checks against the cap is what the caller records."""

    seconds = 0.0


@contextlib.contextmanager
def capped_op(cap_s=None):
    """Time one operation against the cap. A success past the cap and an exception (the client's reply-wait timeout, say) after running past the cap both
    raise OpOverCap; an exception within the cap is raised as it is. Every operation loop that enforces the cap uses this one wrapper."""
    cap_s = core.CAP_S if cap_s is None else cap_s
    box = _Elapsed()
    core.arm_cap(
        cap_s
    )  # the driver ends the run if this operation passes the cap while the engine holds the GIL (#725)
    t0 = time.perf_counter()
    try:
        yield box
    except OpOverCap:
        raise
    except Exception as e:
        seconds = time.perf_counter() - t0
        if seconds > cap_s:
            raise OpOverCap(
                f"one operation failed after {seconds:.0f} s, past the cap of {cap_s} s ({type(e).__name__})"
            ) from e
        raise
    finally:
        core.disarm_cap()
    box.seconds = time.perf_counter() - t0
    check_op(box.seconds, cap_s)


class Watchdog:
    """Writes the over-cap row and ends the process when one execution passes the cap (an engine cannot be asked to stop)."""

    def __init__(self, seconds, on_fire, extra=None):
        self.seconds = seconds
        self.t = threading.Timer(seconds, on_fire)
        self.t.daemon = True
        self.extra = extra  # fields of the over-cap row that only the process holding the row knows (the driver adds them if it ends the run)

    def __enter__(self):
        if self.extra:
            core.publish_cap_row(self.extra, ".extra")
        core.arm_cap(
            self.seconds
        )  # a memory store: the driver ends the run if this execution passes the cap while the engine holds the GIL (#725)
        self.t.start()

    def __exit__(self, *a):
        self.t.cancel()
        core.disarm_cap()


def run_olap(eng, cell, form, queries, ref, row, cap_s=core.CAP_S, w=core.W_TIMED, on_cap=None, full=None):
    base = client_runner.split(cell["workload"])[0]
    n = int(base[1:])
    row["stored_types"] = getattr(eng, "STORED_TYPES", None)
    stmts = tpch.apply_form(queries[n]["stmts"], form)
    eng.query_no = n  # an engine with a language of its own (table_native.py) runs its translation of query n
    if client_runner.counted(cell["workload"]):
        return run_olap_clients(eng, cell, n, stmts, ref, row, full)

    def one(timed=False):
        if timed:
            memory_peak.window_mark("start")
        try:
            rows, dt = _one()
        finally:
            if timed:
                memory_peak.window_mark("end", 1)
        return nat.plain_rows(rows), dt  # after the clock

    def _one():
        with Watchdog(cap_s, lambda: on_cap and on_cap(time.perf_counter())):
            t0 = time.perf_counter()
            rows = eng.script(stmts)
            dt = time.perf_counter() - t0
        return rows, dt

    cold_rows, cold = one()
    row["cold_ms"] = cold * 1000
    ok, note = check_answer(cold_rows, ref, n, full)
    times, digest = [], core.digest_rows(cold_rows)
    reps = 1 if cold > core.COLD_REDUCE_S else w
    last = cold_rows
    checks = [(ok, note)]  # the cold answer and every timed repetition are checked, not the last one alone (#878)
    humemdb_engine.watch(eng)
    for _ in range(reps):
        rows, dt = one(timed=True)  # the repetitions the median is taken over; the cold run is not in the CPU figure
        times.append(dt * 1000)
        last = rows
        checks.append(check_answer(rows, ref, n, full))
    humemdb_engine.stop(eng, row)
    ok2, note2 = checks[-1]
    failed = [c for c in checks if c[0] is False]
    if failed:
        ok2, note2 = failed[0]
    row.update(
        {
            "iters": len(times),
            "w_reduced": reps != w,
            "answer_digest": core.digest_rows(last),
            "answer_rows": len(last),
            "answer_ok": ok2,
            "answer_note": note2,
            "answer_cold_ok": ok,
            "digest_stable": core.digest_rows(last) == digest,
            "metrics": {"median_ms": statistics.median(times)},
            "median_ms": statistics.median(times),
            **client_runner.tail_fields(times),
            "min_ms": min(times),
            "max_ms": max(times),
        }
    )
    return row


def run_olap_clients(eng, cell, n, stmts, ref, row, full=None):
    """A TPC-H query with several clients at the same time: each one runs the query again and again for the run time, and every distinct answer is checked after
    the clock, as the one-client cell checks each of its executions."""
    clients = client_runner.split(cell["workload"])[1]
    writes = n == 15  # each client creates and drops a view of its own
    client_runner.announce(row, clients, eng.client_mode(writes))
    mode, many = table_clients.run_query(eng, n, stmts, clients)
    checks = [check_answer(rows, ref, n, full) for _, rows in many["warm_answers"] + many["answers"]]
    failed = [c for c in checks if c[0] is not True]
    ok, note = failed[0] if failed else checks[0]
    row.update(
        {
            "warm_ops": many["warm_ops"],
            "answer_rows": len((many["warm_answers"] + many["answers"])[-1][1]),
            **client_runner.row_fields(many, mode, eng.klass == "in-process", ok, note),
        }
    )
    return row


# ---------------------------------------------------------------- OLTP


def state(eng):
    """The harness's own check of the three tables, before and after a write cell's operations, inside the context an engine gives for such reads (`check_reads`)."""
    with getattr(eng, "check_reads", contextlib.nullcontext)():
        o = eng.fetch("SELECT count(*), sum(o_orderkey), sum(o_totalprice) FROM orders")[0]
        c = eng.fetch("SELECT sum(c_acctbal) FROM customer")[0]
        ln_ = eng.fetch("SELECT count(*) FROM lineitem")[0]
    return {
        "orders": float(o[0]),
        "okey_sum": float(o[1] or 0),
        "ototal": float(o[2] or 0),
        "cacct": float(c[0] or 0),
        "lineitem": float(ln_[0]),
    }


def _close(a, b, tol=0.01):
    return abs(a - b) <= tol


def _in_list(keys):
    return ", ".join(str(int(k)) for k in keys)


@contextlib.contextmanager
def transaction(eng):
    """One transaction around the statements of a transactional cell (read_modify_write, tpch_rf1, tpch_rf2): `begin`, the body, `commit`. A failure inside the body rolls the
    transaction back before the error goes on, on an engine that has a transaction (`has_txn`), so no half of the statements stays written (#547). An engine without one
    (Elasticsearch) has nothing to roll back and its `begin` and `commit` do nothing."""
    eng.begin()
    try:
        yield
    except BaseException:
        if eng.has_txn:
            try:
                eng.rollback()
            except (
                Exception
            ) as e:  # the failure that is being raised stays the one to raise; `rollback_check` reads this
                eng.rollback_error = f"{type(e).__name__}: {e}"[:300]
        raise
    eng.commit()


def read_modify_write(eng, x):
    """The statements of one read_modify_write operation on order key `x`: read its customer, add 1 to the order's total price, take 1 from the customer's balance."""
    ph = eng.ph
    with transaction(eng):
        r = eng.fetch(f"SELECT o_custkey FROM orders WHERE o_orderkey = {ph}", (x,))
        eng.exec(f"UPDATE orders SET o_totalprice = o_totalprice + 1 WHERE o_orderkey = {ph}", (x,))
        eng.exec(f"UPDATE customer SET c_acctbal = c_acctbal - 1 WHERE c_custkey = {ph}", (eng.key_value(r[0][0]),))


class InjectedFailure(Exception):
    """The failure that `rollback_check` puts in the middle of a read_modify_write."""


def rollback_check(eng, ws):
    """Untimed, on a writable engine of a class with `has_txn` (#547): run one read_modify_write whose SECOND write fails, and read the table state before and after. The first write
    (the order's total price) has been sent when the failure comes, so a class that does not run the operation in one transaction leaves it behind. Returns {"status", "error", ...}."""
    warm, timed = ws["read_modify_write"]
    x = (list(warm) + list(timed))[0]
    before = state(eng)
    real = eng.exec
    calls = []
    eng.rollback_error = None

    def failing(sql, params=()):
        if (
            sql.lstrip().upper().startswith(("BEGIN", "COMMIT", "ROLLBACK"))
        ):  # a class that sends them through `exec` (SQL engines)
            return real(sql, params)
        calls.append(sql)
        if len(calls) == 2:
            raise InjectedFailure("injected between the two writes")
        return real(sql, params)

    eng.exec = failing
    try:
        read_modify_write(eng, x)
        return {"status": "error", "error": "the injected failure did not stop the operation"}
    except InjectedFailure:
        pass
    finally:
        del eng.exec  # back to the class's own method
    if getattr(
        eng, "rollback_error", None
    ):  # the rollback request failed: the state reads below may not see the open transaction's write
        return {
            "status": "error",
            "error": "the rollback request failed: " + eng.rollback_error,
            "writes_sent": len(calls),
        }
    after = state(eng)
    same = all(_close(after[k], before[k]) for k in before)
    out = {
        "status": "ok" if same else "error",
        "error": "" if same else f"a partial write stayed after the failure: before {before}, after {after}",
        "writes_sent": len(calls),
        "before": before,
        "after": after,
    }
    server = getattr(eng, "server_failure_check", None)
    if same and server:
        # a class that sends its writes in ONE request at `commit` (SurrealDB) never sends the first write when the client-side failure comes first: it also lets the SERVER fail the second write
        out["server_side"] = server(x)
        if out["server_side"]["status"] != "ok":
            out.update(
                status="error",
                error="after a failure of the second write on the server: " + out["server_side"]["error"],
            )
    return out


READBACK_SAMPLE = 25  # works of an insert cell that are read back and compared with the input after the clock


def _sample(items, n=READBACK_SAMPLE):
    """At most `n` items spread over the list (the first, the last and evenly between), the same for every engine."""
    if len(items) <= n:
        return list(items)
    step = (len(items) - 1) / (n - 1)
    return [items[round(i * step)] for i in range(n)]


def _same_row(got, want):
    """Whether a row of `SELECT *` is the row of the data, on the columns of the data."""
    return core.rows_equal(nat.plain_rows([list(got)[: len(want)]]), [list(want)])[0]


def read_back_orders(eng, rows):
    """(ok, note): each row of `rows` (text values of a `orders.tbl.u*` line) is read back by its key and equals the input. Taken after the clock."""
    ph = eng.ph
    bad = []
    for x in _sample(rows):
        got = eng.fetch(f"SELECT * FROM orders WHERE o_orderkey = {ph}", (int(x[0]),))
        if len(got) != 1 or not _same_row(got[0], x):
            bad.append(int(x[0]))
    return not bad, (f"{len(bad)} inserted orders read back differ from the input, first {bad[0]}" if bad else "")


def read_back_lines(eng, sets):
    """(ok, note): the lineitem rows of a sample of the inserted orders, read back by `l_orderkey`, are the input's (as a multiset)."""
    ph = eng.ph
    bad = []
    width = next((len(ls[0]) for _, ls in sets if ls), None)  # the columns of an input line
    for o, lines in _sample(sets):
        got = eng.fetch(f"SELECT * FROM lineitem WHERE l_orderkey = {ph}", (int(o[0]),))
        if not core.rows_equal(nat.plain_rows(list(r)[:width] for r in got), [list(x) for x in lines])[0]:
            bad.append(int(o[0]))
    return not bad, (
        f"the lineitems of {len(bad)} inserted orders differ from the input, first {bad[0]}" if bad else ""
    )


def run_oltp(eng, cell, ws, row):
    row["stored_types"] = getattr(eng, "STORED_TYPES", None)
    w = cell["workload"]
    if tpcc.is_tpcc(w):
        return tpcc.run_cell(eng, cell, row)
    ph = eng.ph
    before = state(eng)
    lat = []
    ok, note = True, ""
    if w in ("tpch_rf1", "tpch_rf2"):
        sets = ws.get(w)
        if not sets:
            raise SystemExit(f"no update set for {w} in this data")
        memory_peak.window_mark("start")
        t0 = time.perf_counter()
        if w == "tpch_rf1":
            for o, lines in sets:
                with capped_op(), transaction(eng):
                    eng.exec(eng.insert_sql("orders"), eng.adapt_row("orders", o))
                    if lines:
                        eng.many(eng.insert_sql("lineitem"), [eng.adapt_row("lineitem", x) for x in lines])
        else:
            for k in sets:
                with capped_op(), transaction(eng):
                    eng.exec(f"DELETE FROM lineitem WHERE l_orderkey = {ph}", (k,))
                    eng.exec(f"DELETE FROM orders WHERE o_orderkey = {ph}", (k,))
        total = time.perf_counter() - t0
        memory_peak.window_mark("end", len(sets))
        after = state(eng)
        if w == "tpch_rf1":
            ok = after["orders"] == before["orders"] + len(sets) and after["lineitem"] == before["lineitem"] + sum(
                len(x[1]) for x in sets
            )
            # the stored values, not only the counts: a sample of the inserted orders and their lineitems is read back and compared with the input (humemai/mmdbbench#880)
            ok_o, note_o = read_back_orders(eng, [o for o, _ in sets])
            ok_l, note_l = read_back_lines(eng, sets)
            ok, note = ok and ok_o and ok_l, "; ".join(x for x in (note_o, note_l) if x)
        else:
            left = eng.fetch(f"SELECT count(*) FROM lineitem WHERE l_orderkey IN ({_in_list(sets)})")[0][0]
            ok = after["orders"] == before["orders"] - len(sets) and left == 0
        row.update(
            {"ops": len(sets), "total_s": total, "metrics": {"total_s": total}, "answer_ok": ok, "answer_note": note}
        )
        return row
    w, clients = client_runner.split(w)
    counted = client_runner.counted(
        cell["workload"]
    )  # reads and read-modify-write: through `client_runner`, at 1 client too
    warm, timed = ws[w]

    expected_rows = ws.get("point_read_rows")  # key -> the row of `orders.tbl`, drawn with the work set
    read_rows = []  # (key, rows) of the point reads

    def op(x):
        if w == "insert":
            eng.exec(eng.insert_sql("orders"), eng.adapt_row("orders", x))
        elif w == "update":
            eng.exec(f"UPDATE customer SET c_acctbal = c_acctbal + 1 WHERE c_custkey = {ph}", (x,))
        elif w == "delete":
            eng.exec(f"DELETE FROM orders WHERE o_orderkey = {ph}", (x,))
        else:
            raise ValueError(f"{cell['workload']}: this workload runs with a number of clients in its id")
        return True

    all_ok = True
    many = None
    if counted:
        client_runner.announce(row, clients, eng.client_mode(w == "read_modify_write"))
        mode, many = table_clients.run(eng, w, warm, timed, clients)
        if w == "point_read":
            read_rows = [(timed[i], r) for i, r in many["answers"]] + [(warm[i], r) for i, r in many["warm_answers"]]
            all_ok = all(len(r) == 1 for _, r in read_rows)
        n = (
            many["warm_ops"] + many["ops"]
        )  # every acknowledged operation moves the state: a lost update shows in the sums
    else:
        for x in warm:
            with capped_op():
                all_ok &= bool(op(x))
        memory_peak.window_mark("start")
        t_all = time.perf_counter()
        for x in timed:
            with capped_op() as t:
                all_ok &= bool(op(x))
            lat.append(t.seconds * 1000)
        wall = time.perf_counter() - t_all
        memory_peak.window_mark("end", len(timed))
        n = len(warm) + len(timed)
    after = state(eng)

    def key(x):
        return int(x[0]) if isinstance(x, (tuple, list)) else int(x)

    if w == "point_read":
        ok = all_ok
        if expected_rows is not None:
            bad = [x for x, r in read_rows if len(r) != 1 or not _same_row(r[0], expected_rows[str(x)])]
            ok = ok and not bad
            note = f"{len(bad)} rows read differ from the data, first {bad[0]}" if bad else ""
        else:
            note = "one row came back for each key; the rows were not compared (the work set has no reference rows)"
    elif w == "insert":
        ok = after["orders"] == before["orders"] + n and after["okey_sum"] == before["okey_sum"] + sum(
            key(x) for x in warm + timed
        )
        ok_r, note = read_back_orders(eng, warm + timed)  # the stored values of a sample, after the clock
        ok = ok and ok_r
    elif w == "update":
        ok = _close(after["cacct"], before["cacct"] + n)
    elif w == "delete":
        left = eng.fetch(f"SELECT count(*) FROM orders WHERE o_orderkey IN ({_in_list(warm + timed)})")[0][0]
        ok = after["orders"] == before["orders"] - n and left == 0
    elif w == "read_modify_write":
        ok = _close(after["ototal"], before["ototal"] + n) and _close(after["cacct"], before["cacct"] - n)
        if not ok:
            note = f"lost or doubled updates: {n} operations, the order totals moved by {after['ototal'] - before['ototal']:.2f}, the balances by {after['cacct'] - before['cacct']:.2f}"
    if many is not None:
        row.update(
            {"warm_ops": many["warm_ops"], **client_runner.row_fields(many, mode, eng.klass == "in-process", ok, note)}
        )
        return row
    lat.sort()
    row.update(
        {
            "ops": len(timed),
            "warm_ops": len(warm),
            "median_ms": statistics.median(lat),
            **client_runner.tail_fields(lat),
            "total_s": wall,
            "ops_per_s": len(timed) / wall if wall > 0 else None,
            "answer_ok": bool(ok),
            "answer_note": note,
            "metrics": {"median_ms": statistics.median(lat), "ops_per_s": len(timed) / wall if wall > 0 else None},
        }
    )
    return row


# ---------------------------------------------------------------- one run


def execute(
    cell, eng, store, run_dir, forms, queries, ws, answers_dir, ref_dir, claim_cpus, emit, *, shared_group=None
):
    """Run one table cell once. `emit(row)` receives the finished row (also called by the watchdog with an over-cap row).
    Pass the verified parent path as shared_group only when the driver runs directly in that group."""
    emit = hostjob.emit_with_cell_fields(emit, None)  # the cell's cores and CPU quota on every row (mmdbbench#754)

    def body(row, on_cap):
        if cell["lane"] == LANE_OLAP:
            row["exec_t0"] = time.time()
            base = client_runner.split(cell["workload"])[0]
            n = int(base[1:])
            f = forms.get(base, {})
            if not f.get("form"):
                row.update(
                    {
                        "outcome": f.get("outcome", "not run"),
                        "error": f.get("error", "no form was qualified"),
                        "tried": f.get("tried"),
                        "metrics": {},
                    }
                )
            else:
                ref, src = reference(n, answers_dir, ref_dir)
                row.update({"form": f["form"], "reference": src})
                run_olap(eng, cell, f["form"], queries, ref, row, on_cap=on_cap, full=full_reference(n, ref_dir))
                row["outcome"] = ("answered" if f["form"] == "suite" else "rewrite") if row["answer_ok"] else "wrong"
        else:
            row["exec_t0"] = time.time()
            row.update(run_oltp(eng, cell, ws, row))
            if "pending_check" not in row:  # else the driver checks, in a process of its own, after this one has ended
                row["outcome"] = "answered" if row.get("answer_ok") else "wrong"

    if tpcc.is_tpcc(cell["workload"]):
        eng.schema = tpcc.SCHEMA  # an engine that reads its collections or tables from the schema opens the TPC-C ones
    return run_limited(cell, eng, store, run_dir, claim_cpus, emit, is_write(cell), body, shared_group=shared_group)


def run_limited(
    cell, eng, store, run_dir, claim_cpus, emit, writable, body, harness=None, cold_start=True, *, shared_group=None
):
    """`run_envelope` under the limit of a whole cell, the same for every lane and every engine (mmdbbench#866). The deadline goes into the cap file when the cell's
    child starts, so engine open and container start are inside it, and the driver, a process that opens no engine, ends the run when it is past. A cell that
    comes back after the deadline but inside the driver's grace period is recorded as over its limit as well. No figure for the size (#174): no limit."""
    limit = core.cell_limit_s(cell.get("scale"))
    with core.cell_limit(limit) as guard:

        def emit_checked(row, hard):
            if guard.passed() and row.get("invalid_reason") != core.sq.DRIVER_BUDGET:
                row.update(core.over_limit_fields(limit))
            return emit(row, hard)

        return run_envelope(
            cell,
            eng,
            store,
            run_dir,
            claim_cpus,
            emit_checked,
            writable,
            body,
            harness,
            cold_start,
            shared_group=shared_group,
        )


def run_envelope(
    cell, eng, store, run_dir, claim_cpus, emit, writable, body, harness=None, cold_start=True, *, shared_group=None
):
    """The part of a run every lane family shares: covariates, open, settings read-back, the cell's own `body(row, on_cap)`, errors as results, stats,
    close and the row. `body` fills `row` (outcome, metrics, exec_t0) and may call `on_cap(now)` for the watchdog. Used by the other lanes too.

    `cold_start` (rule T6): the engine's own files leave the page cache between the load and the engine's start, the outcome goes on the row as
    `cache_drop_*`, and a cell whose drop failed runs no queries (outcome `cache drop failed`). The lifecycle lane has its own cold reopen and passes False."""
    row = dict(cell)
    row.update(harness=harness or core.HARNESS, ts_utc=core.now_utc(), pid=os.getpid(), **hostjob.cell_fields())
    row.pop("driver_budget_rechecked", None)  # a cell that is an earlier result must not carry its check into this run
    row["budget_shared"] = False  # until the live check below proves it, so a run that ends early claims nothing
    try:
        allocation = cell_budget.driver_fields()
        row.update(allocation)
        # A wrapper (including a served subclass) can use a separate process. Only
        # the registered in-process table adapters run entirely in this driver.
        registered_table = (
            "driver_budget" in allocation
            and cell.get("lane") in (LANE_OLAP, LANE_OLTP)
            and type(eng) is engines.ENGINES.get(cell.get("backend"))
        )
        embedded_scope = registered_table and eng.klass == "in-process"
        scoped_service = "driver_budget" in allocation and getattr(eng, "server_in_scope", False) is True
        if embedded_scope or scoped_service:
            group = row["driver_budget"]["group"]
            if shared_group is not None and shared_group != group:
                raise ValueError("explicit group differs from the verified driver scope")
            shared_group = group
        meter = memory_peak.start_meter(shared_group=shared_group)
        if embedded_scope:
            meter.embedded = True
    except (OSError, KeyError, ValueError) as exc:
        row.update(outcome="error", valid=False, invalid_reason=core.sq.DRIVER_BUDGET, error=str(exc), metrics={})
        core.publish_cap_row(row)
        emit(row, hard=False)
        return row
    cell_class = cell["durability_class"]
    cov = Cov(claim_cpus)
    cov.start()
    t_start = time.time()
    scope_base = memory_peak.own_scope_use()  # the container's start-up is not the cell's work
    state_box = {}

    def on_cap(now):
        row.update(
            {
                "outcome": "over cap",
                "cap_s": core.CAP_S,
                "error": f"one execution passed the cap of {core.CAP_S} s; the run was stopped",
                "valid": True,
                "metrics": {},
            }
        )
        row.update(state_box)
        # the run ends here, before `run_stats`: a server in this container that ran out of memory is said now (#1296)
        if getattr(eng, "server_in_scope", False) and memory_peak.oom_kill_count():
            row["server_oom_killed"] = True
        emit(row, hard=True)

    pagecache.DROPS.reset()
    if getattr(eng, "fresh", False):
        pagecache.DROPS.not_applicable("a load cell builds its store from nothing: there is no loaded file to drop")
    try:
        t0 = time.perf_counter()
        eng.open(store, run_dir, writable)
        row["open_s"] = time.perf_counter() - t0
        if scoped_service:
            member = getattr(eng, "server_member", None)
            if not member:
                raise cell_budget.Rejected("missing shared server placement")
            row["scoped_server"] = dict(member)
        containers = [n for n in getattr(eng, "container_names", lambda: [getattr(eng, "cname", None)])() if n]
        for name in containers:
            meter.add_container_name(name)
        meter.reset()  # the copy of the store and the start of the engine are the harness's: the peaks count from here
        # T6: the engine process that answers the queries started after the drop (the copy is dropped inside `open`, before the start)
        if cold_start:
            row.update(pagecache.DROPS.fields(restart_done=True))
        row["engine_version"] = eng.version()
        row_provenance.stamp(
            row, getattr(eng, "IMAGE", None)
        )  # the commit of the harness and the image of a served engine (#878)
        row["engine_class"] = eng.klass
        row["settings"] = eng.settings()
        ok, bad = eng.settings_ok()
        if cell_class != "-" and eng.declares_durability():
            # a write row says what the engine ran at: the class, the setting as read back, the loss window and the flag (design 3.0, 6.6)
            row.update(eng.durability_fields())
        row["settings_ok"] = ok
        if scoped_service:
            # The server was checked at startup, before the connection and settings reads.
            # Compare the live pair with the original identities, not another startup record.
            expected = row["scoped_server"]
            current = cell_budget.scoped_pair(expected["pid"])
            if current["server"]["start_ticks"] != expected["start_ticks"]:
                raise ValueError("server process identity changed during engine open")
            if current != {**row["driver_budget"], "server": expected}:
                raise cell_budget.Rejected("driver or server budget changed during engine open")
            row["driver_budget_rechecked"] = True
        elif "driver_budget" in allocation:
            # Every lane using this executor can change placement during setup.
            # Verifying the driver alone does not put a separate server in its group.
            try:
                if cell_budget.driver_fields() != allocation:
                    raise ValueError("driver budget changed during engine open")
                row["driver_budget_rechecked"] = True
            except (OSError, KeyError, ValueError) as exc:
                row.update(
                    outcome="error", valid=False, invalid_reason=core.sq.DRIVER_BUDGET, error=str(exc), metrics={}
                )
        # A container is outside the driver's scope whatever the adapter calls itself.
        separate = bool(containers) or not (eng.klass == "in-process" or scoped_service)
        row.update(cell_budget.shared_fields(row, separate=separate))
        core.publish_cap_row(
            row
        )  # untimed, once: the driver completes it into the over-cap row if it has to end the run (#725)
        if row.get("invalid_reason") == core.sq.DRIVER_BUDGET:
            pass  # Skip execution, still close the engine and meter.
        elif not ok:
            row.update({"outcome": "not run", "error": f"settings read back differ: {bad}", "metrics": {}})
        elif cold_start and not pagecache.DROPS.ok():
            # a repetition never reports a cold figure when the drop failed, or when the engine's open dropped nothing (T6)
            row.update(
                {
                    "outcome": "cache drop failed",
                    "error": row.get("cache_drop_error") or "the engine's open recorded no drop of its files",
                    "metrics": {},
                    "valid": False,  # no figure was measured: the run does not count toward the cell's valid runs
                    "invalid_reason": "cache drop failed",
                }
            )
        else:
            try:
                body(row, on_cap)
            except OpOverCap:  # an operation that came back after the cap is over cap, however long the client waits
                on_cap(time.perf_counter())
            except client_runner.WrongAnswer as e:
                row.update({"outcome": "wrong", "answer_ok": False, "answer_note": str(e)[:600], "metrics": {}})
    except cell_budget.Rejected as exc:
        row.update(outcome="error", valid=False, invalid_reason=core.sq.DRIVER_BUDGET, error=str(exc), metrics={})
        core.publish_cap_row(row)
    except SystemExit:
        # the run is being stopped (a SIGTERM turned into SystemExit): the engine still closes, so a container does not outlive the run (#370)
        try:
            eng.close()
        except Exception:
            pass
        raise
    except Exception as e:  # a failure is a result: the error text goes into the row
        row.update({"outcome": "error", "error": f"{type(e).__name__}: {e}"[:600], "metrics": {}})
        if eng.is_syntax_error(e):
            row["outcome"] = "cannot express"
    if "exec_t0" in row:
        row["exec_t1"] = time.time()
    humemdb_engine.stop(
        eng, row
    )  # a timed execution that raised left before its lane's own stop: keep what was counted
    row.update(meter.stop())  # the last sample, before the engine closes
    row.update(meter.cpu_fields())  # the timed parts the lane marked, none when it marked none
    # An exception can interrupt an open window. Preserve the engine's own failure for
    # correctness and OOM decisions, even when that leaves no usable CPU measurement.
    # Pending TPC-C checks must still run. The driver applies the meter error after the verdict.
    if "cpu_meter_error" in row and (meter.external_server or row.get("outcome") in ("answered", "rewrite")):
        row.update(outcome="error", valid=False, invalid_reason=row["cpu_meter_error"])
    try:
        row.update(eng.run_stats())
    except Exception:
        pass
    ru = resource.getrusage(resource.RUSAGE_SELF)
    wall_s = time.time() - t_start
    # the server is in no figure of this process: take the whole scope's, over the same span as `wall_s`
    scope_use = memory_peak.own_scope_use() if row.get("scoped_server") else {}
    scope_use = {k: v - scope_base.get(k, 0.0) for k, v in scope_use.items()}
    pending = row.get("pending_check")
    if pending:  # TPC-C: the check of the database is a process of its own (`table_driver.Run`), and it opens the store this one leaves
        eng.keep_store = True
        pending.update(run_dir=run_dir, run_vol=getattr(eng, "run_vol", None))
        if "outcome" not in row:
            row.update({"outcome": "not checked", "error": "the check after the cell has not run"})
    try:
        eng.close()
    except Exception as e:
        row["close_error"] = str(e)[:200]
    if cell.get("backend") in ("humemdb", "humemdb_server"):
        row.setdefault(humemdb_engine.FIELD, None)  # null: a cell whose reads are not watched
        row["copy_bytes"] = humemdb_copy.copy_bytes(run_dir)  # after the close, so outside every timed part
    row.update(
        cov.end(row.get("exec_t0"), row.get("exec_t1"))
    )  # the timed part only: not the close of the engine after it
    row.update(
        {
            "wall_s": wall_s,
            "cpu_s": ru.ru_utime + ru.ru_stime,
            "maxrss_mib": ru.ru_maxrss / 1024.0,
            "io_blocks": ru.ru_inblock + ru.ru_oublock,
            "claim_cpus": claim_cpus,
        }
    )
    row.update(scope_use)
    row.setdefault("valid", True)
    emit(row, hard=False)
    return row
