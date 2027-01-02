"""The drivers: one run is one child process (`cli.py run-one`) placed on its cpus; the solo pass and the shared-queue parallel pass start them.

The driver never imports an engine. It starts children, reads the one row each prints, judges the run valid or not (PREREG section 10),
appends the row and tops up an invalid run at most twice. A run it cannot read is a row with `valid: false`, never a silent gap.
"""

import json
import math
import os
import random
import shutil
import signal
import subprocess
import sys
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # experiments/: shared_queue.py
import hostjob
import memory_peak  # noqa: E402
import one_container  # noqa: E402
import row_provenance  # noqa: E402
import vendor_memory  # noqa: E402
import shared_queue as sq  # noqa: E402
import table_core as core  # noqa: E402
import worker_sets  # noqa: E402

CLI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "table_cli.py")

# How often the queue loop looks for a finished run: the longest a worker stays empty between two runs (plus the time to fork the child).
QUEUE_POLL_S = 0.005
SPLIT_EVERY_S = 0.5  # a calibration run reads what its memory is (anonymous or file cache) at most this often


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
    """Read IDs and labels together so a concurrent start cannot look foreign."""
    unit = hostjob.job_unit()
    # Volume copies and other short-lived helpers also belong to the Worker's exact job.
    key, expected = ("humemops.job", unit) if unit else ("mmdb.table_lanes", "1")
    rows = _docker_lines("ps", "--format", '{{.ID}}|{{.Label "' + key + '"}}')
    return [row.partition("|")[0] for row in rows if row.partition("|")[2] != expected]


# Runs this driver has ended. A container a run's docker client created after its cleanup (#370) carries the run's label, so a sweep by these ids finds it;
# a container of any other run, another driver or another study is never listed here.
ENDED = set()


def _labelled(kind, key):
    """(id or name, value of label `key`) of every container (`ps -a`) or volume that carries the label."""
    fmt = '{{.ID}} {{.Label "' + key + '"}}' if kind == "ps" else '{{.Name}} {{.Label "' + key + '"}}'
    args = (
        ["ps", "-a", "--filter", f"label={key}", "--format", fmt]
        if kind == "ps"
        else ["volume", "ls", "--filter", f"label={key}", "--format", fmt]
    )
    return [ln.split() for ln in _docker_lines(*args)]


def sweep_ended():
    """Remove what a run left behind after its own cleanup: containers and volumes whose run label names a run this driver has ended."""
    for kind, rm in (("ps", ["rm", "-f", "-v"]), ("volume", ["volume", "rm", "-f"])):
        ids = [x[0] for x in _labelled(kind, "mmdb.table_lanes.run") if len(x) == 2 and x[1] in ENDED]
        if ids:
            _docker(*rm, *ids)


def server_oom_killed(run_id):
    """True when the kernel's out-of-memory kill hit a container of this run: asked before `cleanup_run` removes it. A run that was stopped (by this driver, or by
    its own cap, which exits at once) wrote a row without the server's statistics (#952)."""
    ids = _docker("ps", "-aq", "--filter", f"label=mmdb.table_lanes.run={run_id}")
    return any(_docker("inspect", "-f", "{{.State.OOMKilled}}", i) == ["true"] for i in ids)


def cleanup_run(run_id):
    ENDED.add(run_id)
    ids = _docker("ps", "-aq", "--filter", f"label=mmdb.table_lanes.run={run_id}")
    if ids:
        _docker("rm", "-f", "-v", *ids)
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


CHILD_PYTHON_ENV = "MMDB_CHILD_PYTHON"


def child_python(cell, environ=None):
    """The interpreter of the child of one run. The driver's own, unless `MMDB_CHILD_PYTHON` (a JSON object {backend: path of a python}) names one for the cell's backend: the two embedded
    ArcadeDB wheels (`arcadedb` native and `arcadedb-jvm`) install the same module and cannot share an environment, so one mixed pass keeps one environment per build and each cell starts in its own (#794)."""
    raw = (environ if environ is not None else os.environ).get(CHILD_PYTHON_ENV)
    if not raw:
        return sys.executable
    py = json.loads(raw).get(cell.get("backend"))
    if py and not os.path.exists(py):
        raise RuntimeError(f"{CHILD_PYTHON_ENV}: {py} (backend {cell.get('backend')}) does not exist")
    return py or sys.executable


