"""The vector lane's parallel pass: the shared queue (experiments/shared_queue.py, humemai/mmdbbench#378) over cells that are child processes.

One run is one cell started as `argv_for(job)` under taskset on its worker's cpus (and in a cgroup scope with its memory limit when asked). The
driver logs one record per run to `queue.jsonl`: worker, cpus, start, end, the runs that overlapped it and for how long, the share of the run in which
all workers were busy, the foreign load outside the workers. A run whose workers were not all busy for 90 percent of it is invalid (verdict.run_valid).
"""
import json
import os
import signal
import subprocess
import sys

from . import containers, covariates, verdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))      # experiments/: shared_queue.py
import shared_queue as sq  # noqa: E402

STOP_WAIT_S = 120       # a stopped cell closes its engine (a container stop takes up to 5 s plus the removal); past this the group is killed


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
    def __init__(self, p, stat0, stop_wait_s):
        self.p, self.stat0, self.stop_wait_s = p, stat0, stop_wait_s

    def poll(self):
        return self.p.poll()

    def kill(self):
        stop_group(self.p, self.stop_wait_s)


def read_log(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def run_queue_phase(cfg, queue, peaks_mb, argv_for, rows, log_path, gate=covariates.temperature_gate, taskset=True, cgroup=False, poll_s=0.5,
                    read_stat=lambda: covariates._read("/proc/stat"), stop_wait_s=STOP_WAIT_S, have=None, log=print, clock=None, sleep=None):
    """Run the queue. `argv_for(job)` is the command of a run; `rows()` returns the rows written so far (each has the `job` the child got in
    VECLANE_JOB). Returns what `shared_queue.run_queue` returns."""
    passed, temp = gate()
    used = set()
    for w in cfg.workers:
        used |= set(cpu_list(w))
    kw = {k: v for k, v in (("clock", clock), ("sleep", sleep)) if v is not None}

    def start(job, cpus, need):
        env = dict(os.environ, VECLANE_JOB=job["job"], VECLANE_WORKER=str(cfg.workers.index(cpus)), VECLANE_CPUS=cpus, VECLANE_ROLE="data")
        argv = argv_for(job)
        if taskset:
            argv = ["taskset", "-c", cpus] + argv
        if cgroup:
            argv = sq.cgroup_prefix(need, "vl-" + job["job"]) + argv
        stat0 = covariates.parse_cpu_busy(read_stat() or "")
        return _Child(subprocess.Popen(argv, env=env, start_new_session=True), stat0, stop_wait_s)

    def finish(job, child, rec):
        stat1 = covariates.parse_cpu_busy(read_stat() or "")
        foreign = covariates.busy_cores(child.stat0, stat1, [c for c in stat1 if c not in used])
        record = {"job": job["job"], "cell": job["cell"], "rep": job["rep"], "block": job["block"], "worker": rec["worker"], "cpus": rec["cpus"],
                  "need_mb": rec["need_mb"], "extra": rec["extra"], "start": rec["t0"], "end": rec["t1"], "rc": child.p.returncode,
                  "overlaps": rec["overlaps"], "busy_fraction": round(rec["busy_fraction"], 4), "n_workers": cfg.n, "foreign_busy_cores": foreign,
                  "gate_passed": passed, "gate_temp_c": temp}
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
        containers.sweep_dead_owners()          # a container of a cell that ended without closing it goes here; one whose owner lives is never touched
        mine = [r for r in rows() if r.get("job") == job["job"]]
        if not mine:
            return "no row"
        ok, why = verdict.run_valid(mine[-1], record, foreign)
        return None if ok else why

    return sq.run_queue(cfg, queue, peaks_mb, start, finish, poll_s=poll_s, log=log, have=have, **kw)
