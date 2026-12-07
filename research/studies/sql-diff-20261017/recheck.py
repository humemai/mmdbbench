#!/usr/bin/env python3
"""recheck.py : reruns every repro/*.json twice on ArcadeDB (7 variants) + DuckDB + SQLite, prints class, stability over the two runs, and a mask of the minimized query.
run: taskset -c 12-15 nice -n 10 uv run --no-project --with duckdb python -I recheck.py repro > log/recheck.log"""
import json, sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import minimize as M, run_oracles as RO
from compare import classify
arc = M.Arc(70); n = 0
for f in sorted(glob.glob(sys.argv[1] + "/*.json")):
    r = json.load(open(f, encoding="utf-8")); d, qa, qs = r["data"], r["arcadedb_sql"], r["oracle_sql"]
    runs = [arc.run(d, [qa]) for _ in range(2)]
    stable = all(json.dumps(runs[0][v][0].get("rows", runs[0][v][0].get("err")), sort_keys=True) == json.dumps(runs[1][v][0].get("rows", runs[1][v][0].get("err")), sort_keys=True) for v in runs[0])
    rec = {v: runs[0][v][0] for v in runs[0]}; rec["duck"] = RO.run(RO.build_duck(d), qs, "duck"); rec["lite"] = RO.run(RO.build_lite(d), qs, "lite")
    c, sub, _ = classify(rec, r.get("ordered", False))
    print(f"{os.path.basename(f):38s} {c:10s} stable={stable} rows=T{len(d['T'])}/U{len(d['U'])}  {qa[:110]}", flush=True)
arc.close()
