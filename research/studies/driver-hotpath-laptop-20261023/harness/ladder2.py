# Orientation ladder 2: facade-level variants of the one-row read, all through httpx's PUBLIC API, vs bare httpx and the shipped driver. One process, interleaved rounds.
import sys, os, time, json, statistics, base64
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import routes as R
from common import *
import httpx
from arcadedb_driver import ArcadeDBServer, basic_auth, QueryEnvelope
srv = ArcadeDBServer(base_url="http://%s:%d" % (HOST, HTTP_PORT), auth=basic_auth(USER, PASSWORD)); db = srv.db(DB)
hx = srv.raw.get_httpx_client()
ST = R.sql_named("read1", c=1)
PATH = "/api/v1/query/%s" % DB
ENC = json.JSONEncoder(ensure_ascii=False, separators=(",", ":"), allow_nan=False)
URLO = hx.base_url.copy_with(raw_path=hx.base_url.raw_path + PATH.lstrip("/").encode())
CT = {"Content-Type": "application/json"}
arms = {}
arms["driver shipped"] = lambda i: db.query(language="sql", command=ST, params=R.sql_params("read1", i)).result
arms["bare httpx.post rel url json="] = lambda i: hx.post(PATH, json={"command": ST, "language": "sql", "params": R.sql_params("read1", i)}).json()["result"]

def env(resp):
    d = resp.json()
    return QueryEnvelope(result=d["result"], limit=d["limit"], returned=d["returned"], truncated=d["truncated"])
def v1(i):   # no models: same httpx call as the generated one (relative url, json=)
    r = hx.request("POST", PATH, json={"command": ST, "language": "sql", "params": R.sql_params("read1", i)}, headers=CT)
    assert r.status_code == 200
    return env(r).result
arms["V1 no models (rel url, json=)"] = v1
def v2(i):   # + absolute URL object cached
    r = hx.request("POST", URLO, json={"command": ST, "language": "sql", "params": R.sql_params("read1", i)}, headers=CT)
    assert r.status_code == 200
    return env(r).result
arms["V2 + cached absolute URL"] = v2
def v3(i):   # + content=bytes from a module-level encoder
    r = hx.request("POST", URLO, content=ENC.encode({"command": ST, "language": "sql", "params": R.sql_params("read1", i)}).encode(), headers=CT)
    assert r.status_code == 200
    return env(r).result
arms["V3 + content=bytes"] = v3
def v3b(i):   # content bytes with stdlib default json.dumps (cached encoder, spaces, ASCII escapes)
    r = hx.request("POST", URLO, content=json.dumps({"command": ST, "language": "sql", "params": R.sql_params("read1", i)}).encode(), headers=CT)
    assert r.status_code == 200
    return env(r).result
arms["V3b content=bytes json.dumps default"] = v3b
def v4(i):   # build_request + send explicitly
    req = hx.build_request("POST", URLO, content=ENC.encode({"command": ST, "language": "sql", "params": R.sql_params("read1", i)}).encode(), headers=CT)
    r = hx.send(req)
    assert r.status_code == 200
    return env(r).result
arms["V4 build_request + send"] = v4
def v5(i):   # headers dict reused (shared) vs fresh
    r = hx.post(URLO, content=ENC.encode({"command": ST, "language": "sql", "params": R.sql_params("read1", i)}).encode(), headers=CT)
    return env(r).result
arms["V5 hx.post"] = v5

def v6(i):   # abs URL + json= and NO headers argument
    r = hx.request("POST", URLO, json={"command": ST, "language": "sql", "params": R.sql_params("read1", i)})
    assert r.status_code == 200
    return env(r).result
arms["V6 abs url, json=, no headers arg"] = v6
HCT = httpx.Headers(CT)
def v7(i):
    r = hx.request("POST", URLO, content=ENC.encode({"command": ST, "language": "sql", "params": R.sql_params("read1", i)}).encode(), headers=HCT)
    assert r.status_code == 200
    return env(r).result
arms["V7 content=, prebuilt httpx.Headers"] = v7
def v8(i):
    r = hx.request("POST", URLO, json={"command": ST, "language": "sql", "params": R.sql_params("read1", i)}, headers=CT)
    assert r.status_code == 200
    return env(r).result
arms["V8 abs url, json=, headers=CT (generated parity)"] = v8
names = list(arms)
N, W, ROUNDS = 1500, 300, 7
res = {n: [] for n in names}
for n in names:
    for i in range(W): arms[n](i)
ans = {n: json.dumps(arms[n](7), sort_keys=True) for n in names}
assert len(set(ans.values())) == 1, ans
for rd in range(ROUNDS):
    order = names[rd % len(names):] + names[:rd % len(names)]
    for n in order:
        f = arms[n]; ts = []
        for i in range(N):
            a = time.perf_counter(); f(500 + i); ts.append(time.perf_counter() - a)
        ts.sort(); res[n].append(ts[N // 2] * 1e6)
ds = statistics.median(res["driver shipped"])
print("| arm | median of per-round p50 (us) | shipped / arm |"); print("|---|---|---|")
for n in names:
    m = statistics.median(res[n]); print("| %s | %.0f | %.2fx |" % (n, m, ds / m))
