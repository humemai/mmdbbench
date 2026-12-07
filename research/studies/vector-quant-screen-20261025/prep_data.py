#!/usr/bin/env python3
"""prep_data.py DATASET N NQ OUTROOT: base.npy / q.npy / gt.npy / meta.json for one (dataset, N) cell, exact fp32 ground truth, untimed.

DATASET
  sift128               first N rows of ~/bench-data/dense1m/sift_train.npy (128-d, EUCLIDEAN); queries = sift_test.npy[:NQ]; truth = exact squared L2
  dbpedia-openai3-1536  real OpenAI text-embedding-3-large embeddings of DBpedia entities (1536-d, COSINE; Qdrant/dbpedia-entities-openai3-text-embedding-3-large-1536-1M,
                        license MIT), as converted by bindings/python/examples/download_data.py `dbpedia-openai3-1536-1m` (raw float32 shards + <name>.meta.json; PR #510).
                        HELD-OUT queries: the LAST 1000 rows of the 1M (rows 999000..999999); queries = the first NQ of them (NQ <= 1000), so they are never in a base.
                        base = the first min(N, 999000) rows. N = 100000 -> rows 0..99999; N = 1000000 -> rows 0..998999 (the 1M minus the held-out rows: meta n = 999000,
                        the cell keeps the label 1000000). Every cell uses the same queries. Rows are re-normalised to unit L2 norm in float64 and stored as float32, so
                        cosine = dot product and ArcadeDB COSINE / jvector COSINE see the very vectors the truth was computed on. Truth = exact fp32 dot product
                        (numpy, base in chunks of 20,000 rows, 1000 queries at a time: well under 2 GB), top 10 by cosine, ties ordered by lower row number; a float64 recomputation
                        for 16 queries checks it. gt.npy col 0 is the exact nearest neighbour (recall@1), cols 0-9 recall@10.
  dbpedia-openai3-768, dbpedia-openai3-256   (added 2026-10-26, before any run on them; N = 100000 only) the SAME base rows (0..99,999) and the SAME 1000 held-out query rows as
                        dbpedia-openai3-1536-100000, truncated to the first 768 / 256 dimensions and L2-renormalised in float64 (stored as float32, COSINE). text-embedding-3-large is
                        Matryoshka-trained, so a prefix of the vector, renormalised, is a valid lower-dimensional embedding: that is what the `dimensions` parameter of OpenAI's embeddings
                        API does (https://platform.openai.com/docs/guides/embeddings#reducing-embedding-dimensions). The truth is recomputed from scratch on the truncated vectors: exact
                        float64 dot product on the stored vectors, all 1000 queries, top 10, ties by lower row. The 1536-d truth is never reused. A float32 pass is kept as a cross-check
                        (its agreement is printed and stored in meta.json). Stored vectors must have |norm - 1| < 1e-6 (asserted).
Source dir: env DBPEDIA_DIR (default ~/build-scratch/dl-dbpedia-out/DBPEDIA-OPENAI3-1536-1M, the output dir of download_data.py for the 1m option).
The files are untrusted data: raw float32 and JSON only (no pickle, no code), sizes and values are checked.
Output dir: OUTROOT/DATASET-N/. gt.npy is NQ x 10 int32 (row numbers = the `id` of the documents). Idempotent: exits at once if meta.json exists (written last).
numpy only (run through `uv run`)."""
import json, os, sys, time
import numpy as np

ds, n, nq, root = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
out = os.path.join(root, f"{ds}-{n}"); os.makedirs(out, exist_ok=True)
if os.path.exists(os.path.join(out, "meta.json")):
    print("PREP present", out); sys.exit(0)
SIFT = os.path.expanduser("~/bench-data/dense1m/"); SEED = 20261025; K = 10
DBP = os.path.expanduser(os.environ.get("DBPEDIA_DIR", "~/build-scratch/dl-dbpedia-out/DBPEDIA-OPENAI3-1536-1M"))


def finish(base_or_none, Q, gt, sim, dim, nbase, extra):
    if base_or_none is not None: np.save(os.path.join(out, "base.npy"), base_or_none)
    np.save(os.path.join(out, "q.npy"), Q); np.save(os.path.join(out, "gt.npy"), gt)
    json.dump({"dataset": ds, "n": nbase, "nq": len(Q), "dim": dim, "similarity": sim, **extra}, open(os.path.join(out, "meta.json"), "w"))
    print(f"PREP ok {out} n={nbase} nq={len(Q)} dim={dim} sim={sim}")


