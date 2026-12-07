#!/usr/bin/env python3
"""Crash-mid-ingest check of the bindings (reuses stress.py of ../ingest-integrity-stress-20261110).

One CYCLE = a child process loads 400,000 deterministic rows in 8 calls of 50,000 through one ingest path, the parent kills it with SIGKILL
at a random time after the database exists, a fresh process reopens the database and checks what is stored. Rules: README.md (written before any cycle).

  crash.py run     --tree T --wheel native|jvm --path P --seed S --work DIR --out FILE   one cycle, one JSON line appended to FILE
  crash.py child   --tree T --wheel W --path P --db DIR                                   (internal) the loader
  crash.py verify  --tree T --wheel W --path P --db DIR                                   (internal) the checker, prints one JSON line
"""
import argparse
import json
import os
import random
import select
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "ingest-integrity-stress-20261110"))
sys.dont_write_bytecode = True
import stress as S  # noqa: E402

TOTAL, CHUNK, COMMIT = 400_000, 50_000, 5_000
SEQUENTIAL = ("many", "cols", "arrow", "df", "vertices")  # one writer, commit every COMMIT rows: the stored rows are a prefix, a multiple of COMMIT
PARALLEL = ("many_par", "cols_par", "arrow_par", "df_par")  # writers commit in any order: only integrity of what is stored
PATHS = SEQUENTIAL + PARALLEL


def child(a):
    arcadedb = S.load_wheel(a.tree, a.wheel)
    mods = S.Mods()
    shutil.rmtree(a.db, ignore_errors=True)
    db = arcadedb.create_database(a.db)
    S.make_type(db, "T", kind="VERTEX" if a.path == "vertices" else "DOCUMENT", buckets=4 if a.path in PARALLEL else None)
    print("READY", flush=True)
    plan = {"commit": COMMIT, "fail": "none"}
    for call in range(TOTAL // CHUNK):
        S.ingest(a.path, db, "T", S.make_rows(CHUNK, start=call * CHUNK), plan, mods, None)
        print("CALL %d" % (call + 1), flush=True)
    print("DONE", flush=True)
    db.close()
    return 0


def verify(a):
    arcadedb = S.load_wheel(a.tree, a.wheel)
    out = {"path": a.path, "reopen": False, "stored": None, "dups": None, "values": None, "prefix": None, "multiple": None, "error": None}
    try:
        db = arcadedb.open_database(a.db)
        out["reopen"] = True
        rows = [{n: r.get(n) for n in S.SCHEMA} for r in db.query("sql", "SELECT FROM T")]
        out["stored"] = len(rows)
        ks = sorted(r["k"] for r in rows)
        out["dups"] = len(ks) - len(set(ks))
        want = S.digest(S.SCHEMA, [S.make_rows(1, start=k)[0] for k in ks])
        out["values"] = S.digest(S.SCHEMA, rows) == want
        if a.path in SEQUENTIAL:
            out["prefix"] = ks == list(range(len(ks)))
            out["multiple"] = len(ks) % COMMIT == 0
        db.close()
    except Exception as e:  # a failed reopen is the finding
        out["error"] = "%s: %s" % (type(e).__name__, str(e)[:300])
    print(json.dumps(out), flush=True)
    return 0


def run(a):
    rng = random.Random("%s:%s:%s" % (a.seed, a.wheel, a.path))
    delay = rng.uniform(0.0, 2.0)
    db = os.path.join(a.work, "db")
    shutil.rmtree(a.work, ignore_errors=True)
    os.makedirs(a.work)
    cmd = [sys.executable, "-I", os.path.abspath(__file__)]
    common = ["--tree", a.tree, "--wheel", a.wheel, "--path", a.path, "--db", db]
    p = subprocess.Popen(cmd + ["child"] + common, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
    state = {"ready": False, "calls": 0, "done": False}
    t_ready = None
    killed = False
    while True:
        # the kill time does not depend on a line arriving: wait on the pipe with a timeout up to the deadline
        timeout = None if t_ready is None else max(0.0, t_ready + delay - time.time())
        if t_ready is not None and timeout == 0.0 and not state["done"]:
            os.killpg(p.pid, signal.SIGKILL)
            killed = True
            break
        ready, _, _ = select.select([p.stdout], [], [], timeout)
        if not ready:
            continue
        line = p.stdout.readline()
        if not line:
            break
        line = line.strip()
        if line == "READY":
            state["ready"] = True
            t_ready = time.time()
        elif line.startswith("CALL"):
            state["calls"] = int(line.split()[1])
        elif line == "DONE":
            state["done"] = True
    if not killed and not state["done"] and p.poll() is None:
        os.killpg(p.pid, signal.SIGKILL)
        killed = True
    p.wait()
    v = subprocess.run(cmd + ["verify"] + common, capture_output=True, text=True, timeout=600)
    last = [x for x in v.stdout.splitlines() if x.startswith("{")]
    res = json.loads(last[-1]) if last else {"error": "verifier printed no result: rc %s %s" % (v.returncode, v.stderr[-200:])}
    res.update({"wheel": a.wheel, "seed": a.seed, "delay_s": round(delay, 3), "killed": killed, "calls_seen": state["calls"], "completed": state["done"]})
    with open(a.out, "a") as f:
        f.write(json.dumps(res) + "\n")
    shutil.rmtree(a.work, ignore_errors=True)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("run", "child", "verify"))
    ap.add_argument("--tree")
    ap.add_argument("--wheel", choices=("native", "jvm"))
    ap.add_argument("--path", choices=PATHS)
    ap.add_argument("--seed", default="1")
    ap.add_argument("--work")
    ap.add_argument("--out")
    ap.add_argument("--db")
    a = ap.parse_args()
    return {"run": run, "child": child, "verify": verify}[a.mode](a)


if __name__ == "__main__":
    sys.exit(main())
