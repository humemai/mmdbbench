"""Prepare exact cosine answers for one Cohere workload outside the benchmark."""

import argparse
import fcntl
import os
from pathlib import Path
from tempfile import TemporaryDirectory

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
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        ready = Path(temp) / "answers"
        with ready.open("xb") as f:
            if spec.scope:
                from . import scoped, scoring

                values = scoped.field_values(spec.scope, len(base))
                conds = scoped.conditions(spec.scope, len(base), len(queries))
                answers = scoped.Answers("cosine", base, queries, values, conds)
                np.savez(
                    f,
                    spec=spec.id,
                    rows=len(base),
                    seed=scoped.SEED,
                    k=scoring.K,
                    queries=queries,
                    answers=np.column_stack((answers.threshold, answers.sizes)),
                )
            else:
                ids, scores = top_cosine(base, queries)
                np.asarray(ids.shape, dtype="<u4").tofile(f)
                ids.tofile(f)
                scores.tofile(f)
        # Serialize publication among builders. The final file appears only after a complete write.
        directory = os.open(output.parent, os.O_DIRECTORY)
        try:
            fcntl.flock(directory, fcntl.LOCK_EX)
            if output.exists():
                raise FileExistsError(output)
            ready.rename(output)
        finally:
            os.close(directory)
    print(datasets.sha256_file(output), output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--dataset", choices=[s.id for s in datasets.SPECS.values() if s.similarities], required=True)
    args = parser.parse_args()
    build(args.data_root, datasets.SPECS[args.dataset])


if __name__ == "__main__":
    main()
