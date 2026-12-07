#!/usr/bin/env python3
"""REMOVE WHEN: see run-access.sh. run_http.py QUERIES OUT: every query POSTed to ArcadeDB's HTTP API (/api/v1/query/arcdb, opencypher),
rows as the server's "result" array, in Arc.java's output shape."""
import base64, json, sys, time, urllib.request, urllib.error
URL = "http://127.0.0.1:12480/api/v1/query/arcdb"
AUTH = "Basic " + base64.b64encode(b"root:diffpass123").decode()
with open(sys.argv[2], "w", encoding="utf-8") as out:
    for line in open(sys.argv[1], encoding="utf-8"):
        if not line.strip(): continue
        q = json.loads(line); t0 = time.time()
        req = urllib.request.Request(URL, data=json.dumps({"language": "opencypher", "command": q["q"]}).encode(),
                                     headers={"Content-Type": "application/json", "Authorization": AUTH})
        try:
            with urllib.request.urlopen(req, timeout=35) as r: body = json.loads(r.read())
            rows = body.get("result")
            o = {"id": q["id"], "ok": False, "err": "TOOBIG"} if body.get("truncated") or (isinstance(rows, list) and len(rows) > 20000) else {"id": q["id"], "ok": True, "ms": int((time.time() - t0) * 1000), "rows": rows}
        except urllib.error.HTTPError as e:
            try: msg = json.loads(e.read()).get("exception") or str(e)
            except Exception: msg = str(e)
            o = {"id": q["id"], "ok": False, "err": f"{msg}"[:400]}
        except Exception as e:
            o = {"id": q["id"], "ok": False, "err": ("TIMEOUT" if "timed out" in str(e) else f"{type(e).__name__}: {e}")[:400]}
        out.write(json.dumps(o) + "\n")
