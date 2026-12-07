#!/usr/bin/env python3
"""prep_data.py --data DIR --n N --nq NQ --warm W --out DIR: query files and exact ground truth for the first N SIFT train vectors. Untimed. numpy only.
Outputs: q_timed.npy (NQ x 128 float32, test[:NQ]), q_warm.npy (W warm-up queries: test[NQ:NQ+W] when the test file has them, else noisy train vectors),
gt.npy (NQ x 10 int32, exact top-10 by squared L2 over train[:N], brute force in chunks; ids = row numbers = the `id` property of the documents)."""
import argparse, json, os
import numpy as np
p = argparse.ArgumentParser(); p.add_argument("--data", required=True); p.add_argument("--n", type=int, required=True)
p.add_argument("--nq", type=int, default=1000); p.add_argument("--warm", type=int, default=3000); p.add_argument("--out", required=True)
a = p.parse_args(); os.makedirs(a.out, exist_ok=True)
X = np.ascontiguousarray(np.load(os.path.join(a.data, "sift_train.npy"), mmap_mode="r")[: a.n], dtype=np.float32)
T = np.load(os.path.join(a.data, "sift_test.npy")).astype(np.float32)
Q = T[: a.nq]
if len(T) >= a.nq + a.warm:
    W = T[a.nq: a.nq + a.warm]; wsrc = "test-heldout"
else:
    rng = np.random.default_rng(7); W = np.clip(X[rng.integers(0, a.n, a.warm)] + rng.normal(0, 8, (a.warm, X.shape[1])), 0, 255).astype(np.float32); wsrc = "train+noise"
x2 = (X * X).sum(1); gt = np.empty((len(Q), 10), dtype=np.int32)
for s in range(0, len(Q), 100):
    d = x2[None, :] - 2.0 * (Q[s: s + 100] @ X.T)
    top = np.argpartition(d, 10, axis=1)[:, :10]
    gt[s: s + 100] = np.take_along_axis(top, np.argsort(np.take_along_axis(d, top, 1), axis=1, kind="stable"), 1)
np.save(os.path.join(a.out, "q_timed.npy"), Q); np.save(os.path.join(a.out, "q_warm.npy"), W); np.save(os.path.join(a.out, "gt.npy"), gt)
json.dump({"n": a.n, "nq": len(Q), "warm": len(W), "warm_source": wsrc, "dim": int(X.shape[1])}, open(os.path.join(a.out, "meta.json"), "w"))
print(f"prep_data ok: n={a.n} nq={len(Q)} warm={len(W)} ({wsrc}) gt {gt.shape}")
