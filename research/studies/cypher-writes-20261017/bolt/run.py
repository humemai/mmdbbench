# REMOVE WHEN: the Cypher write candidates of 2026-10-17 are filed or dropped.
# run.py PROTOCOL CASE...   PROTOCOL: bolt-auto | bolt-tx | http ; CASE: 1..4
# One fresh database per (case, protocol); the graph is read back over HTTP in every case.
import base64, json, os, sys, threading, time, urllib.request, urllib.error
from neo4j import GraphDatabase, basic_auth

PW = os.environ["CW_PW"]; HTTP = "http://127.0.0.1:12480"; BOLT = "bolt://127.0.0.1:17687"
AUTH = "Basic " + base64.b64encode(f"root:{PW}".encode()).decode()
CASES = {
  "1": ("create-then-error", "", "CREATE (:A {k: 1}) WITH 1 AS z RETURN 1 / (z - 1) AS e"),
  "2": ("set-then-error", "CREATE (:A {k: 0}), (:A {k: 1})", "MATCH (n:A) WITH n ORDER BY n.k SET n.i = 10 / (n.k - 1)"),
  "3": ("merge-pairs", "CREATE (:A {k: 0}), (:A {k: 1}), (:A {k: 2})", "MATCH (a:A), (b:A) WHERE a.k < b.k MERGE (a)-[:S]->(b)"),
  "4": ("label-round-trip", "CREATE (:A {k: 0})", "MATCH (n:A) REMOVE n:A SET n:A RETURN labels(n) AS l"),
}

def http(path, body, timeout=60):
    req = urllib.request.Request(HTTP + path, json.dumps(body).encode(), {"Authorization": AUTH, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors="replace")
        try: return e.code, json.loads(raw)
        except Exception: return e.code, {"raw": raw}

def cypher_http(db, q, timeout=60): return http(f"/api/v1/command/{db}", {"language": "cypher", "command": q}, timeout)

def graph(db):
    s, r = cypher_http(db, "MATCH (n) RETURN labels(n) AS l, properties(n) AS p ORDER BY n.k", 10)
    if s != 200: return f"READBACK FAILED {s} {r}"
    nodes = [f"{x['l']}{x['p']}" for x in r["result"]]
    s, r2 = cypher_http(db, "MATCH ()-[r]->() RETURN count(r) AS c", 10)
    rels = r2["result"][0]["c"] if s == 200 else f"? ({s})"
    return f"nodes {nodes}, relationships {rels}"

def short(e):
    m = str(e).split("\n")[0]
    import re; m = re.sub(r"#\d+:\d+", "#R", m)
    return f"error {type(e).__name__}[{getattr(e, 'code', '')}]: {m}"

def do_bolt(db, q, tx):
    with GraphDatabase.driver(BOLT, auth=basic_auth("root", PW)) as drv:
        with drv.session(database=db) as ses:
            try:
                if tx:
                    t = ses.begin_transaction()
                    try:
                        t.run(q).consume(); t.commit()
                    except Exception:
                        try: t.rollback()
                        except Exception: pass
                        raise
                else:
                    ses.run(q).consume()
                return "ok"
            except Exception as e:
                return short(e)

def do_http(db, q):
    s, r = cypher_http(db, q)
    return "ok" if s == 200 else f"error HTTP {s}: {str(r.get('detail') or r.get('error') or r).splitlines()[0][:200]}"

def main():
    proto, ids = sys.argv[1], sys.argv[2:]
    hung = False
    for i in ids:
        name, setup, q = CASES[i]
        db = f"c{i}_{proto.replace('-', '_')}"
        http("/api/v1/server", {"command": f"drop database {db}"})
        s, r = http("/api/v1/server", {"command": f"create database {db}"})
        assert s == 200, (s, r)
        for c in ("create vertex type A", "create vertex type B", "create edge type R", "create edge type S"):
            s, r = http(f"/api/v1/command/{db}", {"language": "sql", "command": c}); assert s == 200, (s, r)
        if setup:
            s, r = cypher_http(db, setup); assert s == 200, (s, r)
        before = graph(db)
        box = {}
        fn = (lambda: do_http(db, q)) if proto == "http" else (lambda: do_bolt(db, q, proto == "bolt-tx"))
        th = threading.Thread(target=lambda: box.update(out=fn()), daemon=True); th.start(); th.join(15)
        out = box.get("out", "NO ANSWER AFTER 15 s")
        if "out" not in box: hung = True
        print(f"RESULT case {i} {name} | {proto} | {out} | before: {graph(db) if False else before} | after: {graph(db)}", flush=True)
    if hung:
        print("HUNG", flush=True); sys.stdout.flush(); os._exit(3)
    os._exit(0)
main()
