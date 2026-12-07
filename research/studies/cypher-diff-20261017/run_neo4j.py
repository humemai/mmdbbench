#!/usr/bin/env python3
"""run_neo4j.py build DATADIR | run QUERIES OUT | repro SPEC OUT     (Bolt 127.0.0.1:17687, neo4j driver 6.3.1)"""
import json, sys, time
import neo4j
from neo4j import GraphDatabase, Query
import os
# BOLT, BOLT_AUTH (2026-10-20, the access-path differential): another Bolt server (ArcadeDB's Bolt plugin) and its user:password
_auth = os.environ.get("BOLT_AUTH")
drv = GraphDatabase.driver(os.environ.get("BOLT", "bolt://127.0.0.1:17687"), auth=tuple(_auth.split(":", 1)) if _auth else None)

def jl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]

def val(v):
    if isinstance(v, neo4j.graph.Node): return {"id": v.get("id"), "_labels": sorted(v.labels)}
    if isinstance(v, neo4j.graph.Relationship): return {"_rel": v.type}
    if isinstance(v, neo4j.graph.Path): return {"_path": len(v.relationships)}
    if isinstance(v, list): return [val(x) for x in v]
    if isinstance(v, dict): return {k: val(x) for k, x in v.items()}
    return v

def run_q(s, q, tmo=30):
    t0 = time.time()
    try:
        res = s.run(Query(q, timeout=tmo))
        rows = []
        for r in res:
            if len(rows) >= 20000: return {"ok": False, "err": "TOOBIG"}
            rows.append({k: val(r[k]) for k in r.keys()})
        return {"ok": True, "rows": rows, "ms": int((time.time() - t0) * 1000)}
    except Exception as e:
        msg = f"{type(e).__name__}: {e}".replace("\n", " ")[:400]
        if "timed out" in msg.lower() or "terminated" in msg.lower(): msg = "TIMEOUT"
        return {"ok": False, "err": msg}

def build(d):
    with drv.session() as s:
        s.run("MATCH (n) DETACH DELETE n").consume()
        for lab in ("Person", "N"): s.run(f"CREATE INDEX idx_{lab} IF NOT EXISTS FOR (n:{lab}) ON (n.id)").consume()
        s.run("CALL db.awaitIndexes(300)").consume()
        for lab, fn in (("Person", "ldbc_person"), ("N", "syn_nodes")):
            rows = jl(f"{d}/{fn}.jsonl")
            for i in range(0, len(rows), 2000):
                s.run(f"UNWIND $rows AS r CREATE (n:{lab}) SET n = r", rows=rows[i:i+2000]).consume()
        ks = jl(f"{d}/ldbc_knows.jsonl")
        for i in range(0, len(ks), 5000):
            s.run("UNWIND $rows AS r MATCH (a:Person {id:r.src}),(b:Person {id:r.dst}) CREATE (a)-[x:KNOWS {since:r.since}]->(b)", rows=ks[i:i+5000]).consume()
        es = jl(f"{d}/syn_edges.jsonl")
        for t in ("R", "R2"):
            rows = [{"src": e["src"], "dst": e["dst"], "p": {k: v for k, v in e.items() if k in ("w", "t")}} for e in es if e["type"] == t]
            s.run(f"UNWIND $rows AS r MATCH (a:N {{id:r.src}}),(b:N {{id:r.dst}}) CREATE (a)-[x:{t}]->(b) SET x = r.p", rows=rows).consume()
        print("#META neo4j built", s.run("MATCH (n) RETURN count(n) AS c").single()["c"], s.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"])
        print("#META", s.run("CALL dbms.components() YIELD name, versions RETURN name, versions").single().data())

def main():
    mode = sys.argv[1]
    if mode == "build": return build(sys.argv[2])
    if mode == "repro":
        spec = json.load(open(sys.argv[2]))
        with drv.session() as s:
            s.run("MATCH (n) DETACH DELETE n").consume()
            try:
                for st in spec["setup"]: s.run(st).consume()
            except Exception as e:
                json.dump([{"ok": False, "err": "SETUP " + str(e)[:300]}], open(sys.argv[3], "w")); return
            json.dump([run_q(s, q) for q in spec["queries"]], open(sys.argv[3], "w"), ensure_ascii=False)
        return
    qs = jl(sys.argv[2])
    with drv.session() as s, open(sys.argv[3], "w", encoding="utf-8") as o:
        for i, q in enumerate(qs):
            r = run_q(s, q["q"]); r["id"] = q["id"]
            o.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
            if i % 200 == 199: o.flush(); print("done", i + 1, flush=True)
main()