class Run:
    """A child process: pinned, with its own output file; `finish()` reads its row."""

    slot = None  # the cap file of the run (set by __init__)
    capped = None  # the cap (seconds) of the execution that this driver ended, if it did
    check = check_result = None  # the process that checks the database after the cell (TPC-C), and its answer
    stopped = False  # `kill` was asked: no check starts
    image = cidfile = None  # set for a run that is one container (`one_container`)
    run_dir = None
    capped_scope = (
        None  # "cell" when the limit of the whole cell ended it (mmdbbench#857), None for the cap of one execution
    )

    def __init__(self, cell, cpus, claim, ctx, role, mode, extra=None, share=None):
        self.cell, self.cpus, self.role, self.mode = cell, cpus, role, mode
        self.extra = extra or {}
        self.run_id = uuid.uuid4().hex[:12]
        self.cli, self.ctx = CLI, ctx  # a mixed pass sets `CLI` per lane: the check of this run goes to the same one
        refuse_clients_beside_server(ctx, [cell])
        self.run_dir = os.path.join(ctx["work"], "run", self.run_id)
        os.makedirs(os.path.join(ctx["work"], "logs"), exist_ok=True)
        self.out = os.path.join(ctx["work"], "logs", self.run_id + ".out")
        self.err = os.path.join(ctx["work"], "logs", self.run_id + ".err")
        self.image = one_container.image_for(CLI, cell.get("backend"))
        # a container is placed by its own cpuset, and not every database's image has `taskset` (#1112)
        cmd = [] if self.image else ["taskset", "-c", cpus]
        if ctx.get("nice") is not None:
            cmd = ["nice", "-n", str(ctx["nice"])] + cmd
        need = self.extra.get("need_mb")
        ceiling = self.extra.get("full_limit_mb", ctx["mem_gb"] * 1024)
        limit = sq.cell_limit_mb(need, ceiling) if need else None
        self.limit_mb = limit if self.extra.get("cgroup") else None
        # A test whose database has moved into one container always has its limit: the same one as an embedded test's scope, else the cap (#1112).
        self.cidfile = None
        if self.image:
            self.limit_mb = limit = int(limit or ceiling)
            self.cidfile = os.path.join(ctx["work"], "logs", self.run_id + ".cid")
        if self.limit_mb and not self.image:
            cmd = sq.cgroup_prefix(self.limit_mb, "mmdb-" + self.run_id, share or hostjob.cpus_in(cpus)) + cmd
        cmd += [
            child_python(cell),
            CLI,
            "run-one",
            "--cell-json",
            json.dumps(cell),
            "--work",
            ctx["work"],
            "--data-root",
            ctx["data_root"],
            "--cpus",
            cpus,
            "--claim-cpus",
            claim,
            "--mem-gb",
            str(ctx["mem_gb"]),
            "--run-dir",
            self.run_dir,
        ]
        env = dict(
            os.environ, TABLELANES_RUN_ID=self.run_id, MMDB_HELPER_CPUS=cpus
        )  # the helper containers of the run get these cpus (`hostjob.JOB_LABEL`, #878)
        env.pop(hostjob.CELL_CORES_ENV, None)
        env.pop(hostjob.NO_QUOTA_ENV, None)
        env.pop(hostjob.DRIVER_SCOPE_ENV, None)
        if self.limit_mb and not self.image:
            env[hostjob.DRIVER_SCOPE_ENV] = f"mmdb-{self.run_id}.scope"
        if share:  # a queued run is placed on the shared cpus and may use this many of them (the solo pass uses all it is placed on)
            env[hostjob.CELL_CORES_ENV] = str(share)
            if not self.limit_mb:
                env[hostjob.NO_QUOTA_ENV] = "1"
        # the cap seen from here (#725): the child writes the deadline of its running execution into this file; a child past it is ended by poll()
        self.slot_path = os.path.join(ctx["work"], "logs", self.run_id + ".cap")
        self.slot = core.CapSlot(self.slot_path, create=True)
        env[core.CAP_SLOT_ENV] = self.slot_path
        if limit:
            env["TABLELANES_MEM_LIMIT_MB"] = str(limit)
        self.foreign0 = foreign_containers() if not ctx.get("allow_foreign") else []
        self.t0 = time.time()
        self.env, self.share = env, share
        if self.image:
            cmd = self._contained(cmd, self.cidfile, self.limit_mb, env)
        self.p = subprocess.Popen(cmd, stdout=open(self.out, "w"), stderr=open(self.err, "w"), env=env)
        self.t1 = None
        split = {"split_every_s": SPLIT_EVERY_S} if mode == "calibration" else {}
        if self.image:
            self.watch = memory_peak.Watch(
                self.cidfile, read=one_container.peak_mib, read_split=one_container.split_mib, **split
            )
        else:
            self.watch = (
                memory_peak.Watch(self.p.pid, **split) if self.limit_mb else None
            )  # only a run in its own scope has a cgroup of its own to read (the pid of systemd-run is the scope's)

    def _contained(self, cmd, cidfile, limit_mb, env):
        """`cmd`, run as the one container of this test (`one_container`)."""
        import table_engines as engines

        cores = self.share or hostjob.cpus_in(self.cpus)

        return one_container.command(
            cmd,
            image=self.image,
            cidfile=cidfile,
            cpus=self.cpus,
            cores=cores,
            memory_mib=limit_mb,
            python=child_python(self.cell),
            env=env,
            rw=[self.ctx["work"]],
            ro=[self.ctx["data_root"]],
            labels=(engines.LABEL, f"mmdb.table_lanes.run={self.run_id}"),
            shm_bytes=one_container.shm_bytes(self.cli, self.cell.get("backend"), self.ctx["mem_gb"], cores),
        )

    def poll(self):
        """True when the run is over: the child has ended (`t1`) and, where it left a check of its database, that process has ended too."""
        if self.t1 is None:
            if self.p.poll() is None:
                if self.watch:
                    self.watch.poll()
                self.end_if_over_cap()
                if self.t1 is None:
                    return False
            else:
                self.t1 = time.time()
            if self.capped is None and not self.stopped:
                self.start_check()
        return self.check is None or self.check_ended()

    def _printed(self, path, tag):
        """The last line of `path` that starts with `tag`, parsed, or None."""
        found = None
        try:
            with open(path) as fh:
                for ln in fh:
                    if ln.startswith(tag + " "):
                        found = json.loads(ln[len(tag) + 1 :])
        except OSError:
            pass
        return found

    def start_check(self):
        """A cell that left `pending_check` in its row (TPC-C): check its database in a new process, after the child and its scope are gone. The process has its
        own scope and its own time limit, and nothing it uses is in the cell's figures."""
        row = self._printed(self.out, "ROW")
        if not row or row.get("outcome") != "not checked" or not row.get("pending_check"):
            return
        cmd = [] if self.image else ["taskset", "-c", self.cpus]
        if self.ctx.get("nice") is not None:
            cmd = ["nice", "-n", str(self.ctx["nice"])] + cmd
        if self.image:
            limit_mb = max(self.limit_mb, int(self.ctx["mem_gb"] * 1024))
        elif self.limit_mb:
            limit_mb = max(self.limit_mb, int(self.ctx["mem_gb"] * 1024))
            cmd = (
                sq.cgroup_prefix(limit_mb, "mmdb-check-" + self.run_id, self.share or hostjob.cpus_in(self.cpus)) + cmd
            )
        cmd += [child_python(self.cell), self.cli, "check-one", "--cell-json", json.dumps(self.cell)]
        cmd += ["--work", self.ctx["work"], "--data-root", self.ctx["data_root"], "--cpus", self.cpus]
        cmd += ["--mem-gb", str(self.ctx["mem_gb"]), "--pending", json.dumps(row["pending_check"])]
        env = {
            k: v
            for k, v in self.env.items()
            if k not in (core.CAP_SLOT_ENV, "TABLELANES_MEM_LIMIT_MB", hostjob.DRIVER_SCOPE_ENV)
        }
        if self.image:
            env["TABLELANES_MEM_LIMIT_MB"] = str(limit_mb)
            cmd = self._contained(cmd, self.cidfile + ".check", limit_mb, env)
        self.check_limit_s = core.check_limit_s(self.cell.get("scale"))
        self.check_t0 = time.time()
        self.check = subprocess.Popen(
            cmd, stdout=open(self.out + ".check", "w"), stderr=open(self.err + ".check", "w"), env=env
        )

    def check_ended(self):
        if self.check_result is not None:
            return True
        if self.check.poll() is None:
            if time.time() - self.check_t0 <= self.check_limit_s:
                return False
            self._stop_check()
            self.check_result = {
                "error": f"the check after the cell was stopped at its own limit of {self.check_limit_s:g} s"
            }
        else:
            self.check_result = self._printed(self.out + ".check", "CHECK")
            if self.check_result is None:
                with open(self.err + ".check") as fh:
                    tail = fh.read()[-300:]
                self.check_result = {
                    "error": f"the check after the cell failed with exit code {self.check.returncode}: {tail}"
                }
        self.check_result["check_s"] = time.time() - self.check_t0
        return True

    def _stop_check(self):
        if self.image:
            one_container.end(self.cidfile + ".check")
        _kill_descendants(self.check.pid)
        self.check.kill()
        self.check.wait()

    def _apply_check(self, row):
        pending = row.pop("pending_check", None)
        if not pending or row.get("outcome") != "not checked":
            return
        res = dict(self.check_result or {"error": "the check after the cell did not run"})
        if "error" in res:  # no verified answer, so no figure
            row.update(outcome="error", metrics={}, **res)
        else:
            row.pop("error", None)
            row.update(res, outcome="answered" if res["answer_ok"] else "wrong")
            if res["answer_ok"] and row.get("cpu_meter_error"):
                row.update(outcome="error", valid=False, invalid_reason=row["cpu_meter_error"])

    def end_if_over_cap(self):
        """End the child when one execution is past its cap plus `core.CAP_GRACE_S` and the child has not ended it: the cap in the child is a timer thread that an
        engine holding the GIL keeps from running (#725). The child and its client processes are killed (SIGKILL: a Python signal handler cannot run either)."""
        hit = self.slot.overdue_entry(core.CAP_GRACE_S) if self.slot is not None else None
        if hit is None:
            return
        self.capped = hit[1]
        self.capped_scope = "cell" if hit[0] == core.CELL_SLOT else None
        if self.cidfile:
            one_container.end(self.cidfile)
        _kill_descendants(self.p.pid)
        self.p.kill()
        self.p.wait()
        self.t1 = time.time()

    def capped_row(self):
        """The over-cap row of a run the driver ended: the child's row as it stood before the timed part, with the fields of the child's own over-cap row."""
        try:
            row = json.load(open(self.slot_path + ".partial"))
        except (OSError, ValueError):
            row = dict(
                self.cell, harness=core.HARNESS, durability_class=self.cell.get("durability_class"), budget_shared=False
            )
        if row.get("invalid_reason") == sq.DRIVER_BUDGET:
            return row  # a known allocation failure takes precedence over a later timeout
        cap = int(self.capped) if float(self.capped).is_integer() else self.capped
        row.update(
            {
                "outcome": "over cap",
                "cap_s": cap,
                "error": f"one execution passed the cap of {cap} s; the run was stopped by the driver",
                "valid": True,
                "metrics": {},
                "cap_enforced_by": "driver",
            }
        )
        if self.capped_scope == "cell":
            row.update(
                core.over_limit_fields(cap),
                error=f"the cell passed its limit of {cap} s; the run was stopped by the driver",
            )
        if (
            self.capped_scope != "cell"
        ):  # the fields a step published for its own cap (an ingest's lower bound) do not describe a cell the whole-cell limit ended
            try:
                row.update(json.load(open(self.slot_path + ".extra")))
            except (OSError, ValueError):
                pass
        return row

    def kill(self):
        """Stop the child (SIGTERM, then SIGKILL after 15 s) and remove what it started. The child closes its engine on SIGTERM; the cleanup is the second line."""
        self.stopped = True
        if self.check is not None and self.check.poll() is None:
            self._stop_check()
        if self.p.poll() is None:
            self.p.terminate()
            try:
                self.p.wait(15)
            except subprocess.TimeoutExpired:
                if self.cidfile:
                    one_container.end(self.cidfile)
                self.p.kill()
                self.p.wait()
        self.poll()
        # A stopped queue never calls finish. Keep logs and partial diagnostics.
        self._cleanup_scratch()

    def _cleanup_scratch(self):
        """Release only this run's disposable files after both children have stopped."""
        cleanup_run(self.run_id)
        if self.run_dir:
            shutil.rmtree(self.run_dir, ignore_errors=True)
        if self.slot is not None:
            self.slot.close()
            self.slot = None
        self._remove_slot_files(("",))
        for cidfile in (self.cidfile, self.cidfile and self.cidfile + ".check"):
            if cidfile and os.path.exists(cidfile):
                os.remove(cidfile)

    def _remove_slot_files(self, suffixes):
        path = getattr(self, "slot_path", None)
        if not path:
            return
        for suffix in suffixes:
            try:
                os.remove(path + suffix)
            except OSError:
                pass

    def finish(self, ctx):
        self.poll()
        row = self._printed(self.out, "ROW")
        # the second form is left by a lane that removes its server itself, inside the run (`lifecycle_served.ServedContainer.remove`)
        oom = server_oom_killed(self.run_id) or os.path.exists(getattr(self, "slot_path", "") + ".oom")
        self._cleanup_scratch()
        if row is not None:
            self._apply_check(row)
        if row is None and self.capped is not None:
            row = self.capped_row()
        self._remove_slot_files((".partial", ".extra", ".oom"))
        if row is None:
            tail = ""
            try:
                tail = open(self.err).read()[-300:]
            except OSError:
                pass
            row = dict(
                self.cell,
                harness=core.HARNESS,
                outcome="error",
                metrics={},
                valid=False,
                invalid_reason="no row",
                error=f"child exit {self.p.returncode}: {tail}",
                budget_shared=False,  # no child, so no check
            )
        row_provenance.stamp(row)  # a row the child could not write (no row) carries the commit too (#878)
        row.update(
            {
                "mode": self.mode,
                "role": self.role,
                "cpus": self.cpus,
                "t0": self.t0,
                "t1": self.t1,
                "run_id": self.run_id,
                "run": ctx.get("run_name"),
                "foreign_containers": len(self.foreign0)
                + (0 if ctx.get("allow_foreign") else len(foreign_containers())),
            }
        )
        row.update(self.extra)
        if oom:
            row["server_oom_killed"] = True
        row["cgroup_peak_mib"] = self.watch.peak_mib if self.watch else None
        if self.watch and self.mode == "calibration":
            row.update(memory_peak.split_fields("cgroup", self.watch.split_mib))
        return row


