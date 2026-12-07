#!/usr/bin/env python3
"""REMOVE WHEN: see run-bolt-w.sh. run_http_w.py CASES OUT: run_neo4j_w.py over ArcadeDB's HTTP API (127.0.0.1:12481, database arcdb):
reset, setup and the one write through /api/v1/command (opencypher, auto-commit), read-back through /api/v1/query."""
import base64, json, sys, urllib.request, urllib.error
B = "http://127.0.0.1:12481/api/v1/"; AUTH = "Basic " + base64.b64encode(b"root:diffpass123").decode()
NQ = "MATCH (n) RETURN labels(n) AS l, properties(n) AS p"
RQ = "MATCH (a)-[r]->(b) RETURN labels(a) AS al, properties(a) AS ap, type(r) AS t, properties(r) AS rp, labels(b) AS bl, properties(b) AS bp"
def call(ep, q):
    req = urllib.request.Request(B + ep + "/arcdb", data=json.dumps({"language": "opencypher", "command": q}).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": AUTH})
    try:
        with urllib.request.urlopen(req, timeout=35) as r: return json.loads(r.read())["result"]
    except urllib.error.HTTPError as e:
        try: b = json.loads(e.read()); msg = (b.get("exception") or "") + ": " + (b.get("detail") or b.get("error") or "")
        except Exception: msg = str(e)
        raise RuntimeError(msg)
def strip(rows): return [{k: v for k, v in r.items() if not k.startswith("@")} for r in rows]
cases = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8") if l.strip()]
with open(sys.argv[2], "w", encoding="utf-8") as o:
    for i, c in enumerate(cases):
        rec = {"id": c["id"]}
        try:
            call("command", "MATCH (n) DETACH DELETE n")
            if c["setup"]: call("command", c["setup"])
            rec["pre"] = [call("query", "MATCH (n) RETURN count(*) AS c")[0]["c"], call("query", "MATCH ()-[r]->() RETURN count(*) AS c")[0]["c"]]
        except Exception as e:
            rec.update(ok=False, setup_err=str(e)[:300]); o.write(json.dumps(rec) + "\n"); continue
        try: rec["rows"] = strip(call("command", c["q"])); rec["ok"] = True
        except Exception as e: rec["ok"] = False; rec["err"] = str(e).replace("\n", " ")[:400]
        try: rec["nodes"] = strip(call("query", NQ)); rec["rels"] = strip(call("query", RQ))
        except Exception as e: rec["rb_err"] = str(e)[:300]
        o.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
