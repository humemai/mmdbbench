# REMOVE WHEN: see mvn_job.sh. Reproducer of ArcadeData/arcadedb#10562 (tae898): the MongoDB protocol after the instance behind a served name is replaced.
# usage: python mongo_repro.py TRIGGER HTTP_PORT MONGO_PORT   TRIGGER = control | restore | closeopen | dropcreate ; prints RESULT|trigger|step|value-or-exception lines. Needs pymongo<4.
import sys, json, base64, urllib.request, urllib.error, time, os
from pymongo import MongoClient
trig, hp, mp = sys.argv[1], sys.argv[2], sys.argv[3]
PW = "playwithdata123"; AUTH = "Basic " + base64.b64encode(f"root:{PW}".encode()).decode()
def http(path, body):
    r = urllib.request.Request(f"http://127.0.0.1:{hp}{path}", data=json.dumps(body).encode(), headers={"Authorization": AUTH, "Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(r, timeout=60) as x: return x.status, json.loads(x.read() or b"{}")
    except urllib.error.HTTPError as e: return e.code, {"error": e.read().decode()[:300]}
def srv(cmd, **kw): return http("/api/v1/server", dict({"command": cmd}, **kw))
def sql(c): return http("/api/v1/command/pdb", {"language": "sql", "command": c})
def new_client(): return MongoClient(f"mongodb://root:{PW}@127.0.0.1:{mp}/?authMechanism=PLAIN&authSource=%24external", serverSelectionTimeoutMS=8000)
def count(c):
    try: return c.pdb.T.count_documents({})
    except Exception as e: return f"EXC {type(e).__name__}: {str(e)[:120]}"
def out(step, v): print(f"RESULT|{trig}|{step}|{v}", flush=True)
srv("create database pdb"); sql("create document type T")
for i in range(5): sql(f"INSERT INTO T SET i = {i}")
old = new_client(); out("before-trigger old-client", count(old))
if trig == "restore":
    import re
    st, b = sql("backup database"); m = re.search(r'"backupFile"\s*:\s*"([^"]+)"', json.dumps(b)); f = os.path.basename(m.group(1)) if m else None
    if not f: out("backup-raw", json.dumps(b)[:300])
    out("backup", f"{st} {f}")
    sql("INSERT INTO T SET i = 99"); sql("INSERT INTO T SET i = 100")      # 7 rows now; the restore brings back 5
    out("http-count-before-restore", sql("select count(*) as c from T")[1].get("result"))
    st, b = srv(f"restore backup pdb {f} as pdb", overwrite=True); out("restore", f"{st} {json.dumps(b)[:100]}")
    expect = 5
elif trig == "closeopen":
    st, b = srv("close database pdb"); out("close", st); out("while-closed old-client", count(old))
    st, b = srv("open database pdb"); out("open", st); expect = 5
elif trig == "dropcreate":
    st, b = srv("drop database pdb"); out("drop", st); st, b = srv("create database pdb"); out("create", st)
    sql("create document type T")
    for i in range(3): sql(f"INSERT INTO T SET i = {i}")
    expect = 3
else: expect = 5
time.sleep(1)
out("http-count-after", sql("select count(*) as c from T")[1].get("result"))
a = count(old); b = count(new_client())
out("after-trigger old-client", a); out("after-trigger new-client", b)
out("VERDICT", "OK" if (a == expect and b == expect) else f"FAIL(expect {expect})")
