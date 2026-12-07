"""REMOVE WHEN: the replies to surrealdb#7542, #7543 and #7544 are posted (or dropped). Script as in the issue body.
KNN answers while DEFINE INDEX ... CONCURRENTLY builds an HNSW index, one line per query.

Standard library only; talks to a running `surreal start` over HTTP /sql.
Usage: python3 concurrent_trace.py [N] [DIM] [SECONDS]
Loads N vectors into a table with no index, runs DEFINE INDEX ... CONCURRENTLY,
then queries back to back for SECONDS, printing the index status beside each
query's row count (K = 10) and latency.
"""
import json
import os
import random
import sys
import time
import urllib.request

URL = os.environ.get("SURREAL_URL", "http://127.0.0.1:8000")
N = int(sys.argv[1]) if len(sys.argv) > 1 else 50_000
DIM = int(sys.argv[2]) if len(sys.argv) > 2 else 64
SECONDS = float(sys.argv[3]) if len(sys.argv) > 3 else 40


def _signin():
    req = urllib.request.Request(
        URL + "/signin", data=json.dumps({"user": "root", "pass": "root"}).encode(),
        method="POST", headers={"Accept": "application/json", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return "Bearer " + json.loads(r.read())["token"]


AUTH = _signin()


def sql(text, scoped=True):
    headers = {"Authorization": AUTH, "Accept": "application/json"}
    if scoped:
        headers.update({"Surreal-NS": "repro", "Surreal-DB": "trace"})
    req = urllib.request.Request(URL + "/sql", data=text.encode(), method="POST", headers=headers)
    with urllib.request.urlopen(req, timeout=3600) as r:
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


sql("DEFINE NAMESPACE IF NOT EXISTS repro; USE NS repro; DEFINE DATABASE IF NOT EXISTS trace",
    scoped=False)
sql("REMOVE TABLE IF EXISTS product; DEFINE TABLE product SCHEMALESS")
for s in range(0, N, 1_000):
    sql("INSERT INTO product " + json.dumps(
        [{"id": i, "embedding": unit(DIM)} for i in range(s, min(s + 1_000, N))]))
print(f"loaded {N} x {DIM}", flush=True)
queries = [unit(DIM) for _ in range(50)]
sql(f"DEFINE INDEX pe ON product FIELDS embedding HNSW DIMENSION {DIM} DIST EUCLIDEAN CONCURRENTLY")
t0, j, counts = time.perf_counter(), 0, {}
while time.perf_counter() - t0 < SECONDS:
    status = json.dumps(sql("INFO FOR INDEX pe ON product"), separators=(",", ":"))
    q = queries[j % len(queries)]
    t = time.perf_counter()
    rows = sql(f"SELECT id FROM product WHERE embedding <|10,100|> {json.dumps(q)}")
    ms = (time.perf_counter() - t) * 1000
    print(f"t={time.perf_counter() - t0:6.2f} s  rows {len(rows):2d}/10  {ms:8.1f} ms  {status}",
          flush=True)
    counts[len(rows)] = counts.get(len(rows), 0) + 1
    j += 1
print(f"queries by rows returned: {dict(sorted(counts.items()))}", flush=True)
