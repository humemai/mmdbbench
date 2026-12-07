#!/usr/bin/env python3
"""abrun.py NAME ROUNDS JDK CORES PROG METRIC_RE A_PATCH B_PATCH -- prog args...   (REMOVE WHEN: the gap-triage-20261013 report is filed)

Interleaved A/B for tools/ab.py. Each round runs arm A then arm B (order alternates by round), each a fresh JVM through run.sh on CORES, with
PATCH=<dir of patched classes> for an arm whose patch is not "-". The program prints lines matched by METRIC_RE (first group = label, second =
value; one jsonl file per label). Env: DBSRC, XMX, MEM, GATE_C (package must be <= this before a JVM starts, 5 s polls, 300 s cap).
Writes out/NAME.<label>.jsonl: {round, arm, value, pkg_c, throttle, throttle_ms, t0, t1, gate_wait_s}. Round 0 is the warm-up ab.py drops.
"""
import json, os, re, subprocess, sys, time, glob
HERE = os.path.dirname(os.path.abspath(__file__))
name, rounds, jdk, cores, prog, mre, pa, pb = sys.argv[1:9]
rounds = int(rounds)
pargs = sys.argv[sys.argv.index("--") + 1:]
patch = {"A": pa, "B": pb}
CORES = [c for part in cores.split(",") for c in range(int(part.split("-")[0]), int(part.split("-")[-1]) + 1)]
def rd(p):
    try: return int(open(p).read())
    except OSError: return 0
def pkg_c():
    for z in glob.glob("/sys/class/thermal/thermal_zone*"):
        if open(f"{z}/type").read().strip() == "x86_pkg_temp": return rd(f"{z}/temp") // 1000
    return 0
def thr(f): return sum(rd(f"/sys/devices/system/cpu/cpu{c}/thermal_throttle/{f}") for c in CORES)
def camera_open():
    try:
        with open(os.path.expanduser("~/build-scratch/laptop_noise.jsonl"), "rb") as f:
            f.seek(0, 2); f.seek(max(0, f.tell() - 2000))
            last = [json.loads(l) for l in f.read().decode().splitlines()[1:] if l.strip()]
        return any(r.get("camera") for r in last[-3:])
    except Exception:
        return False
def sleepoff(): return time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()
os.makedirs(f"{HERE}/out", exist_ok=True)
for r in range(rounds):
    for arm in (("A", "B") if r % 2 == 0 else ("B", "A")):
        gate = int(os.environ.get("GATE_C", "65")); w0 = time.time()
        # the user's camera or microphone open (a call) voids a timed round: wait it out (15 s polls, 3 h cap), then cool to the gate
        while time.time() - w0 < 10800 and camera_open(): time.sleep(15)
        w1 = time.time()
        while gate and pkg_c() > gate and time.time() - w1 < 300: time.sleep(5)
        waited = round(time.time() - w0, 1)
        c0, th0, tm0, s0, t0 = pkg_c(), thr("core_throttle_count"), thr("core_throttle_total_time_ms"), sleepoff(), time.time()
        env = dict(os.environ)
        env.pop("PATCH", None)
        if patch[arm].startswith("flag:"): env["JVMFLAGS"] = patch[arm][5:]
        elif patch[arm].startswith("lib:"): env["LIB"] = patch[arm][4:]
        elif patch[arm] != "-": env["PATCH"] = patch[arm]
        base = f"{HERE}/out/runs/{name}-r{r}-{arm}"; os.makedirs(f"{HERE}/out/runs", exist_ok=True)
        subprocess.run([f"{HERE}/run.sh", cores, "0", jdk, base, prog, "--", *pargs], env=env, capture_output=True, text=True)
        t1, th1, tm1, s1 = time.time(), thr("core_throttle_count"), thr("core_throttle_total_time_ms"), sleepoff()
        out = open(base + ".txt").read() if os.path.exists(base + ".txt") else ""
        got = 0
        for m in re.finditer(mre, out, re.M):
            row = {"round": r, "arm": arm, "value": float(m.group(2)), "pkg_c": c0, "throttle": th1 - th0, "throttle_ms": tm1 - tm0,
                   "t0": t0, "t1": t1, "gate_wait_s": waited, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0))}
            if abs(s1 - s0) > 1: row["slept"] = True
            with open(f"{HERE}/out/{name}.{m.group(1)}.jsonl", "a") as f: f.write(json.dumps(row) + "\n")
            got += 1
        if not got: print(f"round {r} arm {arm}: no result\n{out[-600:]}", file=sys.stderr)
        print(f"round {r} arm {arm} done {time.strftime('%H:%M:%SZ', time.gmtime())} gate_wait {waited}s start {c0}C", flush=True)
