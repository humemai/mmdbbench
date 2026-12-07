#!/usr/bin/env python3
"""run_ladybug.py build DATADIR DBPATH | run DBPATH QUERIES OUT | repro SPEC OUT     (ladybug 0.21.2)"""
import csv, json, os, shutil, sys, time
import ladybug

def jl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]

DDL = [
 "CREATE NODE TABLE Person(id INT64, firstName STRING, lastName STRING, gender STRING, age INT64, city INT64, browser STRING, PRIMARY KEY(id))",
 "CREATE REL TABLE KNOWS(FROM Person TO Person, since INT64)",
 "CREATE NODE TABLE N(id INT64, g INT64, i INT64, f DOUBLE, s STRING, b BOOLEAN, li INT64[], ls STRING[], PRIMARY KEY(id))",
 "CREATE REL TABLE R(FROM N TO N, w INT64, t STRING)",
 "CREATE REL TABLE R2(FROM N TO N)",
]

def val(v):
    if isinstance(v, dict):
        if "_label" in v or "_id" in v or "_src" in v:
            return {"id": v.get("id"), "_labels": [v["_label"]] if "_label" in v else None} if "id" in v else {"_rel": v.get("_label")}
        return {k: val(x) for k, x in v.items()}
    if isinstance(v, list): return [val(x) for x in v]
    return v

def run_q(conn, q, tmo=30000):
    t0 = time.time()
    try:
        try: conn.set_query_timeout(tmo)
        except Exception: pass
        res = conn.execute(q)
        if isinstance(res, list): res = res[-1]
        cols = res.get_column_names(); rows = []
        try: tys = [str(t) for t in res.get_column_data_types()]
        except Exception: tys = [""] * len(cols)
        big = [("INT128" in t) for t in tys]
        def fix(v, b): return int(v) if b and isinstance(v, str) else v
        while res.has_next():
            if len(rows) >= 20000: return {"ok": False, "err": "TOOBIG"}
            rows.append({c: val(fix(x, b)) for c, x, b in zip(cols, res.get_next(), big)})
        return {"ok": True, "rows": rows, "ms": int((time.time() - t0) * 1000)}
    except Exception as e:
        msg = f"{type(e).__name__}: {e}".replace("\n", " ")[:400]
        if "timeout" in msg.lower() or "interrupt" in msg.lower(): msg = "TIMEOUT"
        return {"ok": False, "err": msg}

def build(d, path):
    if os.path.exists(path): shutil.rmtree(path, ignore_errors=True);
    if os.path.exists(path): os.remove(path)
    db = ladybug.Database(path, max_num_threads=4); c = ladybug.Connection(db)
    for s in DDL: c.execute(s)
    tmp = os.path.dirname(path)
    with open(f"{tmp}/lb_person.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        for p in jl(f"{d}/ldbc_person.jsonl"): w.writerow([p["id"], p["firstName"], p["lastName"], p["gender"], p["age"], p["city"], p["browser"]])
    with open(f"{tmp}/lb_knows.csv", "w", newline="") as f:
        w = csv.writer(f)
        for e in jl(f"{d}/ldbc_knows.jsonl"): w.writerow([e["src"], e["dst"], e["since"]])
    c.execute(f"COPY Person FROM '{tmp}/lb_person.csv' (HEADER=false)")
    c.execute(f"COPY KNOWS FROM '{tmp}/lb_knows.csv' (HEADER=false)")
    for n in jl(f"{d}/syn_nodes.jsonl"):
        p = {k: n.get(k) for k in ("id", "g", "i", "f", "s", "b", "li", "ls")}
        # typed casts so None / empty list parameters bind
        c.execute("CREATE (:N {id:$id, g:$g, i:$i, f:$f, s:$s, b:$b, li:CAST($li AS INT64[]), ls:CAST($ls AS STRING[])})", p)
    for e in jl(f"{d}/syn_edges.jsonl"):
        if e["type"] == "R":
            c.execute("MATCH (a:N {id:$s}),(b:N {id:$d}) CREATE (a)-[:R {w:$w, t:$t}]->(b)", {"s": e["src"], "d": e["dst"], "w": e.get("w"), "t": e.get("t")})
        else:
            c.execute("MATCH (a:N {id:$s}),(b:N {id:$d}) CREATE (a)-[:R2]->(b)", {"s": e["src"], "d": e["dst"]})
    print("#META ladybug", ladybug.__version__, c.execute("MATCH (n:Person) RETURN count(*)").get_next(), c.execute("MATCH ()-[r:KNOWS]->() RETURN count(*)").get_next(),
          c.execute("MATCH (n:N) RETURN count(*)").get_next(), c.execute("MATCH ()-[r:R]->() RETURN count(*)").get_next())

def main():
    mode = sys.argv[1]
    if mode == "build": return build(sys.argv[2], sys.argv[3])
    if mode == "repro":
        spec = json.load(open(sys.argv[2])); p = os.path.expanduser("~/build-scratch/cypher-diff/work/lb_repro")
        shutil.rmtree(p, ignore_errors=True)
        if os.path.exists(p): os.remove(p)
        db = ladybug.Database(p, max_num_threads=2); c = ladybug.Connection(db)
        try:
            for s in spec["ddl_ladybug"] + spec["setup"]: c.execute(s)
        except Exception as e:
            json.dump([{"ok": False, "err": "SETUP " + str(e)[:300]}], open(sys.argv[3], "w")); return
        json.dump([run_q(c, q) for q in spec["queries"]], open(sys.argv[3], "w"), ensure_ascii=False); return
    db = ladybug.Database(sys.argv[2], read_only=True, max_num_threads=4); c = ladybug.Connection(db)
    with open(sys.argv[4], "w", encoding="utf-8") as o:
        for i, q in enumerate(jl(sys.argv[3])):
            r = run_q(c, q["q"]); r["id"] = q["id"]
            o.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
            if i % 200 == 199: o.flush(); print("done", i + 1, flush=True)
main()
