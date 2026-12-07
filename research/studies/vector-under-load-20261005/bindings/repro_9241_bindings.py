"""#9241 through the Python bindings: while COMPACT INDEX runs on an LSM_VECTOR index, does a
search with a record's own vector still find the records added since the last graph build?

N records, a built graph (one COMPACT INDEX), then M records one per transaction (they wait in
the delta buffer). COMPACT INDEX then runs on a second thread while this thread searches every
recent record and K older ones with their own vectors, pass after pass.
"""

import os
import random
import shutil
import sys
import threading
import time

import arcadedb_embedded as arcadedb
import jpype
from arcadedb_embedded import to_java_float_array

DIM = 32


def vec(i):
    r = random.Random(i * 7919 + 17)
    return [r.uniform(-1.0, 1.0) for _ in range(DIM)]


def stats(db):
    TypeIndex = jpype.JClass("com.arcadedb.index.TypeIndex")
    idx = jpype.JObject(db._java_db.getSchema().getIndexByName("V[emb]"), TypeIndex)
    s = idx.getIndexesOnBuckets()[0].getStats()
    return " ".join(f"{k}={s.get(k)}" for k in ("graphNodeCount", "deltaVectorsCount", "activeVectors", "compactionCount"))


def found(db, i, rid):
    rows = db.query("sql", "SELECT @rid AS r FROM (SELECT expand(vectorNeighbors('V[emb]', ?, 10)))", [to_java_float_array(vec(i))]).to_list()
    return any(str(r.get("r")) == rid for r in rows)


def main(path, n, m, k):
    if os.path.exists(path):
        shutil.rmtree(path)
    db = arcadedb.create_database(path)
    C = jpype.JClass("com.arcadedb.Constants")
    print(f"engine {C.getRawVersion()} {C.getBuildNumber()}; N {n} M {m} K {k}", flush=True)
    db.command("sql", "CREATE VERTEX TYPE V")
    db.command("sql", "CREATE PROPERTY V.id LONG")
    db.command("sql", "CREATE PROPERTY V.emb ARRAY_OF_FLOATS")
    db.command("sql", f"CREATE INDEX ON V (emb) LSM_VECTOR METADATA {{dimensions: {DIM}, similarity: 'COSINE'}}")
    rids = {}
    for start in range(0, n, 1000):
        with db.transaction():
            for i in range(start, min(n, start + 1000)):
                v = db.new_vertex("V").set("id", i).set("emb", to_java_float_array(vec(i))).save()
                rids[i] = str(v.get_rid())
    t = time.time()
    db.command("sql", "COMPACT INDEX `V[emb]`")
    print(f"loaded {n}, built the graph with COMPACT INDEX in {time.time() - t:.1f} s: {stats(db)}", flush=True)
    for i in range(n, n + m):
        with db.transaction():
            v = db.new_vertex("V").set("id", i).set("emb", to_java_float_array(vec(i))).save()
            rids[i] = str(v.get_rid())
    recent = list(range(n, n + m))
    older = random.Random(1).sample(range(n), k)

    def one_pass():
        mr = sum(1 for i in recent if not found(db, i, rids[i]))
        mo = sum(1 for i in older if not found(db, i, rids[i]))
        return mr, mo

    print(f"inserted {m}, one per transaction: {stats(db)}", flush=True)
    print(f"before COMPACT INDEX: recent missing/older missing = {one_pass()}", flush=True)

    done = {}

    def compact():
        t0 = time.time()
        try:
            done["result"] = str([r.to_dict() for r in db.command("sql", "COMPACT INDEX `V[emb]`")])
        except Exception as e:  # noqa: BLE001
            done["result"] = f"raised {e}"
        done["secs"] = time.time() - t0

    t0 = time.time()
    th = threading.Thread(target=compact)
    th.start()
    passes, with_miss, worst_r, worst_o, first, last = 0, 0, 0, 0, None, None
    last_line = None
    while th.is_alive():
        at = time.time() - t0
        mr, mo = one_pass()
        passes += 1
        line = f"recent missing {mr} of {m}, older missing {mo} of {k}; {stats(db)}"
        if mr or mo:
            with_miss += 1
            worst_r, worst_o = max(worst_r, mr), max(worst_o, mo)
            first = at if first is None else first
            last = at
        if line != last_line:
            print(f"  pass {passes} at +{at * 1000:.0f} ms: {line}", flush=True)
            last_line = line
    th.join()
    print(f"COMPACT INDEX took {done['secs']:.1f} s: {done['result']}")
    print(f"during it: {passes} passes, {with_miss} with a miss; most missing in one pass: recent {worst_r} of {m}, older {worst_o} of {k}; "
          f"passes with misses from {first and round(first * 1000)} to {last and round(last * 1000)} ms")
    print(f"after COMPACT INDEX: recent missing/older missing = {one_pass()}; {stats(db)}")
    db.close()


if __name__ == "__main__":
    base = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
    main(os.path.join(base, "db"), n, 300, 300)
