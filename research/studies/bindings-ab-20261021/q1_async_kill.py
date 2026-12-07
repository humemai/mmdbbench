# REMOVE WHEN: the bindings A/B study (README.md here) is finished.
# q1_async_kill.py [REPEATS]: probe (i) of FINDINGS-2.md. For every MODE x VIA x (SYNC, WAL) run q1_child.py (it SIGKILLs itself), reopen with q1_child.py verify,
# print one TSV line per run: mode via sync wal | kill line | on_ok lines | count after reopen | CHECK DATABASE.
import subprocess, sys, os, itertools
from qcommon import *
reps = int(sys.argv[1]) if len(sys.argv) > 1 else 1
modes = sys.argv[2].split(",") if len(sys.argv) > 2 else ["kill_on_ok", "kill_applied", "nowait_kill", "wait_kill"]   # q1_async_kill.py REPS [MODE,MODE...]
def run(*a):
    return subprocess.run([sys.executable, os.path.join(HERE, "q1_child.py"), *a], capture_output=True, text=True, timeout=300)
print("mode\tvia\tsync\twal\trep\tkilled\tkill_line\ton_ok_lines\tcount\tcontiguous\tcheck")
for rep in range(reps):
    for mode, via, (sync, wal) in itertools.product(modes, ["create", "command"], [tuple(c.split(":")) for c in os.environ.get("Q1_CFG", "no:wal,yes_nometadata:wal,no:nowal").split(",")]):   # Q1_CFG=no:nowal limits the SYNC:WAL cells
        p = fresh(f"q1-{mode}-{via}-{sync}-{wal}-{rep}"); os.makedirs(p); db = os.path.join(p, "db")
        r = run("run", db, mode, via, sync, wal); lines = open(db + ".log").read().splitlines() if os.path.exists(db + ".log") else []
        v = run("verify", db); vj = [l for l in v.stdout.splitlines() if l.startswith("VERIFY ")]
        import json
        j = json.loads(vj[0][7:]) if vj else {"count": "verify-failed: " + (v.stderr[-200:] or v.stdout[-200:]), "check": "?", "contiguous": "?"}
        kill = next((l for l in lines if l.startswith("KILL")), "no kill line (exit %s)" % r.returncode); import re; oks = [int(re.search(r"applied=(\d+)", l).group(1)) for l in lines if l.startswith("on_ok")]; last = oks[-1] if oks else 0
        print(f"{mode}\t{via}\t{sync}\t{wal}\t{rep}\t{r.returncode}\t{kill}\t{last}\t{j['count']}\t{max(0, last - j['count']) if isinstance(j['count'], int) else '?'}\t{j['contiguous']}\t{j['check']}", flush=True)
        shutil.rmtree(p, ignore_errors=True)
