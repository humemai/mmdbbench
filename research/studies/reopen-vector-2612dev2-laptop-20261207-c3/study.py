#!/usr/bin/env python3
"""study.py: the orchestration of a bindings study kit (the same file in every such kit; what differs is plan.py). run_ab.sh is the only caller.

  study.py label LABEL            print "STUDY OUTNAME NIGHT NIGHTS" for a queue label, exit 2 for an unknown one
  study.py run STUDY OUTDIR       build or verify the templates, run the rounds, score
  study.py trees                  verify the unzipped wheels against the tree hashes of the pins (exit 4 when one differs)
  study.py noise-fresh            exit 0 when the laptop's interference sampler wrote a sample in the last 60 s
  study.py confined | widened | other-confine     the desktop confinement checks

A unit-round is every arm of one unit, REPS fresh processes per arm back to back, the arm order "ABZ" rotated by round // 2 places and
reversed on odd rounds. Before each process the package must be at most KIT_GATE_C (after the first process of a unit-round: also at
most 2 C above that process's start), after at most KIT_GATE_CAP_S of waiting. All units advance together: rounds 0 to BASE - 1, then 2
more for every unit with a WEAK gating figure, up to CAP rounds. No unit-round starts when it is not expected to end before
KIT_DEADLINE; a study that is not complete then is PARTIAL and the next label goes on with it.
Exit: 0 read, 3 not every figure read, 4 identity failure, 6 a unit stopped on failed runs, 7 partial (queue the next label).
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan  # noqa: E402

ARMS = "ABZ"
WHEEL_OF = {"A": "native", "B": "jvm", "Z": "native"}
DESKTOP = ("code", "chrome", "claude")
KEEP = re.compile(r"^(RESULT|CHECK|INFO|TEMPLATE) |^Traceback|^[A-Za-z_.]*(Error|Exception)|AssertionError")


def dry():
    return os.environ.get("KIT_DRYRUN") == "1"


def read_text(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def write_json(path, obj):
    with open(path + ".new", "w") as f:
        json.dump(obj, f, indent=1)
    os.replace(path + ".new", path)


def tree_hash(root):
    """sha256 over "sha256  relative path" of every file but compiled Python, in path order."""
    files = []
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        files += [os.path.relpath(os.path.join(base, n), root) for n in names if not n.endswith(".pyc")]
    total = hashlib.sha256()
    for rel in sorted(files):
        h = hashlib.sha256()
        with open(os.path.join(root, rel), "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        total.update(f"{h.hexdigest()}  {rel}\n".encode())
    return total.hexdigest()


def tree_of(wheel):
    """The unzipped wheel ("native" or "jvm"): <KIT_TREES>/<wheel>."""
    return os.path.join(os.path.expanduser(os.environ["KIT_TREES"]), wheel)


def check_trees():
    bad = 0
    for wheel in ("native", "jvm"):
        got = tree_hash(tree_of(wheel))
        want = os.environ[f"KIT_{wheel.upper()}_TREE_SHA256"]
        print(f"tree {wheel} {got} {'ok' if got == want else 'DIFFERS from ' + want}")
        bad += got != want
    return 4 if bad else 0


# ---------------------------------------------------------------- host checks
def temp_c():
    base = "/sys/class/hwmon"
    for h in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        if read_text(f"{base}/{h}/name") == "coretemp":
            v = read_text(f"{base}/{h}/temp1_input")
            return int(v) / 1000.0 if v else -1.0
    return -1.0


def throttle_ms(cpus):
    total = 0
    for cpu in cpus:
        v = read_text(f"/sys/devices/system/cpu/cpu{cpu}/thermal_throttle/core_throttle_total_time_ms")
        if not v:
            return None
        total += int(v)
    return total


def noise_fresh():
    path = os.path.expanduser(os.environ["KIT_NOISE"])
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 65536))
            last = f.read().splitlines()[-1]
        age = time.time() - json.loads(last)["ts"]
    except (OSError, ValueError, KeyError, IndexError) as e:
        print(f"noise sampler: cannot read {path}: {type(e).__name__}")
        return 1
    print(f"noise sampler: last sample {age:.0f} s ago")
    return 0 if age < 60 else 1


def my_procs():
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            if os.stat(f"/proc/{name}").st_uid != os.getuid():
                continue
        except OSError:
            continue
        yield int(name)


def desktop_outside():
    """(processes, threads that may run outside cores 0-3) of the editor, browser and agent processes."""
    procs = outside = 0
    for pid in my_procs():
        if read_text(f"/proc/{pid}/comm") not in DESKTOP:
            continue
        procs += 1
        try:
            tids = os.listdir(f"/proc/{pid}/task")
        except OSError:
            continue
        for tid in tids:
            try:
                outside += not os.sched_getaffinity(int(tid)) <= {0, 1, 2, 3}
            except OSError:
                pass
    return procs, outside


def confined():
    t0 = time.time()
    while True:
        procs, outside = desktop_outside()
        if not outside or time.time() - t0 > 90:
            break
        time.sleep(1)
    print(f"desktop: {procs} processes, {outside} threads outside cores 0-3 after {time.time() - t0:.0f} s")
    return 1 if outside else 0


def other_confine():
    for pid in my_procs():
        if pid == os.getpid():
            continue
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                words = f.read().split(b"\0")
        except OSError:
            continue
        if b"controlplane.worker.lanes.confine" in words and b"--apply" in words:
            print(f"a desktop confinement is already running (pid {pid})")
            return 1
    return 0


# ---------------------------------------------------------------- processes
def uv_python(wheel):
    """The interpreter command of one wheel: only the JVM arm gets JPype."""
    argv = ["uv", "run", "--no-project", "--quiet", "--python", os.environ["KIT_PYTHON"]]
    for spec in os.environ["KIT_DEPS"].split():
        argv += ["--with", spec]
    if wheel == "jvm":
        argv += ["--with", os.environ["KIT_DEPS_JVM"]]
    return argv + ["python", "-I", "-B"]


def cell_env(wheel, heap=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("ARCADEDB_") and k != "PYTHONPATH"}
    env["CELL_TREE"] = tree_of(wheel)
    heap = heap or os.environ.get("KIT_HEAP")  # the same explicit maximum heap for both wheels in every run (a sweep run passes its own)
    half_mib = int(next(x for x in open("/proc/meminfo") if x.startswith("MemTotal")).split()[1]) // 2048
    if dry():
        heap = heap or os.environ.get("KIT_DRY_HEAP", "2g")
    if wheel == "native":
        # KIT_HEAP (config.env) is the heap of every run; without it the wheel's default, half of the memory the process sees, would be written out
        env["ARCADEDB_NATIVE_ISOLATE_ARGS"] = f"-Xmx{heap}" if heap else f"-Xmx{half_mib}m"
    elif heap:
        env["ARCADEDB_JVM_ARGS"] = f"-Xmx{heap}"
    return env


def gate(first_start):
    limit, cap = float(os.environ["KIT_GATE_C"]), float(os.environ["KIT_GATE_CAP_S"])
    if first_start is not None:
        limit = min(limit, first_start + 2.0)
    t0 = time.time()
    while not dry() and temp_c() > limit and time.time() - t0 < cap:
        time.sleep(2)
    return time.time() - t0


# ---------------------------------------------------------------- templates (untimed, built once per pinned native wheel)
def template_root():
    return os.path.join(os.path.expanduser(os.environ["KIT_WORK"]), "templates", f"{os.environ['KIT_NATIVE_TREE_SHA256'][:12]}-{os.environ['KIT_SCALE']}")


def template_state(shape):
    base = os.path.join(template_root(), shape)
    state = {"db": tree_hash(base)}
    for aux in plan.template_aux(shape):
        with open(os.path.join(template_root(), aux), "rb") as f:
            state[aux] = hashlib.sha256(f.read()).hexdigest()
    return state


def templates(shapes, outdir):
    root = template_root()
    os.makedirs(root, exist_ok=True)
    seen = {}
    for shape in shapes:
        final, manifest = os.path.join(root, shape), os.path.join(root, f"{shape}.manifest.json")
        if not os.path.exists(manifest):
            tmp = final + ".tmp"
            shutil.rmtree(tmp, ignore_errors=True)
            shutil.rmtree(final, ignore_errors=True)
            t0 = time.time()
            env = cell_env("native")
            env.update(plan.scale_env(os.environ["KIT_SCALE"]))
            p = subprocess.run(uv_python("native") + [os.path.join(HERE, plan.TEMPLATE_SCRIPT), shape, tmp, root], cwd=root, env=env,
                               capture_output=True, text=True, errors="replace", timeout=float(os.environ["KIT_TEMPLATE_TIMEOUT_S"]))
            with open(os.path.join(root, f"{shape}.build.log"), "w") as f:
                f.write(p.stdout + p.stderr)
            if f"TEMPLATE ok {shape}" not in p.stdout.splitlines():
                print(f"template {shape}: the build failed, rc {p.returncode} (see {root}/{shape}.build.log)\n{(p.stdout + p.stderr)[-3000:]}", flush=True)
                return None
            os.replace(tmp, final)
            write_json(manifest, template_state(shape))
            print(f"{time.strftime('%F %T')} template {shape} built in {time.time() - t0:.0f} s", flush=True)
        with open(manifest) as f:
            want = json.load(f)
        if template_state(shape) != want:
            print(f"template {shape} differs from its manifest: stop", flush=True)
            return None
        seen[shape] = want
    record = os.path.join(outdir, "templates.json")
    old = json.loads(read_text(record) or "{}")
    if any(old.get(s) not in (None, v) for s, v in seen.items()):
        print(f"{outdir} was started on other templates (see {record}): stop", flush=True)
        return None
    old.update(seen)
    write_json(record, old)
    return root


# ---------------------------------------------------------------- one process
def cell(outdir, tpl, unit, arm, tag, first_start, side=None):
    """One fresh process of cell.py on a fresh copy of the unit's template. Writes <tag>.txt and <tag>.meta; returns (ok, start temperature)."""
    wheel = WHEEL_OF[arm]
    work = os.path.join(os.path.expanduser(os.environ["KIT_WORK"]), "run", f"{unit}.{arm}")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(os.path.join(work, "log"))
    subprocess.run(["cp", "-a", os.path.join(tpl, plan.SHAPE_OF[unit]), os.path.join(work, "db")], check=True)
    env = cell_env(wheel, side)
    env.update(plan.scale_env(os.environ["KIT_SCALE"]))
    env.update(plan.cell_env(unit, os.environ["KIT_STUDY"]))
    env.update(CELL_DB=os.path.join(work, "db"), CELL_TEMPLATES=tpl, CELL_BACKEND=wheel, ARCADEDB_LOG_DIR=os.path.join(work, "log"))
    os.sync()
    waited = gate(first_start)
    cpus = sorted(os.sched_getaffinity(0))
    meta = {"pkg_c": temp_c(), "load1": os.getloadavg()[0], "gate_wait_s": waited, "ncores": len(cpus), "cpus": cpus, "arm": arm, "wheel": wheel}
    th0 = throttle_ms(cpus)
    meta["t0"] = time.time()
    try:
        p = subprocess.run(uv_python(wheel) + [os.path.join(HERE, "cell.py"), unit, arm], cwd=work, env=env, capture_output=True, text=True,
                           errors="replace", timeout=float(os.environ["KIT_CELL_TIMEOUT_S"]))
        rc, out = p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired:
        rc, out = 124, "TimeoutError: the cell timeout"
    meta["t1"] = time.time()
    th1 = throttle_ms(cpus)
    meta.update(rc=rc, throttle_read=th0 is not None and th1 is not None, throttle_ms=0 if th0 is None or th1 is None else th1 - th0)
    ok = rc == 0 and re.search(rf"^CHECK ok {unit}\s*$", out, re.M) is not None
    kept = [x for x in out.splitlines() if KEEP.search(x)]
    if not ok:
        kept += ["INFO tail " + x for x in out.splitlines()[-30:]]
    with open(tag + ".txt", "w") as f:
        f.write("\n".join(kept) + f"\nINFO exit_code={rc}\n")
    write_json(tag + ".meta", meta)
    shutil.rmtree(work, ignore_errors=True)
    return ok, meta["pkg_c"]


