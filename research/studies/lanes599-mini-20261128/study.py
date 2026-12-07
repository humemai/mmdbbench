#!/usr/bin/env python3
"""study.py LABEL OUTDIR : the runs of the lane layout study. PREREG.md has the question, the layouts, and the rules; config.json has this host's layouts, cells, and limits.

A run measures one cell in one shape for a few seconds in every lane of one case at the same instant: `alone` (one reference lane), `aa` (the control lane alone a second
time), `layout` (every lane of one layout), and `soak` (a layout, wide, for several minutes). Every lane gets its probe processes pinned to the lane's cores. LABEL is
`smoke` (every distinct run once, short: a setup check that prints no figure) or a set of config.json (`main`, `main-b`; `-r2` for the one declared rerun).

Finished runs are kept: a restarted study skips them. report.py writes OUTDIR/analysis.txt at the end.
KIT_DRYRUN=1 replaces the probes and every host reading with made-up ones (it tests this file and report.py, it measures nothing); KIT_DRY_FAULT=throttle|noise|foreign
injects one kind of failure. Exit: 0 all planned runs are in (smoke: passed), 4 runs failed, 5 refused (the host is not as registered, or not quiet), 7 the deadline
stopped the study before the planned rounds were done (the analysis of what exists is written). Standard library only.
"""

import datetime
import hashlib
import json
import os
import random
import selectors
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import report  # noqa: E402  (the kit's own files, covered by SHA256SUMS)
import sample  # noqa: E402

DRY = os.environ.get("KIT_DRYRUN") == "1"
FAULT = os.environ.get("KIT_DRY_FAULT", "")
FAIL_STOP = 6  # this many runs in a row with a failed probe stop the study


def say(text):
    print(f"{time.strftime('%H:%M:%S')} {text}", flush=True)


def cpus(text):
    return report.cpus(text)


def procs_for(lane, shape):
    """Wide: one process per logical CPU of the lane (work that can use every core). Narrow: one process (work that cannot)."""
    return len(cpus(lane)) if shape == "wide" else 1


def round_blocks(cfg, set_name):
    """[(cell, shape, [unit, ...])] of one round of a set: the reference lanes alone, the control lane a second time, and every layout."""
    layouts = cfg["sets"][set_name]
    blocks = []
    for cell, spec in cfg["cells"].items():
        for shape in spec["shapes"]:
            used = [n for n in layouts if shape == "narrow" or any(len(cpus(x)) > 1 for x in cfg["layouts"][n]["lanes"])]
            refs = []
            for name in used:
                for ref in cfg["layouts"][name]["judged"].values():
                    if (shape == "narrow" or len(cpus(ref)) > 1) and ref not in refs:
                        refs.append(ref)
            units = [{"case": "alone", "name": r, "lanes": [r]} for r in refs]
            if cfg["aa_lane"] in refs:
                units.append({"case": "aa", "name": cfg["aa_lane"], "lanes": [cfg["aa_lane"]]})
            units += [{"case": "layout", "name": n, "lanes": cfg["layouts"][n]["lanes"]} for n in used]
            blocks.append((cell, shape, units))
    return blocks


def unit_id(unit):
    return f"r{unit['round']:02d}-{unit['cell']}-{unit['shape']}-{unit['case']}-{unit['name'].replace(',', '_')}"


def schedule(cfg, set_name):
    """The rounds of a set in the registered order: an odd round draws the cell blocks and the cases inside each block from the seed, an even round is the round before it reversed."""
    rng = random.Random(f"{cfg['seed']}-{set_name}")
    rounds, previous = [], []
    for r in range(1, cfg["rounds"] + 1):
        if r % 2 == 1:
            blocks = round_blocks(cfg, set_name)
            rng.shuffle(blocks)
            previous = []
            for cell, shape, units in blocks:
                units = list(units)
                rng.shuffle(units)
                previous += [dict(u, cell=cell, shape=shape) for u in units]
            order = previous
        else:
            order = list(reversed(previous))
        out = []
        for unit in order:
            unit = dict(unit, round=r)
            unit["id"] = unit_id(unit)
            out.append(unit)
        rounds.append(out)
    return rounds


def soak_units(cfg, set_name):
    return [
        {"case": "soak", "name": n, "lanes": cfg["layouts"][n]["lanes"], "cell": "int", "shape": "wide", "round": 0, "id": f"soak-{n}"}
        for n in cfg["sets"][set_name]
    ]


