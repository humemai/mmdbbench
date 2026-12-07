"""PRODUCT quantization on buckets smaller than, at and above pq_clusters (arcadedb-python, native vs JVM).

Usage: python -I probe.py <workdir> <modes>      modes: comma list of `guard` and `bypass`

Question: the JVM build refuses a PRODUCT index whose bucket holds fewer than pq_clusters vectors (the Python guard
`_ensure_product_quantization_ready`), the native build does not. Engine source (LSMVectorIndex.isPQTrainable, fix #5417)
says a bucket index that small builds its graph with exact scores, skips the PQ codebook, and answers approximate search
by an exact search. This probe measures it: recall of find_nearest_approximate and find_nearest against exact numpy cosine
neighbours, whether the approximate scores are exact scores (no PQ in force) or PQ estimates, and the engine's metadata.

Mode `guard` runs the public API as shipped. Mode `bypass` sets the private flag `index._pq_ready = True` first, which makes
the Python guard return at once, so the engine alone decides (on the native build the guard sees the whole type, so the two
modes differ only on the JVM build).

One cell = one fresh database in one child process (a fresh JVM on the JVM build). One `PROBE cell <json>` line per cell.
The workdir must be on disk (not /tmp, not /dev/shm); the caller passes one under ~/build-scratch.
"""

import itertools
import json
import os
import shutil
import subprocess  # nosec B404 - runs this same file as a child
import sys
import time

BUCKETS = 4
PQ_CLUSTERS = 16
PER_BUCKET = (5, 15, 16, 17, 40)
DIMS = ((8, 4), (32, 8))  # (dimensions, pq_subspaces)
QUERIES = 20
CELL_TIMEOUT_S = 900
MSG_LEN = 160


def exc_info(e):
    return {"exc": type(e).__name__, "msg": " ".join(str(e).split())[:MSG_LEN]}


def scalar(v):
    if isinstance(v, (bool, int, float, str)) or v is None:
        return v
    return str(v)


def cell_id(per_bucket, dims, mode):
    return f"b{per_bucket}_d{dims}_{mode}"


def cosine_top(vectors, query, k):
    import numpy as np

    v = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
    q = query / np.linalg.norm(query)
    sims = v @ q
    order = np.argsort(-sims, kind="stable")[:k]
    return [int(i) for i in order], [float(sims[i]) for i in order]


def ids_of(hits):
    return [int(h[0].get("id")) for h in hits]


def run_cell(per_bucket, dims, subspaces, mode, workdir):
    import numpy as np
    import arcadedb

    out = {
        "backend": arcadedb.__backend__,
        "mode": mode,
        "per_bucket": per_bucket,
        "dims": dims,
        "pq_subspaces": subspaces,
        "pq_clusters": PQ_CLUSTERS,
    }
    n = per_bucket * BUCKETS
    rng = np.random.default_rng(1000 * dims + per_bucket)
    vectors = rng.standard_normal((n, dims)).astype("float32")
    queries = rng.standard_normal((QUERIES, dims)).astype("float32")

    folder = os.path.join(workdir, cell_id(per_bucket, dims, mode))
    os.makedirs(folder)
    db = arcadedb.create_database(os.path.join(folder, "db"))
    try:
        db.command("sql", f"CREATE VERTEX TYPE T BUCKETS {BUCKETS}")
        db.command("sql", "CREATE PROPERTY T.id INTEGER")
        db.command("sql", "CREATE PROPERTY T.v ARRAY_OF_FLOATS")
        index = db.create_vector_index(
            "T",
            "v",
            dimensions=dims,
            quantization="PRODUCT",
            pq_subspaces=subspaces,
            pq_clusters=PQ_CLUSTERS,
            build_graph_now=False,
        )
        with db.transaction():
            for i in range(n):
                db.command(
                    "sql", "INSERT INTO T SET id = ?, v = ?", i, [float(x) for x in vectors[i]]
                )
        out["total"] = list(db.query("sql", "SELECT count(*) AS c FROM T"))[0].get("c")
        out["buckets"] = [
            list(db.query("sql", f"SELECT count(*) AS c FROM bucket:T_{b}"))[0].get("c")
            for b in range(BUCKETS)
        ]
        if mode == "bypass":
            index._pq_ready = True  # private: makes _ensure_product_quantization_ready return at once

        t0 = time.time()
        try:
            index.build_graph_now()
            out["build"] = "ok"
        except Exception as e:  # noqa: BLE001
            out["build"] = exc_info(e)
        out["build_s"] = round(time.time() - t0, 3)

        truth5 = [cosine_top(vectors, q, 5) for q in queries]
        for name, fn in (("approx", index.find_nearest_approximate), ("exact", index.find_nearest)):
            res = {}
            try:
                hits1 = [ids_of(fn(q.tolist(), k=1)) for q in queries]
                hits5_raw = [fn(q.tolist(), k=5) for q in queries]
                hits5 = [ids_of(h) for h in hits5_raw]
                res["recall1"] = round(
                    sum(1 for h, t in zip(hits1, truth5) if h[:1] == t[0][:1]) / QUERIES, 4
                )
                res["recall5"] = round(
                    sum(len(set(h) & set(t[0])) / 5 for h, t in zip(hits5, truth5)) / QUERIES, 4
                )
                res["n_returned_k5"] = sorted({len(h) for h in hits5})
                res["distinct_top5_sets"] = len({tuple(sorted(h)) for h in hits5})
                res["distinct_top1"] = len({h[0] for h in hits5 if h})
                res["scores_q0"] = [round(float(h[1]), 5) for h in hits5_raw[0]]
                res["_raw"] = [[float(h[1]) for h in hs] for hs in hits5_raw]
                res["_ids"] = hits5
            except Exception as e:  # noqa: BLE001
                res = exc_info(e)
            out[name] = res
        out["truth_distinct_top5_sets"] = len({tuple(sorted(t[0])) for t in truth5})
        out["truth_cos_q0"] = [round(c, 5) for c in truth5[0][1]]

        # approximate scores equal to exact scores for the same ids means no PQ estimate is in force
        a, x = out.get("approx", {}), out.get("exact", {})
        if "_raw" in a and "_raw" in x:
            diffs = []
            for ia, sa, ie, sx in zip(a["_ids"], a["_raw"], x["_ids"], x["_raw"]):
                exact_by_id = dict(zip(ie, sx))
                diffs += [abs(s - exact_by_id[i]) for i, s in zip(ia, sa) if i in exact_by_id]
            out["approx_vs_exact_score_maxdiff"] = max(diffs) if diffs else None
            out["approx_vs_exact_same_ids"] = a["_ids"] == x["_ids"]
        for r in (a, x):
            r.pop("_raw", None)
            r.pop("_ids", None)

        try:
            out["metadata"] = {k: scalar(v) for k, v in index.get_metadata().items()}
        except Exception as e:  # noqa: BLE001
            out["metadata"] = exc_info(e)
        try:
            out["stats"] = {k: scalar(v) for k, v in index.get_stats().items()}
        except Exception as e:  # noqa: BLE001
            out["stats"] = exc_info(e)

        # per-bucket engine view: the JVM build hands over the bucket LSMVectorIndex objects, the native shim does not
        per_bucket_state = []
        try:
            for sub in index._iter_lsm_indexes():
                row = {}
                for name in ("getName", "countEntries", "isPQSearchAvailable", "getPQVectorCount"):
                    fn = getattr(sub, name, None)
                    if fn is None:
                        continue
                    try:
                        row[name] = scalar(fn())
                    except Exception as e:  # noqa: BLE001
                        row[name] = exc_info(e)
                per_bucket_state.append(row)
        except Exception as e:  # noqa: BLE001
            per_bucket_state = exc_info(e)
        out["lsm_indexes"] = per_bucket_state
        shim = getattr(index, "_shim", None)
        if shim is not None:
            try:
                out["engine_info"] = {k: scalar(v) for k, v in shim.engine_info().items()}
            except Exception as e:  # noqa: BLE001
                out["engine_info"] = exc_info(e)
    finally:
        try:
            if db.is_open():
                db.close()
        except Exception as e:  # noqa: BLE001
            out["close_failed"] = exc_info(e)
    return out