def unit_round(outdir, tpl, unit, k, streak):
    """Every arm of one unit once (REPS processes each). Returns why the unit must stop, or None."""
    shift = (k // 2) % len(ARMS)
    order = ARMS[shift:] + ARMS[:shift]
    if k % 2:
        order = order[::-1]
    first_start = None
    t0 = time.time()
    for arm in order:
        for rep in range(plan.reps(unit)):
            tag = os.path.join(outdir, "ab", f"{unit}.{arm}.{k}.{rep}")
            ok, start = cell(outdir, tpl, unit, arm, tag, first_start)
            if first_start is None:
                first_start = start
            streak[unit] = 0 if ok else streak.get(unit, 0) + 1
            print(f"{time.strftime('%F %T')} {unit} r{k:02d} {arm} rep {rep} start {start:.0f} C {'ok' if ok else 'FAILED (see ' + tag + '.txt)'}", flush=True)
            if not ok and k == 0:
                return "a run of round 0 failed its checks"
            if streak[unit] >= 3:
                return "three failed runs in a row"
    for tag_name, arm, heap in plan.sidecars(unit, k):
        tag = os.path.join(outdir, "side", tag_name)
        if not os.path.exists(tag + ".meta"):
            ok, _ = cell(outdir, tpl, unit, arm, tag, None, side=heap)
            print(f"{time.strftime('%F %T')} sidecar {tag_name} {'ok' if ok else 'not ok'}", flush=True)
    open(os.path.join(outdir, "units", f"{unit}.r{k:02d}.done"), "w").close()
    print(f"unit {unit} round {k} took {time.time() - t0:.0f} s", flush=True)
    return None


def sweep(outdir):
    """Delete the files of every unit-round that did not finish (a stop, a crash, a time limit)."""
    for name in os.listdir(os.path.join(outdir, "ab")):
        p = name.split(".")
        if len(p) >= 5 and p[2].isdigit() and not os.path.exists(os.path.join(outdir, "units", f"{p[0]}.r{int(p[2]):02d}.done")):
            os.remove(os.path.join(outdir, "ab", name))


def score(study, outdir, final):
    env = dict(os.environ, KIT_FINAL="1" if final else "0")
    p = subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "score.py"), study, outdir], capture_output=True, text=True, env=env)
    if p.returncode not in (0, 3):
        sys.stderr.write(p.stdout + p.stderr)
        raise SystemExit(1)
    with open(os.path.join(outdir, "analysis.txt"), "w") as f:
        f.write(p.stdout)
    with open(os.path.join(outdir, "verdict.json")) as f:
        return json.load(f)