def smoke_units(cfg):
    """Every distinct run of every set once, and a short soak of every layout."""
    seen, out = set(), []
    for set_name in cfg["sets"]:
        for unit in schedule(dict(cfg, rounds=1), set_name)[0] + soak_units(cfg, set_name):
            key = (unit["cell"], unit["shape"], unit["case"], unit["name"])
            if key not in seen:
                seen.add(key)
                out.append(unit)
    return out


def command(cfg, cell, lane, seconds, binary):
    if cell == "llc":
        return [sys.executable, "-I", "-B", str(HERE / "llc.py"), "--cpus", lane, "--seconds", str(seconds)]
    return [str(binary), cell, "--cpus", lane, "--seconds", str(seconds), "--table-kib", str(cfg["cache_table_kib"]),
            "--copy-mib", str(cfg["mem_copy_mib"]), "--chase-mib", str(cfg["mem_chase_mib"])]


def read_line(stream, timeout):
    """One line of a child's pipe, or None after `timeout` seconds without one."""
    with selectors.DefaultSelector() as sel:
        sel.register(stream, selectors.EVENT_READ)
        if not sel.select(timeout):
            return None
    return stream.readline()


def gate(cfg):
    """Wait until the package is at most gate_c, for at most gate_cap_s; the run then goes on and records its start temperature."""
    began = time.monotonic()
    temp = sample.package_temp()
    while temp is not None and temp > cfg["gate_c"] and time.monotonic() - began < cfg["gate_cap_s"]:
        time.sleep(2)
        temp = sample.package_temp()
    return {"start_pkg_c": temp, "gate_wait_s": round(time.monotonic() - began, 1), "gate_ok": temp is not None and temp <= cfg["gate_c"]}


def run_unit(ctx, unit, seconds, interval):
    cfg, binary = ctx["cfg"], ctx["binary"]
    record = dict(unit, seconds=seconds, started=time.time(), **gate(cfg))
    sampling = set(cpus(cfg["sampler_cpus"]))
    children = []  # (lane, Popen)
    try:
        for lane in unit["lanes"]:
            allowed = set(cpus(lane))
            for _ in range(procs_for(lane, unit["shape"])):
                child = subprocess.Popen(
                    command(cfg, unit["cell"], lane, seconds, binary), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    text=True, bufsize=1, preexec_fn=lambda c=allowed: os.sched_setaffinity(0, c),
                )
                children.append((lane, child))
        first = [read_line(child.stderr, 180) for _, child in children]
        ready = all(line is not None and line.strip() == "ready" for line in first)
        lanes = {lane: (cpus(lane), [c.pid for name, c in children if name == lane]) for lane in unit["lanes"]}
        sampler = sample.Sampler(lanes, cpus(cfg["watched_cpus"]), interval, ctx["out"] / "samples" / f"{unit['id']}.jsonl")
        perf = sample.Perf(ctx["counters"], ctx["out"] / "perf" / f"{unit['id']}.txt", sampling)
        outputs = [None] * len(children)
        if ready:
            sampler.start()
            perf.start()
            time.sleep(0.2)  # perf has its counters open before the probes start
            for _, child in children:
                child.stdin.write("go\n")
                child.stdin.flush()
            deadline = time.monotonic() + seconds * 2 + 120
            for i, (_, child) in enumerate(children):
                outputs[i] = read_line(child.stdout, max(1, deadline - time.monotonic()))
            sampler.stop()
            sampler.mark_end()  # the probes are not reaped yet, so their CPU time can still be read
            counts = perf.stop()
            sampler.write()
            record["host"] = sampler.summary()
            record["perf"] = sample.perf_summary(counts, lanes, record["host"]["wall_s"])
        record["procs"] = []
        for i, (lane, child) in enumerate(children):
            if not ready or outputs[i] is None:
                child.kill()
            try:
                _, err = child.communicate(timeout=30)
            except subprocess.TimeoutExpired:
                child.kill()
                _, err = child.communicate()
            err = ((first[i] or "") + (err or ""))[-600:]
            try:
                out = json.loads(outputs[i]) if outputs[i] else None
            except ValueError:
                out = None
            record["procs"].append({"lane": lane, "rc": child.returncode, "out": out, "err": "" if child.returncode == 0 else err})
    finally:
        for _, child in children:
            if child.poll() is None:
                child.kill()
                child.wait()
    return record


# ---- the dry run: made-up readings, to test the orchestration and the rules of report.py ---------------------------------------------------------------------


