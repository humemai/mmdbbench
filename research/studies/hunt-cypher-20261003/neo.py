#!/usr/bin/env python3
"""Differential harness, Neo4j side: load the typed-JSON graph, run the JSONL queries, write canonical JSONL.

usage: neo.py graph.json queries.jsonl out.jsonl
"""
import json
import math
import os
import sys

from neo4j import GraphDatabase
from neo4j.graph import Node, Path, Relationship

HERE = os.path.dirname(os.path.abspath(__file__))
PW = open(os.path.join(HERE, ".neo4j-pass")).read().strip()
URI = os.environ.get("NEO4J_URI", "bolt://127.0.0.1:17687")


def typed(v):
    if v is None or isinstance(v, (bool, str)):
        return v
    if isinstance(v, list):
        return [typed(x) for x in v]
    if "I" in v:
        return int(v["I"])
    if "F" in v:
        return float(v["F"])
    if "M" in v:
        return {k: typed(x) for k, x in v["M"].items()}
    raise ValueError(v)


def enc(v):
    if v is None or isinstance(v, (bool, str)):
        return v
    if isinstance(v, int):
        return {"I": v}
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return {"F": repr(v).replace("nan", "NaN").replace("inf", "Infinity")}
        return {"F": v}
    if isinstance(v, Node):
        return {"N": enc(v.get("id"))}
    if isinstance(v, Relationship):
        return {"R": enc(v.get("eid")), "t": v.type}
    if isinstance(v, Path):
        out = [enc(v.nodes[0])]
        for i, r in enumerate(v.relationships):
            out.append(enc(r))
            out.append(enc(v.nodes[i + 1]))
        return {"P": out}
    if isinstance(v, dict):
        return {"M": {k: enc(x) for k, x in sorted(v.items())}}
    if isinstance(v, (list, tuple)):
        return [enc(x) for x in v]
    return {"X": str(v)}


def rows(result):
    out = []
    for rec in result:
        out.append({k: enc(rec[k]) for k in sorted(rec.keys())})
    return out


def load(drv, g):
    with drv.session() as s:
        s.run("MATCH (n) CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 1000 ROWS").consume()
        for idx in s.run("SHOW INDEXES YIELD name, type WHERE type <> 'LOOKUP' RETURN name").values():
            s.run(f"DROP INDEX {idx[0]}").consume()
        groups = {}
        for n in g["nodes"]:
            groups.setdefault(tuple(n["labels"]), []).append({k: typed(v) for k, v in n["props"].items()})
        for labels, props in groups.items():
            lab = "".join(":" + x for x in labels)
            s.run(f"UNWIND $rows AS p CREATE (n{lab}) SET n = p", rows=props).consume()
        etypes = {}
        for e in g["edges"]:
            etypes.setdefault(e["type"], []).append({"s": e["src"], "d": e["dst"], "p": {k: typed(v) for k, v in e["props"].items()}})
        for t, rws in etypes.items():
            # one statement per edge type, edges created in eid order
            s.run(f"UNWIND $rows AS r MATCH (a {{id: r.s}}), (b {{id: r.d}}) CREATE (a)-[e:{t}]->(b) SET e = r.p", rows=rws).consume()
        cnt = s.run("MATCH (n) RETURN count(n) AS n").single()["n"], s.run("MATCH ()-[r]->() RETURN count(r) AS n").single()["n"]
        assert cnt == (len(g["nodes"]), len(g["edges"])), (cnt, len(g["nodes"]), len(g["edges"]))


def main():
    gpath, qpath, opath = sys.argv[1:4]
    g = json.load(open(gpath))
    drv = GraphDatabase.driver(URI, auth=("neo4j", PW), notifications_min_severity="OFF")
    if "--noload" not in sys.argv:
        load(drv, g)
    n = errs = 0
    with open(qpath) as fin, open(opath, "w") as fout, drv.session() as s:
        for line in fin:
            if not line.strip():
                continue
            q = json.loads(line)
            params = {k: typed(v) for k, v in q.get("params", {}).items()}
            try:
                if "readback" in q:
                    tx = s.begin_transaction()
                    try:
                        w = rows(tx.run(q["q"], **params))
                        r = rows(tx.run(q["readback"], **params))
                        res = {"w": w, "r": r}
                    finally:
                        tx.rollback()
                else:
                    res = {"rows": rows(s.run(q["q"], **params))}
            except Exception as ex:  # noqa: BLE001
                res = {"err": f"{type(ex).__name__}: {str(ex)[:300]}"}
                errs += 1
            fout.write(json.dumps({"id": q["id"], "res": res}) + "\n")
            n += 1
    print(f"neo4j queries={n} errors={errs}")
    drv.close()


if __name__ == "__main__":
    main()
