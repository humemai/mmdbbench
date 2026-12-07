#!/usr/bin/env python3
"""Run draft Cypher against the pinned Neo4j on an emptied database, each statement auto-committed.

usage: neo_check.py spec.json     spec = {"name": {"setup": [...], "queries": [...]}, ...}
"""
import json
import os
import sys

from neo4j import GraphDatabase

HERE = os.path.dirname(os.path.abspath(__file__))
PW = open(os.path.join(HERE, ".neo4j-pass")).read().strip()
drv = GraphDatabase.driver("bolt://127.0.0.1:17687", auth=("neo4j", PW), notifications_min_severity="OFF")


def fmt(v):
    from neo4j.graph import Node, Relationship, Path
    if isinstance(v, Node):
        return f"node(id={v.get('id')})"
    if isinstance(v, Relationship):
        return f"rel({v.type} {dict(v)})"
    if isinstance(v, Path):
        return "path[" + ", ".join(str(r.get("eid")) for r in v.relationships) + "]"
    if isinstance(v, list):
        return "[" + ", ".join(fmt(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k}: {fmt(x)}" for k, x in v.items()) + "}"
    return repr(v)


spec = json.load(open(sys.argv[1]))
print("neo4j server:", drv.get_server_info().agent)
for name, s in spec.items():
    print(f"=== {name}")
    with drv.session() as ses:
        ses.run("MATCH (n) DETACH DELETE n").consume()
        for idx in ses.run("SHOW INDEXES YIELD name, type WHERE type <> 'LOOKUP' RETURN name").values():
            ses.run(f"DROP INDEX {idx[0]}").consume()
        for st in s.get("setup", []):
            ses.run(st).consume()
        for q in s["queries"]:
            try:
                rows = [", ".join(f"{k}={fmt(r[k])}" for k in r.keys()) for r in ses.run(q)]
                print(f"{q}\n    -> {rows}")
            except Exception as e:  # noqa: BLE001
                print(f"{q}\n    -> ERROR {type(e).__name__}: {str(e)[:200]}")
drv.close()
