"""The vector lane's parallel pass: the shared queue (experiments/shared_queue.py, humemai/mmdbbench#378) over cells that are child processes.

One run is one cell started as `argv_for(job)` under taskset on the shared placement, with its share as a CPU quota (and in a cgroup scope with its memory limit when asked). The
driver logs one record per run to `queue.jsonl`: worker, cpus, start, end, the runs that overlapped it and for how long, the share of the run in which
all workers were busy, the foreign load outside the placement. How busy the workers were is recorded and never a validity rule (verdict.run_valid, #378).
"""

import json
import os
import signal
import subprocess
import sys
import time
import uuid

from . import contained, containers, covariates, engines, schedule, verdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # experiments/: shared_queue.py
import hostjob  # noqa: E402
import memory_peak  # noqa: E402
import one_container  # noqa: E402
import shared_queue as sq  # noqa: E402

STOP_WAIT_S = 120  # a stopped cell closes its engine (a container stop takes up to 5 s plus the removal); past this the group is killed


def cpu_list(spec):
    from .cell import parse_cpus

    return sorted(parse_cpus(spec))


def stop_group(proc, wait_s=STOP_WAIT_S):
    """End a cell: SIGTERM to its whole process group (the cell runs in its own session, so `uv run` and the python below it both get the signal and the
    python process closes its engine), then SIGKILL to the group when it has not ended after wait_s. Returns the return code."""
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        return proc.wait(timeout=wait_s)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        return proc.wait()


class _Child:
    def __init__(
        self,
        p,
        stat0,
        stop_wait_s,
        temp0=None,
        peak_of=memory_peak.cgroup_peak_mib,
        temp_of=covariates.package_temp_c,
        cap_s=None,
        exec_id=None,
        read_stat=None,
        snap_every_s=1.0,
    ):
        self.p, self.stat0, self.stop_wait_s = p, stat0, stop_wait_s
        self.read_stat, self.snap_every_s, self.snaps = (
            read_stat,
            snap_every_s,
            [],
        )  # (time, cpu busy counters) while the run lasts: the foreign window of the timed part is cut from these (#878)
        self.exec_id = exec_id
        self.cap_s, self.t_start, self.timed_out = cap_s, time.time(), False
        self.temp0, self.peak_of, self.temp_of = temp0, peak_of, temp_of
        self.peak_mib, self.temp_max = None, temp0
        self.server_oom = False  # read before the run is stopped at the run cap (#952)

    def poll(self):
        rc = self.p.poll()
        if rc is None and self.cap_s is not None and time.time() - self.t_start > self.cap_s:
            self.timed_out = True  # the run outlived its own supervisor (`schedule.RUN_CAP_S`): stop the run's group; the cell is over its limit and is not run again (#881)
            self.server_oom = containers.oom_under(self.p.pid)
            self.kill()
            return self.p.poll()
        if (
            rc is None
        ):  # memory.peak only grows, so the last reading before the end is the peak (a lower bound by the last poll)
            m = self.peak_of(self.p.pid)
            if m is not None:
                self.peak_mib = m if self.peak_mib is None else max(self.peak_mib, m)
            t = self.temp_of()
            if t is not None:
                self.temp_max = t if self.temp_max is None else max(self.temp_max, t)
            if self.read_stat is not None:
                now = time.time()
                if not self.snaps or now - self.snaps[-1][0] >= self.snap_every_s:
                    self.snaps.append((now, covariates.parse_cpu_busy(self.read_stat() or "")))
        return rc

    def stat_at(self, t_from):
        """The cpu counters at the first look at or after `t_from` (the time the timed part started), or None when the run was not looked at then."""
        for t, snap in self.snaps:
            if t >= t_from:
                return snap
        return None

    def kill(self):
        stop_group(self.p, self.stop_wait_s)


