#!/usr/bin/env python3
"""showrepro.py repro/A.json ... : data rows + answers of the minimized repros"""
import json, sys
def a(x):
    if not x["ok"]: return "ERR " + x["err"].split("\n")[0][:110]
    return json.dumps(x["rows"], ensure_ascii=False)[:160]
for f in sys.argv[1:]:
    r = json.load(open(f, encoding="utf-8")); A = r["answers"]
    print("==", f.split("/")[-1], "|", r["arcadedb_sql"]); print("   oracle:", r["oracle_sql"] if r["oracle_sql"] != r["arcadedb_sql"] else "(same)")
    print("   T:", json.dumps(r["data"]["T"], ensure_ascii=False)[:300], "U:", json.dumps(r["data"]["U"])[:150])
    print("   arc typed:", a(A["arc_typed"][0]), "| idx:", a(A["arc_idx"][0]), "| bk4idx:", a(A["arc_bk4idx"][0]), "| schemaless:", a(A["arc_schemaless"][0])); print("   duck:", a(A["duckdb"]), "| sqlite:", a(A["sqlite"]))
