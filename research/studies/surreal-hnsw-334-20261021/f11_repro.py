"""REMOVE WHEN: the replies to surrealdb#7542, #7543 and #7544 are posted (or dropped). Script as in the issue body.
Standalone repro: a KNN read overlapping HNSW compaction corrupts the index.

Python 3 standard library only. Start a server first:

    docker run --rm -p 8000:8000 surrealdb/surrealdb:latest start --user root --pass root memory

then run `python3 f11_repro.py` (optionally `--secs 60 --readers 1`).
"""

import argparse
import base64
import json
import math
import random
import threading
import time
import urllib.request

URL = "http://127.0.0.1:8000/sql"
AUTH = "Basic " + base64.b64encode(b"root:root").decode()

TARGET = [5.621, -1.752, 8.54]
A1 = [4.472, -3.344, 5.459]  # distance 3.6534 -- true nearest
A2 = [1.999, -0.343, 8.25]  # distance 3.8972 -- true second nearest
BATCH = 200


def sql(db, text):
    req = urllib.request.Request(
        URL,
        data=f"USE NS f11 DB {db};\n{text}".encode(),
        headers={"Accept": "application/json", "Authorization": AUTH},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        results = json.load(resp)[1:]  # drop the USE result
    for r in results:
        if r["status"] != "OK":
            raise RuntimeError(r["result"])
    return [r["result"] for r in results]


def dist(v):
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(v, TARGET)))


EXPECTED = sorted([dist(A1), dist(A2)])
DISTANCE = f"vector::distance::euclidean(f1, {TARGET})"
KNN = f"RETURN array::sort((SELECT VALUE {DISTANCE} FROM v WHERE f1 <|2,40|> {TARGET}));"
SCAN = f"RETURN array::slice(array::sort((SELECT VALUE {DISTANCE} FROM v WHERE f1 != NONE)), 0, 2);"


def far_vector(rng):
    while True:  # > 40 units from the target, so the anchors stay the true top-2
        v = [round(rng.uniform(-60, 60), 3) for _ in range(3)]
        if dist(v) > 40:
            return v


def ok(got):
    return len(got) == 2 and all(abs(a - b) < 1e-9 for a, b in zip(got, EXPECTED))


def run_arm(arm, secs, readers):
    db = arm.replace("-", "_")
    sql(db, f"DEFINE INDEX ix ON TABLE v FIELDS f1 HNSW DIMENSION 3; CREATE v:a1 SET f1 = {A1}; CREATE v:a2 SET f1 = {A2};")
    time.sleep(6)  # let the anchors compact into the graph
    assert ok(sql(db, KNN)[0]), "baseline KNN already wrong"

    stop, lock = threading.Event(), threading.Lock()
    stats = {"reads": 0, "wrong": 0, "writes": 0}

    def writer():
        rng, i = random.Random(7), 0
        while not stop.is_set():
            try:  # the compaction task can make a batch hit a retryable write conflict
                sql(db, "; ".join(f"CREATE v:f{i + j} SET f1 = {far_vector(rng)}" for j in range(BATCH)) + ";")
                sql(db, "; ".join(f"DELETE v:f{i + j}" for j in range(BATCH)) + ";")
                with lock:
                    stats["writes"] += 2 * BATCH
            except RuntimeError:
                pass
            i += BATCH

    def reader(query):
        while not stop.is_set():
            got = sql(db, query)[0]
            with lock:
                stats["reads"] += 1
                stats["wrong"] += not ok(got)

    threads = [threading.Thread(target=writer, daemon=True)]
    query = {"scan-reader": SCAN, "knn-reader": KNN}.get(arm)
    if query:
        threads += [threading.Thread(target=reader, args=(query,), daemon=True) for _ in range(readers)]
    for t in threads:
        t.start()
    time.sleep(secs)
    stop.set()
    for t in threads:
        t.join(timeout=30)

    time.sleep(7)  # let the final backlog compact, then judge the resting state
    knn, scan = sql(db, KNN)[0], sql(db, SCAN)[0]
    verdict = "index intact" if ok(knn) else "INDEX BROKEN"
    print(f"{arm:12s} writes={stats['writes']:>6} reads={stats['reads']:>5} wrong={stats['wrong']:>5}"
          f" | after churn: knn={knn} scan={scan} -> {verdict}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--secs", type=float, default=120)
    ap.add_argument("--readers", type=int, default=4)
    ap.add_argument("--arms", nargs="+", default=["writer-only", "scan-reader", "knn-reader"])
    a = ap.parse_args()
    for arm in a.arms:
        run_arm(arm, a.secs, a.readers)
