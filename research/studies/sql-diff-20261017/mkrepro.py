#!/usr/bin/env python3
"""mkrepro.py NAME ARC_SQL ORACLE_SQL 'T_ROWS_JSON' ['U_ROWS_JSON']  -> repro/CANDIDATE_NAME.json (hand-written minimal case, same format as minimize.py output)"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import minimize as M, run_oracles as RO
name, qa, qs = sys.argv[1:4]; d = {"T": json.loads(sys.argv[4]), "U": json.loads(sys.argv[5]) if len(sys.argv) > 5 else []}
arc = M.Arc(80); runs = [arc.run(d, [qa], True), arc.run(d, [qa], True)]
ans = {"arc_typed": [r["arct"][0] for r in runs], "arc_idx": [r["arci"][0] for r in runs], "arc_idxpost": [r["arcp"][0] for r in runs], "arc_bk4": [r["arcb"][0] for r in runs], "arc_bk4idx": [r["arcx"][0] for r in runs],
       "arc_idxchurn": [r["arcc"][0] for r in runs], "arc_schemaless": [r["arcs"][0] for r in runs], "duckdb": RO.run(RO.build_duck(d), qs, "duck"), "sqlite": RO.run(RO.build_lite(d), qs, "lite")}
c = M.cls_of(arc, d, qa, qs, False)
json.dump({"id": name, "tmpl": "hand", "class": "CANDIDATE", "arcadedb_sql": qa, "oracle_sql": qs, "ordered": False, "mask": M.mask(qa), "data": d, "answers": ans, "original_arcadedb_sql": qa, "classify_after_min": list(c)}, open(f"repro/CANDIDATE_{name}.json", "w", encoding="utf-8"), ensure_ascii=False)
print(name, c)
arc.close()