def run(study, outdir):
    outdir = os.path.abspath(outdir)
    os.environ["KIT_STUDY"] = study
    for sub in ("ab", "side", "units"):
        os.makedirs(os.path.join(outdir, sub), exist_ok=True)
    smoke = study == "smoke"
    units = list(plan.units(study))
    not_run = []
    if not smoke:
        root, kit = os.environ["KIT_ROOT"], os.environ["KIT_SHA"]
        passed = [u for u in units if any(read_text(os.path.join(root, d, f"PASS-{u}")) == kit for d in ("smoke", "smoke2", "smoke3"))]
        not_run = [u for u in units if u not in passed]
        for u in not_run:
            print(f"unit {u} is not run: its rehearsal did not pass with this kit", flush=True)
        units = passed
    write_json(os.path.join(outdir, "not-run.json"), not_run)
    if not units:
        print("stop: no unit of this study has a passed rehearsal", flush=True)
        return 4
    sweep(outdir)
    tpl = templates(sorted({plan.SHAPE_OF[u] for u in units}), outdir)
    if tpl is None:
        return 6
    base = int(os.environ["KIT_SMOKE_ROUNDS"]) if smoke else int(os.environ["KIT_ROUNDS"])
    cap = base if smoke else int(os.environ["KIT_MAXR"])
    deadline = float(os.environ.get("KIT_DEADLINE") or 0)
    state = os.path.join(outdir, "extension.json")
    extended = json.loads(read_text(state) or "{}")
    planned = {u: extended.get(u, base) for u in units}
    stopped_file = os.path.join(outdir, "stopped.json")
    stopped = json.loads(read_text(stopped_file) or "{}")
    estimate = dict(plan.FIRST_GUESS_S)
    estimate.update(json.loads(read_text(os.path.join(outdir, "estimate.json")) or "{}"))
    streak = {}
    night_over = False
    while True:
        for k in range(max(planned.values())):
            for u in units:
                if night_over or u in stopped or k >= planned[u] or os.path.exists(os.path.join(outdir, "units", f"{u}.r{k:02d}.done")):
                    continue
                if deadline and time.time() + estimate[u] > deadline:
                    night_over = True
                    print(f"the time limit of the run is reached: {u} round {k} is not expected to end before the deadline", flush=True)
                    continue
                t0 = time.time()
                why = unit_round(outdir, tpl, u, k, streak)
                if why:
                    stopped[u] = f"round {k}: {why}"
                    print(f"unit {u} stops: {stopped[u]}", flush=True)
                    write_json(stopped_file, stopped)
                    continue
                if k > 0 or not plan.sidecars(u, k):
                    estimate[u] = (time.time() - t0) * 1.2
                    write_json(os.path.join(outdir, "estimate.json"), estimate)
        write_json(stopped_file, stopped)
        if night_over:
            break
        weak = score(study, outdir, False)["weak_units"]
        more = [u for u in weak if u not in stopped and planned[u] < cap]
        if not more:
            break
        for u in more:
            planned[u] = extended[u] = min(cap, planned[u] + 2)
            print(f"unit {u} is WEAK: its rounds are raised to {planned[u]}", flush=True)
        write_json(state, extended)
    final = True
    if night_over:
        # the last declared run reads what is there; an earlier run reads nothing and hands over to the next label
        final = int(os.environ["KIT_NIGHT"]) >= int(os.environ["KIT_NIGHTS"])
        done = all(os.path.exists(os.path.join(outdir, "units", f"{u}.r{k:02d}.done")) for u in units if u not in stopped for k in range(base))
        if done and not score(study, outdir, False)["weak_units"]:
            final = True
    v = score(study, outdir, final)
    if any("identity" in w for why in v["invalid_units"].values() for w in why):
        return 4
    if not final:
        return 7
    if stopped:
        return 6
    return 0 if v["decision"] == "READ" else 3


