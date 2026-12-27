"""Read the HDF5 and Big ANN files of the vector lane.

Big ANN stores two little-endian uint32 values (count, dimension) followed by the rows.
Prefixes retain the original count. Use file size and element width for the actual count.
Answer files contain (queries, k), then uint32 ids and float32 scores. Convert the
Cohere cosine similarities to distances before checking the order.
"""

import dataclasses
import hashlib
import json
import os

import numpy as np

HEADER_BYTES = 8


@dataclasses.dataclass(frozen=True)
class Spec:
    id: str
    dim: int
    engine_metric: str  # what the engines are asked for: ip, l2 or cosine
    score_metric: str  # how the published scores are defined: ip (stored negated), l2sq, l2 or cosine (1 - cos)
    tol: float  # absolute tolerance on the score, PREREG section 2
    fmt: str  # bigann or hdf5
    base: str
    queries: str
    gt: str
    n_base: int
    n_queries: int
    size: str  # small or large
    hdf5: str = ""
    timed: bool = (
        True  # False: not in the scheduled design (wiki768, #800: inner product is not offered by every database)
    )
    scope: str = ""  # "tenant" or "filtered": the search is within a scope (scoped.py, #899); "" searches everything
    dtype: str = "<f4"
    similarities: bool = False


SPECS = {
    s.id: s
    for s in (
        Spec(
            "wiki768",
            768,
            "ip",
            "ip",
            1e-4,
            "bigann",
            "wiki-cohere-768/wikipedia_base_prefix1M.bin",
            "wiki-cohere-768/wikipedia_query.bin",
            "wiki-cohere-768/wikipedia-1M",
            1_000_000,
            5000,
            "small",
            timed=False,  # kept for the published 26.12 rows and by name, not scheduled (#800)
        ),
        Spec(
            "caselaw1536",
            1536,
            "cosine",  # the engines are asked for cosine; the published scores stay squared L2, which ranks the same on unit-length vectors (#800)
            "l2sq",
            1e-5,
            "bigann",
            "caselaw-1536/caselaw_base_prefix1M.bin",
            "caselaw-1536/caselaw_query_embeddings.bin",
            "caselaw-1536/caselaw_gt_1M.bin",
            1_000_000,
            5000,
            "small",
            timed=False,
        ),
        *(
            Spec(
                f"cohere{m}m",
                768,
                "cosine",
                "cosine",
                1e-5,
                "bigann",
                f"wiki-cohere-768/wikipedia_base_prefix{m}M.bin",
                "wiki-cohere-768/wikipedia_query.bin",
                f"own-answers/cohere{m}m.npz",
                m * 1_000_000,
                5000,
                size,
                similarities=True,
            )
            for m, size in ((1, "small"), (10, "large"))
        ),
        Spec(
            "sift10m",
            128,
            "l2",
            "l2sq",
            1e-3,
            "bigann",
            "bigann-128/base_prefix10M.u8bin",
            "bigann-128/query.public.10K.u8bin",
            "bigann-128/bigann-10M-gt100",
            10_000_000,
            10_000,
            "large",
            dtype="u1",
        ),
        Spec(
            "sift1m",
            128,
            "l2",
            "l2",
            1e-3,
            "hdf5",
            "",
            "",
            "",
            1_000_000,
            10_000,
            "small",
            hdf5="sift1m/sift-128-euclidean.hdf5",
        ),
        Spec(
            "deep96",
            96,
            "cosine",
            "cosine",
            1e-3,
            "hdf5",
            "",
            "",
            "",
            9_990_000,
            10_000,
            "large",
            hdf5="deep-image-96/deep-image-96-angular.hdf5",
            timed=False,
        ),
    )
}

# The two scoped searches use the same files but have their own cells and stores.
for _name in ("caselaw1536", "cohere1m", "cohere10m"):
    for _scope in ("tenant", "filtered"):
        _key = f"{_name}-{_scope}"
        SPECS[_key] = dataclasses.replace(SPECS[_name], id=_key, scope=_scope)
        if SPECS[_name].similarities:
            SPECS[_key] = dataclasses.replace(SPECS[_key], gt=f"own-answers/{_key}.npz")


class DataError(Exception):
    pass


def read_header(path):
    with open(path, "rb") as f:
        raw = f.read(HEADER_BYTES)
    if len(raw) != HEADER_BYTES:
        raise DataError(f"{path}: shorter than the 8-byte header")
    n, d = np.frombuffer(raw, dtype="<u4")
    return int(n), int(d)