def _parent_of(pid):
    """The parent pid of `pid` from /proc, or None when it is gone."""
    try:
        with open(f"/proc/{pid}/stat") as f:
            return int(f.read().rsplit(")", 1)[1].split()[1])
    except (OSError, ValueError, IndexError):
        return None


def _below(root, pid):
    """True when the parent chain of `pid` reaches `root`."""
    seen = set()
    while pid is not None and pid > 1 and pid not in seen:
        if pid == root:
            return True
        seen.add(pid)
        pid = _parent_of(pid)
    return False


_pidfd_open = one_container.pidfd_open
_pidfd_send_signal = one_container.pidfd_send_signal


def _kill_descendants(root, sig=signal.SIGKILL):
    """Signal every process below `root` through a pidfd. The list comes from /proc and the numbers can be reused before a signal is sent. A pidfd is opened for
    every listed process and the process behind it is checked to be below `root` (its parent chain reaches `root`) before any signal goes out, because killing a
    parent reparents its children and would fail the check of the next one; the signals then go through the pidfds, so a process that exited and whose pid was
    reused is skipped or fails with ProcessLookupError, and an unrelated process of the account is never hit (#736)."""
    fds = []
    try:
        for pid in _descendants(root):
            try:
                fd = _pidfd_open(pid)
            except OSError:
                continue
            if _below(root, pid):
                fds.append(fd)
            else:
                os.close(fd)
        for fd in fds:
            try:
                _pidfd_send_signal(fd, sig)
            except OSError:
                pass
    finally:
        for fd in fds:
            os.close(fd)


def _descendants(pid):
    """The pids below `pid` (children, their children, ...), from /proc."""
    parent_of = {}
    for name in os.listdir("/proc"):
        if name.isdigit():
            try:
                with open(f"/proc/{name}/stat") as f:
                    parent_of[int(name)] = int(f.read().rsplit(")", 1)[1].split()[1])
            except (OSError, ValueError, IndexError):
                pass
    out, todo = [], [pid]
    while todo:
        cur = todo.pop()
        kids = [c for c, pp in parent_of.items() if pp == cur]
        out.extend(kids)
        todo.extend(kids)
    return out


