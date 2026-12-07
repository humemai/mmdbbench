# run.py --scales 10000,50000,100000 --variants default [--reps 1] : load then query (fresh process) for every cell. Appends results.jsonl.
# Never filters stderr (inherited). Stops with exit 3 after 3 phases in a row with no RESULT line; exit 1 at the end if any phase was not ok.
import argparse, json, os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); P = os.path.expanduser("~/build-scratch/footprint-agent-memory/jvm"); W = os.path.expanduser("~/build-scratch/vector-default-recall")
ap = argparse.ArgumentParser(); ap.add_argument("--scales", default="10000,50000,100000"); ap.add_argument("--variants", default="default"); ap.add_argument("--reps", type=int, default=1)
ap.add_argument("--dataset", default="random"); ap.add_argument("--out", default=os.path.join(HERE, "results.jsonl")); ap.add_argument("--skip-done", action="store_true", help="2026-10-24 resume: skip (variant,n,rep) cells that already have an ok query row in --out")
a = ap.parse_args()
DONE = set()
if a.skip_done and os.path.exists(a.out):
    for l in open(a.out):
        r = json.loads(l)
        if r["phase"] == "query" and r["status"] == "ok": DONE.add((r["variant"], r["n"], r["rep"]))
empty = bad = 0; os.makedirs(W, exist_ok=True)
for rep in range(a.reps):
  for v in a.variants.split(","):
    for n in map(int, a.scales.split(",")):
        if (v, n, rep) in DONE: print(f"SKIP finished cell {v} {n} rep={rep}", flush=True); continue
        d = f"{W}/{a.dataset}-{v}-{n}-{rep}"; shutil.rmtree(d, ignore_errors=True)
        for ph in ("load", "query"):
            p = subprocess.run(["uv", "run", "--project", P, "--frozen", "python", f"{HERE}/repro.py", ph, v, str(n), d, a.dataset], stdout=subprocess.PIPE, text=True)
            line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT ")), None)
            if line is None:
                empty += 1; bad += 1; r = {"phase": ph, "variant": v, "n": n, "status": "no-result-line", "rc": p.returncode}; print("!! NO RESULT LINE", r, flush=True)
            else: empty = 0; r = json.loads(line[7:]); bad += r["status"] != "ok"
            r["rep"] = rep; r.setdefault("dataset", a.dataset); open(a.out, "a").write(json.dumps(r) + "\n")
            print("ROW", ph, v, n, r["status"], [(x["label"][:22], x.get("kind"), x["self_top1"], x["recall10"]) for x in r.get("passes", [])][:4], flush=True)
            if empty >= 3: print("STOP: 3 phases without result", flush=True); sys.exit(3)
        shutil.rmtree(d, ignore_errors=True)
print(f"DONE bad_phases={bad}", flush=True); sys.exit(1 if bad else 0)