def rows_in_file(path, dim, strict=True, dtype="<f4"):
    """Row count from the file size. `strict` demands a whole number of rows; a partial file (a downloaded part) may pass strict=False."""
    body = os.path.getsize(path) - HEADER_BYTES
    row = np.dtype(dtype).itemsize * dim
    if strict and body % row:
        raise DataError(f"{path}: {body} bytes after the header is not a whole number of {dim}-dimension rows")
    return body // row


def open_rows(path, dim, n_rows, strict=True, dtype="<f4"):
    """A read-only memory map of the first n_rows rows. The header count is ignored; the dimension must match the header."""
    _n_hdr, d_hdr = read_header(path)
    if d_hdr != dim:
        raise DataError(f"{path}: header dimension {d_hdr}, expected {dim}")
    have = rows_in_file(path, dim, strict=strict, dtype=dtype)
    if strict and have != n_rows:
        raise DataError(f"{path}: file holds {have} rows, the published prefix is {n_rows}")
    if have < n_rows:
        raise DataError(f"{path}: file holds {have} rows, {n_rows} requested")
    return np.memmap(path, dtype=dtype, mode="r", offset=HEADER_BYTES, shape=(n_rows, dim))


def read_gt(path, n_queries=None, k=None):
    """(ids uint32 [q, k], scores float32 [q, k]) of a published ground-truth file; the size must match its header exactly."""
    q, kk = read_header(path)
    if os.path.getsize(path) != HEADER_BYTES + q * kk * 8:
        raise DataError(f"{path}: size {os.path.getsize(path)} does not match {q} x {kk} ids and scores")
    ids = np.fromfile(path, dtype="<u4", count=q * kk, offset=HEADER_BYTES).reshape(q, kk)
    scores = np.fromfile(path, dtype="<f4", count=q * kk, offset=HEADER_BYTES + q * kk * 4).reshape(q, kk)
    if n_queries is not None:
        if n_queries > q:
            raise DataError(f"{path}: {q} queries, {n_queries} requested")
        ids, scores = ids[:n_queries], scores[:n_queries]
    if k is not None:
        ids, scores = ids[:, :k], scores[:, :k]
    if not np.all(np.isfinite(scores)):
        raise DataError(f"{path}: non-finite score")
    if not np.all(np.diff(scores, axis=1) >= 0):
        raise DataError(f"{path}: scores are not ascending in every row")
    return ids, scores


@dataclasses.dataclass
class Dataset:
    spec: Spec
    base: object
    queries: np.ndarray
    gt_ids: np.ndarray
    gt_scores: np.ndarray
    n_base: int
    gt_source: str  # published, exact-cosine, or bruteforce-smoke (smoke only, never a result)
    files: list  # [{"file", "bytes", "sha256"}] for the run manifest


def exact_gt(metric, base, queries, k=100, chunk=20000):
    """Brute-force ground truth for a smoke prefix (not a published file; labelled bruteforce-smoke). Ties break by lowest id."""
    from .scoring import exact_scores_matrix

    n = len(base)
    k = min(k, n)
    ids = np.zeros((len(queries), k), dtype=np.uint32)
    sc = np.zeros((len(queries), k), dtype=np.float32)
    for i in range(len(queries)):
        best = np.full(n, 0.0)
        for s in range(0, n, chunk):
            best[s : s + chunk] = exact_scores_matrix(metric, np.asarray(base[s : s + chunk]), queries[i])
        order = np.lexsort((np.arange(n), best))[:k]
        ids[i] = order
        sc[i] = best[order]
    return ids, sc


def _file_entry(root, rel, manifest):
    path = os.path.join(root, rel)
    ent = {"file": rel, "bytes": os.path.getsize(path), "sha256": None}
    for m in (manifest or {}).get("entries", []):
        if m["file"] == rel:
            if m["bytes"] != ent["bytes"]:
                raise DataError(f"{rel}: {ent['bytes']} bytes on disk, manifest says {m['bytes']}")
            ent["sha256"] = m["sha256"]
    return ent


def sha256_file(path, block=1 << 24):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(block)
            if not b:
                return h.hexdigest()
            h.update(b)


