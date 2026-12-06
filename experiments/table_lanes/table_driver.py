"""The drivers: one run is one child process (`cli.py run-one`) pinned to its cpus; the solo pass and the two-slot parallel pass start them.

The driver never imports an engine. It starts children, reads the one row each prints, judges the run valid or not (PREREG section 10),
appends the row and tops up an invalid run at most twice. A run it cannot read is a row with `valid: false`, never a silent gap.
"""
import json
import os
import random
import subprocess
import sys
import time
import uuid

import table_core as core

CLI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cli.py")

# How often the pair loop looks for a finished run. A slot whose run ended starts its next filler at the next look, so this is also the longest
# the slot stays empty between two fillers (plus the time to fork the child).
FILL_POLL_S = 0.005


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
        cmd += [sys.executable, CLI, "run-one", "--cell-json", json.dumps(cell), "--work", ctx["work"], "--data-root", ctx["data_root"],
                "--cpus", cpus, "--claim-cpus", claim, "--mem-gb", str(ctx["mem_gb"]), "--run-dir", os.path.join(ctx["work"], "run", self.run_id)]
        env = dict(os.environ, TABLELANES_RUN_ID=self.run_id)
        # A filler is never data and never judged, so it makes no `docker ps` call: those two calls took tens of ms before `t0`, and the slot was
        # empty for that time between two short fillers (#280).
        self.foreign0 = foreign_containers() if not (ctx.get("allow_foreign") or role == "filler") else []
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


def overlap(row, others):
    """Share of the timed section of `row` (exec_t0 to exec_t1, else the whole process) during which the other slot had a process running."""
    a, b = row.get("exec_t0", row["t0"]), row.get("exec_t1", row["t1"])
    covered = 0.0
    cur = a
    for s, e in sorted((o["t0"], o["t1"]) for o in others if o.get("t1")):
        s, e = max(s, cur), min(e, b)
        if e > s:
            covered += e - s
            cur = e
    return covered / max(b - a, 1e-9)


def judge(row, ctx, neighbour_runs=None):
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
    if neighbour_runs is not None:
        if overlap(row, neighbour_runs) < core.OVERLAP_MIN:
            return "neighbour present less than 90 percent of the run"
        starts = [o["t0"] for o in neighbour_runs if o.get("t0") is not None]
        if starts and min(abs(row["t0"] - s) for s in starts) > core.START_GAP_S and all(o["t0"] > row["t0"] for o in neighbour_runs):
            return "start gap above 5 s"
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
    """One unit of the schedule: a pair, an anchor or a drift check. Returns the rows written. What an ended run left running is removed before and after."""
    sweep_ended()
    try:
        return _run_unit(ctx, unit, cells_by_id, log)
    finally:
        sweep_ended()


