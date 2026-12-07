"""The drivers: one run is one child process (`cli.py run-one`) pinned to its cpus; the solo pass and the shared-queue parallel pass start them.

The driver never imports an engine. It starts children, reads the one row each prints, judges the run valid or not (PREREG section 10),
appends the row and tops up an invalid run at most twice. A run it cannot read is a row with `valid: false`, never a silent gap.
"""
import json
import os
import random
import shutil
import subprocess
import sys
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))      # experiments/: shared_queue.py
import shared_queue as sq  # noqa: E402
import table_core as core  # noqa: E402

CLI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cli.py")

# How often the queue loop looks for a finished run: the longest a worker stays empty between two runs (plus the time to fork the child).
QUEUE_POLL_S = 0.005


def _docker(*a):
    try:
        return subprocess.run(["docker", *a], capture_output=True, text=True, timeout=60).stdout.split()
    except (OSError, subprocess.SubprocessError):
        return []


def _docker_lines(*a):
    try:
        return subprocess.run(["docker", *a], capture_output=True, text=True, timeout=60).stdout.splitlines()
    except (OSError, subprocess.SubprocessError):
        return []


def foreign_containers():
    """Names of running containers that carry no label of this study."""
    ours = set(_docker("ps", "-q", "--filter", "label=mmdb.table_lanes=1"))
    return [c for c in _docker("ps", "-q") if c not in ours]


# Runs this driver has ended. A container a run's docker client created after its cleanup (#370) carries the run's label, so a sweep by these ids finds it;
# a container of any other run, another driver or another study is never listed here.
ENDED = set()


def _labelled(kind, key):
    """(id or name, value of label `key`) of every container (`ps -a`) or volume that carries the label."""
    fmt = '{{.ID}} {{.Label "' + key + '"}}' if kind == "ps" else '{{.Name}} {{.Label "' + key + '"}}'
    args = ["ps", "-a", "--filter", f"label={key}", "--format", fmt] if kind == "ps" else ["volume", "ls", "--filter", f"label={key}", "--format", fmt]
    return [ln.split() for ln in _docker_lines(*args)]


def sweep_ended():
    """Remove what a run left behind after its own cleanup: containers and volumes whose run label names a run this driver has ended."""
    for kind, rm in (("ps", ["rm", "-f"]), ("volume", ["volume", "rm", "-f"])):
        ids = [x[0] for x in _labelled(kind, "mmdb.table_lanes.run") if len(x) == 2 and x[1] in ENDED]
        if ids:
            _docker(*rm, *ids)


def cleanup_run(run_id):
    ENDED.add(run_id)
    ids = _docker("ps", "-aq", "--filter", f"label=mmdb.table_lanes.run={run_id}")
    if ids:
        _docker("rm", "-f", *ids)
    vols = _docker("volume", "ls", "-q", "--filter", f"label=mmdb.table_lanes.run={run_id}")
    if vols:
        _docker("volume", "rm", "-f", *vols)


def temp_gate(max_c=70.0, wait_s=900):
    """Wait until the package is at most max_c, at most wait_s. Returns (gate_ok, temperature). No sensor: ok, None."""
    import table_cells as cells
    t0 = time.time()
    while True:
        t = cells.package_temp_c()
        if t is None or t <= max_c:
            return True, t
        if time.time() - t0 > wait_s:
            return False, t
        time.sleep(5)


