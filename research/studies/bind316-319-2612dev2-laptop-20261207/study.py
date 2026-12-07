#!/usr/bin/env python3
"""study.py: the orchestration of the two measurements (PREREG-316.md, PREREG-319.md). run_ab.sh is the only caller.

  study.py run STUDY OUTDIR   STUDY: smoke, 316 or 319
  study.py trees              verify the unzipped wheels against the tree hashes of config.env (exit 4 when one differs)
  study.py hash DIR           print the tree hash of a folder
  study.py noise-fresh        exit 0 when the laptop's interference sampler wrote a sample in the last 60 s
  study.py confined           wait until every thread of the editor, browser and agent processes is on cores 0-3 (exit 1 after 90 s)
  study.py widened            print how many of those threads may run outside cores 0-3 (information, after the release)
  study.py other-confine      exit 0 when no process is running the desktop confinement, 1 when one is

A unit is one set of cells run by the arms A, B and Z back to back, one fresh process each, the order rotated by round // 2 places and
reversed on odd rounds. Before each run the package must be at most KIT_GATE_C (after the first arm of a round: also at most 2 C above
that arm's start), waiting at most KIT_GATE_CAP_S. Rounds 0 to KIT_ROUNDS - 1, then 2 more for a unit while the scorer says WEAK, up
to KIT_MAXR rounds. No round starts when it is not expected to end before KIT_DEADLINE.
Exit: 0 scored, 3 INVALID or WEAK, 4 identity failure, 6 a failed cell or a wrong answer.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ARMS = "ABZ"
UNITS = {"316": ["d316"], "319": ["n100", "n1m", "j1m"]}
UNITS["smoke"] = UNITS["316"] + UNITS["319"]
JVM_UNITS = ("j1m",)
# first guess of one round in seconds, replaced by the measured time of the unit's last round
FIRST_GUESS = {"d316": 240, "n100": 240, "n1m": 300, "j1m": 360}
DESKTOP = ("code", "chrome", "claude")


def env_int(name):
    return int(os.environ[name])


def dry():
    return os.environ.get("KIT_DRYRUN") == "1"


def read_text(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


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


def released(unit, arm):
    """True when the arm runs the released wheel (A of the pins KIT_A_*): arms A and Z of the vertex units. Arm B and every arm of d316 run the wheel of KIT_*."""
    return unit != "d316" and arm != "B"


def tree_dir(is_released, wheel):
    """The unzipped wheel ("native" or "jvm"): <KIT_A_TREES>/<wheel> for the released one, <KIT_TREES>/<wheel> for the other."""
    return os.path.join(os.path.expanduser(os.environ["KIT_A_TREES" if is_released else "KIT_TREES"]), wheel)


def tree_of(unit, arm):
    """The unzipped wheel of one arm of one unit."""
    if dry():
        return os.path.join(HERE, "standin")
    return tree_dir(released(unit, arm), "jvm" if unit in JVM_UNITS else "native")


def engine_prefix(unit, arm):
    """The engine every cell of this arm must report (the released wheel and the other one are different builds)."""
    return os.environ["KIT_A_ENGINE_PREFIX" if released(unit, arm) else "KIT_ENGINE_PREFIX"]


def check_trees():
    bad = 0
    for side, is_released in (("A", True), ("B", False)):
        for wheel in ("native", "jvm"):
            got = tree_hash(tree_dir(is_released, wheel))
            want = os.environ[f"KIT_{'A_' if is_released else ''}{wheel.upper()}_TREE_SHA256"]
            print(f"tree {side} {wheel} {got} {'ok' if got == want else 'DIFFERS from ' + want}")
            bad += got != want
    return 4 if bad else 0


def temp_c():
    base = "/sys/class/hwmon"
    for h in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        if read_text(f"{base}/{h}/name") == "coretemp":
            v = read_text(f"{base}/{h}/temp1_input")
            return int(v) / 1000.0 if v else -1.0
    return -1.0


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


def gate(first_start):
    limit, cap = float(os.environ["KIT_GATE_C"]), float(os.environ["KIT_GATE_CAP_S"])
    if first_start is not None:
        limit = min(limit, first_start + 2.0)
    t0 = time.time()
    while not dry() and temp_c() > limit and time.time() - t0 < cap:
        time.sleep(2)
    return time.time() - t0


def cell(outdir, unit, arm, tag):
    """One fresh process of cell.py on a new work folder."""
    work = os.path.join(outdir, "db", tag)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(os.path.join(work, "log"))
    env = {k: v for k, v in os.environ.items() if not k.startswith("ARCADEDB_")}
    env["ARCADEDB_LOG_DIR"] = os.path.join(work, "log")
    if unit in JVM_UNITS:
        env["ARCADEDB_JVM_ARGS"] = f"-Xmx{os.environ['KIT_HEAP']}"
    else:
        env["ARCADEDB_NATIVE_ISOLATE_ARGS"] = f"-Xmx{os.environ['KIT_HEAP']}"
    if dry():
        env["KIT_STANDIN"] = f"{unit} {arm}"
    os.sync()
    meta = {"pkg_c": temp_c(), "load1": os.getloadavg()[0], "start": time.time()}
    try:
        p = subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "cell.py"), unit, arm, tree_of(unit, arm), work], cwd=work, env=env,
                           capture_output=True, text=True, errors="replace", timeout=float(os.environ["KIT_CELL_TIMEOUT_S"]))
        rc, out, err = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        rc, out, err = 124, "", "cell timeout"
    meta["end"] = time.time()
    found = [x[x.index("RESULT_JSON ") + 12:] for x in out.splitlines() if "RESULT_JSON " in x]
    try:
        res = json.loads(found[-1]) if found else {"ok": False, "error": f"no result, rc {rc}", "figs": {}}
    except ValueError:
        res = {"ok": False, "error": "the result line does not parse", "figs": {}}
    if rc != 0:
        res["ok"] = False
        res.setdefault("error", f"exit status {rc}")
    res.update(meta=meta, rc=rc)
    if not res["ok"] or any(f.get("digest_bad") for f in res["figs"].values()):
        res["stderr_tail"] = (err or out)[-3000:]
    shutil.rmtree(work, ignore_errors=True)
    return res


def write_json(path, obj):
    with open(path + ".new", "w") as f:
        json.dump(obj, f)
    os.replace(path + ".new", path)


def score(study, outdir):
    p = subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "score.py"), study, outdir], capture_output=True, text=True)
    if p.returncode not in (0, 3):
        sys.stderr.write(p.stdout + p.stderr)
        raise SystemExit(1)
    with open(os.path.join(outdir, "analysis.txt"), "w") as f:
        f.write(p.stdout)
    with open(os.path.join(outdir, "verdict.json")) as f:
        return json.load(f)


def run(study, outdir):
    outdir = os.path.abspath(outdir)
    raw = os.path.join(outdir, "raw")
    os.makedirs(raw, exist_ok=True)
    smoke = study == "smoke"
    units = list(UNITS[study])
    if not smoke:
        kit = os.environ["KIT_SHA"]
        passed = [u for u in units if any(read_text(os.path.join(os.environ["KIT_ROOT"], d, f"PASS-{u}")) == kit for d in ("smoke", "smoke2", "smoke3"))]
        for u in units:
            if u not in passed:
                print(f"unit {u} is not run: its rehearsal did not pass with this kit", flush=True)
        write_json(os.path.join(outdir, "not-run.json"), [u for u in units if u not in passed])
        units = passed
        if not units:
            print("stop: no unit of this study has a passed rehearsal", flush=True)
            return 4
    base = 2 if smoke else env_int("KIT_ROUNDS")
    cap = 2 if smoke else env_int("KIT_MAXR")
    deadline = float(os.environ.get("KIT_DEADLINE") or 0)
    state = os.path.join(outdir, "extension.json")
    extended = json.loads(read_text(state) or "{}")
    planned = {u: extended.get(u, base) for u in units}
    estimate = dict(FIRST_GUESS)
    streak = {u: 0 for u in units}
    stopped = {}
    # one unit after the other: a unit finishes its rounds, with its top-ups, before the next one starts
    for u in units:
        r = 0
        while r < planned[u] and u not in stopped:
            done = os.path.join(raw, f"{u}.r{r:02d}.done")
            if not os.path.exists(done):
                if deadline and time.time() + estimate[u] > deadline:
                    stopped[u] = f"the deadline: round {r} was not expected to end before it"
                    break
                shift = (r // 2) % len(ARMS)
                order = ARMS[shift:] + ARMS[:shift]
                if r % 2:
                    order = order[::-1]
                u0 = time.time()
                first_start = None
                for arm in order:
                    waited = gate(first_start)
                    rec = cell(outdir, u, arm, f"{u}.{arm}")
                    if first_start is None:
                        first_start = rec["meta"]["pkg_c"]
                    rec.update(round=r, order=order, gate_wait_s=waited)
                    write_json(os.path.join(raw, f"{u}.{arm}.{r:02d}.json"), rec)
                    wrong = [m for f in rec["figs"].values() for m in f.get("digest_bad", [])]
                    failed = not rec["ok"] or bool(wrong)
                    streak[u] = streak[u] + 1 if failed else 0
                    times = " ".join(f"{k} {f['wall_s']:.2f}s" for k, f in rec["figs"].items())
                    print(f"{time.strftime('%F %T')} {u} r{r:02d} {arm} {times} start {rec['meta']['pkg_c']:.0f} C waited {waited:.0f} s {'FAILED' if failed else 'ok'}", flush=True)
                    if failed:
                        print(f"  {rec.get('error', '')} {'; '.join(wrong[:3])}\n{rec.get('stderr_tail', '')}", flush=True)
                    identity = rec.get("identity")
                    if identity is not None and (not identity["from_tree"] or not identity["engine"].startswith(engine_prefix(u, arm))):
                        stopped[u] = f"identity: {identity}"
                    if streak[u] >= 3:
                        stopped[u] = "three failed cells in a row"
                    if u in stopped:
                        print(f"unit {u} stops: {stopped[u]}", flush=True)
                        break
                if u in stopped:
                    break
                estimate[u] = (time.time() - u0) * 1.2
                open(done, "w").close()
                print(f"unit {u} round {r} took {time.time() - u0:.0f} s", flush=True)
            r += 1
            if r == planned[u] and r < cap and u in score(study, outdir)["weak_units"]:
                planned[u] = extended[u] = min(cap, r + 2)
                write_json(state, extended)
                print(f"unit {u} is WEAK: its rounds are raised to {planned[u]}", flush=True)
    write_json(os.path.join(outdir, "stopped.json"), stopped)
    v = score(study, outdir)
    if any(s.startswith("identity") for s in stopped.values()):
        return 4
    if v["failed_cells"]:
        return 6
    return 3 if v["decision"] != "READ" else 0


def main():
    what = sys.argv[1]
    if what == "run":
        return run(sys.argv[2], sys.argv[3])
    if what == "trees":
        return check_trees()
    if what == "hash":
        print(tree_hash(sys.argv[2]))
        return 0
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
