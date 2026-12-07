#!/usr/bin/env python3
"""prepare.py SIFT_TRAIN.npy SIFT_TEST.npy OUTDIR N128 Q128 N768 Q768 NGT: the study's data files, written once by pin.sh and pinned by sum.

sift128*: the first N128 vectors of the SIFT1M base file (JvRepro's data), Q128 of its queries, and the exact top 10 of the first NGT
queries over those N128 vectors. c768*: seeded clustered vectors (64 centres N(0,1)^768, a point is a random centre plus 0.35 N(0,1)^768,
seeds 41 centres, 42 base, 43 queries: the shape of JvHD in the 2026-10-21 study, drawn with numpy here), with the same exact top 10.
"""

import sys
from pathlib import Path

import numpy as np

TOPK = 10


def write_vecs(path: Path, rows: np.ndarray, dtype: str) -> None:
    width = rows.shape[1]
    out = np.empty((rows.shape[0], width + 1), dtype="<i4")
    out[:, 0] = width
    out[:, 1:] = np.ascontiguousarray(rows, dtype=dtype).view("<i4")
    out.tofile(path)


def exact_top(base: np.ndarray, queries: np.ndarray) -> np.ndarray:
    q = queries.astype(np.float64)
    best_d = np.full((len(q), 0), 0.0)
    best_i = np.full((len(q), 0), 0, dtype=np.int64)
    for start in range(0, len(base), 10000):
        x = base[start : start + 10000].astype(np.float64)
        d = (q * q).sum(1)[:, None] + (x * x).sum(1)[None, :] - 2.0 * (q @ x.T)
        d = np.concatenate([best_d, d], axis=1)
        i = np.concatenate([best_i, np.tile(np.arange(start, start + len(x)), (len(q), 1))], axis=1)
        keep = np.argsort(d, axis=1, kind="stable")[:, :TOPK]
        best_d = np.take_along_axis(d, keep, 1)
        best_i = np.take_along_axis(i, keep, 1)
    return best_i


def emit(out: Path, name: str, base: np.ndarray, queries: np.ndarray, ngt: int) -> None:
    write_vecs(out / f"{name}.base.fvecs", base, "<f4")
    write_vecs(out / f"{name}.query.fvecs", queries, "<f4")
    write_vecs(out / f"{name}.gt.ivecs", exact_top(base, queries[:ngt]), "<i4")
    print(name, base.shape, queries.shape, "ground truth for", ngt)


def main(argv: list[str]) -> None:
    train, test, out = argv[0], argv[1], Path(argv[2])
    n128, q128, n768, q768, ngt = (int(v) for v in argv[3:8])
    out.mkdir(parents=True, exist_ok=True)
    base = np.load(train, mmap_mode="r", allow_pickle=False)
    queries = np.load(test, mmap_mode="r", allow_pickle=False)
    assert base.ndim == 2 and base.shape[1] == 128 and len(base) >= n128, base.shape
    assert queries.ndim == 2 and queries.shape[1] == 128 and len(queries) >= q128, queries.shape
    emit(out, "sift128", np.asarray(base[:n128], dtype=np.float32), np.asarray(queries[:q128], dtype=np.float32), ngt)
    centres = np.random.default_rng(41).standard_normal((64, 768)).astype(np.float32)

    def draw(n: int, seed: int) -> np.ndarray:
        r = np.random.default_rng(seed)
        which = r.integers(0, 64, n)
        return centres[which] + np.float32(0.35) * r.standard_normal((n, 768)).astype(np.float32)

    emit(out, "c768", draw(n768, 42), draw(q768, 43), ngt)


if __name__ == "__main__":
    main(sys.argv[1:])
