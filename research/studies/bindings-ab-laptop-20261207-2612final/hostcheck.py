#!/usr/bin/env python3
"""hostcheck.py: the host and wheel checks of the kit (functions copied unchanged from study.py of ../reopen-first-query-2612dev2-laptop-20261205). run_ab.sh is the only caller.

  hostcheck.py trees          verify the unzipped wheels against the tree hashes of the pins (exit 4 when one differs)
  hostcheck.py noise-fresh    exit 0 when the laptop's interference sampler wrote a sample in the last 60 s
  hostcheck.py confined | widened | other-confine     the desktop confinement checks
  hostcheck.py smokecheck OUT PAIRS RUNS   exit 0 when every pair folder of both packages has at least RUNS runs, each with CHECK ok, a RESULT line and the right backend
"""
import hashlib
import json
import os
import re
import sys
import time

DESKTOP = ("code", "chrome", "claude")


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


def smokecheck(out, expected, minruns):
    """The rehearsal passes when every run of every pair folder printed INFO backend=<package>, a RESULT line and CHECK ok."""
    bad, folders = [], 0
    for pkg in ("native", "jvm"):
        base = os.path.join(out, pkg)
        for name in sorted(os.listdir(base)) if os.path.isdir(base) else []:
            folders += 1
            runs = [n for n in os.listdir(os.path.join(base, name)) if re.fullmatch(r"[AB]\.\d+\.txt", n)]
            if len(runs) < int(minruns):
                bad.append(f"{pkg}/{name}: {len(runs)} runs")
            for n in runs:
                text = read_text(os.path.join(base, name, n))
                if not (f"backend={pkg}" in text and re.search(r"^RESULT ", text, re.M) and re.search(r"^CHECK ok\s*$", text, re.M)):
                    bad.append(f"{pkg}/{name}/{n}")
    if folders != 2 * int(expected):
        bad.append(f"{folders} pair folders, expected {2 * int(expected)}")
    print(f"smokecheck: {folders} pair folders, {len(bad)} problems")
    for b in bad[:40]:
        print("  " + b)
    return 1 if bad else 0


def main():
    what = sys.argv[1]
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
    if what == "smokecheck":
        return smokecheck(sys.argv[2], sys.argv[3], sys.argv[4])
    raise SystemExit(f"unknown command {what}")


if __name__ == "__main__":
    sys.exit(main())
