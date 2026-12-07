#!/usr/bin/env python3
"""run_neo4j_w.py CASES OUT   (Bolt 127.0.0.1:17688, my container cwrite-neo4j, neo4j driver 6.3.1): reset, setup, ONE auto-commit write query, read-back."""
import json, sys
import neo4j
from neo4j import GraphDatabase, Query
import os
# BOLT, BOLT_AUTH (2026-10-20, the access-path differential): another Bolt server (ArcadeDB's Bolt plugin) and its user:password
_auth = os.environ.get("BOLT_AUTH")
drv = GraphDatabase.driver(os.environ.get("BOLT", "bolt://127.0.0.1:17688"), auth=tuple(_auth.split(":", 1)) if _auth else None)
NQ = "MATCH (n) RETURN labels(n) AS l, properties(n) AS p"
RQ = "MATCH (a)-[r]->(b) RETURN labels(a) AS al, properties(a) AS ap, type(r) AS t, properties(r) AS rp, labels(b) AS bl, properties(b) AS bp"
def main():
    cases = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8") if l.strip()]
    with drv.session() as s, open(sys.argv[2], "w", encoding="utf-8") as o:
        for i, c in enumerate(cases):
            rec = {"id": c["id"]}
            try:
                s.run("MATCH (n) DETACH DELETE n").consume()
                if c["setup"]: s.run(c["setup"]).consume()
                rec["pre"] = [s.run("MATCH (n) RETURN count(*) AS c").single()["c"], s.run("MATCH ()-[r]->() RETURN count(*) AS c").single()["c"]]
            except Exception as e:
                rec.update(ok=False, setup_err=str(e)[:300]); o.write(json.dumps(rec) + "\n"); continue
            try:
                if os.environ.get("BOLT_TX"):   # (2026-10-20) the write in an explicit transaction, committed, as execute_write does
                    with s.begin_transaction(timeout=30) as tx:
                        rec["rows"] = [r.data() for r in tx.run(c["q"])]; tx.commit()
                else:
                    rec["rows"] = [r.data() for r in s.run(Query(c["q"], timeout=30))]
                rec["ok"] = True
            except Exception as e:
                rec["ok"] = False; rec["err"] = (type(e).__name__ + ": " + str(e)).replace("\n", " ")[:400]
            try:
                rec["nodes"] = [r.data() for r in s.run(NQ)]; rec["rels"] = [r.data() for r in s.run(RQ)]
            except Exception as e:
                rec["rb_err"] = str(e)[:300]
            o.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
            if i % 200 == 199: o.flush(); print("done", i + 1, flush=True)
main()