def _run_unit(ctx, unit, cells_by_id, log=print):
    slots = ctx["slots"]
    claim = ctx["claim_cpus"]
    rows = []
    if unit["kind"] in ("anchor", "drift"):
        cell = cells_by_id[unit["cell"]]
        cpus = slots[unit["slot"]] if unit["kind"] == "anchor" else ctx["solo_cpus"]
        mode = unit["kind"]
        extra = {"when": unit.get("when"), "slot": unit.get("slot")}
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
    sides = {s: unit[s] for s in ("A", "B")}
    todo = {s: sides[s]["data"] for s in sides}
    for attempt in range(core.MAX_TOPUP + 1):
        ok, temp = temp_gate(ctx.get("gate_c", 70.0), ctx.get("gate_wait_s", 900))
        runs = {}
        for s in ("A", "B"):
            c = cells_by_id[sides[s]["cell"]]
            role = "data" if todo[s] else "standin"
            runs[s] = Run(c, slots[s], claim, ctx, role, "parallel",
                          {"slot": s, "round": unit.get("round"), "topup": attempt, "gate_ok": ok, "gate_temp_c": temp,
                           "neighbour": sides["B" if s == "A" else "A"]["cell"], "neighbour_class": ctx["classes"].get(sides["B" if s == "A" else "A"]["cell"]),
                           "cell_class": ctx["classes"].get(sides[s]["cell"])})
        fillers = {"A": [], "B": []}
        while not all(r.poll() for r in runs.values()) or False:
            for s in ("A", "B"):
                o = "B" if s == "A" else "A"
                # the slot whose run ended first keeps a neighbour running until the other one ends
                if runs[s].poll() and not runs[o].poll():
                    last = fillers[s][-1] if fillers[s] else runs[s]
                    if last.poll():
                        fillers[s].append(Run(cells_by_id[sides[s]["cell"]], slots[s], claim, ctx, "filler", "parallel", {"slot": s, "round": unit.get("round")}))
            time.sleep(FILL_POLL_S)
        for s in ("A", "B"):
            for f in fillers[s]:
                f.kill()
        rows_now = {}
        for s in ("A", "B"):
            o = "B" if s == "A" else "A"
            others = [runs[o]] + fillers[o]
            nb = [{"t0": x.t0, "t1": x.t1} for x in others if x.t1]
            row = runs[s].finish(ctx)
            reason = judge(row, ctx, nb) if runs[s].role == "data" else None
            record(ctx, row, reason)
            rows.append(row)
            rows_now[s] = reason
            log(f"pair r{unit.get('round')} {s} {core.cell_id(row)} {runs[s].role} {row.get('outcome')} {'valid' if not reason else 'INVALID ' + reason}")
        for f_list in fillers.values():
            for f in f_list:
                row = f.finish(ctx)
                row["valid"] = False
                row["invalid_reason"] = "filler (never data)"
                core.append_row(os.path.join(ctx["work"], "rows.jsonl"), row)
        todo = {s: (todo[s] and rows_now[s] is not None) for s in sides}
        if not any(todo.values()):
            break
    return rows


def filler_gap_gate(ctx, rnd=1):
    """(ok, median gap in s, number of gaps) between two consecutive fillers of one slot in round `rnd` of this run name, from the rows written so far.
    PREREG-pass-2 section 5: not ok when the median is above core.FILLER_GAP_MAX_S. Fewer than 20 gaps: ok (nothing to judge)."""
    rows = core.read_rows(os.path.join(ctx["work"], "rows.jsonl"))
    gaps = []
    for s in ("A", "B"):
        fl = sorted((r["t0"], r["t1"]) for r in rows if r.get("role") == "filler" and r.get("slot") == s and r.get("round") == rnd
                    and r.get("run") == ctx.get("run_name") and r.get("t1"))
        gaps += [b[0] - a[1] for a, b in zip(fl, fl[1:]) if 0 <= b[0] - a[1] < 1.0]
    if len(gaps) < 20:
        return True, None, len(gaps)
    m = sorted(gaps)[len(gaps) // 2]
    return m <= core.FILLER_GAP_MAX_S, m, len(gaps)


def parallel_pass(ctx, schedule, cells, log=print, rounds=None):
    """The whole schedule, or the rounds (lo, hi) of it. The start drift checks run with round 1, the end ones with the last round. After the last unit of
    round 1 the filler gap gate runs; a failed gate stops the pass (`GAP_GATE_FAIL`)."""
    cbid = _cell_by_id(cells)
    ctx = dict(ctx, classes=schedule["classes"])
    lo, hi = rounds or (1, schedule.get("max_round", 10 ** 9))
    units = [u for u in schedule["units"]
             if (u["kind"] == "drift" and ((u["when"] == "start" and lo <= 1) or (u["when"] == "end" and hi >= schedule.get("max_round", 10 ** 9))))
             or (u["kind"] != "drift" and lo <= u["round"] <= hi)]
    last1 = max((i for i, u in enumerate(units) if u.get("round") == 1), default=None)
    out = []
    for i, unit in enumerate(units):
        out += run_unit(ctx, unit, cbid, log)
        if i == last1:
            ok, m, n = filler_gap_gate(ctx)
            log(f"filler gap gate after round 1: median {None if m is None else round(m * 1000, 1)} ms over {n} gaps: {'ok' if ok else 'FAIL'}")
            if not ok:
                raise SystemExit(f"GAP_GATE_FAIL: median gap {m * 1000:.1f} ms above {core.FILLER_GAP_MAX_S * 1000:.0f} ms")
    return out
