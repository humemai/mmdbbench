"""gen.py: the units, shapes, seeds and data generators of the vector study (PREREG.md), shared by tmpl.py and cell.py. The data and the
generator are those of vec.py of the study of 2026-10-26 (vector-wheels-ab-laptop-20261026), unchanged: SIFT1M rows for 128-d, a seeded
clustered mixture for 768-d and 1536-d. SCALE (1 in a timed run; 50 in the rehearsal; 100 in a dry run) divides every size."""
import os

import numpy as np

SCALE = max(1, int(os.environ.get("SCALE", "1")))
# unit -> (vectors, dimension, data kind)
SPEC = {"vec128": (100_000, 128, "sift"), "vec768": (100_000, 768, "mix"), "vec1536": (100_000, 1536, "mix"), "vec128m": (1_000_000, 128, "sift")}
K, NREC, EF_SAFE = 10, 300, 100
NT = max(200, 2000 // SCALE)            # timed queries per block (2000 in a timed run)
NW = max(50, 250 // SCALE)              # warm-up queries per mode (untimed)
SEED, TX, C, MLAT = 20261026, 1000, 256, 12
SIFT = os.environ.get("SIFT_DIR", "~/bench-data/dense1m")
# the two SIFT files, pinned (the same bytes as data.sha256 of the study of 2026-10-26)
SIFT_SHA256 = {"sift_train.npy": "4921953796bc066d3a4be1c6b26e32a27b8931080f21afe30824a63e65cb768d",
               "sift_test.npy": "88e61604b7ad2efee410551fbf6fd800594f4008ac599e2f75fe5a58f569f7b9"}


def size_of(unit):
    n0, dim, kind = SPEC[unit]
    return max(2000, n0 // SCALE), dim, kind


class Data:
    """Rows and queries of one unit, identical on every arm. The mixture is generated block by block (never the whole matrix at once)."""

    def __init__(self, unit):
        self.n, self.dim, self.kind = size_of(unit)
        if self.kind == "sift":
            self.train = np.load(os.path.join(SIFT, "sift_train.npy"), mmap_mode="r")
            self.test = np.load(os.path.join(SIFT, "sift_test.npy"), mmap_mode="r")
        else:
            p = np.random.default_rng([SEED, self.dim, 1])
            self.cen = p.standard_normal((C, self.dim), dtype=np.float32)
            self.cen /= np.linalg.norm(self.cen, axis=1, keepdims=True)
            q, _ = np.linalg.qr(p.standard_normal((self.dim, MLAT)))
            self.wb = np.ascontiguousarray(q.T, dtype=np.float32)       # MLAT x D, orthonormal rows

    def block(self, tag, b):
        r = np.random.default_rng([SEED, self.dim, tag, b])
        k = r.integers(0, C, TX)
        z = r.standard_normal((TX, MLAT), dtype=np.float32)
        e = r.standard_normal((TX, self.dim), dtype=np.float32)
        x = self.cen[k] + np.float32(0.12) * (z @ self.wb) + np.float32(0.004) * e
        x /= np.linalg.norm(x, axis=1, keepdims=True)
        return x.astype(np.float32, copy=False)

    def rows(self, lo, hi):
        if self.kind == "sift":
            return np.ascontiguousarray(self.train[lo:hi], dtype=np.float32)
        b0, b1 = lo // TX, (hi + TX - 1) // TX
        return np.concatenate([self.block(0, b) for b in range(b0, b1)])[lo - b0 * TX: hi - b0 * TX]

    def queries(self):
        if self.kind == "sift":
            return np.ascontiguousarray(self.test[: NREC + 2000], dtype=np.float32)
        return np.concatenate([self.block(2, b) for b in range(3)])[: NREC + 2000]

    def exact_topk(self, queries):
        """Exact top-K ids per query row (L2 for SIFT, dot = cosine on unit vectors for the mixture), chunks of 50,000 rows."""
        nq = len(queries)
        best_s = np.full((nq, K), np.inf, np.float32)
        best_i = np.zeros((nq, K), np.int64)
        for lo in range(0, self.n, 50_000):
            x = self.rows(lo, min(self.n, lo + 50_000))
            s = ((x * x).sum(1)[None, :] - 2 * (queries @ x.T)) if self.kind == "sift" else -(queries @ x.T)
            ci = np.argpartition(s, K - 1, axis=1)[:, :K]
            cs = np.take_along_axis(s, ci, axis=1)
            all_s, all_i = np.concatenate([best_s, cs], axis=1), np.concatenate([best_i, ci + lo], axis=1)
            sel = np.argpartition(all_s, K - 1, axis=1)[:, :K]
            best_s, best_i = np.take_along_axis(all_s, sel, axis=1), np.take_along_axis(all_i, sel, axis=1)
        return [set(int(i) for i in r) for r in best_i]
