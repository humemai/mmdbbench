"""Per-query work on the l3s tiny tier (BigANN base_small, 100k SPLADE documents, first 1,000 dev queries).

For each query: nnz (query terms), posting mass (sum of the document frequency of its terms over the corpus),
the share of documents touched by at least one query term, and the share of the posting mass carried by the
query's 5 widest terms. Writes out/corpus_stats.tsv (one row per query) and prints a summary.

    taskset -c 12-15 uv run --with numpy python corpus_stats.py ~/bench-data/bigann out/corpus_stats.tsv
"""
import os
import struct
import sys

import numpy as np


def read_csr(path, limit=None):
    with open(path, "rb") as fh:
        nrow, ncol, nnz = struct.unpack("<qqq", fh.read(24))
        indptr = np.frombuffer(fh.read(8 * (nrow + 1)), dtype="<i8")
        idx = np.frombuffer(fh.read(4 * nnz), dtype="<i4")
        val = np.frombuffer(fh.read(4 * nnz), dtype="<f4")
    n = nrow if limit is None else min(limit, nrow)
    e = int(indptr[n])
    return indptr[: n + 1], idx[:e], val[:e], ncol


data, out = sys.argv[1], sys.argv[2]
bp, bi, bv, ncol = read_csr(os.path.join(data, "base_small.csr"))
qp, qi, qv, _ = read_csr(os.path.join(data, "queries.dev.csr"), 1000)
ndocs = len(bp) - 1
df = np.bincount(bi, minlength=ncol)
doc_of = np.repeat(np.arange(ndocs), np.diff(bp))
print(f"corpus: {ndocs:,} docs, {len(bi):,} postings, {len(bi) / ndocs:.1f} nnz/doc, dims {ncol}")
rows = []
for q in range(len(qp) - 1):
    dims = qi[qp[q]:qp[q + 1]]
    mass = df[dims].astype(np.int64)
    touched = np.isin(bi, dims)
    ndoc_touched = len(np.unique(doc_of[touched]))
    top5 = np.sort(mass)[::-1][:5].sum()
    rows.append((q, len(dims), int(mass.sum()), ndoc_touched, float(top5) / max(1, mass.sum()), int(mass.max())))
a = np.array(rows, dtype=np.float64)
with open(out, "w") as f:
    f.write("q\tnnz\tposting_mass\tdocs_touched\ttop5_share\tmax_df\n")
    for r in rows:
        f.write("\t".join(str(x) for x in r) + "\n")
for name, col in (("nnz", 1), ("posting_mass", 2), ("docs_touched", 3), ("top5_share", 4), ("max_df", 5)):
    v = a[:, col]
    print(f"{name:13s} min {v.min():10.3f} p50 {np.percentile(v, 50):10.3f} p90 {np.percentile(v, 90):10.3f} "
          f"p99 {np.percentile(v, 99):10.3f} max {v.max():10.3f} mean {v.mean():10.3f}")
print(f"docs touched / corpus: p50 {np.percentile(a[:, 3], 50) / ndocs:.3f}, p99 {np.percentile(a[:, 3], 99) / ndocs:.3f}")