def split_by_need(cells, declared_mb, measured_mb, cfg):
    """(need, too_big): the memory need in MiB of every queue cell before the margin: its figure in `measured_mb` when there is one, else the declared cap
    `declared_mb`; `too_big` lists a cell whose need plus margin is above the whole budget (the driver refuses to start with one)."""
    need, too_big = {}, {}
    for c in cells:
        need[c] = measured_mb.get(c, declared_mb)
        if sq.need_mb(cfg, need[c]) > cfg.budget_mb:
            too_big[c] = f"need {sq.need_mb(cfg, need[c])} MiB is above the budget {cfg.budget_mb} MiB"
    return need, too_big


def run_readings(rows, changes=()):
    """`of(rec)`: (the row of a queue record or None, the highest container peak read for that run or None). `changes` are the second rows (#907): a served engine's
    container may grow while it is changed, after its own row was read, and the higher peak counts; a server killed for memory in the changes counts too (#794)."""
    row_of = {r.get("exec_id") or ("job", r.get("job")): r for r in rows}
    second = {r.get("exec_id") or ("job", r.get("job")): r for r in changes}

    def of(rec):
        key = rec.get("exec_id") or ("job", rec["job"])
        row, after = row_of.get(key), second.get(key) or {}
        peaks = [x for x in ((row or {}).get("container_peak_mib"), after.get("container_peak_mib")) if x is not None]
        if row is not None and after.get("server_oom_killed"):
            row = dict(row, server_oom_killed=True)
        return row, max(peaks, default=None)

    return of


def reached_limit(rec, row=None, server_mib=None, cap_mb=None):
    """True when a run reached the limit it ran in (`memory_peak.filled_limit`: the client's scope, the server's container, or an OOM kill there), or its child was
    killed for memory: such a run says the limit was too small, not what the cell needs (#878, #794)."""
    oom = bool((row or {}).get("server_oom_killed") or rec.get("server_oom_killed"))
    return memory_peak.filled_limit(rec.get("memory_peak_mib"), server_mib, rec.get("need_mb"), cap_mb, oom) or (
        rec.get("rc") in memory_peak.OOM_EXIT_CODES
    )


def learn_peaks(qlog, rows, full_mb=None, changes=(), served=lambda cell: False, marks=None):
    """{cell: peak in MiB} from the valid runs of a calibration block: the run's cgroup peak (the client and an in-process engine) plus the container's own
    peak for a served engine (`container_peak_mib` of the row, read before the container stopped), the highest over the cell's runs. A run with neither
    reading gives no figure, and a cell with no figure is not in the result. With `full_mb` (the cap of the lane, MiB), a run that reached its limit (`reached_limit`) while that limit was below the cap is left out: its
    figure is the limit, and the cell is run again at the cap (#878). A record with `invalid_reason` (the queue judged the run invalid) gives nothing either.

    A run that ended censored (over a limit, not finished, out of memory at the cap) is a finished calibration and gives a figure too (`sq.censored_peak`, #794).
    A served cell (`served(cell)`) whose container peak was not read has only its client's memory, whatever its outcome: it gives no figure below the cap, and the
    cap at the cap (#883). `marks` {cell: outcome or None} is filled for the cells that get a figure."""
    readings = run_readings(rows, changes)
    out = {}
    for rec in qlog:
        if rec.get("invalid_reason"):
            continue
        row, server = readings(rec)
        outcome = "did not finish" if rec.get("timeout") else verdict.run_outcome(row, rec)
        censored = outcome in sq.SETTLING_OUTCOMES
        if not censored and (row is None or row.get("error") or outcome in ("error", None)):
            continue
        if full_mb and (rec.get("need_mb") or 0) < full_mb and reached_limit(rec, row, server, full_mb):
            continue
        unread = served(rec["cell"]) and server is None
        v = None if unread else memory_peak.run_peak_mib(rec.get("memory_peak_mib"), server)
        if censored or unread:
            v = sq.censored_peak(outcome, v, bool(full_mb) and (rec.get("need_mb") or 0) >= full_mb, full_mb)
        if v is not None:
            out[rec["cell"]] = max(out.get(rec["cell"], 0.0), v)
            if marks is not None:
                marks[rec["cell"]] = outcome if censored else None
    return {c: round(v, 1) for c, v in out.items()}


