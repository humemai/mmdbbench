# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 1b/1c: real SIGINT (catch and raw) and kill -9 mid-ingest, randomized timing; verify reopen + CHECK DATABASE + contiguous ids + count aligned to batch.
import subprocess, sys, os, random, time, signal, json
from common import *
RUN = os.path.join(HERE, "run.sh"); MODE = sys.argv[1]; ROUNDS = int(sys.argv[2]); random.seed(int(sys.argv[3]) if len(sys.argv) > 3 else 7)
APIS = ["pandas", "arrow", "polars", "columns", "many", "vertex"]
BATCH, TOTAL = 5000, 1_500_000
bad = {}; seen = {}
for r in range(ROUNDS):
    api = APIS[r % len(APIS)]; catch = "catch" if (MODE == "sigint" and (r // len(APIS)) % 2 == 0) else "raw"
    path = fresh(f"sig_{MODE}_{r}")
    p = subprocess.Popen([RUN, "ingest_child.py", "ingest", path, api, str(BATCH), str(TOTAL), catch], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    out = []
    for line in p.stdout:
        out.append(line.rstrip())
        if line.startswith("START"): break
    delay = random.uniform(0.1, 2.5); time.sleep(delay)
    pid = int(open(path + ".pid").read())
    try: os.kill(pid, signal.SIGINT if MODE == "sigint" else signal.SIGKILL)
    except ProcessLookupError: print('  (finished before the signal) poll=%s out=%s' % (p.poll(), out[-3:]), flush=True)
    try: rest = p.communicate(timeout=60)[0]
    except subprocess.TimeoutExpired:
        p.kill(); rest = "HANG: child did not exit within 60 s after the signal"
    open(os.path.join(HERE,'logs',f'{MODE}_{r}_{api}_{catch}.log'),'w').write(rest)
    tail = [l for l in rest.splitlines() if l.startswith(("INTERRUPTED", "DONE", "CLOSED", "HANG", "Traceback", "KeyboardInterrupt", "RuntimeError", "java."))]
    v = subprocess.run([RUN, "ingest_child.py", "verify", path, api, str(BATCH)], capture_output=True, text=True, timeout=120)
    vl = [l for l in v.stdout.splitlines() if l.startswith("VERIFY")]
    if not vl:
        key = (api, catch, "VERIFY-FAILED"); bad.setdefault(key, []).append((r, (v.stdout + v.stderr)[-300:].replace("\n", " ")))
        continue
    d = json.loads(vl[0][7:]); done = any(t.startswith("DONE") for t in tail)
    ok = d["ok"] and d["contiguous"] and d["aligned"] and d["scan"] == d["idx"] == d["count"]
    key = (api, catch, "PASS" if ok else "FAIL"); seen[key] = seen.get(key, 0) + 1
    extra = ""
    if "INTERRUPTED" in " ".join(tail):
        n = int([t for t in tail if t.startswith("INTERRUPTED")][0].split("=")[1]); extra = f" child-saw-count={n} equal={n == d['count']}"
        if n != d["count"]: ok = False
    print(f"round {r} {api} {catch} delay={delay:.2f} done={done} tail={tail[:3]} verify={d}{extra}", flush=True)
    if not ok: bad.setdefault(key, []).append((r, d, tail))
    shutil_path = path
    import shutil; shutil.rmtree(path, ignore_errors=True)
for key, n in sorted(seen.items()): res(f"1.{MODE}.{key[0]}.{key[1]}", "PASS" if key[2] == "PASS" else "FAIL", f"{n} rounds {key[2]}")
for key, l in bad.items(): res(f"1.{MODE}.{key[0]}.{key[1]}.detail", "FAIL", json.dumps(l, default=str)[:900])