def fake_unit(ctx, unit, seconds, interval):  # noqa: ARG001
    cfg = ctx["cfg"]
    rng = random.Random(unit["id"])
    smt = cfg.get("smt_pairs", [])
    busy = {}  # physical core -> processes placed on it, spread over a lane's cores first
    placed = []
    for lane in unit["lanes"]:
        own = cpus(lane)
        for i in range(procs_for(lane, unit["shape"])):
            physical = sorted({next((j for j, p in enumerate(smt) if c in p), 100 + c) for c in own}, key=lambda p: busy.get(p, 0))[0]
            busy[physical] = busy.get(physical, 0) + 1
            placed.append((lane, physical, own[i % len(own)]))
    procs, lanes = [], {}
    for lane, physical, cpu in placed:
        rate = 100.0 * (0.55 if cpus(lane)[0] >= cfg.get("ecore_first", 1000) else 1.0) * (0.65 if busy[physical] > 1 else 1.0)
        rate *= 1 + rng.gauss(0, 0.002 if FAULT != "noise" else 0.08)
        ratio = 1.2 * (1.12 if busy[physical] > 1 else 1.0) * (1 + rng.gauss(0, 0.002 if FAULT != "noise" else 0.08))
        out = {"cell": unit["cell"], "cpus_allowed": report.kernel_list(cpus(lane)), "rounds": 100, "elapsed_s": seconds, "rounds_per_s": rate, "ba": ratio,
               "aa": 1 + rng.gauss(0, 0.002 if FAULT != "noise" else 0.08), "aa_p10": 0.99, "aa_p90": 1.01, "a_ns": 1.0, "b_ns": ratio, "utime_s": seconds, "stime_s": 0.0,
               "maxrss_kb": 20000, "minflt": 0, "majflt": 0, "nvcsw": 1, "nivcsw": 1, "run_delay_ns": 0, "read_bytes": 0, "write_bytes": 0, "cpus_seen": str(cpu),
               "cpu_moves": 0, "partial": False}
        procs.append({"lane": lane, "rc": 0, "out": out, "err": ""})
        throttled = int(seconds * 50) if FAULT == "throttle" and len(unit["lanes"]) > 4 else 0
        lanes[lane] = {"foreign_cores": 0.9 if FAULT == "foreign" and unit["round"] == 2 else 0.01, "busy_cores": 1.0, "own_cores": 1.0, "freq_mhz_mean": 2400.0,
                       "freq_mhz_min": 2300.0, "core_ms": throttled, "package_ms": 0, "core_count": 0, "package_count": 0}
    host = {"wall_s": seconds, "samples": 3, "pkg_c_max": 60.0 + 2 * len(unit["lanes"]), "pkg_c_mean": 58.0, "core_c_max": 66.0, "core_temp_max": {}, "psi_share": {"cpu": 0.0, "memory": 0.0, "io": 0.0},
            "mem_available_min_gb": 40.0, "swap_used_mb_max": 0.0, "vm_per_s": {"pgfault": 10.0, "pgmajfault": 0.0, "pswpin": 0.0, "pswpout": 0.0}, "disk_read_mb_s": 0.0,
            "disk_write_mb_s": 0.0, "disk_busy_share": 0.0, "ctxt_per_s": 100.0, "procs_running_mean": 2.0, "cpu_busy": {}, "iowait_share_watched": 0.0, "lanes": lanes,
            "unused_watched_busy_cores": 0.01}
    return dict(unit, seconds=seconds, started=time.time(), start_pkg_c=55.0, gate_wait_s=0.0, gate_ok=True, procs=procs, host=host, perf=None)


# ---- preflight ----------------------------------------------------------------------------------------------------------------------------------------------


def refuse(out, text):
    say(f"REFUSED: {text}")
    (out / "REFUSED.txt").write_text(text + "\n")
    return None


def quiet(cfg, seconds=5):
    """Cores busy over `seconds` on the cores the study measures on (nothing of the study runs yet)."""
    a, _ = sample.cpu_times()
    time.sleep(seconds)
    b, _ = sample.cpu_times()
    return sum(b[c][0] - a[c][0] for c in cpus(cfg["watched_cpus"])) / sample.HZ / seconds


