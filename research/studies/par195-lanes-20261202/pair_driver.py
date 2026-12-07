#!/usr/bin/env python3
"""pair_driver.py: one claim of the parallel pass (humemai/mmdbbench#195), a solo-lane claim that runs at most two cells at once.

OUT names the claim: m1 (smoke), q01.. (the schedule's claims), t1 / t2 (top-ups of invalid runs), each with an optional -r2 for a second queue of the
same claim. The schedule's units run in order. A unit is one of:
  pair       two cells, slot A (cpus 0-5) and slot B (6-11), started together after one temperature gate. The slot that finishes first runs its cell
             again and again (`filler`, never data) until the other data run ends, so the neighbour is there for the whole run; the filler that is
             then running is killed and its containers removed. A `standin` is a filler from the start (the round has no free partner of that class).
  anchor     one cell in one slot, the other slot idle.
  solocheck  one cell on cpus 0-11, alone: a drift check against the solo rows.
Every run is one runner.py call built exactly as the cell's solo study builds it (cellspec.py), in the slot's own copy of that study's frozen tree.
A unit whose data runs all have a record in an earlier claim is skipped. Exit: 0 every data run PASS, 2 usage, 4 a precondition, 5 REFUSED, 6 a data
run FAILED, 7 only censored runs, 8 the throttle stop rule.
CMP_LOCAL=1 with PAR_FAKE_RUNNER=<script> is the laptop rehearsal: no lane check, no docker, never a result."""
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402

LOCAL = os.environ.get("CMP_LOCAL") == "1"
FAKE = os.environ.get("PAR_FAKE_RUNNER") if LOCAL else None
OUT_RE = re.compile(r"^(m1|q[0-9]{2}|t[12])(-r[0-9])?$")
STUDIES = ("b5", "crate", "sdblife")
POLL_S = 0.05 if LOCAL else 0.5
LIVE = {}   # slot -> Run


def now_utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def say(fh, text):
    fh.write(" | ".join(text.splitlines()) + "\n")
    fh.flush()
    os.fsync(fh.fileno())
    print(text, flush=True)


def docker(*args):
    return subprocess.run(["docker", *args], capture_output=True, text=True)


def containers(pid=None, running_only=False):
    if LOCAL:
        return []
    flt = f"label=dbbench.runner={pid}" if pid else "label=dbbench=1"
    r = docker("ps", "-q" if running_only else "-aq", "--filter", flt)
    return r.stdout.split()


def remove_containers(pid=None):
    """Remove the containers of one runner (or of the pass), until none is left: a killed `docker run` can still create one."""
    for _ in range(5):
        ids = containers(pid)
        if not ids:
            return []
        docker("rm", "-fv", *ids)
        time.sleep(2)
    return containers(pid)


def foreign_containers():
    """Running containers that no live runner of this claim owns."""
    if LOCAL:
        return []
    mine = {str(r.pid()) for r in LIVE.values()}
    r = docker("ps", "--no-trunc", "--format", '{{.Names}}\t{{.Label "dbbench.runner"}}\t{{.Image}}\t{{.Command}}')
    out = []
    for line in r.stdout.splitlines():
        name, owner, image, command = (line.split("\t") + ["", "", ""])[:4]
        helper = not owner and image == "dbbench:client" and "du -sb /v" in command   # the runner's own unlabelled volume-size helper
        if owner not in mine and not helper:
            out.append(name)
    return out


