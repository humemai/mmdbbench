# REMOVE WHEN: the footprint numbers are in the bindings docs and the disk-overhead issue is filed or dropped (see README).
# run.py [--scales 10000,100000,1000000] [--reps 3] [--arms a,b,...]: every cell (arm x scale) x reps as separate processes of cell.py
# (load, then query in a FRESH process, then compact). Appends one JSON line per phase to results.jsonl and prints one row per phase.
# Never filters a child's stderr (inherited). Stops with exit 3 after 3 consecutive phases that print no RESULT line; exits 1 at the
# end if any phase had status error/oom/killed.
import argparse, json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.expanduser("~/build-scratch/footprint-agent-memory")
ENV = {"jvm": "jvm", "native": "native", "ladybug": "ref", "sqlite": "ref"}
ap = argparse.ArgumentParser(); ap.add_argument("--scales", default="10000,100000,1000000"); ap.add_argument("--reps", type=int, default=3)
ap.add_argument("--arms", default="jvm-default,jvm-2g,jvm-512m,native-default,native-xms512m"); ap.add_argument("--ref-scale", type=int, default=100000)
ap.add_argument("--out", default=os.path.join(HERE, "results.jsonl")); ap.add_argument("--skip-done", action="store_true", help="2026-10-24 resume: skip (arm,n,rep) cells that already have a finished row set in --out")
a = ap.parse_args()
def done_cells():  # a cell is finished when its last phase row exists (compact for engines, query for sqlite/ladybug) or its load row is not ok
    d = set(); rows = [json.loads(l) for l in open(a.out)] if os.path.exists(a.out) else []
    for r in rows:
        last = "query" if r["arm"] in ("sqlite", "ladybug") else "compact"
        if r["mode"] == last or (r["mode"] == "load" and r["status"] != "ok"): d.add((r["arm"], r["n"], r["rep"]))
    return d
DONE = done_cells() if a.skip_done else set()
empty = 0; bad = 0
def phase(mode, arm, n, rep, d):
    global empty, bad
    cmd = ["uv", "run", "--project", f"{B}/{ENV[arm.split('-')[0]]}", "--frozen", "python", f"{HERE}/cell.py", mode, arm, str(n), d]
    t0 = time.time()
    # 2026-10-24: run the cell in its own process group and kill the whole group on timeout. subprocess.run's timeout
    # killed only `uv`, and the python child kept running as an orphan (three JVM cells at once, laptop load ~30).
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True, start_new_session=True)
    try: out_, _ = proc.communicate(timeout={"load": 3 * 3600}.get(mode, 3600)); p = subprocess.CompletedProcess(cmd, proc.returncode, out_)
    except subprocess.TimeoutExpired:
        import signal
        try: os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        out_, _ = proc.communicate(); p = None; out = (out_ or "")
    else: out = p.stdout
    line = next((l for l in out.splitlines() if l.startswith("RESULT ")), None)
    if line is None:
        empty += 1; bad += 1
        r = {"mode": mode, "arm": arm, "n": n, "status": "no-result-line", "rc": getattr(p, "returncode", "timeout"), "wall_s": round(time.time() - t0, 1)}
        print(f"!! NO RESULT LINE: {mode} {arm} n={n} rep={rep} rc={r['rc']} ({empty} in a row)", flush=True)
    else:
        empty = 0; r = json.loads(line[7:]); bad += r["status"] != "ok"
    r["rep"] = rep
    with open(a.out, "a") as f: f.write(json.dumps(r) + "\n")
    g = lambda k: r.get(k, "-")
    print(f"ROW {r['mode']:7s} {arm:15s} n={n:<8d} rep={rep} runtime={r.get('runtime', '?')[:34]} maxheap={g('java_max_heap_mib')} status={r['status']} "
          f"open={g('rss_open_mib')} peak_load={g('peak_load_mib')} after_load={g('rss_after_load_mib')} peak_query={g('peak_query_mib')} wrong={g('q_wrong')}/{g('queries')} wall={r['wall_s']}s", flush=True)
    if empty >= 3: print("!! 3 phases in a row with no RESULT line: stopping", flush=True); sys.exit(3)
    return r
for n in map(int, a.scales.split(",")):
    arms = a.arms.split(",") + (["ladybug", "sqlite"] if n == a.ref_scale else [])
    for arm in arms:
        for rep in range(1, a.reps + 1):
            if (arm, n, rep) in DONE: print(f"SKIP finished cell {arm} n={n} rep={rep}", flush=True); continue
            d = f"{B}/db/{arm}-{n}-{rep}" + (".db" if arm in ("sqlite", "ladybug") else ""); shutil.rmtree(d, ignore_errors=True)
            os.makedirs(os.path.dirname(d), exist_ok=True)
            r = phase("load", arm, n, rep, d)
            if r["status"] == "ok":
                phase("query", arm, n, rep, d)
                if arm not in ("sqlite", "ladybug"): phase("compact", arm, n, rep, d)
            shutil.rmtree(d, ignore_errors=True)
print(f"DONE bad_phases={bad}", flush=True); sys.exit(1 if bad else 0)
