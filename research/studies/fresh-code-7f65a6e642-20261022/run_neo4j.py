#!/usr/bin/env python3
"""REMOVE WHEN: the temporal candidates are filed or dropped.
run_neo4j.py QUERIES OUT   (Bolt 127.0.0.1:17699, neo4j driver 6.3.1). A query line may carry "qn" (Neo4j text) instead of "q".
Cells are encoded like TArc: [type, text]; driver exceptions that are not Neo4jError are marked DRIVER: (not counted as Neo4j errors)."""
import json, sys, time
import neo4j
from neo4j import GraphDatabase, Query
from neo4j.exceptions import Neo4jError

def enc(v):
    if v is None: return ["null", ""]
    if isinstance(v, bool): return ["bool", str(v).lower()]
    if isinstance(v, int): return ["int", str(v)]
    if isinstance(v, float): return ["float", repr(v)]
    if isinstance(v, str): return ["str", v]
    if isinstance(v, list): return ["list", [enc(x) for x in v]]
    return ["other:" + type(v).__name__, str(v)]

drv = GraphDatabase.driver("bolt://127.0.0.1:17699", auth=None)
for i in range(60):
    try: drv.verify_connectivity(); break
    except Exception: time.sleep(2)
else: sys.exit("neo4j not reachable")
n = 0
with drv.session() as s, open(sys.argv[2], "w", encoding="utf-8") as o:
    s.run("MATCH (n) DETACH DELETE n").consume()
    print("#META", s.run("CALL dbms.components() YIELD name, versions RETURN name, versions").single().data(), flush=True)
    for line in open(sys.argv[1], encoding="utf-8"):
        if not line.strip(): continue
        q = json.loads(line); text = q.get("qn", q["q"]); r = {"id": q["id"]}
        try:
            res = s.run(Query(text, timeout=30)); rows = []
            for rec in res:
                rows.append({k: enc(rec[k]) for k in rec.keys()})
                if len(rows) > 5000: break
            res.consume(); r["ok"] = True; r["rows"] = rows
        except Neo4jError as e:
            r["ok"] = False; r["err"] = f"{type(e).__name__}: {e}".replace("\n", " ")[:300]
        except Exception as e:
            r["ok"] = False; r["err"] = f"DRIVER: {type(e).__name__}: {e}".replace("\n", " ")[:300]
        o.write(json.dumps(r, ensure_ascii=False) + "\n"); n += 1
        if n % 500 == 0: o.flush(); print("done", n, flush=True)
