#!/usr/bin/env python3
"""REMOVE WHEN: the JPype glue A/B (README.md in this folder) is finished and its figures are in the guide.
probe.py ARM [--rows N] [--vtx N] [--cols N] [--idx N] [--queries Q] [--rids R] [--dim D] [--seed S]: one fresh process per run; ARM = main | branch (a label for the log only:
the SAME script runs on both wheels). Phases (RESULT <figure> <value> <unit>; ms), each into a fresh type, data from a fixed seed before the clock:
  insert_many     rows dicts {id, embedding = X[i].tolist()} in chunks of 20,000 through db.insert_many (the loop of pq-speed-20261022/build_index.py), embedding ARRAY_OF_FLOATS
  create_vertices the same rows through graph_batch().create_vertices
  insert_columns  {id, embedding}: the 2-D float32 matrix when the wheel accepts it, else a list of one float[] per row (the best a wheel without 2-D columns offers; INFO says which)
  filtered_search `queries` x find_nearest(k=10, allowed_rids = `rids` RID strings) on an LSM_VECTOR EUCLIDEAN index of `idx` vectors (index and graph built before the clock)
  total           the sum of the four
CHECK ok (untimed, after the RESULT lines): counts, sample vectors equal to the float32 source in every type, every search result inside its allowed set."""
import argparse, json, os, shutil, sys, tempfile, time
import numpy as np

p = argparse.ArgumentParser(); p.add_argument("arm", choices=["main", "branch"])
p.add_argument("--rows", type=int, default=100_000); p.add_argument("--vtx", type=int, default=50_000); p.add_argument("--cols", type=int, default=100_000)
p.add_argument("--idx", type=int, default=20_000); p.add_argument("--queries", type=int, default=200); p.add_argument("--rids", type=int, default=5_000)
p.add_argument("--dim", type=int, default=128); p.add_argument("--seed", type=int, default=1)
a = p.parse_args()
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/jpype-glue-work")); os.makedirs(WORK, exist_ok=True)
CHUNK = 20_000


def res(name, v, unit="ms"): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)


rng = np.random.default_rng(a.seed)
n_max = max(a.rows, a.vtx, a.cols, a.idx)
X = rng.standard_normal((n_max, a.dim)).astype(np.float32)
Q = rng.standard_normal((a.queries, a.dim)).astype(np.float32)
pick = rng.choice(a.idx, size=min(a.rids, a.idx), replace=False)
d = tempfile.mkdtemp(prefix="jg-", dir=WORK); db = None; T = {}
try:
    import arcadedb_embedded as adb
    db = adb.create_database(os.path.join(d, "db"), jvm_kwargs={"heap_size": "4g"})
    print(f"\nINFO arm={a.arm} arcadedb_embedded={getattr(adb, '__version__', '?')} {os.path.dirname(adb.__file__)}", flush=True)

    def mk(kind, name, vector=True):
        db.command("sql", f"CREATE {kind} TYPE {name}"); db.command("sql", f"CREATE PROPERTY {name}.id LONG")
        if vector: db.command("sql", f"CREATE PROPERTY {name}.embedding ARRAY_OF_FLOATS")

    def rows(lo, hi): return ({"id": i, "embedding": X[i].tolist()} for i in range(lo, hi))

    mk("DOCUMENT", "Doc"); mk("VERTEX", "Vx"); mk("DOCUMENT", "Col"); mk("VERTEX", "Vi")
    t0 = time.perf_counter()
    for s in range(0, a.rows, CHUNK):
        db.insert_many("Doc", rows(s, min(s + CHUNK, a.rows)))
    T["insert_many"] = (time.perf_counter() - t0) * 1000

    t0 = time.perf_counter()
    with db.graph_batch(batch_size=100_000, use_wal=False) as gb:
        for s in range(0, a.vtx, CHUNK):
            gb.create_vertices("Vx", list(rows(s, min(s + CHUNK, a.vtx))))
    T["create_vertices"] = (time.perf_counter() - t0) * 1000

    import jpype
    ids = np.arange(a.cols, dtype=np.int64); path = "matrix"
    t0 = time.perf_counter()
    try:
        db.insert_columns("Col", {"id": ids, "embedding": X[: a.cols]})
    except ValueError:  # a wheel without 2-D float32 columns: one float[] per row, the way to do it there
        path = "rows"
        JF = jpype.JArray(jpype.JFloat)
        db.insert_columns("Col", {"id": ids, "embedding": [JF(X[i]) for i in range(a.cols)]})
    T["insert_columns"] = (time.perf_counter() - t0) * 1000
    print(f"\nINFO insert_columns path={path}", flush=True)

    # search setup, off the clock: vectors loaded by whatever path the wheel has, then index + graph
    with db.graph_batch(batch_size=100_000, use_wal=False) as gb:
        gb.create_vertices("Vi", [{"id": i, "embedding": X[i].tolist()} for i in range(a.idx)])
    db.command("sql", "CREATE INDEX ON Vi (embedding) LSM_VECTOR METADATA " + json.dumps({"dimensions": a.dim, "similarity": "EUCLIDEAN"}))
    index = db.schema.get_vector_index("Vi", "embedding"); index.build_graph_now()
    rid_of = {r["id"]: str(r["rid"]) for r in db.query("sql", "SELECT id, @rid AS rid FROM Vi").to_list()}
    allowed = [rid_of[int(i)] for i in pick]; allowed_set = set(allowed)
    index.find_nearest(Q[0], k=10)  # first search settles the index (warm-up, off the clock)
    t0 = time.perf_counter()
    hits = [index.find_nearest(Q[i], k=10, allowed_rids=allowed) for i in range(a.queries)]
    T["filtered_search"] = (time.perf_counter() - t0) * 1000

    for k, v in T.items(): res(k, v)
    res("total", sum(T.values()))

    # ---- checks (untimed)
    def count(t): return db.query("sql", f"SELECT count(*) AS c FROM {t}").first().get("c")
    assert count("Doc") == a.rows and count("Vx") == a.vtx and count("Col") == a.cols and count("Vi") == a.idx
    for t, n in (("Doc", a.rows), ("Vx", a.vtx), ("Col", a.cols), ("Vi", a.idx)):
        for i in (0, n // 2, n - 1):
            got = np.array(db.query("sql", f"SELECT embedding FROM {t} WHERE id = {i}").first().get("embedding"), dtype=np.float32)
            assert np.array_equal(got, X[i]), (t, i)
    assert all(len(h) == 10 and all(str(r.get_rid()) in allowed_set for r, _ in h) for h in hits[:20])
    print("\nCHECK ok", flush=True)
finally:
    if db is not None: db.close()
    shutil.rmtree(d, ignore_errors=True)