def judge(row, ctx):
    """The reason a run is invalid, or None (PREREG section 10).

    The child's own verdict comes first (#878): a row that says `valid: false` with a reason (the cache drop failed, say) is invalid for that reason, never
    stored as valid. A run with a wrong answer (or a failed consistency check) is a finished run with no figure, like one over its limit: the database's own
    fault, never noise, so no host reason voids it. In the timed pass it settles its cell as `wrong` (`sq.SETTLING_OUTCOMES`). In a calibration it is a finished
    calibration: the memory it used is the peak, and the timed run decides the outcome.
    Foreign load never voids a calibration run either: it is kept in the row's `foreign_load` (#794)."""
    if row.get("invalid_reason") == "no row":
        return "no row"
    if row.get("valid") is False:
        return str(row.get("invalid_reason") or "invalid")
    if row.get("outcome") == "error":
        return "errored"
    if row.get("settings_ok") is False:
        return "settings differ"
    if row.get("outcome") == "wrong":
        return None
    f = row.get("foreign_cores_mean")
    load = None
    if f is not None and f > core.FOREIGN_CORES and not ctx.get("allow_foreign"):
        load = f"foreign CPU {f:.2f} cores"
    elif row.get("foreign_containers"):
        load = "foreign container"
    if load:
        if row.get("mode") != "calibration":
            return load
        row["foreign_load"] = load  # a calibration run measures a memory peak: recorded, never a reason (#794)
    m = row.get("metrics") or {}
    if "ops_per_s" in m and m["ops_per_s"] is None:
        return "no ops_per_s"  # a non-positive wall: the run has no throughput, so the run-count rule must read the next valid run (#737)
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
    refuse_clients_beside_server(ctx, [c for c, ok in cells if ok])  # all of them, before the first run starts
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
                    r = Run(
                        cell, ctx["solo_cpus"], ctx["solo_cpus"], ctx, "data", "solo", {"rep": rep, "topup": attempt}
                    )
                    while not r.poll():
                        time.sleep(0.2)
                    row = r.finish(ctx)
                    reason = judge(row, ctx)
                    record(ctx, row, reason)
                    written.append(row)
                    log(
                        f"solo rep {rep} {core.cell_id(row)} {row.get('outcome')} {'valid' if not reason else 'INVALID ' + reason}"
                    )
                    if not reason:
                        break
            sweep_ended()
    return written


def write_static_rows(ctx, pairs=None, **extra):
    """The static row of every cell the pass does not run (`ctx["static"]`, the lane's cells with no form: `cannot express`, `not run`, a stub; or `pairs`, each row
    with `extra`), once per run name and `extra`. The kit has no solo step, so the pass writes them itself, and every scheduled cell is in the result with its
    outcome (#878). Returns the number written."""
    pairs = ctx.get("static") or [] if pairs is None else pairs
    path = os.path.join(ctx["work"], "rows.jsonl")
    have = {
        core.row_key(r)
        for r in core.read_rows(path)
        if r.get("mode") == "static"
        and r.get("run") == ctx.get("run_name")
        and all(r.get(k) == v for k, v in extra.items())
    }
    todo = [(c, f) for c, f in pairs if core.row_key({**c, "aa_copy": f.get("aa_copy")}) not in have]
    make = ctx.get("static_row")
    if make:
        for c, f in todo:
            core.append_row(path, dict(make(c, f), mode="static", role="static", run=ctx.get("run_name"), **extra))
    else:
        static_rows(ctx, todo, **extra)
    return len(todo)


def static_rows(ctx, cells_with_forms, **extra):
    """One row for each cell that has no form: its result is the recorded error, never a missing row."""
    for cell, f in cells_with_forms:
        row = dict(
            cell,
            harness=core.HARNESS,
            mode="static",
            role="static",
            valid=True,
            metrics={},
            ts_utc=core.now_utc(),
            run=ctx.get("run_name"),
            outcome=f.get("outcome", "not run"),
            error=f.get("error"),
            tried=f.get("tried"),
            **{k: f[k] for k in ("not_run_after", "aa_copy") if k in f},
            **extra,
        )
        row_provenance.stamp(row)
        core.append_row(os.path.join(ctx["work"], "rows.jsonl"), row)


# ---------------------------------------------------------------- parallel


def _cell_by_id(cells):
    return {core.cell_id(c): c for c in cells}


class _Proc:
    """The `poll`/`kill` of a Popen, over a `Run` (whose `poll` is a bool)."""

    def __init__(self, run):
        self.run = run

    def poll(self):
        return 0 if self.run.poll() else None

    def kill(self):
        self.run.kill()


def queue_config(ctx):
    """The workers config of the pass (worker_sets.py), or a refusal: the budget and the margin have no default."""
    q = ctx.get("queue") or {}
    try:
        return worker_sets.queue_config(q.get("budget_gb"), q.get("margin_mb"))
    except sq.QueueError as e:
        raise SystemExit(f"QUEUE_CONFIG: {e}")


def have_valid(ctx, cells, mixed_pass=None):
    """Valid parallel data runs of this run name already in rows.jsonl, per cell: a restart of the pass does not repeat them. Only the rows of this pass
    count: a mixed pass (`mixed_pass` = its id, humemai/mmdbbench#588) counts the rows with its id, a per-lane pass the rows with none."""
    return {c: len(v) for c, v in have_rows(ctx, cells, mixed_pass).items()}


def have_settled(ctx, cells, mixed_pass=None):
    """{cell: outcome} of the cells a finished run of this pass already settled (`sq.SETTLING_OUTCOMES`): a restart starts none of their jobs (#878)."""
    out = {}
    for c, rs in have_rows(
        ctx, cells, mixed_pass, fillers=True
    ).items():  # a filler that settled its cell settles it after a restart too
        hit = [r["outcome"] for r in rs if r.get("outcome") in sq.SETTLING_OUTCOMES]
        if hit:
            out[c] = hit[0]
    for c, outcome in list(out.items()):
        if outcome == "wrong":  # the A/A copy and its cell are one cell to a wrong answer
            out.setdefault(
                c.removesuffix(core.AA_SUFFIX) if c.endswith(core.AA_SUFFIX) else c + core.AA_SUFFIX, outcome
            )
    return out


def have_figures(ctx, cells, mixed_pass=None):
    """{cell: [figure of each valid run in finish order]}: what the spread rule reads on a restart (`core.run_figure`). The order is the verdict's
    (`table_analyze.verdicts` sorts by `t1`, falling back to `t0`), so the restart and the verdict pick the same first runs when runs of a cell finish out of start order."""
    return {c: [core.run_figure(r) for r in v] for c, v in have_rows(ctx, cells, mixed_pass).items()}


def have_rows(ctx, cells, mixed_pass=None, fillers=False):
    out = {}
    for r in sorted(
        core.read_rows(os.path.join(ctx["work"], "rows.jsonl")), key=lambda r: r.get("t1") or r.get("t0", 0.0)
    ):
        if (
            r.get("mode") == "parallel"
            and r.get("role") == "data"
            and r.get("valid")
            and (fillers or not r.get("extra_run"))
            and r.get("run") == ctx.get("run_name")
            and r.get("mixed_pass") == mixed_pass
            and core.row_key(r) in cells
        ):
            out.setdefault(core.row_key(r), []).append(r)
    return out


def have_bad(ctx, cells, mixed_pass=None):
    """{cell: [reasons]} of the runs of this pass already on disk that were invalid for the cell's own reason (not the host's: foreign load, the throttle), so a restart counts them toward the
    three that break a cell instead of giving it three more (#878)."""
    out = {}
    for r in resume_rows(ctx, mixed_pass):
        if (
            r.get("mixed_pass") != mixed_pass
        ):  # exactly this pass: a per-lane restart never counts the rows of a mixed pass, nor the reverse
            continue
        reason = str(r.get("invalid_reason") or "")
        if (
            not r.get("valid")
            and reason
            and core.row_key(r) in cells
            and not reason.startswith((*sq.HOST_REASONS, sq.MEMORY_END_PREFIX))
        ):
            out.setdefault(core.row_key(r), []).append(reason)
    return out


def resume_rows(ctx, mixed_pass=None):
    """The data rows of this run name already on disk (what a resume would add to): their provenance must be the one running now (`row_provenance.refuse_mix`)."""
    return [
        r
        for r in core.read_rows(os.path.join(ctx["work"], "rows.jsonl"))
        if r.get("mode") == "parallel"
        and r.get("role", "data") == "data"
        and r.get("run") == ctx.get("run_name")
        and (mixed_pass is None or r.get("mixed_pass") == mixed_pass)
    ]


