#!/usr/bin/env python3
"""repro.py repro/<file>.json [REPS=2]  : reruns one minimized repro on ArcadeDB (6 variants, REPS times; raw Java classes) + DuckDB + SQLite and prints each answer.
   run: ./repro.sh repro/<file>.json      (the repro files hold the data rows, both SQL texts and the answers recorded at minimization time)"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import minimize as M, run_oracles as RO
r = json.load(open(sys.argv[1], encoding="utf-8")); reps = int(sys.argv[2]) if len(sys.argv) > 2 else 2
arc = M.Arc(90 + os.getpid() % 5)
print("ArcadeDB SQL:", r["arcadedb_sql"]); print("oracle SQL  :", r["oracle_sql"]); print("rows        : T", len(r["data"]["T"]), " U", len(r["data"]["U"]))
runs = [arc.run(r["data"], [r["arcadedb_sql"]], True) for _ in range(reps)]
def show(x):
    if not x["ok"]: return "ERR " + x["err"].split("\n")[0][:120]
    return json.dumps(x["rows"], ensure_ascii=False)[:300] + "  java=" + json.dumps(x.get("types", [])[:1])
for v, name in (("arct", "typed"), ("arci", "idx"), ("arcp", "idxpost"), ("arcb", "bk4"), ("arcx", "bk4idx"), ("arcc", "idxchurn"), ("arcs", "schemaless")):
    outs = [json.dumps(run[v][0].get("rows", run[v][0].get("err")), sort_keys=True) for run in runs]
    print(f"  ArcadeDB {name:10s}", show(runs[0][v][0]), f"[stable over {reps} runs: {len(set(outs)) == 1}]")
print("  DuckDB            ", show(RO.run(RO.build_duck(r["data"]), r["oracle_sql"], "duck"))); print("  SQLite            ", show(RO.run(RO.build_lite(r["data"]), r["oracle_sql"], "lite")))
arc.close()
