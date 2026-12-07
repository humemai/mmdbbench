# Orientation ladder (NOT the measurement protocol): every arm does the same bound one-row SQL read against the live server, in ONE process,
# interleaved in rounds, so the layers of cost can be ordered quickly. The protocol runs (fresh process per arm, 12 reps) are in coordinator.py.
import sys, os, time, json, statistics, http.client, base64
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import routes as R
from common import *
import httpx

AUTH = "Basic " + base64.b64encode(("%s:%s" % (USER, PASSWORD)).encode()).decode()
PATH = "/api/v1/query/%s" % DB
ST = R.sql_named("read1", c=1)
def body_for(i):
    return {"language": "sql", "command": ST, "params": R.sql_params("read1", i)}

arms = {}
# --- ceiling
hc = http.client.HTTPConnection(HOST, HTTP_PORT); hc.connect()
import socket; hc.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
HC_H = {"Authorization": AUTH, "Content-Type": "application/json", "Accept": "*/*", "Accept-Encoding": "gzip, deflate", "Connection": "keep-alive"}
def raw_hc(i):
    hc.request("POST", PATH, body=json.dumps(body_for(i), allow_nan=False).encode(), headers=HC_H)
    r = hc.getresponse(); return json.loads(r.read())["result"]
arms["raw http.client"] = raw_hc
import lean_http
ls = lean_http.Session(); ls.auth = (USER, PASSWORD)
URL = "http://%s:%d%s" % (HOST, HTTP_PORT, PATH)
arms["lean_http (lane)"] = lambda i: ls.post(URL, json=body_for(i), timeout=600).json()["result"]
import requests
rq = requests.Session(); rq.auth = (USER, PASSWORD)
arms["requests.Session"] = lambda i: rq.post(URL, json=body_for(i), timeout=600).json()["result"]
# --- httpx floors, built exactly as the driver builds its client (base_url, Authorization header, timeout None)
def mk(**kw):
    return httpx.Client(base_url="http://%s:%d" % (HOST, HTTP_PORT), headers={"Authorization": AUTH}, timeout=None, **kw)
hx = mk()
arms["httpx.post rel url, json="] = lambda i: hx.post(PATH, json=body_for(i)).json()["result"]
hx_abs = URL
arms["httpx.post abs url, json="] = lambda i: hx.post(hx_abs, json=body_for(i)).json()["result"]
URLO = httpx.URL(URL)
arms["httpx.post URL object, json="] = lambda i: hx.post(URLO, json=body_for(i)).json()["result"]
CT = {"Content-Type": "application/json"}
def hx_content(i):
    return hx.post(URLO, content=json.dumps(body_for(i), ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode(), headers=CT).json()["result"]
arms["httpx.post URL obj, content=bytes"] = hx_content
hx2 = mk(trust_env=False, limits=httpx.Limits(max_connections=1, max_keepalive_connections=1))
arms["httpx trust_env=False, limits"] = lambda i: hx2.post(URLO, json=body_for(i)).json()["result"]
# --- the shipped driver
from arcadedb_driver import ArcadeDBServer, basic_auth
srv = ArcadeDBServer(base_url="http://%s:%d" % (HOST, HTTP_PORT), auth=basic_auth(USER, PASSWORD)); db = srv.db(DB)
arms["driver shipped"] = lambda i: db.query(language="sql", command=ST, params=R.sql_params("read1", i)).result
# --- prebuilt Request via client.send (skips build_request merge work)
hx3 = mk()
def hx_send(i):
    req = httpx.Request("POST", URLO, headers={"Authorization": AUTH, "Content-Type": "application/json"}, content=json.dumps(body_for(i), ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode())
    return hx3.send(req).json()["result"]
arms["httpx Request()+send (no build_request)"] = hx_send
# --- transport level (private API, orientation only)
hx4 = mk()
tr = hx4._transport
def hx_transport(i):
    req = httpx.Request("POST", URLO, headers={"Authorization": AUTH, "Content-Type": "application/json"}, content=json.dumps(body_for(i), ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode())
    resp = tr.handle_request(req); resp.read(); return json.loads(resp.content)["result"]
arms["HTTPTransport.handle_request (private)"] = hx_transport
import httpcore
pool = httpcore.ConnectionPool()
def hc_pool(i):
    r = pool.request("POST", URL, headers={"Authorization": AUTH, "Content-Type": "application/json"}, content=json.dumps(body_for(i), ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode())
    return json.loads(r.content)["result"]
arms["httpcore.ConnectionPool.request"] = hc_pool

names = list(arms)
N, W, ROUNDS = 1500, 300, 5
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
base = statistics.median(res["raw http.client"])
print("| arm | median of per-round p50 (us) | vs raw http.client | vs driver shipped |"); print("|---|---|---|---|")
ds = statistics.median(res["driver shipped"])
for n in names:
    m = statistics.median(res[n]); print("| %s | %.0f | %.2fx | %.2fx |" % (n, m, m / base, m / ds))