def record_index(qlog):
    """`of(row)`: the queue record of a row, or None. A row and a record are joined by the id of the one execution (`exec_id`: new for every start of a run,
    given to the child as VECLANE_EXEC and written into its row), never by the job id, which two passes in one folder, or a restart of one pass, give again to
    other runs. A row and a record from before the execution id (neither has it) are joined by their job id, so earlier folders stay readable."""
    by_exec = {x["exec_id"]: x for x in qlog if x.get("exec_id")}
    by_job = {x["job"]: x for x in qlog if not x.get("exec_id")}

    def of(row):
        return by_exec.get(row["exec_id"]) if row.get("exec_id") else by_job.get(row.get("job"))

    return of


def read_log(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def twin_of(cell):
    """The A/A copy of a cell, or the cell of an A/A copy: one cell to a wrong answer."""
    suffix = schedule.CONTROL_SUFFIX
    return cell.removesuffix(suffix) if cell.endswith(suffix) else cell + suffix


def queue_hooks(
    cfg,
    argv_for,
    rows,
    log_path,
    gate=covariates.temperature_gate,
    taskset=True,
    cgroup=False,
    cap_s=None,
    temp_now=covariates.package_temp_c,
    read_stat=lambda: covariates._read("/proc/stat"),
    stop_wait_s=STOP_WAIT_S,
    env_extra=None,
    throttle_voids=True,
    full_mb=None,
    after_run=None,
    calibration=False,
    change_rows=None,
):
    """The `start` and `finish` of `shared_queue.run_queue` over the runs of this lane. `after_run(job, record)` is called as each run ends, after its record is logged (the calibration saves the peaks there, #878). `argv_for(job)` is the command of a run (the job's `cell` is this
    lane's own cell id); `rows()` returns the rows written so far (each has the `job` the child got in VECLANE_JOB). `env_extra` is added to the
    environment of every child (a mixed pass names its modality and id there, humemai/mmdbbench#648). `change_rows()` returns the rows of the changes (#907)."""
    passed, temp = gate()
    used = set(cpu_list(cfg.placement))  # the pass's own cpus: every run is placed on all of them

    def start(job, cpus, need):
        need = sq.cell_limit_mb(need, full_mb)
        exec_id = uuid.uuid4().hex  # one id per start: a restart or another pass that reuses the job id never shares it
        env = dict(
            os.environ,
            VECLANE_MEM_LIMIT_MB=str(int(need)),
            VECLANE_JOB=job["job"],
            VECLANE_EXEC=exec_id,
            VECLANE_WORKER=str(job["worker"]),
            MMDB_CELL_CORES=str(cfg.share),
            VECLANE_CPUS=cpus,
            VECLANE_ROLE="data",
            MMDB_HELPER_CPUS=cpus,  # the helper containers of the cell run on its cpus (`hostjob.JOB_LABEL`, #878)
            **(env_extra or {}),
        )
        env.pop("MMDB_CELL_NO_QUOTA", None)
        env.pop(hostjob.DRIVER_SCOPE_ENV, None)
        env.pop(contained.CIDFILE_ENV, None)
        peak_of = {}
        if getattr(engines.ENGINES.get(schedule.split_cell(job["cell"])[0]), "in_test_container", False):
            # the run's one peak is its container's; the scope here holds only the process that waits for it
            cidfile = os.path.join(os.path.dirname(os.path.abspath(log_path)), exec_id + ".cid")
            env[contained.CIDFILE_ENV] = cidfile
            peak_of = {"peak_of": lambda _pid: one_container.peak_mib(cidfile)}
        if not cgroup:  # no scope, so no quota: the row says so (`hostjob.cell_fields`)
            env["MMDB_CELL_NO_QUOTA"] = "1"
        argv = argv_for(job)
        if taskset:
            argv = ["taskset", "-c", cpus] + argv
        if cgroup:
            # The same job id can recur in a second pass. Give each launch a private scope.
            scope = "mmdb-vl-" + exec_id
            env[hostjob.DRIVER_SCOPE_ENV] = scope + ".scope"
            argv = sq.cgroup_prefix(need, scope, cfg.share if taskset else None) + argv
        stat0 = covariates.parse_cpu_busy(read_stat() or "")
        return _Child(
            subprocess.Popen(argv, env=env, start_new_session=True),
            stat0,
            stop_wait_s,
            temp0=temp_now(),
            temp_of=temp_now,
            cap_s=cap_s,
            exec_id=exec_id,
            read_stat=read_stat,
            **peak_of,
        )

    def finish(job, child, rec):
        stat1 = covariates.parse_cpu_busy(read_stat() or "")
        mine = [
            r for r in rows() if r.get("exec_id") == child.exec_id
        ]  # this execution's row: a child that wrote none is not credited with an earlier run's
        # a test in one container: its own last readings, of the search and of the changes, may be later than the last look from here
        inner = mine[-1:] + [r for r in (change_rows() if change_rows else []) if r.get("exec_id") == child.exec_id]
        peaks = [r["cgroup_peak_mib"] for r in inner if r.get("cgroup_peak_mib") is not None]
        if peaks:
            child.peak_mib = max(child.peak_mib or 0, *peaks)
        t_timed = mine[-1].get("timed_t0") if mine else None
        stat_from = (
            child.stat_at(t_timed) if t_timed else None
        )  # foreign load is read over the timed part, not the copy of the store and the open (#878)
        foreign = covariates.busy_cores(stat_from or child.stat0, stat1, [c for c in stat1 if c not in used])
        outcome = mine[-1].get("outcome") if mine else None
        # A failed preflight is never a measured timeout or an engine OOM, even at a near-cap peak.
        bad_budget = bool(mine and mine[-1].get("invalid_reason") == sq.DRIVER_BUDGET)
        # A hang on shutdown cannot erase a wrong answer that the child already wrote.
        timed_out = child.timed_out and not bad_budget and outcome != "wrong"
        # the kernel killed the served engine at its limit: the run's row says it, or the queue read it before it stopped the run
        stopped_oom = getattr(child, "server_oom", False)
        flagged = stopped_oom or bool(mine and mine[-1].get("server_oom_killed"))
        limit = sq.cell_limit_mb(rec["need_mb"], full_mb)
        at_cap = full_mb is not None and limit >= full_mb
        second = [r for r in (change_rows() if change_rows else []) if r.get("exec_id") == child.exec_id]
        memory_end = not bad_budget and (
            (
                not child.timed_out
                and (not mine or outcome in ("error", None))
                and memory_peak.ended_for_memory(child.p.returncode, child.peak_mib, limit, flagged=flagged)
            )
            # over cap or stopped at the run cap behind a killed server is a memory end too
            or memory_peak.killed_without_answer(None if timed_out else outcome, flagged)
            # killed in the changes: below the cap the run is repeated at it; at the cap the search's own row stands
            or (not at_cap and any(r.get("server_oom_killed") for r in second))
        )
        at_full = memory_end and at_cap
        record = {
            "job": job["job"],
            "exec_id": child.exec_id,
            "mixed_pass": (env_extra or {}).get("VECLANE_MIXED_PASS"),
            "cell": job["cell"],
            "rep": job["rep"],
            "worker": rec["worker"],
            "cpus": rec["cpus"],
            "need_mb": limit,
            "reservation_mb": rec["need_mb"],
            "extra": rec["extra"],
            "block": job["block"],
            "start": rec["t0"],
            "end": rec["t1"],
            "rc": child.p.returncode,
            "overlaps": rec["overlaps"],
            "busy_fraction": round(rec["busy_fraction"], 4),
            "n_workers": cfg.n,
            "foreign_busy_cores": foreign,
            "gate_passed": passed,
            "gate_temp_c": temp,
            "host_co_runners": sorted({o["cell"] for o in rec["overlaps"]}),
            "cores_used": rec["cpus"],
            "memory_peak_mib": None if child.peak_mib is None else round(child.peak_mib, 1),
            "pkg_temp_start_c": child.temp0,
            "pkg_temp_max_c": child.temp_max,
            "pkg_temp_end_c": temp_now(),
            "throttle_ms": rec[
                "throttle_ms"
            ],  # the queue's own delta; a failed end read stays None (not measured), never a later sample (#615)
            "throttle_share": rec.get("throttle_share"),  # recorded for every run, calibration included (#755)
            "timeout": timed_out and not memory_end,
            "foreign_window": "timed part" if stat_from else "whole run",
            "outcome": "out of memory" if at_full else ("did not finish" if timed_out and not memory_end else None),
        }
        if memory_end and not at_full:
            record["memory_end"] = True  # the run is repeated at the cap: it counts for nothing (`verdict.run_valid`)
        if stopped_oom:
            record["server_oom_killed"] = True  # there may be no row to carry it
        if not memory_end and (timed_out or mine):
            # A watchdog stop can leave no row, or a partial row from before teardown.
            # Judge the stop itself before saving it for calibration, resume, and analysis.
            result = {"outcome": record["outcome"]} if timed_out else mine[-1]
            ok, why = verdict.run_valid(result, record if throttle_voids else None, foreign)
            if not ok:
                record["invalid_reason"] = (
                    why  # on disk before `after_run` reads the log: an invalid run saves no peak (#794)
                )
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
        containers.sweep_dead_owners()  # a container of a cell that ended without closing it goes here; one whose owner lives is never touched
        if after_run is not None:
            after_run(job, record)
        mine = [r for r in rows() if r.get("exec_id") == child.exec_id]  # read again: the queue log is a row source too
        if timed_out and not memory_end:
            if record.get("invalid_reason"):
                return record["invalid_reason"]
            rec["settled"] = (
                "did not finish"  # the run cap passed: a finished run with no figure; the first one settles the cell (#878)
            )
            return None
        if memory_end:
            if at_full:
                rec["throttle_reason"] = None  # heat cannot undo a confirmed memory end at the lane cap
                rec["settled"] = (
                    "out of memory"  # out of memory at the full cap: the cell's outcome, no figure, no repeat
                )
                return None
            # below the cap a calibration run is not repeated at the same limit: the block ends the cell and the cap decides
            prefix = sq.OVER_CAP_PREFIX if calibration else sq.MEMORY_END_PREFIX
            return f"{prefix}: the run was killed at {limit} MiB (exit {child.p.returncode})"
        if not mine:
            return "no row"
        if mine[-1].get("outcome") == "wrong":
            rec["throttle_reason"] = None  # heat does not make an answer wrong: the queue's backstop must not void it
        ok, why = verdict.run_valid(
            mine[-1], record if throttle_voids else None, foreign
        )  # a calibration run is never invalid for heat: without the record the verdict skips the throttle bound, as `valid_have` does on a restart (#755)
        if ok:
            rec["figure"] = verdict.run_figure(mine[-1])  # read by the spread rule of the queue (#689)
            if mine[-1].get("outcome") in sq.SETTLING_OUTCOMES:
                rec["settled"] = mine[-1][
                    "outcome"
                ]  # a step passed its limit: the first such run settles the cell (#878)
                if rec["settled"] == "wrong":
                    rec["twin"] = twin_of(job["cell"])
        return None if ok else why

    return start, finish


def run_queue_phase(
    cfg,
    queue,
    peaks_mb,
    argv_for,
    rows,
    log_path,
    poll_s=0.5,
    busy_required=True,
    have=None,
    log=print,
    have_figures=None,
    settled=None,
    clock=None,
    sleep=None,
    throttle_ms=covariates.throttle_ms,
    throttle_voids=True,
    weights=None,
    **hook_kw,
):
    """Run the queue. `queue_hooks` makes the runs; the rest is `shared_queue.run_queue`, whose result this returns."""
    kw = {k: v for k, v in (("clock", clock), ("sleep", sleep)) if v is not None}
    start, finish = queue_hooks(cfg, argv_for, rows, log_path, throttle_voids=throttle_voids, **hook_kw)
    return sq.run_queue(
        cfg,
        queue,
        peaks_mb,
        start,
        finish,
        poll_s=poll_s,
        log=log,
        have=have,
        have_figures=have_figures,
        settled=settled,
        throttle_read=throttle_ms,
        throttle_voids=throttle_voids,
        weights=weights,
        **kw,
    )