def client_scoped(ctx):
    """True when client runs get a memory-limited scope of their own (`systemd-run` present and no `--no-cgroup`)."""
    return bool(shutil.which("systemd-run")) and not ctx.get("no_cgroup")


def memory_floor_mb(ctx, cell):
    """The smallest memory limit in MiB a cell's engine can start with (0: none stated). The place for an engine that cannot start in a small container (#883): the lane's `mkctx` may
    set `ctx["memory_floor"]` to a function `backend -> MiB` (read from the engine class); every limit the driver computes (the first calibration limit, the limit of a run) is raised to it, for that engine only."""
    f = ctx.get("memory_floor")
    backend = cell["backend"] if isinstance(cell, dict) else str(cell).split("/")[0]
    return float(f(backend) or 0) if f else 0.0


def served_of(registry):
    """The names of the served engines of a lane's engine registry ({backend: class}): the ones whose client scope and server container can each reach the memory cap (`queue_weights`)."""
    return sorted(b for b, c in registry.items() if getattr(c, "klass", None) == "served")


def refuse_clients_beside_server(ctx, cells):
    """A QueueError for a test with a client count whose database server still has a container of its own: the server and the clients would each get the
    test's cores, twice the budget of every other test (#1065). Such a database is planned and timed once it has moved into one container (#1112)."""
    # set by a lane's `smoke` command alone, never by a run name: it checks that the tests work, its rows are never a result
    if ctx.get("smoke_check"):
        return
    served = set(ctx.get("served_backends") or ())
    bad = sorted(
        core.cell_id(c)
        for c in cells
        if c["backend"] in served
        and not one_container.image_for(CLI, c["backend"])
        and core.is_client_cell(core.cell_id(c))
    )
    if bad:
        raise sq.QueueError(
            f"{len(bad)} tests with a client count (first: {bad[0]}) have a database server in a container of its own, so the server and the clients "
            "would not share one CPU budget: move the database into one container first (humemai/mmdbbench#1112)"
        )


def queue_weights(ctx, cells_by_id):
    """{cell: 2} for a served cell in a calibration block: its client scope and its server container can each reach the cap, so the queue charges it twice (#678). A learned peak already
    sums both (`run_peak_mib`), so the timed queue charges once.
    The names of the served backends come from the context (`mkctx` reads them from the engines; the driver imports none). Other cells are charged once."""
    served = set(ctx.get("served_backends") or ())
    # A test in one container has one ceiling for both sides (#1112).
    served -= {b for b in served if one_container.image_for(CLI, b)}
    return {c: 2 for c, cell in cells_by_id.items() if cell["backend"] in served}


def effective_cap_mb(ctx, cell, full):
    """Honor startup requirements inside the current process budget, even after a replan."""
    return sq.cell_limit_mb(max(full, memory_floor_mb(ctx, cell)), ctx["mem_gb"] * 1024)


def full_limit_mb(ctx, cfg, schedule, cell, calibration=False):
    """What a full attempt can use: in a timed run the same for every client count of one test, in a calibration run the cell's own (what it was asked for)."""
    group = [cell] if calibration else sq.client_group(cell, schedule["peaks_mb"]) or [cell]
    return max(_own_full_limit_mb(ctx, cfg, schedule, c) for c in group)


def _own_full_limit_mb(ctx, cfg, schedule, cell):
    """The cell's own figure. A fallback is a cap, but a measured solo peak still needs its margin."""
    full = schedule["peaks_mb"][cell]
    if schedule.get("peak_source", {}).get(cell) == "solo":
        full = sq.need_mb(cfg, full)
    return effective_cap_mb(ctx, cell, full)


def lane_hooks(ctx, cfg, schedule, cells_by_id, peaks, calibration=False, row_extra=None, log=print):
    """The `start` and `finish` of `shared_queue.run_queue` over the `Run`s of one lane. Every parallel row carries its worker, its overlaps (the runs that
    overlapped it and for how long), `busy_fraction` (the share of the run in which all workers were busy, recorded and never a validity rule) and the
    memory need it was admitted with. `row_extra` is merged into every row (a mixed pass names the modality there). The job's `cell` is the lane's own cell id."""
    cgroup = client_scoped(ctx)
    if not cgroup:
        log("no systemd-run (or --no-cgroup): the runs get no cgroup limit; rows say cgroup_limit_mb null")
    claim = ctx["claim_cpus"]
    classes = schedule["classes"]
    role = mode = "calibration" if calibration else None

    def start(job, cpus, need):
        sweep_ended()
        c = cells_by_id[job["cell"]]
        need = max(need, int(memory_floor_mb(ctx, c)))  # an engine's stated smallest limit (#883)
        return _Proc(
            Run(
                c,
                cpus,
                claim,
                ctx,
                role or "data",
                mode or "parallel",
                {
                    "queue_job": job["job"],
                    "queue_rep": job["rep"],
                    "queue_block": job["block"],
                    "need_mb": need,
                    "full_limit_mb": full_limit_mb(ctx, cfg, schedule, job["cell"], calibration),
                    "cgroup": cgroup,
                    "peak_mb": peaks[job["cell"]],
                    "cell_class": classes.get(job["cell"]),
                    "aa_copy": job["cell"].endswith(core.AA_SUFFIX),
                },
                share=cfg.share,
            )
        )

    def finish(job, proc, rec):
        row = proc.run.finish(ctx)
        # the neighbours and the load are recorded over the timed section of the run (exec_t0 to exec_t1) when the row has one, else over the whole process; never a validity rule (#378)
        ov, busy = (rec["overlaps"], rec["busy_fraction"])
        if row.get("exec_t0") is not None and row.get("exec_t1") is not None:
            ov, busy = rec["window"](row["exec_t0"], row["exec_t1"])
        row.update(
            {
                "worker": rec["worker"],
                "extra_run": rec["extra"],
                "overlaps": ov,
                "busy_fraction": round(busy, 4),
                "n_workers": cfg.n,
                "cgroup_limit_mb": proc.run.limit_mb,
                "throttle_ms": rec.get("throttle_ms"),
                "throttle_share": rec.get("throttle_share"),  # recorded for every run, calibration included (#755)
            }
        )
        row.update(row_extra or {})
        if not calibration and peaks.get(job["cell"]):
            row["min_limit_mib"] = peaks[
                job["cell"]
            ]  # the memory the cell's calibration run needed, file cache included: what the limit was learned from (#901)
        if row.get("outcome") == "wrong":
            rec["throttle_reason"] = None  # heat does not make an answer wrong: the queue's backstop must not void it
        reason = judge(row, ctx) or rec.get(
            "throttle_reason"
        )  # the throttle bound is decided before the row is persisted (#596)
        oom = row.get("server_oom_killed") in (True, "True", "true")
        if reason is None and memory_peak.killed_without_answer(row.get("outcome"), oom):
            reason = (
                memory_peak.SERVER_KILLED
            )  # `over cap` or `not finished` behind a server killed for memory is a memory end (#794)
        full = full_limit_mb(ctx, cfg, schedule, job["cell"], calibration)
        limit = proc.run.limit_mb or sq.cell_limit_mb(rec["need_mb"], full)
        at_cap = limit >= full
        if calibration:
            row["calibration_peak_mib"] = run_peak_mib(row)
            if (
                reason and not at_cap and breached_cap(dict(row, valid=False, invalid_reason=reason))
            ):  # the child's own `valid` is not the decision: `reason` is
                reason = f"{sq.OVER_CAP_PREFIX}: {reason}"  # the first, smaller cap of a two-step calibration: no repeat at this cap (#676)
        # a calibration run below the cap is already marked over its cap above, so only one at the cap ends here as out of memory
        if reason and ended_for_memory(row, reason):
            if not at_cap:
                reason = f"{sq.MEMORY_END_PREFIX}: {reason}"  # the learned limit was a guess: the queue runs the cell again at its full cap, for every engine alike (#878)
            else:
                reason = None  # at the full cap: the cell's outcome is `out of memory`, a finished run with no figure, never repeated
                row.pop("invalid_reason", None)
                row.update(
                    outcome="out of memory",
                    metrics={},
                    error=f"the run ended for memory at its full cap of {limit} MiB",
                )
        if calibration and reason is None:
            cap = full if at_cap else peaks[job["cell"]]
            censored = row.get("outcome") in sq.SETTLING_OUTCOMES
            # a served run at the cap whose server's peak was not read has the cap as its figure: without one it would stop the pass (#794)
            unread = row.get("engine_class") == "served" and row["calibration_peak_mib"] is None and at_cap
            if censored or unread:
                row["calibration_peak_mib"] = sq.censored_peak(
                    row.get("outcome"), row["calibration_peak_mib"], at_cap, cap
                )
            if censored:
                row["calibration_censored"] = row["outcome"]
        record(ctx, row, reason)
        if calibration:
            save_peaks(ctx, schedule)  # the peak of this run is on disk before the next run starts (#878)
        if reason is None:
            rec["figure"] = core.run_figure(row)  # read by the spread rule of the queue (#689)
            if row.get("outcome") in sq.SETTLING_OUTCOMES:
                rec["settled"] = row[
                    "outcome"
                ]  # the first such run settles the cell: the queue starts no more of it (#878)
                if row["outcome"] == "wrong":
                    cell, aa = job["cell"], core.AA_SUFFIX
                    rec["twin"] = cell.removesuffix(aa) if cell.endswith(aa) else cell + aa
        return reason

    return start, finish