if ds == "sift128":
    X = np.load(SIFT + "sift_train.npy", mmap_mode="r")
    assert n <= X.shape[0], (n, X.shape)
    base = np.ascontiguousarray(X[:n], dtype=np.float32)
    Q = np.ascontiguousarray(np.load(SIFT + "sift_test.npy", mmap_mode="r")[:nq], dtype=np.float32); sim = "EUCLIDEAN"
    dim = int(base.shape[1]); gt = np.zeros((len(Q), 10), dtype=np.int32); sq = (base * base).sum(1)
    for s in range(0, len(Q), 100):                      # 100 queries x N floats at a time (400 MB at N = 1M)
        q = Q[s:s + 100]
        S = sq[None, :] - 2.0 * (q @ base.T)             # smaller = nearer
        top = np.argpartition(S, 10, axis=1)[:, :10]
        for i in range(len(q)):
            gt[s + i] = top[i][np.argsort(S[i, top[i]], kind="stable")]
    finish(base, Q, gt, sim, dim, n, {"seed": SEED})
    sys.exit(0)
DBP_DIMS = {"dbpedia-openai3-1536": 1536, "dbpedia-openai3-768": 768, "dbpedia-openai3-256": 256}
if ds not in DBP_DIMS:
    sys.exit(f"unknown dataset {ds}")
tdim = DBP_DIMS[ds]; trunc = tdim < 1536                   # trunc: Matryoshka prefix of the 1536-d rows, renormalised
if trunc: assert n == 100000, f"{ds} exists for N = 100000 only (got {n})"

# ---- dbpedia-openai3-1536 -------------------------------------------------------------------------------------------------------------------------------------------
HELD, CH = 1000, 20000
name = "dbpedia-openai3-1536-1000000"
src = json.load(open(os.path.join(DBP, name + ".meta.json")))
dim, total = int(src["dim"]), int(src["count"])
assert src["dtype"] == "float32" and src.get("normalized") is True and dim == 1536 and total == 1_000_000, src
assert 0 < nq <= HELD and 0 < n, (n, nq)
shards = [(os.path.join(DBP, s["path"]), int(s["start"]), int(s["count"])) for s in src["shards"]]
pos = 0
for p, st, cnt in shards:                                  # contiguous, complete, exactly the bytes expected (a truncated download fails here, not in a benchmark)
    assert st == pos and os.path.getsize(p) == cnt * dim * 4, (p, st, cnt, os.path.getsize(p)); pos += cnt
assert pos == total, (pos, total)
nbase = min(n, total - HELD); hs = total - HELD            # held-out rows start at hs; the base never reaches them
NORM_DEV = [0.0]; STORED_DEV = [0.0]


def rows(a, b):
    """float32 rows [a, b) (raw, unit norm checked, then renormalised in float64) as one array."""
    parts = []
    for p, st, cnt in shards:
        lo, hi = max(a, st), min(b, st + cnt)
        if lo < hi: parts.append(np.fromfile(p, dtype="<f4", count=(hi - lo) * dim, offset=(lo - st) * dim * 4).reshape(hi - lo, dim))
    x = np.concatenate(parts) if len(parts) > 1 else parts[0]
    assert x.shape == (b - a, dim) and np.isfinite(x).all(), (a, b, x.shape)
    nrm = np.sqrt((x.astype(np.float64) ** 2).sum(1)); assert (nrm > 0.5).all() and (nrm < 2.0).all(), (a, b, nrm.min(), nrm.max())
    NORM_DEV[0] = max(NORM_DEV[0], float(np.abs(nrm - 1.0).max()))
    if trunc:                                              # first tdim dimensions, renormalised in float64 (what the API's `dimensions` parameter does)
        y = x[:, :tdim].astype(np.float64); nt = np.sqrt((y * y).sum(1)); assert (nt > 1e-3).all(), (a, b, nt.min())
        out32 = (y / nt[:, None]).astype(np.float32)
    else: out32 = (x / nrm[:, None]).astype(np.float32)
    if trunc: STORED_DEV[0] = max(STORED_DEV[0], float(np.abs(np.sqrt((out32.astype(np.float64) ** 2).sum(1)) - 1.0).max()))
    return out32


