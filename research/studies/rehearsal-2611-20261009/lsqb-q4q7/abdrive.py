#!/usr/bin/env python3
"""abdrive.py: three-arm rotated A/B of LsqbQ4Q7 (arms: r26101, pre=fd407f1bc0, new=a7d931233d), cores 0-1, GATE_C=65 before each JVM.
Writes q4.jsonl and q7.jsonl (ab.py input: A = pre, B = new; and C = r26101 as arm A in the second pair set) under out-ab/."""
import json, os, re, subprocess, sys, time, itertools
H = os.path.dirname(os.path.abspath(__file__)); HOME = os.path.expanduser("~")
ARMS = {"r26101": HOME + "/build-scratch/lib-official-26.10.1",
        "pre": HOME + "/build-scratch/ci-37842207157/arcadedb-lib",
        "new": HOME + "/build-scratch/jars-a7d931233d/arcadedb-lib"}
ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 10
OUT = H + "/out-ab"; os.makedirs(OUT, exist_ok=True)
def temp(): return int(open("/sys/class/thermal/thermal_zone7/temp").read()) // 1000
def thr(): return sum(int(open(f"/sys/devices/system/cpu/cpu{c}/thermal_throttle/core_throttle_total_time_ms").read()) for c in (0, 1))
def gate():
    t0 = time.time()
    while temp() > 65 and time.time() - t0 < 300: time.sleep(5)
orders = list(itertools.permutations(["r26101", "pre", "new"]))
files = {q: open(f"{OUT}/{q}.jsonl", "a") for q in ("q4", "q7")}
for rnd in range(0, ROUNDS + 1):
    for arm in orders[rnd % 6]:
        gate(); p0 = temp(); th0 = thr(); t0 = time.time()
        r = subprocess.run([H + "/run.sh", ARMS[arm], "arcadedb-c25:26.10.1", "30000", "20"], env={**os.environ, "CPUSET": "0,1"}, capture_output=True, text=True)
        t1 = time.time(); th = thr() - th0
        m = {q: re.search(rf"^{q}\s+n=(\d+) median_ms=([\d.]+)", r.stdout, re.M) for q in ("q4", "q7")}
        for q, mm in m.items():
            if mm: files[q].write(json.dumps({"round": rnd, "arm": arm, "value": float(mm.group(2)), "n": int(mm.group(1)), "pkg_c": p0, "throttle_ms": th, "t0": t0, "t1": t1}) + "\n"); files[q].flush()
        print(rnd, arm, {q: (mm.group(1), mm.group(2)) if mm else None for q, mm in m.items()}, f"{t1-t0:.0f}s", flush=True)