# ----------------------------------------------------------------------------------------------- harness


def run_one(per_bucket, dims, mode, workdir):
    subspaces = dict(DIMS)[dims]
    cid = cell_id(per_bucket, dims, mode)
    try:
        result = run_cell(per_bucket, dims, subspaces, mode, workdir)
    except Exception as e:  # noqa: BLE001
        result = {"fatal": exc_info(e)}
    tmp = os.path.join(workdir, f"{cid}.result.tmp")
    with open(tmp, "w") as f:
        json.dump(result, f, sort_keys=True, default=str)
    os.replace(tmp, os.path.join(workdir, f"{cid}.result"))
    return 0


def run_child(per_bucket, dims, mode, workdir):
    cid = cell_id(per_bucket, dims, mode)
    cmd = [sys.executable, "-I", os.path.abspath(__file__), "--one", str(per_bucket), str(dims), mode, workdir]
    status = None
    with open(os.path.join(workdir, f"{cid}.log"), "w") as lf:
        try:
            rc = subprocess.run(  # nosec B603 - fixed argv, this file
                cmd, stdout=lf, stderr=subprocess.STDOUT, timeout=CELL_TIMEOUT_S
            ).returncode
        except subprocess.TimeoutExpired:
            rc = None
            status = {"timeout_s": CELL_TIMEOUT_S}
    path = os.path.join(workdir, f"{cid}.result")
    if os.path.isfile(path):
        with open(path) as f:
            result = json.load(f)
        if rc not in (0, None):
            result = dict(result, exit_code_after_result=rc)
        return result
    return status or {"crash": {"exit_code": rc}}


def main(argv):
    if len(argv) == 6 and argv[1] == "--one":
        return run_one(int(argv[2]), int(argv[3]), argv[4], argv[5])
    if len(argv) != 3:
        print("usage: probe.py <workdir> <guard|bypass|guard,bypass>", file=sys.stderr)
        return 2
    workdir = os.path.realpath(argv[1])
    modes = argv[2].split(",")
    if workdir == "/tmp" or workdir.startswith(("/tmp/", "/dev/shm")) or not set(modes) <= {"guard", "bypass"}:
        print("workdir must be on disk, not /tmp or /dev/shm; modes guard and/or bypass", file=sys.stderr)
        return 2
    os.makedirs(workdir, exist_ok=True)
    import arcadedb

    print(f"PROBE backend {json.dumps(arcadedb.__backend__)}", flush=True)
    for mode, (dims, _), per_bucket in itertools.product(modes, DIMS, PER_BUCKET):
        cid = cell_id(per_bucket, dims, mode)
        shutil.rmtree(os.path.join(workdir, cid), ignore_errors=True)
        for suffix in (".result", ".log"):
            try:
                os.remove(os.path.join(workdir, cid + suffix))
            except FileNotFoundError:
                pass
        result = run_child(per_bucket, dims, mode, workdir)
        print(f"PROBE {cid} {json.dumps(result, sort_keys=True, default=str)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
