# REMOVE WHEN: the protocol-diff candidates of 2026-10-17 are filed or dropped.
# Loads the shared spec over the HTTP command API (the only load route). Usage: PFD_PW=... python3 load.py
import base64, json, os, urllib.request, urllib.error
from spec import COLS, NAMES, ROWS, LINKS, NUMS, EDGES
H = "http://127.0.0.1:22480"; A = "Basic " + base64.b64encode(f"root:{os.environ['PFD_PW']}".encode()).decode()
def post(path, body):
    req = urllib.request.Request(H + path, json.dumps(body).encode(), {"Authorization": A, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r: return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, e.read().decode(errors="replace")[:300]); return {}
def sql(c, **params): return post("/api/v1/command/pfd", {"language": "sql", "command": c, "params": params})
post("/api/v1/server", {"command": "create database pfd"})
sql("CREATE DOCUMENT TYPE Emb")
for t, kind in [("Doc", "DOCUMENT"), ("PV", "VERTEX"), ("Wr", "VERTEX")]:
    sql(f"CREATE {kind} TYPE {t}"); sql(f"CREATE PROPERTY {t}.id INTEGER")
    for c, ty in COLS:
        if t == "Wr" and c in ("c_emb", "c_link"): continue
        sql(f"CREATE PROPERTY {t}.{c} {ty}")
sql("CREATE EDGE TYPE PE"); sql("CREATE PROPERTY PE.w DOUBLE"); sql("CREATE PROPERTY PE.tag STRING"); sql("CREATE PROPERTY PE.ts DATETIME_NANOS")
sql("CREATE VERTEX TYPE Num"); sql("CREATE PROPERTY Num.k INTEGER"); sql("CREATE PROPERTY Num.i INTEGER")
sql("CREATE PROPERTY Num.dec DECIMAL"); sql("CREATE PROPERTY Num.d DOUBLE")
for i, row in ROWS.items():
    r = dict(id=i, **row); sets = ", ".join(f"{k} = :{k}" for k in r)
    for stmt in (f"INSERT INTO Doc SET {sets}", f"CREATE VERTEX PV SET {sets}"):
        res = sql(stmt, **r)
        if not res.get("result"): print("LOAD FAIL", i, stmt[:30], res)
print("lone surrogate insert:", str(sql("INSERT INTO Doc SET id = -8, c_str = :s", s="x\ud800y"))[:230])
for t in ("Doc", "PV"):
    rids = {x["id"]: x["r"] for x in sql(f"SELECT id, @rid AS r FROM {t}").get("result", [])}
    for a, b in LINKS.items(): sql(f"UPDATE {t} SET c_link = :r WHERE id = :id", r=rids[b], id=a)
for k, i, dec, d in NUMS: sql("CREATE VERTEX Num SET k = :k, i = :i, dec = :dec, d = :d", k=k, i=i, dec=dec, d=d)
for a, b, w, tag, ts in EDGES:
    res = sql("CREATE EDGE PE FROM (SELECT FROM PV WHERE id = :a) TO (SELECT FROM PV WHERE id = :b) SET w = :w, tag = :tag, ts = :ts", a=a, b=b, w=w, tag=tag, ts=ts)
    if not res.get("result"): print("EDGE FAIL", a, b, res)
for t in ("Doc", "PV", "Num", "PE"): print(t, sql(f"SELECT count(*) AS n FROM {t}").get("result"))