# ------------------------------------------------------------------------------------------------ host samples
def read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def sample():
    s = {"t": time.time(), "cpu": {}, "core_throttle_ms": {}}
    for line in read("/proc/stat").splitlines():
        m = re.match(r"cpu(\d+) (.*)", line)
        if m:
            v = [int(x) for x in m.group(2).split()]
            s["cpu"][m.group(1)] = [sum(v[:8]) - v[3] - v[4], sum(v[:8])]
    s["temp_c"] = None
    for h in glob.glob("/sys/class/hwmon/hwmon*"):
        if read(h + "/name").strip() == "coretemp":
            v = read(h + "/temp1_input").strip()
            s["temp_c"] = int(v) / 1000.0 if v.isdigit() else None
    for c in range(12):
        v = read(f"/sys/devices/system/cpu/cpu{c}/thermal_throttle/core_throttle_total_time_ms").strip()
        if v.isdigit():
            s["core_throttle_ms"][str(c)] = int(v)
    v = read("/sys/devices/system/cpu/cpu0/thermal_throttle/package_throttle_total_time_ms").strip()
    s["pkg_throttle_ms"] = int(v) if v.isdigit() else None
    m = re.search(r"MemAvailable:\s+(\d+)", read("/proc/meminfo"))
    s["mem_avail_gb"] = round(int(m.group(1)) / 2**20, 2) if m else None
    rd = wr = 0
    for line in read("/proc/diskstats").splitlines():
        p = line.split()
        if len(p) > 9 and re.fullmatch(r"nvme\d+n\d+|sd[a-z]", p[2]):
            rd, wr = rd + int(p[5]), wr + int(p[9])
    s["disk_read_mib"], s["disk_write_mib"] = rd // 2048, wr // 2048
    if LOCAL:
        s["cpu"] = {}   # the rehearsal's own load is not a host condition
    return s


class Sampler(threading.Thread):
    def __init__(self, path):
        super().__init__(daemon=True)
        self.fh, self.halt, self.period = open(path, "a", encoding="utf-8"), threading.Event(), 0.5 if LOCAL else 5.0
        self.write()

    def write(self):
        self.fh.write(json.dumps(sample()) + "\n")
        self.fh.flush()

    def run(self):
        while not self.halt.wait(self.period):
            self.write()