class Run:
    """A child process: pinned, with its own output file; `finish()` reads its row."""

    def __init__(self, cell, cpus, claim, ctx, role, mode, extra=None):
        self.cell, self.cpus, self.role, self.mode = cell, cpus, role, mode
        self.extra = extra or {}
        self.run_id = uuid.uuid4().hex[:12]
        os.makedirs(os.path.join(ctx["work"], "logs"), exist_ok=True)
        self.out = os.path.join(ctx["work"], "logs", self.run_id + ".out")
        self.err = os.path.join(ctx["work"], "logs", self.run_id + ".err")
        cmd = ["taskset", "-c", cpus]
        if ctx.get("nice") is not None:
            cmd = ["nice", "-n", str(ctx["nice"])] + cmd
        self.limit_mb = self.extra.get("need_mb") if self.extra.get("cgroup") else None
        if self.limit_mb:
            cmd = sq.cgroup_prefix(self.limit_mb, "mmdb-" + self.run_id) + cmd
        cmd += [sys.executable, CLI, "run-one", "--cell-json", json.dumps(cell), "--work", ctx["work"], "--data-root", ctx["data_root"],
                "--cpus", cpus, "--claim-cpus", claim, "--mem-gb", str(ctx["mem_gb"]), "--run-dir", os.path.join(ctx["work"], "run", self.run_id)]
        env = dict(os.environ, TABLELANES_RUN_ID=self.run_id)
        self.foreign0 = foreign_containers() if not ctx.get("allow_foreign") else []
        self.t0 = time.time()
        self.p = subprocess.Popen(cmd, stdout=open(self.out, "w"), stderr=open(self.err, "w"), env=env)
        self.t1 = None

    def poll(self):
        if self.t1 is None and self.p.poll() is not None:
            self.t1 = time.time()
        return self.t1 is not None

    def kill(self):
        """Stop the child (SIGTERM, then SIGKILL after 15 s) and remove what it started. The child closes its engine on SIGTERM; the cleanup is the second line."""
        if self.p.poll() is None:
            self.p.terminate()
            try:
                self.p.wait(15)
            except subprocess.TimeoutExpired:
                self.p.kill()
                self.p.wait()
        self.poll()
        cleanup_run(self.run_id)

    def finish(self, ctx):
        self.poll()
        row = None
        try:
            for ln in open(self.out):
                if ln.startswith("ROW "):
                    row = json.loads(ln[4:])
        except OSError:
            pass
        cleanup_run(self.run_id)
        if row is None:
            tail = ""
            try:
                tail = open(self.err).read()[-300:]
            except OSError:
                pass
            row = dict(self.cell, harness=core.HARNESS, outcome="error", metrics={}, valid=False, invalid_reason="no row", error=f"child exit {self.p.returncode}: {tail}")
        row.update({"mode": self.mode, "role": self.role, "cpus": self.cpus, "t0": self.t0, "t1": self.t1, "run_id": self.run_id,
                    "run": ctx.get("run_name"), "foreign_containers": len(self.foreign0) + (0 if ctx.get("allow_foreign") else len(foreign_containers()))})
        row.update(self.extra)
        return row


def judge(row, ctx):
    """The reason a run is invalid, or None (PREREG section 10)."""
    if row.get("invalid_reason") == "no row":
        return "no row"
    if row.get("outcome") == "error":
        return "errored"
    if row.get("settings_ok") is False:
        return "settings differ"
    f = row.get("foreign_cores_mean")
    if f is not None and f > core.FOREIGN_CORES and not ctx.get("allow_foreign"):
        return f"foreign CPU {f:.2f} cores"
    if row.get("foreign_containers"):
        return "foreign container"
    return None


def record(ctx, row, reason):
    row["valid"] = reason is None
    if reason:
        row["invalid_reason"] = reason
    core.append_row(os.path.join(ctx["work"], "rows.jsonl"), row)
    return row


# ---------------------------------------------------------------- solo

def solo_pass(ctx, cells, reps=core.N_RUNS, seed=core.SEED, log=print, check_reps=None):
    """cells: [(cell, has_form)]. Repetition-major; engine order shuffled per repetition. A `@strict` check cell runs `check_reps` times when it is given
    (the kits that register the check cell pass `core.CHECK_RUNS`). Returns the rows written."""
    rng = random.Random(seed)
    written = []
    backends = sorted({c["backend"] for c, _ in cells})
    for rep in range(1, reps + 1):
        order = list(backends)
        rng.shuffle(order)
        for b in order:
            for cell, ok in [x for x in cells if x[0]["backend"] == b]:
                if not ok or (check_reps is not None and core.is_check_cell(core.cell_id(cell)) and rep > check_reps):
                    continue
                for attempt in range(core.MAX_TOPUP + 1):
                    r = Run(cell, ctx["solo_cpus"], ctx["solo_cpus"], ctx, "data", "solo", {"rep": rep, "topup": attempt})
                    while not r.poll():
                        time.sleep(0.2)
                    row = r.finish(ctx)
                    reason = judge(row, ctx)
                    record(ctx, row, reason)
                    written.append(row)
                    log(f"solo rep {rep} {core.cell_id(row)} {row.get('outcome')} {'valid' if not reason else 'INVALID ' + reason}")
                    if not reason:
                        break
            sweep_ended()
    return written


