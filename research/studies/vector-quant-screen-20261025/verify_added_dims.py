#!/usr/bin/env python3
"""verify_added_dims.py DATAROOT: independent checks of dbpedia-openai3-768-100000 and dbpedia-openai3-256-100000 (README "Added dimensions"). Does not import prep_data.py.
1. stored base and query vectors have |norm - 1| < 1e-6 (float64 norm of the stored float32 rows);
2. they equal the first d coordinates of the 1536-d cell's rows, renormalised (same rows, same queries; tolerance 5e-7: the 1536-d file is float32 already);
3. gt.npy equals a brute-force top-10 on 50 random queries (seed 20261026): float64 einsum over the whole base, full stable sort (ties -> lower row), ordered comparison;
4. information: the 1536-d truth is NOT the truth here (overlap of the two top-10 sets). numpy only; run: uv run --project . --frozen python -I verify_added_dims.py ~/build-scratch/vector-quant-screen/data"""
import json, os, sys
import numpy as np
root = os.path.expanduser(sys.argv[1]); ok = True
b15 = np.load(os.path.join(root, "dbpedia-openai3-1536-100000", "base.npy"), mmap_mode="r"); q15 = np.load(os.path.join(root, "dbpedia-openai3-1536-100000", "q.npy")); g15 = np.load(os.path.join(root, "dbpedia-openai3-1536-100000", "gt.npy"))
for d in (768, 256):
    c = os.path.join(root, f"dbpedia-openai3-{d}-100000"); meta = json.load(open(os.path.join(c, "meta.json")))
    b = np.load(os.path.join(c, "base.npy"), mmap_mode="r"); q = np.load(os.path.join(c, "q.npy")); gt = np.load(os.path.join(c, "gt.npy"))
    assert b.shape == (100000, d) and q.shape == (1000, d) and gt.shape == (1000, 10) and b.dtype == np.float32 and q.dtype == np.float32 and gt.dtype == np.int32, (b.shape, q.shape, gt.shape)
    assert meta["dim"] == d and meta["similarity"] == "COSINE" and meta["n"] == 100000 and meta["held_out_rows"] == [999000, 1000000] and meta["base_rows"] == [0, 100000], meta
    nb = max(abs(np.linalg.norm(b[s:s + 20000].astype(np.float64), axis=1) - 1).max() for s in range(0, 100000, 20000)); nq = abs(np.linalg.norm(q.astype(np.float64), axis=1) - 1).max()
    c1 = nb < 1e-6 and nq < 1e-6; ok &= c1
    def recon(x): y = np.asarray(x[:, :d], dtype=np.float64); return y / np.linalg.norm(y, axis=1, keepdims=True)
    dev = max(abs(recon(b15[s:s + 20000]) - b[s:s + 20000]).max() for s in range(0, 100000, 20000)); devq = abs(recon(q15) - q).max()
    c2 = dev < 5e-7 and devq < 5e-7; ok &= c2
    B = np.asarray(b, dtype=np.float64); Q = q.astype(np.float64); sel = np.random.default_rng(20261026).choice(1000, 50, replace=False); bad = 0; gap = 1.0
    for i in sel:
        s = np.einsum("nd,d->n", B, Q[i]); o = np.argsort(-s, kind="stable")[:11]; bad += int(not np.array_equal(o[:10], gt[i])); gap = min(gap, float(s[o[9]] - s[o[10]]))
    c3 = bad == 0; ok &= c3
    ov = float(np.mean([len(set(gt[i].tolist()) & set(g15[i].tolist())) for i in range(1000)])) / 10; differ = int((np.sort(gt, 1) != np.sort(g15, 1)).any(1).sum())
    print(f"d={d}: shape {b.shape}/{q.shape}/{gt.shape}; max|norm-1| base {nb:.2e} query {nq:.2e} [{'OK' if c1 else 'FAIL'} < 1e-6]; vs first-{d}-of-1536 renormalised: base {dev:.2e} query {devq:.2e} [{'OK' if c2 else 'FAIL'} < 5e-7]; "
          f"brute-force top-10 on 50 queries: {50 - bad}/50 identical (ordered), smallest 10th-vs-11th score gap {gap:.2e} [{'OK' if c3 else 'FAIL'}]; info: mean top-10 overlap with the 1536-d truth {ov:.3f}, {differ}/1000 queries have a different set")
print("ALL OK" if ok else "FAILED"); sys.exit(0 if ok else 1)