def queue_pass(ctx, cfg, queue, schedule, cells_by_id, log=print, calibration=False, peaks=None):
    """The shared queue (`shared_queue.run_queue`) over the `Run`s of one lane."""
    peaks = peaks or schedule["peaks_mb"]
    start, finish = lane_hooks(ctx, cfg, schedule, cells_by_id, peaks, calibration, log=log)
    have = (
        {} if calibration else have_valid(ctx, set(queue["needed"]))
    )  # the jobs are read from the logged records, never the first queue: top-up jobs (`t1-000`) are not in it
    return sq.run_queue(
        cfg,
        queue,
        peaks,
        start,
        finish,
        clock=time.time,
        sleep=time.sleep,
        poll_s=QUEUE_POLL_S,
        log=log,
        have=have,
        have_bad={} if calibration else have_bad(ctx, set(queue["needed"])),
        have_figures={} if calibration else have_figures(ctx, set(queue["needed"])),
        settled={} if calibration else have_settled(ctx, set(queue["needed"])),
        throttle_read=sq.sysfs_throttle_ms,
        throttle_voids=not calibration,  # a calibration run measures a memory peak: heat is recorded, never a reason
        weights=queue_weights(ctx, cells_by_id) if calibration else None,
    )


PEAK_FACTOR = 1.2  # the need of a cell in the timed queue is 1.2 times its learned peak, never above the cap (PREREG-vector-lane.md section 12)


def run_peak_mib(row):
    """The peak memory of one run, measured as in the vector lane (`memory_peak`): the run's cgroup peak (client, children, every thread; not maxrss) plus the
    server's own container peak, read before it stopped. None when the run had no scope of its own (`--no-cgroup`): the cell then keeps the cap."""
    if row.get("scoped_server"):
        return row.get("cgroup_peak_mib")  # the verified driver scope already includes the server
    if row.get("engine_class") == "served" and row.get("server_mem_peak_mib") is None:
        return None  # a served run whose server's peak was not read has only its client's, about 100 MiB: it never teaches a limit, the cell keeps the cap (#883)
    return memory_peak.run_peak_mib(row.get("cgroup_peak_mib"), row.get("server_mem_peak_mib"))


def read_peaks(ctx, schedule):
    """The peaks of `saved_peaks`, and for a client count without one that of the same test with more clients (`sq.borrow_calibration`)."""
    return sq.borrow_calibration(saved_peaks(ctx, schedule), schedule.get("needed", {}))


def saved_peaks(ctx, schedule):
    """The learned peaks of the lane's peaks.json, without a cell whose only figure is a run that filled a limit below its cap (`filled_smaller_cap`; an earlier
    version of the calibration saved it, #858): the cell has no peak and is calibrated again."""
    path = os.path.join(ctx["work"], "peaks.json")
    saved = json.load(open(path)) if os.path.exists(path) else {}
    rows = calibration_rows(ctx) if saved else []
    full = schedule["peaks_mb"]
    filled = {core.row_key(r) for r in rows if filled_smaller_cap(r, full.get(core.row_key(r)), ctx)}
    stale = filled - set(learned_peaks(rows, full, ctx))
    return {c: v for c, v in saved.items() if c not in stale}


def timed_needs(schedule, peaks, ctx=None, cbid=None, exclude=()):
    """{cell: need in MiB before the margin} of the timed queue: a cell with a learned peak needs ceil(1.2 x peak), never above its cap (the cap is its figure in the
    schedule); a cell with a measured solo peak keeps it; the A/A copy takes the figure of its original; the client counts of one test take the largest among them. With `ctx` and `cbid` {cell id: cell}, a need is never below its engine's
    stated smallest limit (`memory_floor_mb`): the queue admits what the run will really take (#883, #878)."""
    out = dict(schedule["peaks_mb"])
    for c, src in schedule["peak_source"].items():
        orig = c[: -len(core.AA_SUFFIX)] if c.endswith(core.AA_SUFFIX) else c
        if src == "cap" and orig in peaks:
            out[c] = min(schedule["peaks_mb"][c], math.ceil(PEAK_FACTOR * peaks[orig]))
    if ctx is not None and cbid:
        for c in out:
            if c in cbid:
                out[c] = max(out[c], math.ceil(memory_floor_mb(ctx, cbid[c])))
    return sq.share_max(out, exclude)  # every client count of one test is booked with the largest need among them


BREACH_FRACTION = 0.95  # a run whose cgroup peak reached this share of its memory limit hit the cap


def breached_cap(row):
    """True when a calibration run was stopped by its memory cap: it is not valid, and either its child was killed by SIGKILL (the kernel's out-of-memory kill:
    `child exit -9` or `137` in the error of a row the child could not write), or the cgroup peak it recorded reached the limit it ran in (an engine that
    refused an allocation at the cap and wrote an error row), or its served engine's container says it was OOM-killed."""
    if row.get("valid") or row.get("invalid_reason") == sq.DRIVER_BUDGET:
        return False
    if row.get("server_oom_killed") in (True, "True", "true"):
        return True
    err = str(row.get("error") or "")
    if vendor_memory.is_memory_start_error(err):
        return True  # an engine that refused to start because its own memory settings do not fit the limit needs the cap (#883)
    if str(row.get("invalid_reason")).endswith("no row") and ("child exit -9" in err or "child exit 137" in err):
        return True
    if str(row.get("invalid_reason") or "").startswith(sq.HOST_REASONS):
        return False  # the host's load or heat made the run invalid, not memory: a peak near the limit is no evidence (#678)
    peak, limit = row.get("cgroup_peak_mib"), row.get("cgroup_limit_mb")
    return bool(peak and limit and peak >= BREACH_FRACTION * limit)