def static_rows(ctx, cells_with_forms):
    """One row for each cell that has no form: its result is the recorded error, never a missing row."""
    for cell, f in cells_with_forms:
        row = dict(cell, harness=core.HARNESS, mode="static", role="static", valid=True, metrics={}, ts_utc=core.now_utc(), run=ctx.get("run_name"),
                   outcome=f.get("outcome", "not run"), error=f.get("error"), tried=f.get("tried"))
        core.append_row(os.path.join(ctx["work"], "rows.jsonl"), row)


# ---------------------------------------------------------------- parallel

def _cell_by_id(cells):
    return {core.cell_id(c): c for c in cells}


def run_unit(ctx, unit, cells_by_id, log=print):
    """One unit that runs alone: an anchor (one worker's cpus) or a drift check (the solo cpus). Returns the rows written. What an ended run left
    running is removed before and after."""
    sweep_ended()
    try:
        return _run_unit(ctx, unit, cells_by_id, log)
    finally:
        sweep_ended()


def _run_unit(ctx, unit, cells_by_id, log=print):
    claim = ctx["claim_cpus"]
    rows = []
    cell = cells_by_id[unit["cell"]]
    cpus = ctx["anchor_cpus"] if unit["kind"] == "anchor" else ctx["solo_cpus"]
    mode = unit["kind"]
    extra = {"when": unit.get("when")}
    for attempt in range(core.MAX_TOPUP + 1):
        ok, temp = temp_gate(ctx.get("gate_c", 70.0), ctx.get("gate_wait_s", 900))
        r = Run(cell, cpus, claim, ctx, "data", mode, dict(extra, topup=attempt, gate_ok=ok, gate_temp_c=temp))
        while not r.poll():
            time.sleep(0.2)
        row = r.finish(ctx)
        reason = judge(row, ctx)
        record(ctx, row, reason)
        rows.append(row)
        log(f"{mode} {core.cell_id(row)} {row.get('outcome')} {'valid' if not reason else 'INVALID ' + reason}")
        if not reason:
            break
    return rows


class _Proc:
    """The `poll`/`kill` of a Popen, over a `Run` (whose `poll` is a bool)."""

    def __init__(self, run):
        self.run = run

    def poll(self):
        return 0 if self.run.poll() else None

    def kill(self):
        self.run.kill()


def queue_config(ctx):
    """The workers config of the pass, or a refusal: it has no default (set after humem-ops#771)."""
    q = ctx.get("queue") or {}
    try:
        return sq.QueueConfig.from_args(q.get("workers"), q.get("budget_gb"), q.get("margin_mb"))
    except sq.QueueError as e:
        raise SystemExit(f"QUEUE_CONFIG: {e}")


def have_valid(ctx, cells):
    """Valid parallel data runs of this run name already in rows.jsonl, per cell: a restart of the pass does not repeat them."""
    out = {}
    for r in core.read_rows(os.path.join(ctx["work"], "rows.jsonl")):
        if r.get("mode") == "parallel" and r.get("role") == "data" and r.get("valid") and r.get("run") == ctx.get("run_name") and core.cell_id(r) in cells:
            out[core.cell_id(r)] = out.get(core.cell_id(r), 0) + 1
    return out