def preflight(cfg, out):
    """The host as registered, quiet, and with the C probe built. Returns the context of the runs, or None after writing REFUSED.txt."""
    env = {"started": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "dry": DRY, "kernel": os.uname().release, "host": os.uname().nodename,
           "cpus_allowed_at_start": sample.sysfile("/proc/self/status").split("Cpus_allowed_list:")[-1].split("\n")[0].strip(),
           "environment": {k: v for k, v in os.environ.items() if k.startswith(("HUMEM_HOST_", "HUMEMOPS_JOB", "KIT_"))}}
    sampling = set(cpus(cfg["sampler_cpus"]))
    binary = out / "bin" / "kprobe"
    if DRY:
        (out / "env.json").write_text(json.dumps(env, indent=1) + "\n")
        return {"cfg": cfg, "out": out, "binary": binary, "counters": False}
    watched = cpus(cfg["watched_cpus"])
    turbo = sample.sysfile("/sys/devices/system/cpu/intel_pstate/no_turbo")
    governors = sorted({sample.sysfile(f"/sys/devices/system/cpu/cpu{c}/cpufreq/scaling_governor") for c in watched})
    model = next((x.split(":", 1)[1].strip() for x in sample.sysfile("/proc/cpuinfo").splitlines() if x.startswith("model name")), "unknown")
    if cfg["cpu_model"] not in model:
        return refuse(out, f"this is not the host of the kit: {model}")
    if turbo != str(cfg["expect_no_turbo"]):
        return refuse(out, f"intel_pstate/no_turbo is {turbo}, registered {cfg['expect_no_turbo']}")
    if governors != [cfg["expect_governor"]]:
        return refuse(out, f"governor is {governors}, registered {cfg['expect_governor']}")
    os.sched_setaffinity(0, sampling)
    counters, paranoid, why = sample.perf_usable(sampling)
    say(f"perf_event_paranoid {paranoid}: {why}")
    topology = {}
    for c in watched:
        base = f"/sys/devices/system/cpu/cpu{c}"
        topology[c] = {"siblings": sample.sysfile(f"{base}/topology/thread_siblings_list"),
                       "caches": [f"L{sample.sysfile(f'{base}/cache/index{i}/level')} {sample.sysfile(f'{base}/cache/index{i}/size')} {sample.sysfile(f'{base}/cache/index{i}/shared_cpu_list')}" for i in range(4)
                                  if os.path.isdir(f"{base}/cache/index{i}")]}
    env.update(cpu_model=model, no_turbo=turbo, governor=governors, perf_event_paranoid=paranoid, counters=why, topology=topology,
               epp=sample.sysfile("/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference"), thp=sample.sysfile("/sys/kernel/mm/transparent_hugepage/enabled"),
               cpu_dma_latency_us=sample.cpu_dma_limit(), uptime_s=float(sample.sysfile("/proc/uptime").split()[0]), pkg_c=sample.package_temp(),
               desktop_confined=os.environ.get("KIT_CONFINED", "no"), python=sys.version.split()[0])
    (out / "bin").mkdir(exist_ok=True)
    flags = ["-O2", "-march=x86-64-v3", "-Wall", "-Werror"]
    built = subprocess.run(["gcc", *flags, "-o", str(binary), str(HERE / "kprobe.c")], capture_output=True, text=True, timeout=300, preexec_fn=lambda: os.nice(10))
    if built.returncode != 0:
        return refuse(out, f"kprobe.c did not compile: {built.stderr[-600:]}")
    env.update(gcc=subprocess.run(["gcc", "--version"], capture_output=True, text=True).stdout.splitlines()[0], gcc_flags=flags, kprobe_sha256=hashlib.sha256(binary.read_bytes()).hexdigest())
    available = next(int(x.split()[1]) for x in sample.sysfile("/proc/meminfo").splitlines() if x.startswith("MemAvailable:")) / 1048576
    if available < cfg["memory_gb"] + cfg["memory_floor_gb"]:
        return refuse(out, f"only {available:.1f} GB available; the study needs {cfg['memory_gb']} plus a floor of {cfg['memory_floor_gb']}")
    began = time.monotonic()
    while (busy := quiet(cfg)) > cfg["foreign_cores_limit"]:
        if time.monotonic() - began > cfg["quiet_wait_s"]:
            return refuse(out, f"the measured cores are not quiet: {busy:.2f} cores busy after {cfg['quiet_wait_s']} s of waiting (limit {cfg['foreign_cores_limit']})")
        say(f"waiting for a quiet host: {busy:.2f} cores busy on {cfg['watched_cpus']}")
        time.sleep(25)
    env["quiet_busy_cores"] = round(busy, 3)
    with open(out / "env.json", "a") as handle:  # a restarted study appends its own block
        handle.write(json.dumps(env, indent=1) + "\n")
    return {"cfg": cfg, "out": out, "binary": binary, "counters": counters}


# ---- the study ----------------------------------------------------------------------------------------------------------------------------------------------


def save(out, record):
    path = out / "units" / f"{record['id']}.json"
    path.with_suffix(".new").write_text(json.dumps(record, separators=(",", ":")) + "\n")
    path.with_suffix(".new").replace(path)


def done(out, unit):
    return (out / "units" / f"{unit['id']}.json").is_file()


