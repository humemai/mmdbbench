#!/usr/bin/env python3
"""abrun.py NAME ROUNDS WARM RUNS QUERIES ARM_A ARM_B: interleaved A/B for tools/ab.py.

ARM is "label:jdk" (label = a lib built by build.sh: base, p1, p2). Each round runs arm A then arm B, each a fresh JVM
through run.sh on $CPUS (default 0-3, the P cores) that runs every query in QUERIES (comma list) WARM untimed then RUNS timed and reports the median.
Writes out/NAME.<query>.jsonl, one line per arm and round: {round, arm, value (median ms), pkg_c, throttle, t0, t1, runs}.
Round 0 is the warm-up ab.py drops. A sleep between suspends the round (BOOTTIME - MONOTONIC changes) is flagged "slept".
"""
import json, os, re, subprocess, sys, time, glob

HERE = os.path.dirname(os.path.abspath(__file__))
name, rounds, warm, runs, queries = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5].split(",")
arms = {"A": sys.argv[6], "B": sys.argv[7]}
os.makedirs(f"{HERE}/out", exist_ok=True)
CPUS = os.environ.get("CPUS", "0-3")
CORES = [c for part in CPUS.split(",") for c in (range(int(part.split("-")[0]), int(part.split("-")[-1]) + 1))]


def pkg_c():
    for z in glob.glob("/sys/class/thermal/thermal_zone*"):
        try:
            if open(f"{z}/type").read().strip() == "x86_pkg_temp":
                return int(open(f"{z}/temp").read()) // 1000
        except OSError:
            pass
    return 0


def throttle():
    t = 0
    for c in CORES:
        try:
            t += int(open(f"/sys/devices/system/cpu/cpu{c}/thermal_throttle/core_throttle_count").read())
        except OSError:
            pass
    return t


def throttle_ms():
    t = 0
    for c in CORES:
        try:
            t += int(open(f"/sys/devices/system/cpu/cpu{c}/thermal_throttle/core_throttle_total_time_ms").read())
        except OSError:
            pass
    return t


def sleep_offset():
    return time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()


meta = open(f"{HERE}/out/{name}.meta", "w")
meta.write(json.dumps({"arms": arms, "rounds": rounds, "warm": warm, "runs": runs, "queries": queries}) + "\n")
for r in range(rounds):
    for arm in ("A", "B"):
        spec = arms[arm].split(":")
        build, jdk, db = spec[0], spec[1], "/w/db"
        env = dict(os.environ, CPUS=CPUS)
        # THERMAL GATING (GATE_C, default off): wait until the package is at or below GATE_C before the JVM starts, 5 s polls, 300 s cap
        gate = int(os.environ.get("GATE_C", "0")); w0 = time.time()
        while gate and pkg_c() > gate and time.time() - w0 < 300:
            time.sleep(5)
        waited = round(time.time() - w0, 1)
        c0, th0, tm0, s0, t0 = pkg_c(), throttle(), throttle_ms(), sleep_offset(), time.time()
        out = subprocess.run([f"{HERE}/run.sh", build, jdk, "run", db, warm, runs, *queries], env=env, capture_output=True, text=True).stdout
        t1, th1, tm1, s1 = time.time(), throttle(), throttle_ms(), sleep_offset()
        meta.write(out)
        meta.flush()
        for q in queries:
            m = re.search(rf"^RESULT {re.escape(q)} median_ms ([\d.]+) cores ([\d.]+) checksum (\S+) runs (.*)$", out, re.M)
            if not m:
                print(f"round {r} arm {arm} query {q}: no result\n{out}", file=sys.stderr)
                continue
            row = {"round": r, "arm": arm, "value": float(m.group(1)), "cores": float(m.group(2)), "checksum": m.group(3),
                   "pkg_c": c0, "throttle": th1 - th0, "throttle_ms": tm1 - tm0, "t0": t0, "t1": t1, "runs": m.group(4), "gate_wait_s": waited, "start_c": c0, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0))}
            if abs(s1 - s0) > 1:
                row["slept"] = True
            with open(f"{HERE}/out/{name}.{q}.jsonl", "a") as f:
                f.write(json.dumps(row) + "\n")
        print(f"round {r} arm {arm} done {time.strftime('%H:%M:%SZ', time.gmtime())}", flush=True)
