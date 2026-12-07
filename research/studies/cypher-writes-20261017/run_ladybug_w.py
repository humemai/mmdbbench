#!/usr/bin/env python3
"""run_ladybug_w.py CASES OUT   (ladybug 0.21.2; typed schema: tables A,B with k,i,s,b,li; rel tables R,S with w,t; SERIAL pk hidden)"""
import json, os, shutil, sys
import ladybug
NP = "(pk SERIAL, k INT64, i INT64, s STRING, b BOOLEAN, li INT64[], PRIMARY KEY(pk))"
RP = "(FROM A TO A, FROM A TO B, FROM B TO A, FROM B TO B, w INT64, t STRING)"
DDL = ["CREATE NODE TABLE A" + NP, "CREATE NODE TABLE B" + NP, "CREATE REL TABLE R" + RP, "CREATE REL TABLE S" + RP]
HID = ("_ID", "_LABEL", "pk", "_SRC", "_DST")
def ex(conn, q):
    res = conn.execute(q)
    if isinstance(res, list): res = res[-1]
    cols = res.get_column_names(); out = []
    try: tys = [str(t) for t in res.get_column_data_types()]
    except Exception: tys = [""] * len(cols)
    while res.has_next():
        out.append({c: (int(x) if "INT128" in t and isinstance(x, str) else x) for c, x, t in zip(cols, res.get_next(), tys)})
    return out
def nd(v): return {"l": [v["_LABEL"]], "p": {k: x for k, x in v.items() if k not in HID}}
def main():
    p = os.path.expanduser("~/build-scratch/cypher-writes/lb_db"); shutil.rmtree(p, ignore_errors=True)
    if os.path.exists(p): os.remove(p)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    db = ladybug.Database(p, max_num_threads=2); conn = ladybug.Connection(db)
    for d in DDL: conn.execute(d)
    try: conn.set_query_timeout(30000)
    except Exception: pass
    cases = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8") if l.strip()]
    with open(sys.argv[2], "w", encoding="utf-8") as o:
        for i, c in enumerate(cases):
            rec = {"id": c["id"]}
            try:
                ex(conn, "MATCH (n:A) DETACH DELETE n"); ex(conn, "MATCH (n:B) DETACH DELETE n")
                if c["setup"]: ex(conn, c["setup"])
                rec["pre"] = [ex(conn, "MATCH (n) RETURN count(*) AS c")[0]["c"], ex(conn, "MATCH ()-[r]->() RETURN count(*) AS c")[0]["c"]]
            except Exception as e:
                rec.update(ok=False, setup_err=str(e)[:300]); o.write(json.dumps(rec) + "\n"); continue
            try:
                rec["rows"] = ex(conn, c["q"]); rec["ok"] = True
            except Exception as e:
                rec["ok"] = False; rec["err"] = (type(e).__name__ + ": " + str(e)).replace("\n", " ")[:400]
            try:
                rec["nodes"] = [nd(r["n"]) for t in "AB" for r in ex(conn, f"MATCH (n:{t}) RETURN n")]
                rec["rels"] = [{"al": [r["a"]["_LABEL"]], "ap": nd(r["a"])["p"], "t": r["r"]["_LABEL"], "rp": {k: x for k, x in r["r"].items() if k not in HID},
                                "bl": [r["b"]["_LABEL"]], "bp": nd(r["b"])["p"]} for r in ex(conn, "MATCH (a)-[r]->(b) RETURN a, r, b")]
            except Exception as e:
                rec["rb_err"] = str(e)[:300]
            o.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
            if i % 200 == 199: o.flush(); print("done", i + 1, flush=True)
main()
