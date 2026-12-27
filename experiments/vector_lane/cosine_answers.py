"""Make exact top-100 cosine similarities for a Cohere prefix, outside the benchmark."""

import argparse
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from . import datasets


def _unit(rows):
    x = np.asarray(rows, dtype=np.float64)
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    if not np.all(np.isfinite(norms) & (norms > 0)):
        raise datasets.DataError("cosine requires finite, nonzero rows")
    return x / norms


def top_cosine(base, queries, k=100, block=8192, batch=128):
    """Scan every row in float64. Break ties by ascending row id, even at a block boundary."""
    if len(base) < k:
        raise datasets.DataError("fewer rows than neighbours")
    q = _unit(queries)
    ids = np.zeros((len(q), k), dtype="<u4")
    scores = np.full((len(q), k), -np.inf)
    for first in range(0, len(base), block):
        vectors = _unit(base[first : first + block])
        for start in range(0, len(q), batch):
            dots = q[start : start + batch] @ vectors.T
            for i, row in enumerate(dots, start):
                # Include every tie at the local cutoff before resolving the global top k.
                cutoff = np.partition(row, -k)[-k] if len(row) > k else -np.inf
                keep = np.flatnonzero(row >= max(cutoff, scores[i, -1]))
                if len(keep):
                    values = np.concatenate((scores[i], row[keep]))
                    indices = np.concatenate((ids[i], first + keep))
                    top = np.lexsort((indices, -values))[:k]
                    ids[i], scores[i] = indices[top], values[top]
    return ids, scores.astype("<f4")


def build(root, spec):
    output = root / spec.gt
    if output.exists():
        raise FileExistsError(output)
    base = datasets.open_rows(root / spec.base, spec.dim, spec.n_base)
    queries = datasets.open_rows(root / spec.queries, spec.dim, spec.n_queries)
    ids, scores = top_cosine(base, queries)
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output.parent) as f:
        np.asarray(ids.shape, dtype="<u4").tofile(f)
        ids.tofile(f)
        scores.tofile(f)
        f.flush()
        output.hardlink_to(f.name)  # Atomic, and never overwrites another builder's result.
    print(datasets.sha256_file(output), output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--dataset", choices=("cohere1m", "cohere10m"), required=True)
    args = parser.parse_args()
    build(args.data_root, datasets.SPECS[args.dataset])


if __name__ == "__main__":
    main()
