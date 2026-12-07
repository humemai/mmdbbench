"""One run of one arm of the insert_many re-take (own issue #149), through the installed wheel.

Arms:
  seq-bN / par-bN          1,000,000 LineItem-shaped rows (the #8478 repro's fields) into a
                           type with N buckets, insert_many(commit_every=10_000) or
                           insert_many(parallel=True), one call per 100,000 rows.
  kseq-S / kpar-S          400,000 keyed rows (id LONG, UNIQUE index created before the load)
                           into a 4-bucket type, S = default (round robin) or partitioned
                           (ALTER TYPE ... BucketSelectionStrategy `partitioned('id')`), then
                           20,000 keyed lookups (lookup_by_key) timed one by one.

Each run: a fresh process (the driver starts one per run), an untimed warm-up load of
100,000 rows of the same arm into a scratch database that is then dropped, then the
timed load into a fresh database, the stored count checked, and one RESULT line.
Usage: python p1_bench.py <arm> <rows> <dbroot>
"""
import json
import os
import random
import shutil
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rows import lineitems  # noqa: E402

import arcadedb_embedded as adb  # noqa: E402

CHUNK = 100_000
PROPS = [("l_orderkey", "LONG"), ("l_partkey", "LONG"), ("l_quantity", "DOUBLE"), ("l_extendedprice", "DOUBLE"),
         ("l_discount", "DOUBLE"), ("l_returnflag", "STRING"), ("l_linestatus", "STRING"),
         ("l_shipdate", "STRING"), ("l_shipmode", "STRING")]

arm, n, root = sys.argv[1], int(sys.argv[2]), sys.argv[3]
keyed = arm.startswith("k")
mode = "par" if arm.startswith(("par", "kpar")) else "seq"
if keyed:
    buckets, strategy, tname = 4, arm.split("-", 1)[1], "K"
else:
    buckets, strategy, tname = int(arm.split("-b")[1]), "default", "LineItem"


def setup(db):
    db.command("sql", f"CREATE DOCUMENT TYPE {tname} BUCKETS {buckets}")
    for p, t in ([("id", "LONG")] if keyed else []) + PROPS:
        db.command("sql", f"CREATE PROPERTY {tname}.{p} {t}")
    if keyed:
        db.command("sql", f"CREATE INDEX ON {tname} (id) UNIQUE")
        if strategy == "partitioned":
            db.command("sql", f"ALTER TYPE {tname} BucketSelectionStrategy `partitioned('id')`")


def load(db, rows):
    t0 = time.perf_counter()
    for i in range(0, len(rows), CHUNK):
        chunk = rows[i:i + CHUNK]
        if mode == "par":
            db.insert_many(tname, chunk, parallel=True)
        else:
            db.insert_many(tname, chunk, commit_every=10_000)
    return time.perf_counter() - t0


def own_psi_some_us():
    """Memory stall of this run's own cgroup (the systemd scope), cumulative since the scope started."""
    try:
        cg = open("/proc/self/cgroup").read().strip().split("::", 1)[1]
        for line in open(f"/sys/fs/cgroup{cg}/memory.pressure"):
            if line.startswith("some"):
                return int(line.split("total=")[1])
    except Exception:
        return None


def count(db, target):
    return db.query("sql", f"SELECT count(*) AS c FROM {target}").to_list()[0]["c"]


rows = lineitems(n, keyed=keyed)
t0 = time.perf_counter()
for i in range(0, len(rows), CHUNK):
    json.dumps(rows[i:i + CHUNK])
dumps_s = time.perf_counter() - t0

for d in ("warm", "timed"):
    shutil.rmtree(os.path.join(root, d), ignore_errors=True)

db = adb.create_database(os.path.join(root, "warm"))
setup(db)
load(db, rows[:CHUNK])
db.drop()

db = adb.create_database(os.path.join(root, "timed"))
setup(db)
level = int(db._java_db.async_().getParallelLevel())
load_s = load(db, rows)
stored = count(db, tname)
if stored != n:
    raise SystemExit(f"stored {stored} of {n}")
per_bucket = []
for i in range(buckets):
    try:
        per_bucket.append(count(db, f"bucket:{tname}_{i}"))
    except Exception:
        per_bucket = None
        break

lookup_p50_us = None
if keyed:
    rnd = random.Random(11)
    keys = [rnd.randrange(n) for _ in range(22_000)]
    lat = []
    for j, k in enumerate(keys):
        q0 = time.perf_counter()
        rec = db.lookup_by_key(tname, ["id"], [k])
        dt = time.perf_counter() - q0
        if rec is None:
            raise SystemExit(f"id {k} not found")
        if j >= 2_000:
            lat.append(dt)
    lookup_p50_us = round(statistics.median(lat) * 1e6, 1)

print("\nRESULT " + json.dumps({
    "arm": arm, "rows": n, "buckets": buckets, "mode": mode, "strategy": strategy, "parallel_level": level,
    "load_s": round(load_s, 3), "rows_per_s": round(n / load_s), "stored": stored, "per_bucket": per_bucket,
    "lookup_p50_us": lookup_p50_us, "json_dumps_s": round(dumps_s, 3),
    "engine": db.query("sql", "SELECT version() AS v").to_list()[0]["v"],
    "own_psi_some_us": own_psi_some_us(),
}), flush=True)
db.drop()