def label(text):
    m = re.fullmatch(r"(smoke[23]?)|([a-z]+)(-r2)?-n([1-9])", text)
    if m and m.group(1):
        print("smoke", m.group(1), 1, 1)
        return 0
    if m and m.group(2) in plan.NIGHTS and int(m.group(4)) <= plan.NIGHTS[m.group(2)]:
        print(m.group(2), m.group(2) + (m.group(3) or ""), m.group(4), plan.NIGHTS[m.group(2)])
        return 0
    names = ", ".join(f"{s}-n1..n{n} (rerun: {s}-r2-n1..n{n})" for s, n in plan.NIGHTS.items())
    print(f"OUT must be smoke, smoke2, smoke3, {names}; got '{text}'", file=sys.stderr)
    return 2


def main():
    what = sys.argv[1]
    if what == "label":
        return label(sys.argv[2])
    if what == "run":
        return run(sys.argv[2], sys.argv[3])
    if what == "trees":
        return check_trees()
    if what == "noise-fresh":
        return noise_fresh()
    if what == "confined":
        return confined()
    if what == "widened":
        print("desktop: %d processes, %d threads may run outside cores 0-3" % desktop_outside())
        return 0
    if what == "other-confine":
        return other_confine()
    raise SystemExit(f"unknown command {what}")


if __name__ == "__main__":
    sys.exit(main())