def load_manifest(root):
    p = os.path.join(root, "manifest.json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def load_dataset(
    spec_id, root, n_base=None, n_queries=None, smoke_base_file=None, smoke_query_file=None, verify_sha=False
):
    """Load one dataset. With no overrides it is the published small size and every size is checked against the manifest.

    `n_base` and `smoke_base_file` exist for the smoke only: a prefix of any size, with ground truth by brute force.
    """
    spec = SPECS[spec_id]
    manifest = load_manifest(root)
    smoke = n_base is not None or smoke_base_file is not None
    nq = n_queries or spec.n_queries
    if spec.fmt == "hdf5":
        import h5py

        path = os.path.join(root, spec.hdf5)
        files = [_file_entry(root, spec.hdf5, manifest)]
        with h5py.File(path, "r") as f:
            nb = n_base or spec.n_base
            if not smoke and f["train"].shape[0] != spec.n_base:
                raise DataError(f"{path}: {f['train'].shape[0]} train rows, the published size is {spec.n_base}")
            base = np.asarray(f["train"][:nb], dtype=np.float32)
            queries = np.asarray(f["test"][:nq], dtype=np.float32)
            gt_ids = np.asarray(f["neighbors"][:nq], dtype=np.uint32)
            gt_scores = np.asarray(f["distances"][:nq], dtype=np.float32)
        gt_source = "published"
        if smoke:  # a prefix of the base: the published answers name neighbours of the whole base, so the answers are recomputed on the prefix
            gt_ids, gt_scores = exact_gt(spec.score_metric, base, queries)
            gt_source = "bruteforce-smoke"
    else:
        nb = n_base or spec.n_base
        bpath = smoke_base_file or os.path.join(root, spec.base)
        base = open_rows(bpath, spec.dim, nb, strict=not smoke, dtype=spec.dtype)
        qpath = smoke_query_file or os.path.join(root, spec.queries)
        queries = np.array(open_rows(qpath, spec.dim, nq, strict=False, dtype=spec.dtype), dtype=np.float32)
        files = [] if smoke_base_file else [_file_entry(root, spec.base, manifest)]
        if not smoke_query_file:
            files.append(_file_entry(root, spec.queries, manifest))
        if smoke:
            gt_ids, gt_scores = exact_gt(spec.score_metric, base, queries)
            gt_source = "bruteforce-smoke"
        elif spec.similarities:
            from . import scoped, scoring

            gpath = os.path.join(root, spec.gt)
            with np.load(gpath, allow_pickle=False) as data:
                if (
                    data["spec"].item() != spec.id
                    or data["rows"].item() != nb
                    or not np.array_equal(data["queries"][:nq], queries)
                ):
                    raise DataError(f"{gpath}: wrong cosine reference")
                if spec.scope:
                    if data["k"].item() != scoring.K or data["seed"].item() != scoped.SEED:
                        raise DataError(f"{gpath}: wrong scoped reference")
                    gt_scores = data["answers"][:nq]
                    if (
                        gt_scores.shape != (nq, 2)
                        or not np.isfinite(gt_scores).all()
                        or np.any(gt_scores[:, 1] < 1)
                        or np.any(gt_scores[:, 1] > nb)
                    ):
                        raise DataError(f"{gpath}: invalid scoped answers")
                    gt_ids = np.empty((nq, 0), dtype=np.uint32)
                    gt_source = "precomputed-scope"
                else:
                    gt_ids, scores = data["ids"][:nq], data["scores"][:nq]
                    if (
                        gt_ids.shape != (nq, 100)
                        or gt_ids.dtype != np.dtype("<u4")
                        or int(gt_ids.max()) >= nb
                        or scores.shape != gt_ids.shape
                        or scores.dtype != np.dtype("<f4")
                        or not np.isfinite(scores).all()
                        or np.any(np.abs(scores) > 1)
                        or np.any(np.diff(scores, axis=1) > 0)
                    ):
                        raise DataError(f"{gpath}: invalid cosine answers")
                    gt_scores = 1.0 - scores
                    gt_source = "exact-cosine"
            files.append(_file_entry(root, spec.gt, manifest))
        else:
            gpath = os.path.join(root, spec.gt)
            gt_ids, gt_scores = read_gt(gpath, nq)
            if spec.dtype == "u1" and gt_ids.shape[1] != 100:
                raise DataError(f"{gpath}: expected top 100 answers")
            files.append(_file_entry(root, spec.gt, manifest))
            if int(gt_ids.max()) >= nb:
                raise DataError(f"{gpath}: an answer id is outside the {nb}-row base")
            gt_source = "published"
    for e in files:
        if verify_sha or (spec.similarities and e["file"] == spec.gt):
            have = sha256_file(os.path.join(root, e["file"]))
            if e["sha256"] and e["sha256"] != have:
                raise DataError(f"{e['file']}: sha256 {have} differs from the manifest {e['sha256']}")
            e["sha256"] = have
    return Dataset(spec, base, queries, gt_ids, gt_scores, nb, gt_source, files)