class TopK:
    """running exact top-K (largest score) per query; ties by lower row number."""
    def __init__(s, nq, dt): s.sc = np.full((nq, 0), -np.inf, dt); s.id = np.zeros((nq, 0), np.int64)
    def add(s, S, base_id):
        k = min(K, S.shape[1]); loc = np.argpartition(-S, k - 1, axis=1)[:, :k] if S.shape[1] > k else np.broadcast_to(np.arange(S.shape[1]), S.shape).copy()
        cs = np.concatenate([s.sc, np.take_along_axis(S, loc, 1)], 1); ci = np.concatenate([s.id, loc.astype(np.int64) + base_id], 1)
        o = np.lexsort((ci, -cs), axis=1)[:, :K]; s.sc = np.take_along_axis(cs, o, 1); s.id = np.take_along_axis(ci, o, 1)


Q = rows(hs, hs + nq)                                      # (nq, dim) float32, unit
if trunc: assert Q.shape == (nq, tdim) and STORED_DEV[0] < 1e-6, (Q.shape, STORED_DEV[0])
Q64 = Q.astype(np.float64) if trunc else Q[:16].astype(np.float64)   # trunc: the float64 pass IS the truth, for every query
t32, t64 = TopK(nq, np.float32), TopK(len(Q64), np.float64)
tmp = os.path.join(out, "base.npy.tmp"); t0 = time.time()
with open(tmp, "wb") as f:
    np.lib.format.write_array_header_1_0(f, {"descr": "<f4", "fortran_order": False, "shape": (nbase, tdim)})
    for a in range(0, nbase, CH):
        x = rows(a, min(a + CH, nbase)); f.write(np.ascontiguousarray(x).tobytes())
        t32.add(Q @ x.T, a)                                # float32 dot = cosine on unit vectors
        t64.add(Q64 @ x.astype(np.float64).T, a)
        if (a // CH) % 10 == 0: print(f"PREP {a + len(x)}/{nbase} rows, {time.time() - t0:.0f} s", flush=True)
os.replace(tmp, os.path.join(out, "base.npy"))
gt = (t64 if trunc else t32).id.astype(np.int32); assert gt.shape == (nq, K) and (gt >= 0).all() and (gt < nbase).all()
same = sum(set(t32.id[i].tolist()) == set(t64.id[i].tolist()) for i in range(len(Q64))); top1 = float((t32.sc[:, 0]).min())
if trunc: assert STORED_DEV[0] < 1e-6, STORED_DEV[0]       # float32 vs float64 agreement is information here: the stored truth is the float64 one
else: assert same >= len(Q64) - 1, f"float32 truth differs from float64 truth on {len(Q64) - same} of {len(Q64)} queries"
print(f"PREP gt: {nq} queries x top-{K} over {nbase} rows in {time.time() - t0:.0f} s; fp64 check {same}/{len(Q64)} identical top-{K} sets; "
      f"max |norm-1| before renormalising {NORM_DEV[0]:.2e}; top-1 cosine min/median {top1:.3f}/{float(np.median(t32.sc[:, 0])):.3f}; "
      f"queries with an exact duplicate in the base (cos>0.9999): {int((t32.sc[:, 0] > 0.9999).sum())}", flush=True)
if trunc:
    print(f"PREP matryoshka {dim} -> {tdim}: stored max |norm-1| {STORED_DEV[0]:.2e}; float32 pass vs float64 truth: {same}/{nq} identical top-{K} sets", flush=True)
    extra = {"matryoshka": {"source_dim": dim, "dim": tdim, "method": "first dim coordinates of the 1536-d row, L2-renormalised in float64, stored float32",
                            "ref": "https://platform.openai.com/docs/guides/embeddings#reducing-embedding-dimensions"}, "stored_max_norm_dev": STORED_DEV[0],
             "truth": "exact float64 dot on the stored truncated unit vectors, all queries, top10, ties ordered by lower row (the 1536-d truth is not reused)",
             "fp32_vs_fp64_identical_sets": f"{same}/{nq}"}
else: extra = {"truth": "exact float32 dot on unit vectors, top10, ties ordered by lower row", "fp64_check": f"{same}/{len(Q64)}"}
finish(None, Q, gt, "COSINE", tdim, nbase, {"n_label": n, "held_out_rows": [hs, hs + nq], "base_rows": [0, nbase], "source": src["source"], "source_revision": src["revision"], **extra})
