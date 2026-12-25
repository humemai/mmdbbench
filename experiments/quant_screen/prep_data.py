#!/usr/bin/env python3
"""prep_data.py DATASET OUTDIR [--n 100000] [--nq 1000] [--cache DIR]: base.npy, q.npy, gt.npy and meta.json of one cell of the quantization screen (humemai/mmdbbench#106).

DATASET
  sift128    ann-benchmarks sift-128-euclidean.hdf5 (sha256 pinned, the same file as datasets/manifest.json): the first N train rows, the first NQ test rows, squared L2.
  dbpedia768 the real OpenAI text-embedding-3-large embeddings of DBpedia entities (HF dataset Qdrant/dbpedia-entities-openai3-text-embedding-3-large-1536-1M at a pinned
             revision, MIT): the first N rows of the 1M (shards 0 to 2), the LAST NQ rows (shard 25) as held-out queries, so no query is in the base. Each vector keeps its
             first 768 coordinates and is renormalised to unit length in float64 (the text-embedding-3 models are trained so that a prefix is a valid shorter embedding, which is
             what the `dimensions` parameter of OpenAI's API does), stored as float32, cosine.
The exact top-10 ground truth is computed here from the stored float32 vectors in float64 (numpy, chunked), and 20 queries are re-checked by a plain distance loop. Every
download is checked against a pinned sha256, and the base and query arrays against the sha256 of the arrays themselves (the pin of what the study read, whatever the
download did); the truth file is recorded in meta.json but not pinned (a BLAS can break a tie differently). Output: OUTDIR/{base,q,gt}.npy, OUTDIR/meta.json written last.
Needs numpy; sift128 needs h5py; dbpedia768 needs pyarrow. Run through `uv run --no-project --with ...` (see run_prep.sh)."""

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request

import numpy as np

SIFT_URL = "https://ann-benchmarks.com/sift-128-euclidean.hdf5"
SIFT_SHA = "dd6f0a6ed6b7ebb8934680f861a33ed01ff33991eaee4fd60914d854a0ca5984"
HF_REV = "4a9731217921bc476a0f03544f11f22ae4903fa5"
HF_URL = (
    "https://huggingface.co/datasets/Qdrant/dbpedia-entities-openai3-text-embedding-3-large-1536-1M/resolve/"
    + HF_REV
    + "/data/train-{i:05d}-of-00026.parquet"
)
HF_SHARDS = {  # shard -> (bytes, sha256), from the LFS pointers at the pinned revision
    0: (367354366, "27519d7104c8ac6d0f51ac18e8ac23b29d67cbab8465bc3302b458ca3dcbbb78"),
    1: (367384973, "26c2339d6318674a8e12cb95efc09bc7447fe87513f52dcd40155af74f6389a3"),
    2: (367383864, "16ff6f597d91ee684054b49397c3ada56e71b2acc9a37b8868531c9c500a76b6"),
    25: (367349263, "44b1b03eee0c918b60ad83306f6e0d4384114763dd796540f83a90bb80553fc3"),
}
COLUMN = "text-embedding-3-large-1536-embedding"
DIM768 = 768
# sha256 of the arrays (np.save bytes) at the default N = 100000 and NQ = 1000; run once with --print-pins to fill, then every run checks them.
ARRAY_PINS = {
    "sift128": {
        "base.npy": "d54f9b5de19d74fc5825822871f5692a5b1f76fd7ba2ed7627e688162c5b4392",
        "q.npy": "1c6321fd72f0cb818dc3bbb7f4dfc7b80055c0670cc717a2619c621c435fe8ef",
    },
    "dbpedia768": {
        "base.npy": "8c641b4e4d9c4b852c72b216bad41994f981ac5c5935266223d22007c234f816",
        "q.npy": "6d90802e7b4a40b08ddd18f9fe4af7bf0ab1dcd62bd414340f1d3366b44bfda4",
    },
}


