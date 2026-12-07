"""REMOVE WHEN: the bindings A/B study (README.md here) is finished.
vectors.py --arm ARM --rows N [--dim 128] [--queries 100]: the vector load choices behind R41 (D6) and R35 (D5) of UPSTREAM-ALIGNMENT.md, one fresh process per run.
ARM: mbr_default | mbr_high | mbr_high+rebuild   D6: DOCUMENT type Doc(id, embedding ARRAY_OF_FLOATS) (insert_many writes documents; a vertex type would load through graph_batch, which needs none of this since 26.10.1), the LSM_VECTOR index (COSINE, INT8) created BEFORE the load, then insert_many of N vectors;
                                                 mbr_high sets mutationsBeforeRebuild to 1e9 (no rebuild during the load), `+rebuild` then runs REBUILD INDEX inside the timed part.
     int8 | product                              D5: the same load with quantization INT8 or PRODUCT (index created before the load). DEFERRED: PRODUCT is not scheduled in plan.sh until upstream
                                                 ArcadeData/arcadedb#10514 lands; the `product` arm has never been run.
Timed (total) = load + rebuild + the first vectorNeighbors answer (time until the index serves a first result). Also printed: load_s, rebuild_s, first_search_s, recall_at_10 (of `--queries` queries at
ef_search 100 against exact search in numpy, untimed), rss_delta (peak RSS over the timed part minus before). Checked untimed: count and that the first search returns k hits."""
import gc, json, time
import numpy as np
from bcommon import *


def main():
    p = base_parser(__doc__); p.add_argument("--dim", type=int, default=128); p.add_argument("--queries", type=int, default=100)
    a = p.parse_args(); info(); n, dim = a.rows, a.dim; rng = np.random.default_rng(a.seed)
    X = rng.standard_normal((n, dim)).astype(np.float32); X /= np.linalg.norm(X, axis=1, keepdims=True)
    Q = rng.standard_normal((a.queries, dim)).astype(np.float32); Q /= np.linalg.norm(Q, axis=1, keepdims=True)
    if a.prepare: return
    d, db = fresh_db("vectors")
    try:
        meta = {"dimensions": dim, "similarity": "COSINE", "quantization": "PRODUCT" if a.arm == "product" else "INT8"}
        if a.arm.startswith("mbr_high"): meta["mutationsBeforeRebuild"] = 10**9
        db.command("sql", "CREATE DOCUMENT TYPE Doc"); db.command("sql", "CREATE PROPERTY Doc.id LONG"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
        db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA " + json.dumps(meta))
        rows = [{"id": i, "embedding": X[i].tolist()} for i in range(n)]
        def search(q, k=10, ef=100):
            from arcadedb_embedded import to_java_float_array
            return db.query("sql", "SELECT expand(vectorNeighbors('Doc[embedding]', ?, ?, ?))", to_java_float_array(q), k, ef).to_list()
        gc.collect(); time.sleep(0.5); rebuild_s = 0.0
        with RssPeak() as rss:
            t0 = time.perf_counter(); db.insert_many("Doc", rows); load_s = time.perf_counter() - t0
            if a.arm.endswith("+rebuild"):
                t1 = time.perf_counter(); db.command("sql", "REBUILD INDEX `Doc[embedding]`"); rebuild_s = time.perf_counter() - t1
            t2 = time.perf_counter(); first = search(Q[0]); first_s = time.perf_counter() - t2
            total = time.perf_counter() - t0
        assert db.query("sql", "SELECT count(*) AS c FROM Doc").first().get("c") == n and len(first) == 10, (len(first),)
        exact = np.argsort(-(X @ Q.T), axis=0)[:10].T; hit = 0
        for qi in range(a.queries): hit += len({int(r.get("id")) for r in search(Q[qi])} & set(exact[qi].tolist()))
        print("\nCHECK ok", flush=True)
        result("total", total, "s"); result("load_s", load_s, "s"); result("rebuild_s", rebuild_s, "s"); result("first_search_s", first_s, "s")
        result("recall_at_10", hit / (10 * a.queries), "fraction"); result("rss_delta", rss.delta_mb, "MB")
    finally:
        cleanup(d, db)


if __name__ == "__main__":
    main()
