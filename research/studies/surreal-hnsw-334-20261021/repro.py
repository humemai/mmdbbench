"""REMOVE WHEN: the replies to surrealdb#7542, #7543 and #7544 are posted (or dropped). Script as in the issue body.
SurrealDB HNSW: INFO FOR INDEX says "ready" while KNN still runs at brute-force speed.

Standard library only; talks to a running `surreal start` over HTTP /sql.
Usage: python3 repro.py <mode> [N] [DIM]
  before      DEFINE INDEX on the empty table, then bulk INSERT (the usual order)
  after       bulk INSERT, then a blocking DEFINE INDEX
  concurrent  bulk INSERT, then DEFINE INDEX ... CONCURRENTLY
After the load (and the DEFINE), it prints INFO FOR INDEX and the KNN latency
every 10 s until the latency has been flat for 3 rounds, or 15 minutes pass.
"""
import json
import os
import random
import statistics
import sys
import time
import urllib.request

URL = os.environ.get("SURREAL_URL", "http://127.0.0.1:8000")
# Sign in once and send the session token: HTTP Basic auth re-verifies the
# password hash on every request, which alone costs ~70-90 ms per query here.
def _signin():
    req = urllib.request.Request(
        URL + "/signin", data=json.dumps({"user": "root", "pass": "root"}).encode(),
        method="POST", headers={"Accept": "application/json", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return "Bearer " + json.loads(r.read())["token"]


AUTH = _signin()
MODE = sys.argv[1]
N = int(sys.argv[2]) if len(sys.argv) > 2 else 50_000
DIM = int(sys.argv[3]) if len(sys.argv) > 3 else 64
BATCH = 1_000  # the HTTP /sql endpoint refuses a ~3 MB body (413)
DDL = f"DEFINE INDEX pe ON product FIELDS embedding HNSW DIMENSION {DIM} DIST EUCLIDEAN"


def sql(text, timeout=3600, scoped=True):
    headers = {"Authorization": AUTH, "Accept": "application/json"}
    if scoped:
        headers.update({"Surreal-NS": "repro", "Surreal-DB": MODE})
    req = urllib.request.Request(URL + "/sql", data=text.encode(), method="POST", headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        out = json.loads(r.read())
    for stmt in out:
        if stmt.get("status") != "OK":
            raise RuntimeError(str(stmt.get("result"))[:300])
    return out[-1]["result"]


rnd = random.Random(20260721)


def unit(d):
    v = [rnd.gauss(0, 1) for _ in range(d)]
    n = sum(x * x for x in v) ** 0.5
    return [round(x / n, 6) for x in v]


queries = [unit(DIM) for _ in range(12)]


def knn_ms():
    """Median latency of 12 KNN queries (k=10), and the fewest rows any returned."""
    lat, fewest = [], 10
    for q in queries:
        t = time.perf_counter()
        rows = sql(f"SELECT id FROM product WHERE embedding <|10,100|> {json.dumps(q)}")
        lat.append((time.perf_counter() - t) * 1000)
        fewest = min(fewest, len(rows))
    return statistics.median(lat[2:]), fewest


def info():
    return json.dumps(sql("INFO FOR INDEX pe ON product"), separators=(",", ":"))


print(f"mode={MODE} N={N} DIM={DIM} server={URL}", flush=True)
sql(f"DEFINE NAMESPACE IF NOT EXISTS repro; USE NS repro; DEFINE DATABASE IF NOT EXISTS {MODE}",
    scoped=False)
sql("REMOVE TABLE IF EXISTS product; DEFINE TABLE product SCHEMALESS")
if MODE == "before":
    sql(DDL)
t0 = time.perf_counter()
for s in range(0, N, BATCH):
    rows = [{"id": i, "embedding": unit(DIM)} for i in range(s, min(s + BATCH, N))]
    sql("INSERT INTO product " + json.dumps(rows))
print(f"load {time.perf_counter() - t0:.1f} s", flush=True)
if MODE in ("after", "concurrent"):
    t1 = time.perf_counter()
    try:
        sql(DDL + (" CONCURRENTLY" if MODE == "concurrent" else ""))
        print(f"DEFINE INDEX returned after {time.perf_counter() - t1:.1f} s", flush=True)
    except Exception as exc:
        print(f"DEFINE INDEX FAILED after {time.perf_counter() - t1:.1f} s: {exc}", flush=True)
        sys.exit(1)

start, history = time.perf_counter(), []
while time.perf_counter() - start < 900:
    status = info()
    ms, fewest = knn_ms()
    history.append(ms)
    print(f"t={time.perf_counter() - start:6.1f} s  KNN p50 {ms:9.1f} ms  fewest rows {fewest:2d}/10  "
          f"INFO FOR INDEX {status}", flush=True)
    last = history[-3:]
    if len(last) == 3 and max(last) <= 1.5 * min(last) and (last[-1] < 0.1 * history[0] or history[0] < 500):
        break
    time.sleep(10)
print(f"settled at {history[-1]:.1f} ms; first read after the load was {history[0]:.1f} ms",
      flush=True)
