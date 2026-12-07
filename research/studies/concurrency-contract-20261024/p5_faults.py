"""Probe 5: kill -9 during write bursts (20x, same database), then SIGTERM and SIGINT with a transaction open."""
import json, os, random, signal, subprocess, sys, threading, time, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); BUILD = os.environ["BUILD"]; PROBE = "p5_faults"
KILLS = int(os.environ.get("KILLS", "20")); REPS = int(os.environ.get("REPS", "5"))
WORK = os.environ.get("PROBE_WORK", os.path.expanduser("~/build-scratch/concurrency-20261024/work"))
base = f"{WORK}/p5-{BUILD}-{os.getpid()}"; shutil.rmtree(base, ignore_errors=True); os.makedirs(base); path = base + "/db"
def child(mode):
    return subprocess.Popen([sys.executable, "-u", f"{HERE}/p5_writer.py", path, mode], stdout=subprocess.PIPE, stderr=sys.stderr, text=True)
def pump(p, lines):
    for l in p.stdout:
        lines.append(l.rstrip())
def wait_for(lines, prefix, limit=120):
    t0 = time.time()
    while time.time() - t0 < limit:
        for l in list(lines):
            if l.startswith(prefix): return True
        time.sleep(0.02)
    return False
def verify(acked):
    p = subprocess.run([sys.executable, "-u", f"{HERE}/p5_verify.py", path, str(acked)], stdout=subprocess.PIPE, stderr=sys.stderr, text=True, timeout=600)
    ls = [l for l in p.stdout.splitlines() if l.startswith("VERIFY ")]
    return json.loads(ls[-1][7:]) if ls else dict(ok=False, error=f"no VERIFY line rc={p.returncode}")
results = {"sigkill": [], "sigterm": [], "sigint": []}; acked_total = 0
for it in range(KILLS):
    p = child("burst"); lines = []; threading.Thread(target=pump, args=(p, lines), daemon=True).start()
    started = wait_for(lines, "ACK")
    time.sleep(random.uniform(0.2, 2.5)); os.kill(p.pid, signal.SIGKILL); p.wait()   # kill -9 of the child this probe spawned
    acks = [int(l.split()[1]) for l in lines if l.startswith("ACK ")]; acked = max(acks) if acks else 0
    v = verify(acked); v.update(iter=it, started=started, acked_commits=len(acks), child_rc=p.returncode, runtime=next((l for l in lines if l.startswith("READY")), ""))
    results["sigkill"].append(v); print(f"\nsigkill {it}: " + json.dumps(v), flush=True)
def sig_run(name, mode, sig):
    for it in range(REPS):
        p = child(mode); lines = []; threading.Thread(target=pump, args=(p, lines), daemon=True).start()
        got = wait_for(lines, "INTX"); time.sleep(0.3); os.kill(p.pid, sig)
        try: p.wait(timeout=60); hung = False
        except subprocess.TimeoutExpired:
            hung = True; os.kill(p.pid, signal.SIGUSR1); time.sleep(3); p.kill(); p.wait()   # stack dump to stderr first; our own child
        time.sleep(0.2)
        v = verify(0); v.update(iter=it, mode=mode, in_tx=got, child_rc=p.returncode, hung_after_signal=hung, child_lines=[l for l in lines if not l.startswith(("READY", "INTX"))][:3])
        if mode.endswith("-catch"): v["ok"] = v["ok"] and any(l.startswith("KI_CAUGHT") for l in lines) and not hung
        results[name].append(v); print(f"\n{name} {mode} {it}: " + json.dumps(v), flush=True)
sig_run("sigterm", "midtx-sleep-nocatch", signal.SIGTERM)
sig_run("sigterm", "midtx-busy-nocatch", signal.SIGTERM)
sig_run("sigint", "midtx-sleep-catch", signal.SIGINT)
sig_run("sigint", "midtx-busy-catch", signal.SIGINT)
sig_run("sigint", "midtx-busy-nocatch", signal.SIGINT)
summary = {k: dict(runs=len(v), ok=sum(1 for x in v if x.get("ok")), acked_lost=sum(x.get("acked_lost", 0) for x in v), check_flags=sorted({f for x in v for f in x.get("check_flags", [])}),
                   rcs=sorted({x.get("child_rc") for x in v}, key=str), hung=sum(1 for x in v if x.get("hung_after_signal"))) for k, v in results.items()}
ok = all(s["ok"] == s["runs"] for s in summary.values())
print("\nRESULT " + json.dumps(dict(probe=PROBE, build=BUILD, ok=ok, summary=summary, failures=[x for v in results.values() for x in v if not x.get("ok")][:5]), default=str), flush=True)
shutil.rmtree(base, ignore_errors=True)