def sha256_file(path, chunk=1 << 22):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def fetch(url, dest, sha, size=None):
    """Download to dest unless a file with the pinned sha256 is already there; always verify. Three tries."""
    if os.path.exists(dest) and sha256_file(dest) == sha:
        return dest
    for attempt in range(3):
        try:
            tmp = dest + ".part"
            with (
                urllib.request.urlopen(
                    urllib.request.Request(url, headers={"User-Agent": "mmdbbench-quant-screen"}), timeout=120
                ) as r,
                open(tmp, "wb") as f,
            ):
                while True:
                    b = r.read(1 << 22)
                    if not b:
                        break
                    f.write(b)
            if size is not None and os.path.getsize(tmp) != size:
                raise IOError(f"size {os.path.getsize(tmp)} != {size}")
            got = sha256_file(tmp)
            if got != sha:
                raise IOError(f"sha256 {got} != pinned {sha}")
            os.replace(tmp, dest)
            return dest
        except Exception as e:  # noqa: BLE001 - retried, then raised
            print(f"download of {url} failed ({e}), try {attempt + 1} of 3", file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    sys.exit(f"could not fetch {url} with the pinned sha256")


def unit(x64):
    nrm = np.linalg.norm(x64, axis=1, keepdims=True)
    assert (nrm > 0).all(), "zero vector"
    return x64 / nrm


def top10(base, Q, sim, chunk=20000):
    """exact top 10 per query, float64 on the stored float32 values; ties by lower row. sim EUCLIDEAN (smaller squared L2 first) or COSINE (larger dot first)."""
    nq = len(Q)
    Q64 = Q.astype(np.float64)
    best_s = np.full((nq, 10), np.inf)  # key: smaller is nearer
    best_i = np.zeros((nq, 10), dtype=np.int64)
    for s in range(0, len(base), chunk):
        B = base[s : s + chunk].astype(np.float64)
        if sim == "EUCLIDEAN":
            key = (B * B).sum(1)[None, :] - 2.0 * (Q64 @ B.T)
        else:
            key = -(Q64 @ B.T)
        ids = np.arange(s, s + len(B))[None, :].repeat(nq, 0)
        ks = np.concatenate([best_s, key], 1)
        ii = np.concatenate([best_i, ids], 1)
        o = np.lexsort((ii, ks), axis=1)[:, :10]  # last key is the primary one: score, then row
        best_s = np.take_along_axis(ks, o, 1)
        best_i = np.take_along_axis(ii, o, 1)
    return best_i.astype(np.int32)


def direct_check(base, Q, gt, sim, which):
    """an independent, plain computation for the queries in `which`: the full distance row, no matmul, no chunk merging."""
    for qi in which:
        q = Q[qi].astype(np.float64)
        if sim == "EUCLIDEAN":
            d = np.array([((b.astype(np.float64) - q) ** 2).sum() for b in base])
        else:
            d = -np.array([float(b.astype(np.float64) @ q) for b in base])
        want = np.lexsort((np.arange(len(d)), d))[:10]
        got = gt[qi]
        # a different but equal-score tie is not an error: compare scores
        if not np.array_equal(want, got) and not np.allclose(d[want], d[got], rtol=0, atol=1e-9):
            sys.exit(
                f"ground truth of query {qi} differs from the direct computation: {got.tolist()} vs {want.tolist()}"
            )


def load_sift(n, nq, cache):
    import h5py

    path = fetch(SIFT_URL, os.path.join(cache, "sift-128-euclidean.hdf5"), SIFT_SHA)
    with h5py.File(path, "r") as f:
        base = np.ascontiguousarray(f["train"][:n], dtype=np.float32)
        Q = np.ascontiguousarray(f["test"][:nq], dtype=np.float32)
    return (
        base,
        Q,
        "EUCLIDEAN",
        {"source": SIFT_URL, "source_sha256": SIFT_SHA, "rows": "train[:%d], test[:%d]" % (n, nq)},
    )


def shard_rows(path, take, from_end):
    """float64 rows of the embedding column: the first or the last `take` rows of one shard, 1,000 at a time."""
    import pyarrow.parquet as pq

    pf = pq.ParquetFile(path)
    groups = list(range(pf.num_row_groups))
    if from_end:
        groups.reverse()
    out, got = [], 0
    for g in groups:
        col = pf.read_row_group(g, columns=[COLUMN]).column(0).combine_chunks()
        m = np.asarray(col.values, dtype=np.float64).reshape(len(col), -1)
        assert m.shape[1] == 1536, m.shape
        if from_end:
            m = m[::-1]
        out.append(m[:, :DIM768])
        got += len(m)
        if got >= take:
            break
    rows = np.concatenate(out)[:take]
    return rows[::-1] if from_end else rows


def load_dbpedia(n, nq, cache):
    parts, need = [], n
    for i in (0, 1, 2):
        if need <= 0:
            break
        p = fetch(
            HF_URL.format(i=i), os.path.join(cache, f"train-{i:05d}-of-00026.parquet"), HF_SHARDS[i][1], HF_SHARDS[i][0]
        )
        r = shard_rows(p, need, False)
        parts.append(r)
        need -= len(r)
    assert need <= 0, f"shards 0 to 2 hold fewer than {n} rows"
    base = unit(np.concatenate(parts)).astype(np.float32)
    p = fetch(
        HF_URL.format(i=25), os.path.join(cache, "train-00025-of-00026.parquet"), HF_SHARDS[25][1], HF_SHARDS[25][0]
    )
    Q = unit(shard_rows(p, nq, True)).astype(np.float32)
    for name, x in (("base", base), ("q", Q)):
        dev = float(np.abs(np.linalg.norm(x.astype(np.float64), axis=1) - 1.0).max())
        assert dev < 1e-6, (name, dev)
    return (
        base,
        Q,
        "COSINE",
        {
            "source": "Qdrant/dbpedia-entities-openai3-text-embedding-3-large-1536-1M@" + HF_REV,
            "license": "MIT",
            "rows": "base = rows 0..%d of the 1M, queries = the last %d rows; first %d coordinates, renormalised in float64"
            % (n - 1, nq, DIM768),
        },
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=["sift128", "dbpedia768"])
    ap.add_argument("outdir")
    ap.add_argument("--n", type=int, default=100000)
    ap.add_argument("--nq", type=int, default=1000)
    ap.add_argument("--cache", default=None, help="where downloads go (default: OUTDIR/../download-cache)")
    ap.add_argument(
        "--print-pins",
        action="store_true",
        help="print the sha256 of the arrays instead of checking them (to fill ARRAY_PINS)",
    )
    a = ap.parse_args()
    out = os.path.abspath(a.outdir)
    cache = os.path.abspath(a.cache or os.path.join(out, "..", "download-cache"))
    os.makedirs(out, exist_ok=True)
    os.makedirs(cache, exist_ok=True)
    if os.path.exists(os.path.join(out, "meta.json")):
        print("PREP present", out)
        return
    base, Q, sim, src = (load_sift if a.dataset == "sift128" else load_dbpedia)(a.n, a.nq, cache)
    assert (
        base.dtype == np.float32
        and Q.dtype == np.float32
        and base.shape[0] == a.n
        and Q.shape[0] == a.nq
        and base.shape[1] == Q.shape[1]
    )
    assert np.isfinite(base).all() and np.isfinite(Q).all()
    gt = top10(base, Q, sim)
    rng = np.random.default_rng(20261207)
    direct_check(base, Q, gt, sim, sorted(rng.choice(a.nq, 20, replace=False).tolist()))
    np.save(os.path.join(out, "base.npy"), base)
    np.save(os.path.join(out, "q.npy"), Q)
    np.save(os.path.join(out, "gt.npy"), gt)
    sums = {f: sha256_file(os.path.join(out, f)) for f in ("base.npy", "q.npy", "gt.npy")}
    pins = ARRAY_PINS[a.dataset]
    if a.print_pins:
        print(json.dumps({f: sums[f] for f in ("base.npy", "q.npy")}, indent=1))
    elif (a.n, a.nq) == (100000, 1000):
        for f in ("base.npy", "q.npy"):
            if pins[f] != sums[f]:
                sys.exit(f"{a.dataset}/{f}: sha256 {sums[f]} is not the pinned {pins[f]}")
    meta = {
        "dataset": a.dataset,
        "n": a.n,
        "nq": a.nq,
        "dim": int(base.shape[1]),
        "similarity": sim,
        "k": 10,
        "sha256": sums,
        **src,
    }
    with open(os.path.join(out, "meta.json"), "w") as f:
        json.dump(meta, f, indent=1)
    print(f"PREP ok {out} n={a.n} nq={a.nq} dim={base.shape[1]} sim={sim}")


if __name__ == "__main__":
    main()