# ------------------------------------------------------------------------------------------------ one run
class Run:
    def __init__(self, ctx, unit, slot, cell, role, k, rep, gate_env):
        self.ctx, self.unit, self.slot, self.cell, self.role, self.rep = ctx, unit, slot, cell, role, rep
        self.spec = ctx["specs"][cell]
        self.study = ctx["study_of"][cell]
        self.run = f"{ctx['claim']}-{unit['id']}-{slot}-{role}{k}"
        self.tree = os.path.join(HERE, "slot", "A" if slot == "S" else slot, self.study, "repo", "experiments")
        cpus = common.SLOT_CPUS[slot]
        reps = common.N_ROUNDS
        if self.spec["kind"] == "overlay" and self.spec.get("overlay_reps"):
            reps = self.spec["overlay_reps"]
        fill = {"{rep}": str(min(rep, reps)), "{reps}": str(reps), "{run}": self.run, "{cpus}": cpus}

        def sub(text):
            for a, b in fill.items():
                text = text.replace(a, b)
            return text

        env = dict(os.environ, PATH=os.path.expanduser("~/.local/bin") + os.pathsep + os.environ.get("PATH", ""))
        for k_ in self.spec["pop"]:
            env.pop(k_, None)
        env.update({a: sub(b) for a, b in self.spec["env"].items()})
        env.update(gate_env)
        env["BENCH_LC_HOST_DIR"] = f"/var/tmp/par195-lifecycle-{'A' if slot == 'S' else slot}"   # one database folder per slot
        self.rows_file = sub(self.spec["rows"])
        argv = [sub(x) for x in self.spec["argv"]]
        self.driver_dir = sub(self.spec["driver_out_dir"]) if self.spec.get("driver_out_dir") else None
        if FAKE:
            cmd = [sys.executable, FAKE, self.tree, self.cell, slot, role, str(self.rep)] + argv
        else:
            lock = os.path.expanduser(f"~/.cache/dbbench-par195-slot{'A' if slot == 'S' else slot}.lock")
            cmd = ["taskset", "-c", cpus] + ctx["python"] + [os.path.join(HERE, "slot_runner.py"), self.tree, lock] + argv
        self.logp = os.path.join(ctx["out"], "logs", self.run + ".log")
        os.makedirs(os.path.dirname(self.logp), exist_ok=True)
        self.log = open(self.logp, "w", encoding="utf-8")
        self.log.write(f"$ {' '.join(cmd)}\n")
        self.log.flush()
        self.pidfile = os.path.join(ctx["out"], "logs", self.run + ".pid")
        env["PAR_PIDFILE"] = self.pidfile
        self.start, self.start_utc = time.time(), now_utc()
        self.proc = subprocess.Popen(cmd, cwd=self.tree, env=env, stdout=self.log, stderr=subprocess.STDOUT, start_new_session=True)
        self.gate = gate_env
        self.foreign = []

    def pid(self):
        """The runner's own pid, which its containers carry as a label (under `uv run` it is not the pid that was started)."""
        got = read(self.pidfile).strip()
        return int(got) if got.isdigit() else self.proc.pid

    def kill(self):
        owner = self.pid()
        try:
            os.killpg(self.proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        self.proc.wait()
        return remove_containers(owner)

    def finish(self, killed=False):
        """Write the run's record, copy its rows (and second-pass files) beside the claim, and say one SUMMARY line."""
        end = time.time()
        self.log.close()
        rc = self.proc.returncode
        keep = os.path.join(self.ctx["out"], "runs", self.run)
        os.makedirs(keep, exist_ok=True)
        src = os.path.join(self.tree, "results", self.rows_file)
        rows = common.read_jsonl(src)
        if rows:
            shutil.copy2(src, keep)
        if self.driver_dir:
            d = os.path.join(self.tree, "results", self.driver_dir)
            if os.path.isdir(d):
                shutil.copytree(d, os.path.join(keep, "driver_out"), dirs_exist_ok=True)
        mine = [r for r in rows if r.get("backend") == self.spec["backend"] and r.get("scale") == self.spec["scale"]]
        tail = read(self.logp)[-4000:]
        if killed:
            verdict, note = "KILLED", "filler ended when its neighbour's data run ended"
        elif rc == 0 and mine and not any(r.get("error") for r in mine):
            verdict, note = "PASS", ""
        elif rc != 0 and "-> timeout_after_" in tail:
            verdict, note = "TIMEOUT", "ended at its cap"
        else:
            verdict, note = "FAIL", "rc 0 but no clean row" if rc == 0 else (tail.strip().splitlines() or ["no output"])[-1][:160]
        rec = {"claim": self.ctx["claim"], "unit": self.unit["id"], "unit_kind": self.unit["kind"], "round": self.unit["round"], "run": self.run,
               "slot": self.slot, "cell": self.cell, "role": self.role, "rep": self.rep, "start": self.start, "end": end, "start_utc": self.start_utc,
               "rc": rc, "verdict": verdict, "note": note, "foreign_containers": self.foreign, "gate": self.gate,
               "rows": [{k: r.get(k) for k in ("run_id", "cpuset", "server_cpuset", "cpu_dma_latency_us", "cpu_dma_latency_held", "server_cmd",
                                               "host_throttled_ms", "engine_version", "server_image")} for r in mine]}
        with open(os.path.join(self.ctx["out"], "records.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec) + "\n")
        say(self.ctx["summary"], f"{verdict} {self.run} {self.cell} t={end - self.start:.0f}s gate={self.gate.get('BENCH_PRECELL_GATE_TEMP_C') or '?'}C"
                                 f"+{self.gate.get('BENCH_PRECELL_GATE_WAIT_S')}s rows={len(mine)} {note}".rstrip())
        return rec


def gate(ctx):
    env = {}
    ctx["drv"].temp_gate(env)   # the solo studies' own gate: wait for at most 70 C (cap 900 s), then go on and say so on the row
    return env


def no_gate(ctx):
    t = ctx["drv"].pkg_temp_c()
    return {"BENCH_PRECELL_GATE_TEMP_C": "" if t is None else f"{t:.1f}", "BENCH_PRECELL_GATE_WAIT_S": "0",
            "BENCH_PRECELL_GATE_OK": "true" if t is None or t <= 70 else "false", "BENCH_PRECELL_GATE_MAX_C": "70"}


def run_unit(ctx, unit):
    """Returns the records of the unit's data, anchor and solo-check runs."""
    left = containers()
    if left:
        remove_containers()
    foreign = foreign_containers()
    env = gate(ctx)
    fills, done, quick_fail = {}, [], {}
    LIVE.clear()
    for r in unit["runs"]:
        role = {"data": "data", "standin": "filler", "anchor": "anchor", "solocheck": "solocheck"}[r["role"]]
        LIVE[r["slot"]] = Run(ctx, unit, r["slot"], r["cell"], role, 0, unit["round"] or 1, env)
        LIVE[r["slot"]].foreign = foreign
    pending = {s for s, r in LIVE.items() if r.role != "filler"}
    while pending:
        time.sleep(POLL_S)
        for slot, run in list(LIVE.items()):
            if run.proc.poll() is None:
                continue
            del LIVE[slot]
            if run.role != "filler":
                pending.discard(slot)
                run.foreign += foreign_containers()
                done.append(run.finish())
                rec = done[-1]
            else:
                rec = run.finish()
            if rec["verdict"] != "PASS" and rec["end"] - rec["start"] < 20:
                quick_fail[slot] = quick_fail.get(slot, 0) + 1
            if unit["kind"] == "pair" and pending and slot not in pending and quick_fail.get(slot, 0) < 3:
                fills[slot] = fills.get(slot, 0) + 1
                LIVE[slot] = Run(ctx, unit, slot, run.cell, "filler", fills[slot], run.rep, no_gate(ctx))
    for slot, run in list(LIVE.items()):   # only fillers are left
        finished = run.proc.poll() is not None
        left = run.kill()
        run.finish(killed=not finished)
        if left:
            say(ctx["summary"], f"# containers of {run.run} could not be removed: {left}")
        del LIVE[slot]
    return done


def topup_units(ctx, label):
    """One unit per data or anchor run of the schedule that still has no readable record: the cell in its own slot, its partner as a stand-in."""
    recs = common.records(HERE)
    ok = common.counted(recs, common.samples_by_claim(recs))
    units = []
    for claim, body in ctx["schedule"]["claims"].items():
        if not claim.startswith("q"):
            continue
        for u in body["units"]:
            for r in u["runs"]:
                if r["role"] == "standin" or (r["cell"], r["role"], u["round"]) in ok:
                    continue
                runs = [r] + [dict(x, role="standin") for x in u["runs"] if x["slot"] != r["slot"]]
                units.append({"id": f"{label}{u['id']}{r['slot']}", "kind": u["kind"], "round": u["round"], "runs": runs})
    return units


def main():
    label = os.environ.get("OUT", "")
    m = OUT_RE.match(label)
    if not m:
        print(f"OUT must be m1, q01.., t1 or t2, with an optional -r2 (got {label!r})", file=sys.stderr)
        return 2
    claim = m.group(1)
    out = os.path.join(HERE, label)
    os.makedirs(out, exist_ok=True)
    summary = open(os.path.join(out, "SUMMARY.txt"), "a", encoding="utf-8")
    schedule = json.load(open(os.path.join(HERE, "schedule.json"), encoding="utf-8"))
    say(summary, f"# parallel pass, claim {label}, started {now_utc()}, schedule seed {schedule['seed']}, local {LOCAL}")

    sys.path.insert(0, os.path.join(HERE, "src", "b5"))
    import cell_driver as drv   # noqa: E402  (the rerun study's driver: lane checks, the gate)
    python = [sys.executable] if LOCAL else ["python3"]
    probe = 'import sys; sys.path.insert(0, "src/b5/repo/experiments"); import make_2611_stages'
    if not LOCAL and subprocess.run(["python3", "-c", probe], cwd=HERE, capture_output=True).returncode != 0:
        python = ["uv", "run", "--no-project", "python"]
    ctx = {"claim": label, "out": out, "summary": summary, "schedule": schedule, "drv": drv, "python": python, "specs": {}, "study_of": {}}

    facts = drv.lane_facts(LOCAL)
    json.dump(facts, open(os.path.join(out, "lane-check.json"), "w"), indent=1)
    say(summary, f"# lane {facts['lane']} cpus {facts['cpus']} allowed {facts['allowed']} governor {facts['governor']} package {facts['temp_c']} C "
                 f"idle hold {os.environ.get('BENCH_CPU_DMA_LATENCY_US')}")
    bad = drv.refusals(facts, "s", {"solo"})
    held = None
    if not bad and not LOCAL:
        fc = drv.busy_cores(set(drv.cpu_list(facts["cpus"])), 5)
        say(summary, f"# foreign CPU on the lane's cores before the start: {fc:.2f} cores")
        if drv.cpu_list(facts["cpus"]) != list(range(12)):
            bad.append(f"the lane's cpus are {facts['cpus']}, the slots need 0-11")
        if fc > drv.FOREIGN_MAX_CORES:
            bad.append(f"the lane is not clean: {fc:.2f} cores of foreign CPU")
        try:
            sys.path.insert(0, os.path.join(HERE, "src", "b5", "repo", "experiments"))
            import runner   # noqa: E402
            held = runner.acquire_host_lock()   # the host's real lock, kept to the end: no other runner starts beside the two slots
        except SystemExit as e:
            bad.append(str(e))
    if bad:
        for b in bad:
            say(summary, f"REFUSED {b}")
        return 5

    used = STUDIES
    for study in used:
        src = os.path.join(HERE, "src", study)
        if not LOCAL:
            rc = subprocess.run(python + [os.path.join(HERE, "cellspec.py"), src, "--verify", os.path.join(out, "pre", study)]).returncode
            say(summary, f"{'PASS' if rc == 0 else 'FAIL'} pre/{study} release pair, guards, images, version pins (pre/{study}/SUMMARY.txt)")
            if rc != 0:
                return 4
        spec_file = os.path.join(out, f"specs-{study}.json")
        r = subprocess.run(python + [os.path.join(HERE, "cellspec.py"), src, "--specs", spec_file], capture_output=True, text=True)
        if r.returncode != 0:
            say(summary, f"FAIL pre/{study} cell specs: {(r.stdout + r.stderr)[-400:]}")
            return 4
        for cell, spec in json.load(open(spec_file, encoding="utf-8")).items():
            if not spec["censored"]:
                ctx["specs"][cell] = spec
                ctx["study_of"][cell] = study

    recs = common.records(HERE)
    if claim != "m1" and common.stop_rule_tripped(recs, common.samples_by_claim(recs)):
        n, hot = common.throttle_state(recs, common.samples_by_claim(recs))
        say(summary, f"RESULT STOP throttle stop rule: {hot} of {n} data runs throttled for more than {common.THROTTLE_SHARE:.0%} of their wall time")
        return 8
    units = topup_units(ctx, claim) if claim.startswith("t") else schedule["claims"][claim]["units"]
    missing = sorted({r["cell"] for u in units for r in u["runs"]} - set(ctx["specs"]))
    if missing:
        say(summary, f"FAIL pre/cells the schedule names that no study builds: {missing}")
        return 4
    done_before = {(r["unit"], r["slot"]) for r in recs if r["role"] != "filler" and r["claim"].split("-")[0] == claim}
    sampler = Sampler(os.path.join(out, "samples.jsonl"))
    sampler.start()

    def stop(signum, _frame):
        say(summary, f"RESULT FAIL signal {signum}: killing the running cells and removing their containers")
        for run in list(LIVE.values()):
            run.kill()
        sys.exit(124)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    got = []
    for i, unit in enumerate(units, 1):
        if all((unit["id"], r["slot"]) in done_before for r in unit["runs"] if r["role"] != "standin"):
            say(summary, f"# unit {unit['id']} has its records from an earlier start of this claim: skipped")
            continue
        say(summary, f"# unit {unit['id']} ({i}/{len(units)}) {unit['kind']} round {unit['round']}")
        got += run_unit(ctx, unit)
    left = remove_containers()
    sampler.write()
    sampler.halt.set()
    if held:
        for fh in held:
            fh.close()
    fails = sum(r["verdict"] == "FAIL" for r in got)
    caps = sum(r["verdict"] == "TIMEOUT" for r in got)
    say(summary, f"RESULT {'PASS' if not fails and not caps and not left else 'FAIL'} runs={len(got)} fail={fails} timeout={caps} containers_left={len(left)}")
    shutil.copy2(os.path.join(out, "SUMMARY.txt"), os.path.join(out, "analysis.txt"))
    return 6 if fails or left else 7 if caps else 0


if __name__ == "__main__":
    sys.exit(main())
