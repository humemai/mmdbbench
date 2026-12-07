#!/usr/bin/env python3
"""aa_mix.py --arm LABEL [--rows N --vecs N --dim D --queries Q --seed S]: the A/A workload of the mini lanes calibration (2026-10-22).
REMOVE WHEN: the mini lanes A/A result is read and its verdict is in DECISIONS.md.

One fresh process = one measurement. A CPU+memory mix with the 26.10.2 wheel: (1) insert_columns of ROWS numeric rows (6 columns),
(2) INSERT of VECS random unit vectors (DIM) into a type with an LSM_VECTOR index (INT8, COSINE), (3) one first search, (4) QUERIES
searches (vectorNeighbors k=10 ef=100). The arm label changes NOTHING: both arms run the same code (that is the A/A: the true ratio is 1.000).
Untimed: data generation, building the list of vector rows (keeps the Python heap busy), the checks. Timed (figure `total` = sum of the four):
insert_s, vec_s, first_s, search_s. The checks run before any RESULT line: row count and sum(id), vector count, first search returns 10
rows, and mean recall@10 against exact search over the first 50 queries >= 0.2 (a floor that only catches a broken index: random 128-d vectors give about 0.5). Stdout: INFO, CHECK ok,
RESULT <figure> <value> <unit> (parsed by score.py). Environment: BENCH_HEAP (JVM heap, default 2g), BENCH_WORK (scratch dir)."""
import argparse, gc, json, os, shutil, sys, tempfile, time
import numpy as np

HEAP = os.environ.get("BENCH_HEAP", "2g")
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/ab-2610/scratch/aa-work"))


def result(figure, value, unit):
    print(f"RESULT {figure} {value:.9g} {unit}", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--arm", required=True)
    p.add_argument("--rows", type=int, default=200_000)
    p.add_argument("--vecs", type=int, default=50_000)
    p.add_argument("--dim", type=int, default=128)
    p.add_argument("--queries", type=int, default=500)
    p.add_argument("--seed", type=int, default=1)
    a = p.parse_args()
    import arcadedb_embedded as adb
    from arcadedb_embedded import to_java_float_array
    print(f"INFO arm={a.arm} arcadedb_embedded={getattr(adb, '__version__', '?')} numpy={np.__version__} heap={HEAP} rows={a.rows} vecs={a.vecs} "
          f"dim={a.dim} queries={a.queries} python={sys.version.split()[0]}", flush=True)
    rng = np.random.default_rng(a.seed)
    cols = {"id": np.arange(a.rows, dtype=np.int64), "a": rng.integers(0, 10**9, a.rows), "b": rng.integers(0, 1000, a.rows)}
    for k in "xyz":
        cols[k] = rng.random(a.rows)
    X = rng.standard_normal((a.vecs, a.dim)).astype(np.float32); X /= np.linalg.norm(X, axis=1, keepdims=True)
    Q = rng.standard_normal((a.queries, a.dim)).astype(np.float32); Q /= np.linalg.norm(Q, axis=1, keepdims=True)
    os.makedirs(WORK, exist_ok=True); d = tempfile.mkdtemp(prefix="aa-", dir=WORK)
    db = None
    try:
        db = adb.create_database(os.path.join(d, "db"), jvm_kwargs={"heap_size": HEAP})
        db.command("sql", "CREATE DOCUMENT TYPE T")
        db.command("sql", "CREATE DOCUMENT TYPE Doc"); db.command("sql", "CREATE PROPERTY Doc.id LONG"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
        db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA " + json.dumps({"dimensions": a.dim, "similarity": "COSINE", "quantization": "INT8"}))
        rows = [{"id": i, "embedding": X[i].tolist()} for i in range(a.vecs)]

        def search(q, k=10, ef=100):
            return db.query("sql", "SELECT expand(vectorNeighbors('Doc[embedding]', ?, ?, ?))", to_java_float_array(q), k, ef).to_list()

        gc.collect(); time.sleep(0.5)
        t = time.perf_counter(); n_written = db.insert_columns("T", cols, commit_every=10_000); insert_s = time.perf_counter() - t
        t = time.perf_counter(); db.insert_many("Doc", rows); vec_s = time.perf_counter() - t
        t = time.perf_counter(); first = search(Q[0]); first_s = time.perf_counter() - t
        t = time.perf_counter()
        for qi in range(a.queries):
            search(Q[qi])
        search_s = time.perf_counter() - t
        g = db.query("sql", "SELECT count(*) AS n, sum(id) AS s FROM T").to_columns()
        assert g["n"][0] == a.rows and g["s"][0] == int(cols["id"].sum()) and (n_written in (None, a.rows)), (g, n_written)
        assert db.query("sql", "SELECT count(*) AS c FROM Doc").first().get("c") == a.vecs and len(first) == 10, len(first)
        nq = min(50, a.queries); exact = np.argsort(-(X @ Q[:nq].T), axis=0)[:10].T; hit = 0
        for qi in range(nq):
            hit += len({int(r.get("id")) for r in search(Q[qi])} & set(exact[qi].tolist()))
        recall = hit / (10 * nq); assert recall >= 0.2, recall
        print("\nCHECK ok", flush=True)
        result("total", insert_s + vec_s + first_s + search_s, "s")
        result("insert_s", insert_s, "s"); result("vec_s", vec_s, "s"); result("first_s", first_s, "s"); result("search_s", search_s, "s")
        result("recall_at_10", recall, "fraction")
    finally:
        try:
            if db is not None:
                db.close()
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
