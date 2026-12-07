"""Generic kill -9 driver for cases 5 and 7 (no engine in this process).

kill_runs(script, unit, wargs, kills): runs `script writer DB ACK *wargs` as a child, kills it with SIGKILL at a random moment of a calibrated window
(90 % of the first-ack-to-exit time of one uninterrupted writer), then `script verify DB ACK *wargs` in a fresh child (prints `VERIFY {json}`).
Returns the list of verify dicts, each with it, writer_rc, killed, first_ack_seen, mid_load. `script` is called with PATHMODE unchanged.
"""
import json, os, random, shutil, signal, subprocess, sys, time

WORK = os.environ.get("PROBE_WORK", os.path.expanduser("~/build-scratch/native-merged-faults-20261026/work"))


def kill_runs(script, unit, wargs, kills, quiet=False):
    wargs = [str(x) for x in wargs]
    d = f"{WORK}/{unit}-{os.getpid()}-cal"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    with open(d + "/writer.log", "w") as lf:
        p = subprocess.Popen([sys.executable, "-u", script, "writer", d + "/db", d + "/acks", *wargs], stdout=lf, stderr=subprocess.STDOUT)
        while not (os.path.exists(d + "/acks") and os.path.getsize(d + "/acks") > 0) and p.poll() is None:
            time.sleep(0.002)
        t1 = time.time(); p.wait()
    window = max(0.02, 0.9 * (time.time() - t1))
    if p.returncode != 0:
        print(f"{unit}: CALIBRATION WRITER FAILED rc={p.returncode}: {open(d + '/writer.log').read()[-600:]}", flush=True)
    shutil.rmtree(d, ignore_errors=True)
    print(f"{unit}: calibrated kill window {window:.2f} s", flush=True)
    runs = []
    for it in range(kills):
        d = f"{WORK}/{unit}-{os.getpid()}-{it}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        db, ack, log = d + "/db", d + "/acks", d + "/writer.log"
        open(ack, "w").close()
        with open(log, "w") as lf:
            p = subprocess.Popen([sys.executable, "-u", script, "writer", db, ack, *wargs], stdout=lf, stderr=subprocess.STDOUT)
            t0 = time.time()
            while os.path.getsize(ack) == 0 and p.poll() is None and time.time() - t0 < 180:
                time.sleep(0.005)
            first = os.path.getsize(ack) > 0
            until = time.time() + random.uniform(0.0, window)
            while p.poll() is None and time.time() < until:
                time.sleep(0.002)
            if p.poll() is None:
                os.kill(p.pid, signal.SIGKILL)   # kill -9 of the child this probe spawned
            p.wait()
        killed = p.returncode == -signal.SIGKILL
        v = subprocess.run([sys.executable, "-u", script, "verify", db, ack, *wargs], capture_output=True, text=True, timeout=900)
        lines = [l for l in v.stdout.splitlines() if l.startswith("VERIFY ")]
        r = json.loads(lines[-1][7:]) if lines else {"ok": False, "error": f"no VERIFY line rc={v.returncode}: {v.stderr[-300:]}"}
        r.update(it=it, writer_rc=p.returncode, killed=killed, first_ack_seen=first)
        r["mid_load"] = bool(killed and first and not r.get("complete") and r.get("count", 0) > 0)
        runs.append(r)
        print(f"{unit} kill {it}: " + json.dumps({k: r.get(k) for k in ("ok", "count", "acked_v", "acked_e", "acked_tx", "closed", "mid_load", "writer_rc", "error")}), flush=True)
        if r.get("ok"):
            shutil.rmtree(d, ignore_errors=True)   # keep the directory of a failed run
    return runs, window


def total(runs, key):
    return sum(int(r.get(key, 0) or 0) for r in runs)


def write_json(path, doc):
    tmp = path + ".new"; json.dump(doc, open(tmp, "w"), indent=1, default=str); os.replace(tmp, path)
