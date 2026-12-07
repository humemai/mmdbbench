import time, sys, json, subprocess, time, datetime, os
arm, out = sys.argv[1], sys.argv[2]
rounds = int(sys.argv[3]) if len(sys.argv) > 3 else 9
W = os.path.expanduser("~/build-scratch/perf-ts")
def temp(): return int(open("/sys/class/thermal/thermal_zone7/temp").read())//1000
def thr(): return sum(int(open(f"/sys/devices/system/cpu/cpu{i}/thermal_throttle/core_throttle_count").read()) for i in range(4))
raw = open(out + ".raw.jsonl", "a");
for r in range(int(os.environ.get("R0", 0)), int(os.environ.get("R0", 0)) + rounds):
    order = ["A", "B"] if r % 2 == 0 else ["B", "A"]
    for arm_ab in order:
        venv = "venv-official" if arm_ab == "A" else "venv-main"
        w = time.time()
        while temp() > 76 and time.time() - w < 45: time.sleep(3)
        t = temp(); th0 = thr(); t0 = time.time()
        p = subprocess.run(["taskset", "-c", "0-3", "uv", "run", "python", "-I", f"{W}/drv/run.py", arm, f"{W}/db-{arm}", "3"],
                           cwd=f"{W}/{venv}", capture_output=True, text=True, env={**os.environ, **({"ONLY": os.environ["ONLY"]} if "ONLY" in os.environ else {})})
        th1 = thr(); t1 = time.time()
        line = [l for l in p.stdout.splitlines() if "RESULT " in l]
        if not line: print("FAIL", r, arm_ab, p.stderr[-500:], flush=True); continue
        res = json.loads(line[0].split("RESULT ", 1)[1])
        raw.write(json.dumps({"round": r, "arm": arm_ab, "pkg_c": t, "throttle": th1-th0, "t0": t0, "t1": t1, "ts": datetime.datetime.fromtimestamp(t0, datetime.timezone.utc).isoformat(), "res": res}) + "\n"); raw.flush()
        print(r, arm_ab, "ok", flush=True)
