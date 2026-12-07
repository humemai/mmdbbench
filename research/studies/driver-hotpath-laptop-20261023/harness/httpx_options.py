# Which httpx.Client options change the per-request work of the one-row read? Function calls per request (cProfile ncalls, deterministic) and an in-process interleaved
# p50 (orientation only, not the protocol) for the same bare absolute-URL post under each option. Run with the server up. usage: httpx_options.py
import sys, os, time, json, statistics, cProfile, pstats, base64
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import routes as R
from common import *
import httpx
AUTH = "Basic " + base64.b64encode(("%s:%s" % (USER, PASSWORD)).encode()).decode()
URL = httpx.URL("http://%s:%d/api/v1/query/%s" % (HOST, HTTP_PORT, DB))
ST = R.sql_named("read1", c=1)
def mk(headers=None, **kw):
    h = {"Authorization": AUTH}
    if headers: h.update(headers)
    return httpx.Client(base_url="http://%s:%d" % (HOST, HTTP_PORT), headers=h, **kw)
variants = {
    "default (timeout=None as the driver builds it)": lambda: mk(timeout=None),
    "trust_env=False": lambda: mk(timeout=None, trust_env=False),
    "limits(max_connections=1, max_keepalive_connections=1)": lambda: mk(timeout=None, limits=httpx.Limits(max_connections=1, max_keepalive_connections=1)),
    "http1=True, http2=False explicit": lambda: mk(timeout=None, http1=True, http2=False),
    "event_hooks={} explicit": lambda: mk(timeout=None, event_hooks={"request": [], "response": []}),
    "follow_redirects=True": lambda: mk(timeout=None, follow_redirects=True),
    "timeout=httpx.Timeout(30)": lambda: mk(timeout=httpx.Timeout(30)),
    "Accept-Encoding: identity (no decoder chain)": lambda: mk(timeout=None, headers={"Accept-Encoding": "identity"}),
    "headers minimal (drop User-Agent, Accept, Connection)": lambda: httpx.Client(base_url="http://%s:%d" % (HOST, HTTP_PORT), headers=httpx.Headers({"Authorization": AUTH}), timeout=None),
    "HTTPTransport(retries=0) explicit": lambda: mk(timeout=None, transport=httpx.HTTPTransport(retries=0)),
}
res = {}; calls = {}
clients = {n: f() for n, f in variants.items()}
def call(c, i):
    return c.post(URL, json={"command": ST, "language": "sql", "params": R.sql_params("read1", i)}).json()["result"]
for n, c in clients.items():
    for i in range(300): call(c, i)
    pr = cProfile.Profile(); pr.enable()
    for i in range(1000): call(c, 300 + i)
    pr.disable()
    calls[n] = sum(v[1] for v in pstats.Stats(pr).stats.values()) / 1000
names = list(clients)
for rd in range(9):
    order = names[rd % len(names):] + names[:rd % len(names)]
    for n in order:
        ts = []
        for i in range(1000):
            a = time.perf_counter(); call(clients[n], 2000 + i); ts.append(time.perf_counter() - a)
        ts.sort(); res.setdefault(n, []).append(ts[500] * 1e6)
base = names[0]
print("| option (bare httpx.Client.post, absolute URL, json=) | function calls per request | p50 (us, in-process interleaved, orientation) | vs default |"); print("|---|---|---|---|")
for n in names:
    print("| %s | %.0f | %.0f | %.2fx |" % (n, calls[n], statistics.median(res[n]), statistics.median(res[n]) / statistics.median(res[base])))