def deadline_of(cfg, set_name):
    """Epoch seconds after which no round and no soak may still be running: max_h from the start, and the wall-clock stop of config.json when it lies ahead."""
    end = time.time() + cfg["max_h"][set_name] * 3600
    stop = cfg.get("stop_by", {}).get(set_name)
    if stop:
        at = datetime.datetime.fromisoformat(stop).timestamp()
        if at > time.time():
            end = min(end, at)
    return end


class Overrun(BaseException):
    """The dead-man: a run hung, or the study ran past its deadline. A lane of the host must not stay taken."""


def overrun(signum, frame):  # noqa: ARG001
    raise Overrun()


def main(argv):
    label, out = argv[0], Path(argv[1])
    cfg = json.loads((HERE / "config.json").read_text())
    smoke = label == "smoke"
    set_name = None if smoke else label.removesuffix("-r2")
    if not smoke and set_name not in cfg["sets"]:
        say(f"unknown label {label!r}: smoke, or one of {', '.join(cfg['sets'])} (each also with -r2)")
        return 2
    for sub in ("units", "samples", "perf"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    ctx = preflight(cfg, out)
    if ctx is None:
        return 5
    run = fake_unit if DRY else run_unit
    signal.signal(signal.SIGALRM, overrun)
    if smoke:
        signal.alarm(cfg["smoke_dead_man_s"])
        units = [u for u in smoke_units(cfg) if not done(out, u)]
        for unit in units:
            seconds = cfg["smoke_soak_s"] if unit["case"] == "soak" else cfg["smoke_run_s"]
            began = time.monotonic()
            record = run(ctx, unit, seconds, cfg["sample_s"])
            save(out, record)
            say(f"smoke {unit['id']} {time.monotonic() - began:.1f} s {'; '.join(report.problems(record, cfg)) or 'ok'}")
        ok = report.write_smoke(out, cfg, smoke_units(cfg), counters=ctx["counters"])
        return 0 if ok else 4
    deadline = deadline_of(cfg, set_name)
    say(f"set {set_name}: no round or soak may end after {datetime.datetime.fromtimestamp(deadline).astimezone().isoformat(timespec='minutes')}")
    rounds = schedule(cfg, set_name)
    soaks = soak_units(cfg, set_name)
    steps = [("round", r) for r in rounds[: cfg["soak_after_round"]]] + [("soak", soaks)] + [("round", r) for r in rounds[cfg["soak_after_round"]:]]
    took, failed, stopped = [], 0, ""
    if not DRY:
        signal.alarm(max(60, int(deadline - time.time()) + cfg["dead_man_margin_s"]))
    for kind, units in steps:
        pending = [u for u in units if not done(out, u)]
        if not pending:
            continue
        per_run = sum(took) / len(took) if took else cfg["unit_s_estimate"]
        need = len(pending) * (per_run if kind == "round" else cfg["soak_s"] + 90)
        if not DRY and time.time() + need * 1.05 > deadline:
            stopped = f"{'round %d' % pending[0]['round'] if kind == 'round' else 'the soaks'} needs about {need / 60:.0f} min and the deadline is nearer"
            say(f"stopping: {stopped}")
            if kind == "soak":
                continue
            break
        for unit in pending:
            began = time.monotonic()
            record = run(ctx, unit, cfg["soak_s"] if kind == "soak" else cfg["run_s"], cfg["soak_sample_s"] if kind == "soak" else cfg["sample_s"])
            save(out, record)
            if kind == "round":
                took.append(time.monotonic() - began)
            why = report.problems(record, cfg)
            broken = any(p["rc"] != 0 or p["out"] is None for p in record["procs"])
            failed = failed + 1 if broken else 0
            say(f"{unit['id']} {time.monotonic() - began:.1f} s start {record.get('start_pkg_c')} C {'; '.join(why) or 'ok'}")
            if failed >= FAIL_STOP:
                say(f"stopping: {failed} runs in a row have a failed probe")
                report.write(out, cfg, set_name, rounds, soaks, stopped="runs failed")
                return 4
    missing = [u for r in rounds for u in r if not done(out, u)] + [u for u in soaks if not done(out, u)]
    report.write(out, cfg, set_name, rounds, soaks, stopped=stopped)
    if missing:
        say(f"{len(missing)} planned runs are missing: {stopped or 'see the log'}")
        return 7 if stopped else 4
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Overrun:  # report.py OUTDIR LABEL reads the finished runs afterwards
        say("stopped by the dead-man: a run hung or the study overran its deadline; the finished runs are kept")
        sys.exit(4)