def ended_for_memory(row, reason):
    """True when a timed run that `judge` called invalid for `reason` ended because it ran out of memory at its limit: the child was killed by SIGKILL (the kernel's
    out-of-memory kill) or wrote an error row with the cgroup peak at its limit, or its server container was OOM-killed (`breached_cap`). A wrong answer, a settings
    difference or a reason of the host never is (#878)."""
    return reason in ("no row", "errored", memory_peak.SERVER_KILLED) and breached_cap(
        dict(row, valid=False, invalid_reason=reason)
    )


def filled_smaller_cap(row, full_mb, ctx=None):
    """True when a valid calibration run reached its memory limit (`memory_peak.filled_limit`: its own scope, its server's container, or an OOM kill in it) and that
    limit was below the cell's cap `full_mb` (MiB). The peak counts the file cache, so a run can fill the limit and still pass: the figure is the limit, not the need, and the cell is measured again at
    the cap (#858). Compare with the current budget, since a replan may have raised the cap."""
    limit = row.get("cgroup_limit_mb")
    if not (row.get("valid") and limit and full_mb):
        return False
    if ctx and "mem_gb" in ctx:
        full_mb = effective_cap_mb(ctx, core.row_key(row), full_mb)
    if limit >= full_mb:
        return False
    return memory_peak.filled_limit(
        row.get("cgroup_peak_mib"),
        row.get("server_mem_peak_mib"),
        limit,
        full_mb,
        oom_killed=row.get("server_oom_killed") in (True, "True", "true"),
    )


def learned_peaks(rows, full, ctx=None):
    """{cell: peak in MiB}: the highest peak of the valid calibration runs of each cell, a run that filled a limit below the cell's cap (`full`) left out."""
    out = {}
    for r in rows:
        c = core.row_key(r)
        if r.get("valid") and r.get("calibration_peak_mib") and not filled_smaller_cap(r, full.get(c), ctx):
            out[c] = max(out.get(c, 0.0), r["calibration_peak_mib"])
    return out


def calibration_rows(ctx):
    """The calibration rows of this run name, in file order."""
    return [
        r
        for r in core.read_rows(os.path.join(ctx["work"], "rows.jsonl"))
        if r.get("mode") == "calibration" and r.get("run") == ctx.get("run_name")
    ]


def save_peaks(ctx, schedule):
    """Write the learned peaks of the lane to peaks.json now (atomically): called as each calibration run ends, so an interrupted calibration keeps every peak it has measured and a restart
    calibrates only the cells still without one (#878). Returns the peaks, as `read_peaks` does."""
    peaks = saved_peaks(ctx, schedule)  # only what was measured goes to the file
    learned = learned_peaks(calibration_rows(ctx), schedule["peaks_mb"], ctx)
    peaks = dict(peaks, **{c: round(v, 1) for c, v in learned.items()})
    tmp = os.path.join(ctx["work"], "peaks.json.new")
    with open(tmp, "w") as fh:
        json.dump(peaks, fh, indent=1, sort_keys=True)
    os.replace(tmp, os.path.join(ctx["work"], "peaks.json"))
    sq.write_marks(
        ctx["work"],
        {core.row_key(r): r.get("calibration_censored") for r in calibration_rows(ctx) if core.row_key(r) in learned},
    )
    return sq.borrow_calibration(peaks, schedule.get("needed", {}))


def calibration_block(ctx, cfg, schedule, cbid, cells, caps, name, log):
    """One calibration block: every cell of `cells` runs once at its cap `caps[cell]` (MiB), never as data. The queue is written to `name`."""
    n_order = max(1, min(cfg.n, len(cells)))
    q = sq.build_queue(cells, n_order, needed=1, seed=schedule["seed"], spares=0)
    for j in q["jobs"]:
        j["job"] = "c" + j["job"][1:]
    path = os.path.join(ctx["work"], name)
    with open(path, "w") as fh:
        json.dump(dict(q, config=cfg.as_dict(), calibration=True, peak_factor=PEAK_FACTOR), fh, indent=1)
    log(
        f"calibration block (never data): {len(q['jobs'])} runs of {len(cells)} cells at caps of "
        f"{sorted({int(caps[c]) for c in cells})} MiB on {cfg.n} workers"
    )
    return queue_pass(
        dict(ctx, claim_cpus=cfg.placement),
        cfg,
        q,
        schedule,
        cbid,
        log,
        calibration=True,
        peaks={c: caps[c] for c in cells},
    )


def calibration_todo(ctx, cfg, schedule, cbid, exclude=()):
    """The cells `calibrate` would run: queued, peak only the lane's cap, no learned peak yet (an excluded cell whose cap does not fit the budget is skipped)."""
    peaks = read_peaks(ctx, schedule)
    capped = [c for c, src in schedule["peak_source"].items() if src == "cap" and c in schedule["needed"] and c in cbid]
    return sorted(
        c
        for c, src in schedule["peak_source"].items()
        if src == "cap"
        # of the client counts of one test only the largest runs; a cell left out of the pass is still retried
        and (c in set(exclude) or sq.calibration_cell(c, capped, exclude) == c)
        and c in schedule["needed"]
        and c in cbid
        and not c.endswith(core.AA_SUFFIX)
        and c not in peaks
        and schedule["peaks_mb"][c] > 0
        and not (
            c in set(exclude) and sq.need_mb(cfg, max(schedule["peaks_mb"][c], memory_floor_mb(ctx, c))) > cfg.budget_mb
        )
    )


def calibration_first_caps(ctx, schedule, todo):
    """{cell: first limit in MiB} of the cells that have a smaller first limit (`calibration_first_mb`, and a client scope to enforce it); {} when the lane calibrates at the cap only."""
    first = schedule.get("calibration_first_mb")
    if not first or not client_scoped(ctx):
        return {}
    out = {}
    for c in todo:
        cap = float(schedule["peaks_mb"][c])
        limit = min(max(float(first), memory_floor_mb(ctx, c)), cap)  # never below the engine's stated floor (#883)
        if limit < cap:
            out[c] = limit
    return out


def no_peak(row):
    """True when a valid calibration run read no peak (a served cell whose server's was not read): its cell goes to the cap (#794)."""
    return bool(row.get("valid")) and "calibration_peak_mib" in row and row["calibration_peak_mib"] is None


def calibration_went_over(ctx, schedule, small):
    """The cells with a calibration run at their first limit `small[cell]` that reached it, failed (`breached_cap`), was valid at it (`filled_smaller_cap`) or read no
    peak (`no_peak`)."""
    full = schedule["peaks_mb"]
    return {
        core.row_key(r)
        for r in calibration_rows(ctx)
        if r.get("peak_mb") == small.get(core.row_key(r))
        and (breached_cap(r) or filled_smaller_cap(r, full.get(core.row_key(r)), ctx) or no_peak(r))
    }


