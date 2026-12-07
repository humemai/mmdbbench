"""Probe 4: processes. spawn (own database each), two processes on ONE database, fork after the runtime started, fork before it started."""
import json, os, subprocess, sys, tempfile, time, shutil, signal
HERE = os.path.dirname(os.path.abspath(__file__)); BUILD = os.environ["BUILD"]; PROBE = "p4_procs"
WORK = os.environ.get("PROBE_WORK", os.path.expanduser("~/build-scratch/concurrency-20261024/work"))
base = f"{WORK}/p4-{BUILD}-{os.getpid()}"; shutil.rmtree(base, ignore_errors=True); os.makedirs(base)
def run_child(args, timeout=240, stdin_lines=None):
    p = subprocess.Popen([sys.executable, "-u", f"{HERE}/p4_worker.py", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, stdin=subprocess.DEVNULL)
    try: out, _ = p.communicate(timeout=timeout); to = False
    except subprocess.TimeoutExpired:
        p.kill(); out, _ = p.communicate(); to = True   # the child we started
    print(f"--- child {' '.join(args[:2])} rc={p.returncode} timeout={to}\n{out}--- end child", flush=True)
    res = [json.loads(l[len("CHILDRESULT "):]) for l in out.splitlines() if l.startswith("CHILDRESULT ")]
    return (res[-1] if res else None), p.returncode, to
rows = {}
# 4a spawn, one database per process
sp, rc, to = run_child(["spawn_pool", f"{base}/sp"], timeout=300)
rows["spawn_own_database"] = dict(ok=bool(sp and sp["ok"]), parent_runtime_started=(sp or {}).get("parent_runtime_started"), procs=(sp or {}).get("procs"), rc=rc, timeout=to)
# 4b two processes, ONE database: a holder keeps it open and writes; intruders try to open it
hp = subprocess.Popen([sys.executable, "-u", f"{HERE}/p4_worker.py", "holder", f"{base}/shared"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=sys.stderr, text=True)
def until(prefix):
    while True:
        l = hp.stdout.readline()
        if not l: raise RuntimeError("holder died")
        if l.startswith(prefix): return l.strip()
        print("holder-out:", l, end="", flush=True)
until("READY")
intr = {}
for how in ("rw", "ro", "create"):
    intr[how], rc, to = run_child(["intruder", f"{base}/shared", how], timeout=120)
    hp.stdin.write("write\n"); hp.stdin.flush(); print("holder:", until("WROTE"), flush=True)   # the holder keeps writing between attempts
hp.stdin.write("quit\n"); hp.stdin.flush(); out = hp.stdout.read(); hp.wait(timeout=120)
hres = [json.loads(l[len("CHILDRESULT "):]) for l in out.splitlines() if l.startswith("CHILDRESULT ")]
holder = hres[-1] if hres else None
clean = lambda r: bool(r) and (not r.get("opened")) and "error" in r
rows["same_database_two_processes"] = dict(ok=(clean(intr["rw"]) and clean(intr["create"]) and bool(holder and holder["ok"])),
    holder=holder, intruder_rw=intr["rw"], intruder_read_only=intr["ro"], intruder_create=intr["create"])
# 4c fork AFTER the runtime started (each variant in its own process so a hang cannot hide another)
fa = {}
for v in ("pure_python", "inherited_handle", "new_database", "mp_fork_process"):
    fa[v], rc, to = run_child(["fork_after", v, f"{base}/fa-{v}"], timeout=300)
    if fa[v] is None: fa[v] = dict(error=f"no result line, rc={rc}, timeout={to}")
rows["fork_after_runtime_started"] = dict(ok=all(r.get("parent_ok") for r in fa.values()), variants=fa)
# 4d fork BEFORE the runtime started
fb = {}
for v in ("os_fork", "mp_fork_pool"):
    fb[v], rc, to = run_child(["fork_before", v, f"{base}/fb-{v}"], timeout=400)
    if fb[v] is None: fb[v] = dict(ok=False, error=f"no result line, rc={rc}, timeout={to}")
rows["fork_before_runtime_started"] = dict(ok=all(r.get("ok") for r in fb.values()), variants=fb)
ok = all(r["ok"] for r in rows.values())
print("\nRESULT " + json.dumps(dict(probe=PROBE, build=BUILD, ok=ok, rows=rows), default=str), flush=True)
shutil.rmtree(base, ignore_errors=True)