def queue_pass(ctx, cfg, queue, schedule, cells_by_id, log=print):
    """The shared queue (`shared_queue.run_queue`) over `Run`s. Every parallel row carries its worker, its overlaps (the runs that overlapped it and
    for how long), `busy_fraction` (the share of the run in which all workers were busy) and the memory need it was admitted with."""
    cgroup = bool(shutil.which("systemd-run")) and not ctx.get("no_cgroup")
    if not cgroup:
        log("no systemd-run (or --no-cgroup): the runs get no cgroup limit; rows say cgroup_limit_mb null")
    claim = ctx["claim_cpus"]
    classes = schedule["classes"]
    peaks = schedule["peaks_mb"]

    def start(job, cpus, need):
        sweep_ended()
        c = cells_by_id[job["cell"]]
        return _Proc(Run(c, cpus, claim, ctx, "data", "parallel",
                         {"queue_job": job["job"], "queue_rep": job["rep"], "queue_block": job["block"], "need_mb": need, "cgroup": cgroup,
                          "peak_mb": peaks[job["cell"]], "cell_class": classes.get(job["cell"])}))

    def finish(job, proc, rec):
        row = proc.run.finish(ctx)
        # the rule is judged over the timed section of the run (exec_t0 to exec_t1) when the row has one, else over the whole process
        ov, busy = (rec["overlaps"], rec["busy_fraction"])
        if row.get("exec_t0") is not None and row.get("exec_t1") is not None:
            ov, busy = rec["window"](row["exec_t0"], row["exec_t1"])
        row.update({"worker": rec["worker"], "extra_run": rec["extra"], "overlaps": ov, "busy_fraction": round(busy, 4),
                    "n_workers": cfg.n, "cgroup_limit_mb": proc.run.limit_mb})
        reason = judge(row, ctx) or sq.busy_reason(busy, cfg.n)
        record(ctx, row, reason)
        return reason

    return sq.run_queue(cfg, queue, peaks, start, finish, clock=time.time, sleep=time.sleep, poll_s=QUEUE_POLL_S, log=log, have=have_valid(ctx, set(queue["needed"])))


def parallel_pass(ctx, schedule, cells, log=print):
    """The whole parallel pass: the start drift checks and anchors, the shared queue, the end anchors and drift checks. The workers config has no
    default; without it the pass does not start. The queue is a function of the schedule's seed and the config and is written to queue.json (with
    the config) before the first run. A restart skips the anchors and drift checks that already have a valid row and the valid runs already on disk."""
    cfg = queue_config(ctx)
    cbid = {core.cell_id(c): c for c in cells}
    queued, solo_only = sq.split_by_peak([c for c in schedule["needed"] if c in cbid], schedule["peaks_mb"], cfg)
    solo_only = dict(schedule.get("solo_only", {}), **solo_only)
    wall = {c: v["wall"] for c, v in schedule["cells"].items()}
    queue = sq.build_queue(queued, cfg.n, needed={c: schedule["needed"][c] for c in queued}, seed=schedule["seed"], durations=wall,
                           classes=schedule["classes"])
    probs = sq.check_queue(queue)
    path = os.path.join(ctx["work"], "queue.json")
    with open(path, "w") as fh:
        json.dump(dict(queue, config=cfg.as_dict(), solo_only=solo_only, problems=probs), fh, indent=1)
    log(f"queue: {len(queue['jobs'])} runs of {len(queued)} cells on {cfg.n} workers {cfg.workers}, score {queue['score']} (variant {queue['variant']}), "
        f"{len(solo_only)} cells stay solo, queue sha256 {core.sha256_file(path)[:16]}")
    if probs:
        raise SystemExit("QUEUE_PROBLEMS: " + "; ".join(probs[:5]))
    ctx = dict(ctx, claim_cpus=",".join(cfg.workers), anchor_cpus=cfg.workers[0])
    have_u = {}
    for r in core.read_rows(os.path.join(ctx["work"], "rows.jsonl")):
        if r.get("valid") and r.get("mode") in ("anchor", "drift") and r.get("run") == ctx.get("run_name"):
            k = (r["mode"], r.get("when"), core.cell_id(r))
            have_u[k] = have_u.get(k, 0) + 1
    pre = [u for u in schedule["units"] if u["when"] == "start"]
    post = [u for u in schedule["units"] if u["when"] == "end"]
    out = []

    def units(us):
        for u in us:
            k = (u["kind"], u["when"], u["cell"])
            if u["cell"] not in cbid:
                continue
            if have_u.get(k, 0) > 0:
                have_u[k] -= 1
                continue
            out.extend(run_unit(ctx, u, cbid, log))
    units(pre)
    res = queue_pass(ctx, cfg, queue, schedule, cbid, log)
    log(f"queue done: {sum(res['valid'].values())} valid runs, cells short {res['short']}, never started {len(res['dropped'])}")
    units(post)
    return out