def calibrate(ctx, cfg, schedule, cbid, log=print, exclude=()):
    """The calibration block: every queued cell whose peak is only the lane's cap runs once at the cap, never as data (rows of mode `calibration`), and its
    real peak is written to peaks.json. A cell that is not in peaks.json is calibrated; a restart skips the ones that are. Returns the peaks.

    `exclude` (cells left out by `calibrate --allow-missing`): such a cell is retried when its cap fits the budget and skipped, never refused, when it does not.

    Two steps when the schedule has `calibration_first_mb` (`--calibration-first-gb`, #676): the cell first runs at that smaller cap, so several runs fit the memory
    budget at once; a run that hit it, failed (`breached_cap`) or valid (`filled_smaller_cap`, #858), runs again at the lane's cap. A restart sends a cell with such a
    first run straight to the lane's cap. A cell whose run reaches the lane's cap keeps the cap in the timed pass (`timed_needs`: 1.2 times its peak is above it)."""
    peaks = read_peaks(ctx, schedule)
    todo = calibration_todo(ctx, cfg, schedule, cbid, exclude)
    if not todo:
        log("calibration: every cell has a peak, nothing to calibrate")
        return peaks
    full = {c: max(schedule["peaks_mb"][c], memory_floor_mb(ctx, c)) for c in todo}

    def refuse_over_budget(cells):
        """A cell that goes straight to the lane cap and cannot fit the budget never runs: refuse before any stage (#678). A cell with a first-cap run is checked only when it reaches the fallback block."""
        too_big = sorted(c for c in cells if sq.need_mb(cfg, full[c]) > cfg.budget_mb)
        if too_big:
            raise SystemExit(
                f"CALIBRATION_BUDGET: the calibration at the lane cap needs more than the budget of {cfg.budget_mb} MiB for {too_big[:5]} "
                f"(e.g. {sq.need_mb(cfg, full[too_big[0]])} MiB with the margin); raise --budget-gb or lower the cap"
            )

    first = schedule.get("calibration_first_mb")
    if first and not client_scoped(ctx):
        log(
            "calibration: no systemd-run (or --no-cgroup), so the client runs have no memory limit and the first cap cannot protect the budget; "
            "calibrating at the lane cap"
        )
        first = None
    res = {}
    if first:
        small = {
            c: min(max(float(first), memory_floor_mb(ctx, c)), full[c]) for c in todo
        }  # never below the engine's stated floor (#883)

        def over_first_cap():
            """The cells with a run at the first cap that reached it, failed or valid, or that read no peak."""
            return {
                core.row_key(r)
                for r in calibration_rows(ctx)
                if r.get("peak_mb") == small.get(core.row_key(r))
                and (breached_cap(r) or filled_smaller_cap(r, full.get(core.row_key(r)), ctx) or no_peak(r))
            }

        went_over = over_first_cap()
        step1 = [c for c in todo if c not in went_over and small[c] < full[c]]
        step2 = [c for c in todo if c not in step1]
        refuse_over_budget(step2)
        if step1:
            res = calibration_block(ctx, cfg, schedule, cbid, step1, small, "queue_calibration.json", log)
            got = save_peaks(ctx, schedule)
            # as `mixed_pass.calibrate_together`: a cell with no peak after the first step, whatever the reason, runs at the cap
            step2 += sorted((over_first_cap() | (set(step1) - set(got))) & set(step1))
        step2 = sorted(set(step2))
        if step2:
            log(f"calibration: {len(step2)} cells go to the lane cap (at or over the first cap, or no smaller cap)")
            res = calibration_block(
                ctx,
                cfg,
                schedule,
                cbid,
                step2,
                full,
                "queue_calibration_fallback.json" if step1 else "queue_calibration.json",
                log,
            )
    else:
        refuse_over_budget(todo)
        res = calibration_block(ctx, cfg, schedule, cbid, todo, full, "queue_calibration.json", log)
    peaks = save_peaks(ctx, schedule)
    learned = learned_peaks(calibration_rows(ctx), schedule["peaks_mb"], ctx)
    lost = sorted(c for c in todo if c not in peaks)
    log(
        f"calibration done: peaks of {len(learned)} cells written to peaks.json; none read for {lost or 'none'} (these cells keep the cap); broken {sorted(res.get('broken', {}))}"
    )
    return peaks


def parallel_pass(ctx, schedule, cells, log=print):
    """The whole parallel pass: the shared queue and nothing else (no anchors, no solo reference). The workers config has no default; without it the
    pass does not start. The queue is a function of the schedule's seed and the config and is written to queue.json (with the config) before the first
    run. One cell is queued twice, the second time as its A/A copy (`aa` of the schedule), permuted with the others. A restart skips the valid runs
    already on disk."""
    cfg = queue_config(ctx)
    # all queued cells, before anything runs: a refusal in the middle of the queue would leave the runs beside it going
    refuse_clients_beside_server(ctx, [c for c in cells if core.cell_id(c) in schedule["needed"]])
    write_static_rows(ctx)
    row_provenance.require_known("start the pass", smoke=bool(ctx.get("no_cgroup")))
    row_provenance.refuse_mix(resume_rows(ctx), "resume the pass", current=row_provenance.harness_commit())
    cbid = {core.cell_id(c): c for c in cells}
    for aa in core.aa_pairs(schedule):
        if aa["cell"] in cbid:
            cbid[aa["copy"]] = cbid[aa["cell"]]
    peaks = timed_needs(schedule, calibrate(ctx, cfg, schedule, cbid, log), ctx, cbid)
    queued, solo_only = sq.split_by_peak([c for c in schedule["needed"] if c in cbid], peaks, cfg)
    solo_only = dict(schedule.get("solo_only", {}), **solo_only)
    wall = {c: v["wall"] for c, v in schedule["cells"].items()}
    queue = sq.build_queue(
        queued,
        cfg.n,
        needed={c: schedule["needed"][c] for c in queued},
        seed=schedule["seed"],
        durations=wall,
        classes=schedule["classes"],
        **{k: schedule[k] for k in ("needed_spread", "spread_limit") if k in schedule},
    )
    full = sq.share_max(schedule["peaks_mb"])
    queue["full_mb"] = {c: full[c] for c in queued}  # the full cap of a cell: a first memory end sends it here (#878)
    probs = sq.check_queue(queue)
    path = os.path.join(ctx["work"], "queue.json")
    with open(path, "w") as fh:
        json.dump(dict(queue, config=cfg.as_dict(), solo_only=solo_only, problems=probs), fh, indent=1)
    log(
        f"queue: {len(queue['jobs'])} runs of {len(queued)} cells on {cfg.n} workers of {cfg.share} cpus on {cfg.placement}, score {queue['score']} (variant {queue['variant']}), "
        f"{len(solo_only)} cells stay solo, queue sha256 {core.sha256_file(path)[:16]}"
    )
    if probs:
        raise SystemExit("QUEUE_PROBLEMS: " + "; ".join(probs[:5]))
    ctx = dict(ctx, claim_cpus=cfg.placement)
    res = queue_pass(ctx, cfg, queue, schedule, cbid, log, peaks=peaks)
    log(
        f"queue done: {sum(res['valid'].values())} valid runs, cells short {res['short']}, broken {sorted(res.get('broken', {}))}, stopped {sorted(res.get('stopped', {}))}, "
        f"never started {len(res['dropped'])}, top-up runs {len(res.get('topups', []))}"
    )
    with open(os.path.join(ctx["work"], "queue_result.json"), "w") as fh:
        json.dump({k: res.get(k) for k in ("valid", "short", "broken", "stopped", "dropped", "topups")}, fh, indent=1)
    return res
