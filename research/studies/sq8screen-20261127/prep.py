#!/usr/bin/env python3
"""prep.py L2_DIR OUT_ROOT [COUNT ...]: untimed data preparation of tiervec#72. Reads the pinned L2 set of SIFT in the harness format, scales every
vector and query to unit length (float64, stored float32), takes either all rows or a uniform random subset (numpy default_rng(42).choice without
replacement, rows kept in file order, the rule of real100k), computes the exact top 10 of every query by the cosine, and writes
OUT_ROOT/sift128cos-<100k|1m> (meta.properties last). COUNT defaults to 100000 and 1000000. Needs numpy."""
import hashlib
import sys
from pathlib import Path

import numpy as np

SEED = 42
K = 10


def meta_of(path: Path) -> dict:
    return dict(line.split("=", 1) for line in (path / "meta.properties").read_text().splitlines() if "=" in line and not line.startswith("#"))


def unit(a: np.ndarray) -> np.ndarray:
    b = a.astype(np.float64)
    n = np.linalg.norm(b, axis=1, keepdims=True)
    if not np.all(n > 0):
        raise SystemExit("a vector of length zero cannot be scaled to unit length")
    return (b / n).astype("<f4")


def exact(vectors: np.ndarray, queries: np.ndarray, block: int = 50000) -> np.ndarray:
    """Rows of the K largest dot products per query, best first, ties by the smaller row."""
    best_s = np.full((len(queries), 0), -np.inf)
    best_i = np.zeros((len(queries), 0), dtype=np.int64)
    q = queries.astype(np.float64)
    for lo in range(0, len(vectors), block):
        s = q @ vectors[lo:lo + block].astype(np.float64).T
        i = np.broadcast_to(np.arange(lo, lo + s.shape[1]), s.shape)
        s, i = np.concatenate([best_s, s], axis=1), np.concatenate([best_i, i], axis=1)
        order = np.lexsort((i, -s), axis=1)[:, :K]
        best_s, best_i = np.take_along_axis(s, order, axis=1), np.take_along_axis(i, order, axis=1)
    return best_i.astype("<i4")


def label(count: int) -> str:
    return "1m" if count >= 1000000 else f"{count // 1000}k"


def main(src: Path, root: Path, counts: list[int]) -> None:
    meta = meta_of(src)
    dim, total, nq = int(meta["dim"]), int(meta["count"]), int(meta["queries"])
    if meta.get("metric") != "l2":
        raise SystemExit(f"{src} is not the L2 set")
    vectors = np.fromfile(src / "vectors.f32", dtype="<f4").reshape(total, dim)
    queries = unit(np.fromfile(src / "queries.f32", dtype="<f4").reshape(nq, dim))
    for count in counts:
        if count > total:
            raise SystemExit(f"{count} rows asked, the set has {total}")
        out = root / f"sift128cos-{label(count)}"
        if (out / "meta.properties").is_file() and meta_of(out).get("count") == str(count):
            print(f"{out}: present")
            continue
        out.mkdir(parents=True, exist_ok=True)
        rows = np.arange(total) if count == total else np.sort(np.random.default_rng(SEED).choice(total, count, replace=False))
        v = unit(vectors[rows])
        v.tofile(out / "vectors.f32")
        queries.tofile(out / "queries.f32")
        exact(v, queries).tofile(out / "truth.i32")
        src_sha = hashlib.sha256((src / "meta.properties").read_bytes()).hexdigest()
        lines = {"format": 1, "dim": dim, "count": count, "queries": nq, "truth-k": K, "metric": "cosine", "normalized": "true",
                 "source": "sift128-l2 scaled to unit length", "source-meta-sha256": src_sha, "subset-seed": SEED, "prep-script": "sq8screen prep.py"}
        (out / "meta.properties").write_text("".join(f"{k}={v}\n" for k, v in lines.items()))
        print(f"{out}: written, {count} rows")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("usage: prep.py L2_DIR OUT_ROOT [COUNT ...]")
    main(Path(sys.argv[1]), Path(sys.argv[2]), [int(x) for x in sys.argv[3:]] or [100000, 1000000])
