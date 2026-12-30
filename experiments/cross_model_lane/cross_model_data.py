"""The data and the oracle of the cross-model lane (design 3.10): records, citation edges and vectors of one corpus, the seeded bindings of the operations, and the
expected answers computed in Python.

Two sources, one layout. The registered source is the Caselaw cases (the vector lane's order) joined to the CourtListener citation map (datasets/manifest.json,
`caselaw-courtlistener-join`, open point 18 of docs/next-design.md: the lane keeps this join and drops Semantic Scholar). `generate --profile small --sources DIR` builds it
from the public files of the manifest (cross_model_real.py: the vectors stay in the binary file of the vector lane, `load/vectors.bin`). `generate` without sources writes the
labelled STAND-IN: a seeded corpus of the same shape (clustered unit vectors, a citation graph that points to older records, the attributes year, court, citation count, views
and validity). The data root says `standin` and no row of a figure comes from it.

Layout of a data root:
  inputs.json                    the SHA-256 manifest: files, generator, profile, tables {rows, row_hash}
  load/records.jsonl.gz          one JSON array per record: [id, title, year, court, cites, views, valid]
  load/edges.jsonl.gz            [src, dst]: record `src` cites record `dst`
  load/vectors.jsonl.gz          [id, [x1 .. xd]]   (the real set: load/vectors.bin, fp32 with the 8-byte header of the vector lane, rows in id order; see cross_model_real.py)

The logical operations and what is checked are in cross_model_cells.py. Everything here is pure Python (no numpy) so that the adapter smoke needs no package.
"""

import collections
import gzip
import hashlib
import json
import math
import os
import random

SEED = 20261207  # the lane's seed: bindings and the order of runs
GEN_SEED = 123
STANDIN_VERSION = "cross_model_lane-standin/1"
K = 10  # the vector top-k of every operation (design 3.10)
CM12_K = 100  # CM12 takes the 100 nearest before its hop (mmdbbench#993)
RECALL_FLOOR = 0.95  # recall@10 against the exact top-10, recall@100 against the exact top-100 for CM12 (design 3.10, answers table)
COURTS = ["scotus", "ca1", "ca2", "ca3", "ca4", "ca5", "ca6", "ca7", "ca8", "ca9", "ca10", "cadc"]
YEAR0, YEARS = 1950, 75
PROFILES = {
    # `small` is the registered size (the first 1,000,000 Caselaw cases): it needs the real sources (`generate --sources`), never the stand-in
    "small": {"n": 1_000_000, "dim": 1536, "ops": 20, "real_only": True},
    "smoke": {"n": 240, "dim": 16, "ops": 3, "real_only": False},
    "micro": {"n": 60, "dim": 8, "ops": 3, "real_only": False},
}
READ_OPS = ["CM01", "CM02", "CM03", "CM04", "CM11", "CM12"]
WRITE_OPS = ["CM06", "CM07", "CM08", "CM09"]
CM11_EPS = 1e-5  # CM11: two cases this close in inner product to the query may swap or replace each other
RECORD_FIELDS = ["id", "title", "year", "court", "cites", "views", "valid"]


# ---------------------------------------------------------------- generation


def _unit(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [round(x / n, 6) for x in v]


def standin(n, dim, seed=GEN_SEED):
    """(records, edges, vectors) of the stand-in corpus. Vectors are clustered unit vectors (a case is near the cases of its court and period); an edge points from a case to
    an older one (`dst` < `src`), the out-degree is 0 to 7 and the target is drawn near the case in id and in cluster, so the graph is not uniform. `cites` is the in-degree
    (a stored attribute, as the real citation count is: it is not maintained by the write operations)."""
    rng = random.Random(seed)
    nclu = 6
    centers = [_unit([rng.gauss(0, 1) for _ in range(dim)]) for _ in range(nclu)]
    cluster = [rng.randrange(nclu) for _ in range(n)]
    vectors = [_unit([c + 0.8 * rng.gauss(0, 1) / math.sqrt(dim) for c in centers[cluster[i]]]) for i in range(n)]
    edges = set()
    for i in range(1, n):
        for _ in range(rng.choice([0, 0, 1, 2, 2, 3, 4, 7])):
            lo = max(0, i - 80)
            j = rng.randrange(lo, i) if rng.random() < 0.7 else rng.randrange(0, i)
            if cluster[j] != cluster[i] and rng.random() < 0.5:
                continue
            edges.add((i, j))
    indeg = [0] * n
    for _, d in edges:
        indeg[d] += 1
    records = [
        [
            i,
            f"case {i}",
            YEAR0 + (i * YEARS) // n + rng.randrange(0, 3),
            COURTS[cluster[i] * 2 + rng.randrange(2)],
            indeg[i],
            rng.randrange(0, 50),
            1 if rng.random() < 0.9 else 0,
        ]
        for i in range(n)
    ]
    return records, sorted(edges), [[i, vectors[i]] for i in range(n)]


def write_gz(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with gzip.GzipFile(path, "wb", mtime=0) as fh:  # no time in the header: the same data is the same bytes
        for r in rows:
            fh.write((json.dumps(r, separators=(",", ":")) + "\n").encode())


def read_gz(path):
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                yield json.loads(line)


def files_of(root):
    out = {m: os.path.join(root, "load", f"{m}.jsonl.gz") for m in ("records", "edges", "vectors")}
    binary = os.path.join(root, "load", "vectors.bin")
    if os.path.exists(binary):  # the real set keeps the vectors in the binary file of the vector lane
        out["vectors"] = binary
    return out


def sha256_file(path, chunk=1 << 22):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                return h.hexdigest()
            h.update(b)


class Digest:
    """Row count and an order-independent hash of canonical rows (the sum of the first 8 bytes of each row's SHA-256, modulo 2^64)."""

    def __init__(self):
        self.rows, self.acc = 0, 0

    def add(self, row):
        self.rows += 1
        self.acc = (
            self.acc
            + int.from_bytes(hashlib.sha256(json.dumps(row, separators=(",", ":")).encode()).digest()[:8], "big")
        ) % (1 << 64)

    def to_json(self):
        return {"rows": self.rows, "row_hash": f"{self.acc:016x}"}


def table_digests(paths):
    """records and edges by full row; vectors by id (the values are floats that an engine stores as float32: the state check of a vector is its presence)."""
    out = {}
    for m, p in paths.items():
        d = Digest()
        if m == "vectors" and p.endswith(".bin"):
            for i in range(real_rows(p)):
                d.add(i)
        else:
            for r in read_gz(p):
                d.add(r[0] if m == "vectors" else r)
        out[m] = d.to_json()
    return out


def real_rows(path):
    """Rows of the binary vector file of the real set: the manifest says how many are the set (the file may hold more); a root's `inputs.json` is next to `load/`."""
    root = os.path.dirname(os.path.dirname(path))
    man = os.path.join(root, "inputs.json")
    if os.path.exists(man):
        return json.load(open(man))["generator"]["n"]
    raise SystemExit(f"{path}: no inputs.json beside it, so the number of rows is unknown")


def generate(root, profile="smoke", seed=GEN_SEED, standin_flag=True, sources=None):
    """Write the data root of a profile. `small` is the real join and needs `sources` (a folder with the public files, see cross_model_real.py); the stand-in profiles smoke and
    micro never read a source."""
    pr = PROFILES[profile]
    if pr["real_only"]:
        if not sources:
            raise SystemExit(
                f"profile {profile!r} is the Caselaw and CourtListener join: give --sources DIR with the public files it is built from "
                "(cross_model_real.py lists them; datasets/manifest.json pins them); the stand-in profiles smoke and micro need none (PREREG-cross-model-lane.md, section 2)"
            )
        import cross_model_real as real

        return real.build(root, sources, pr["n"], pr["dim"], pinned=True)
    if os.path.exists(os.path.join(root, "load", "vectors.bin")) or os.path.exists(
        os.path.join(root, "load", "build.json")
    ):
        raise SystemExit(
            f"{root} holds the real set or an unfinished build of it (load/vectors.bin links a public source file, load/build.json records its stages): a stand-in is never written into it"
        )
    if not standin_flag:
        raise SystemExit(
            f"profile {profile!r} is a stand-in: say so with --standin (the registered profile is `small`, built with --sources)"
        )
    rec, edges, vec = standin(pr["n"], pr["dim"], seed)
    paths = files_of(root)
    write_gz(paths["records"], rec)
    write_gz(paths["edges"], edges)
    write_gz(paths["vectors"], vec)
    rels = [os.path.relpath(p, root) for p in paths.values()]
    man = {
        "files": {
            r: {"bytes": os.path.getsize(os.path.join(root, r)), "sha256": sha256_file(os.path.join(root, r))}
            for r in sorted(rels)
        },
        "generator": {"kind": "standin", "name": STANDIN_VERSION, "seed": seed, "n": pr["n"], "dim": pr["dim"]},
        "profile": profile,
        "tables": table_digests(paths),
    }
    json.dump(man, open(os.path.join(root, "inputs.json"), "w"), indent=1, sort_keys=True)
    return man


# ---------------------------------------------------------------- the oracle


def ip(a, b):
    return sum(x * y for x, y in zip(a, b))


class Corpus:
    """The corpus in memory, with the exact operations of the lane. Fine for the stand-in; the real 1M x 1536 corpus needs the numpy path of the vector lane (PREREG, left)."""

    def __init__(self, root):
        p = files_of(root)
        self.rec = {
            r[0]: tuple(r[1:]) for r in read_gz(p["records"])
        }  # id -> (title, year, court, cites, views, valid)
        self.out, self.inn = {}, {}
        for s, d in read_gz(p["edges"]):
            self.out.setdefault(s, []).append(d)
            self.inn.setdefault(d, []).append(s)
        self.vec = {r[0]: r[1] for r in read_gz(p["vectors"])}
        self.dim = len(next(iter(self.vec.values())))

    def copy(self):
        c = object.__new__(Corpus)
        c.rec, c.out, c.inn, c.vec, c.dim = (
            dict(self.rec),
            {k: list(v) for k, v in self.out.items()},
            {k: list(v) for k, v in self.inn.items()},
            dict(self.vec),
            self.dim,
        )
        return c

    def topk(self, q, k=K, year=None, court=None):
        """Exact top-k by inner product, ties by id; `year` is an inclusive pair, `court` an equality."""
        sc = []
        for i, v in self.vec.items():
            r = self.rec.get(i)
            if r is None or (year and not year[0] <= r[1] <= year[1]) or (court and r[2] != court):
                continue
            sc.append((-ip(q, v), i))
        sc.sort()
        return [i for _, i in sc[:k]]

    def attrs(self, i):
        t, y, c, ci, _, _ = self.rec[i]
        return [i, t, y, c, ci]

    def cm01(self, seeds):
        return [self.attrs(i) for i in seeds]

    def cm03(self, seeds):
        return sorted([s, *self.attrs(d)] for s in seeds for d in set(self.out.get(s, [])))

    def cm04(self, seeds, year_min):
        h1 = {d for s in seeds for d in self.out.get(s, [])}
        h2 = {d for h in h1 for d in self.out.get(h, [])}
        reach = [i for i in (h1 | h2) if i not in set(seeds) and self.rec[i][1] >= year_min]
        reach.sort(key=lambda i: (-self.rec[i][3], i))
        return [self.attrs(i) for i in reach[:K]]

    def reach(self, start):
        """The cases within 2 citation hops of `start` (the cases it cites, and the cases those cite), without `start`."""
        h1 = set(self.out.get(start, []))
        return (h1 | {d for h in h1 for d in self.out.get(h, [])}) - {start}

    def cm11(self, start, q, k=K):
        """The cases within 2 citation hops of `start` (the cases it cites, and the cases those cite), without `start`, ranked by the exact inner product with `q`, ties by id."""
        return sorted(self.reach(start), key=lambda i: (-ip(q, self.vec[i]), i))[:k]

    def cm12(self, seeds):
        """(court, number of distinct cases of that court that the seeds cite), by the number descending, then the court."""
        cited = {d for s in seeds for d in self.out.get(s, [])}
        counts = collections.Counter(self.rec[d][2] for d in cited)
        return sorted(([c, n] for c, n in counts.items()), key=lambda r: (-r[1], r[0]))

    def touched_cm07(self, seeds):
        return sorted(set(seeds) | {d for s in seeds for d in self.out.get(s, [])})

    # -- the write operations, applied to the oracle's own copy (the expected post-state)
    def apply_cm06(self, b):
        t, y, c, ci, v, _ = self.rec[b["id"]]
        self.rec[b["id"]] = (t, y, c, ci, v + 1, 1)

    def apply_cm07(self, seeds):
        for i in self.touched_cm07(seeds):
            t, y, c, ci, v, va = self.rec[i]
            self.rec[i] = (t, y, c, ci, v + 1, va)

    def apply_cm08(self, b):
        self.rec[b["id"]] = tuple(b["record"])
        self.vec[b["id"]] = b["vector"]
        self.out[b["id"]] = list(b["refs"])
        for d in b["refs"]:
            self.inn.setdefault(d, []).append(b["id"])

    def apply_cm09(self, b):
        i = b["id"]
        for d in self.out.pop(i, []):
            self.inn[d].remove(i)
        for s in self.inn.pop(i, []):
            self.out[s].remove(i)
        self.rec.pop(i, None)
        self.vec.pop(i, None)

    def state_of(self, ids):
        return {
            str(i): {
                "rec": list(self.rec[i]) if i in self.rec else None,
                "out": sorted(self.out.get(i, [])),
                "in": sorted(self.inn.get(i, [])),
                "vec": i in self.vec,
            }
            for i in sorted(ids)
        }

    def totals(self):
        return {
            "records": len(self.rec),
            "edges": sum(len(v) for v in self.out.values()),
            "vectors": len(self.vec),
            "views_sum": sum(r[4] for r in self.rec.values()),
            "valid_sum": sum(r[5] for r in self.rec.values()),
        }


# ---------------------------------------------------------------- bindings


def _query(rng, corpus, noise=0.3):
    base = corpus.vec[rng.choice(sorted(corpus.vec))]
    return _unit([x + noise * rng.gauss(0, 1) / math.sqrt(len(base)) for x in base])


def iter_vector_chunks(root, size=None):
    """(first id, float32 array of rows) of the vectors of a data root in id order, in bounded memory: the loaders of an engine read the real set through this, never `list(read_gz)`."""
    import cross_model_real as real

    size = size or LOAD_CHUNK
    if real.is_real(root):
        yield from real.iter_vector_chunks(root, size)
        return
    import numpy as np

    batch = []
    for i, v in read_gz(files_of(root)["vectors"]):
        batch.append(v)
        if len(batch) == size:
            yield i - size + 1, np.asarray(batch, dtype=np.float32)
            batch = []
    if batch:
        yield i - len(batch) + 1, np.asarray(batch, dtype=np.float32)


LOAD_CHUNK = 4096  # rows per batch of a loader: 4,096 x 1,536 x 4 bytes = 24 MiB of vectors at a time


def iter_batches(path, size=None):
    """Lists of up to `size` rows of a gzip JSON-lines file, read as a stream: the loaders read records and edges through this, never `list(read_gz(...))`."""
    size = size or LOAD_CHUNK  # read at the call, so a test can set a size that does not divide the row count
    batch = []
    for row in read_gz(path):
        batch.append(row)
        if len(batch) == size:
            yield batch
            batch = []
    if batch:
        yield batch


def iter_record_batches(root, size=None):
    return iter_batches(files_of(root)["records"], size)


def iter_edge_batches(root, size=None):
    return iter_batches(files_of(root)["edges"], size)


def iter_joined(root, size=None):
    """(record rows, float32 array of their vectors) in batches of `size`, in id order. The vector of a record is the row of the same id: the pairing is checked, so a
    loader that writes the record and its vector in one write never meets a vector of another record."""
    chunks = iter_vector_chunks(root, size)
    for recs in iter_record_batches(root, size):
        first, arr = next(chunks)
        ids = [r[0] for r in recs]
        if len(ids) != len(arr) or ids != list(range(first, first + len(arr))):
            raise SystemExit(
                f"the records and the vectors of {root} are not row for row in id order (batch at id {first}: {len(ids)} records, {len(arr)} vectors)"
            )
        yield recs, arr
    if next(chunks, None) is not None:
        raise SystemExit(f"{root}: more vectors than records")


def source_counts(root):
    """Rows of the three tables and the vector dimension, counted from the files as a stream (the loaded state is checked against these)."""
    p = files_of(root)

    def lines(path):
        with gzip.open(path, "rb") as fh:
            return sum(1 for ln in fh if ln.strip())

    man = (
        json.load(open(os.path.join(root, "inputs.json"))) if os.path.exists(os.path.join(root, "inputs.json")) else {}
    )
    gen = man.get("generator", {})
    first = next(iter_vector_chunks(root, 1))[1]
    n_vec = gen["n"] if p["vectors"].endswith(".bin") else lines(p["vectors"])
    return {"records": lines(p["records"]), "edges": lines(p["edges"]), "vectors": n_vec, "dim": int(first.shape[1])}


def open_corpus(root):
    """The oracle's corpus of a data root: in memory for the stand-in, over a memory map for the real set."""
    import cross_model_real as real

    return real.RealCorpus(root) if real.is_real(root) else Corpus(root)


def op_k(op):
    """The number of neighbours the vector step of `op` asks for: the recall of the operation is at this k."""
    return CM12_K if op == "CM12" else K


def draw_cm11(corpus, ops, seed):
    """The bindings of CM11 and their exact answers: a start case with at least `K` cases within 2 hops (drawn with a generator of their own, so the other operations draw what
    they drew before; the cases with the most come next when a small corpus has too few), and the start case's own vector as the query vector."""
    rng = random.Random(f"{seed}/CM11")
    starts = sorted(i for i in corpus.out if i in corpus.rec)
    rng.shuffle(starts)

    def size(i):
        return len(corpus.reach(i))

    picked = []
    for i in starts:
        if size(i) >= K:
            picked.append(i)
            if len(picked) == ops:
                break
    if len(picked) < ops:
        picked += sorted((i for i in starts if i not in picked), key=lambda i: (-size(i), i))[: ops - len(picked)]
    binds = [{"id": i, "q": [float(x) for x in corpus.vec[i]]} for i in picked]
    return binds, [{"exact": corpus.cm11(b["id"], b["q"])} for b in binds]


VECTOR_OPS = ("CM01", "CM02", "CM03", "CM04", "CM07", "CM12")


def used_vectors(params):
    for op in (*VECTOR_OPS, "CM11"):
        for b in params[op]:
            yield b["q"]
    for b in params["CM08"]:
        yield b["vector"]


def add_tuning(params, golden, queries, exact):
    """Match the scoring predicates and depth, changing only the query."""
    tuning = {}
    seen = {tuple(q) for q in used_vectors(params)}
    for op in VECTOR_OPS:
        tuning[op] = []
        for b in params[op]:
            for query in queries:
                vector = tuple(query["q"])
                if vector not in seen:
                    break
            else:
                raise SystemExit("not enough distinct tuning vectors")
            seen.add(vector)
            tuning[op].append({**b, **query})
    params["tuning"] = tuning
    golden["tuning"] = {op: [{"exact": r} for r in exact(op, bs)] for op, bs in tuning.items()}


def draw_params(root, profile, seed=SEED, *, disjoint_tuning=False):
    """The seeded bindings of every operation and the exact answers of the vector steps (the golden file). Write operations take distinct records."""
    import cross_model_real as real

    if real.is_real(root):
        return real.draw_params_real(root, profile, seed, disjoint_tuning=disjoint_tuning)
    pr = PROFILES[profile]
    corpus = Corpus(root)
    rng = random.Random(seed)
    ids = sorted(corpus.rec)
    k = pr["ops"]
    params = {"profile": profile, "seed": seed, "dim": corpus.dim, "n": len(ids), "k": K}
    golden = {}
    for op in ("CM01", "CM03", "CM04", "CM07"):
        params[op] = [{"q": _query(rng, corpus)} for _ in range(k)]
    params["CM02"] = []
    for _ in range(k):
        y0 = YEAR0 + rng.randrange(0, YEARS // 2)
        params["CM02"].append({"q": _query(rng, corpus), "year": [y0, y0 + YEARS // 2], "court": None})
    for b in params["CM04"]:
        b["year_min"] = YEAR0 + rng.randrange(0, YEARS // 2)
    pool = list(ids)
    rng.shuffle(pool)
    params["CM06"] = [{"id": pool.pop()} for _ in range(k)]
    params["CM09"] = [{"id": pool.pop()} for _ in range(k)]
    new0 = max(ids) + 1
    params["CM08"] = []
    rng08 = random.Random(f"{seed}/CM08")
    for j in range(k):
        refs = sorted(rng.sample(ids, min(5, len(ids))))
        params["CM08"].append(
            {
                "id": new0 + j,
                "record": [f"case {new0 + j}", YEAR0 + YEARS, COURTS[rng.randrange(len(COURTS))], 0, 0, 1],
                "vector": _query(rng08, corpus),  # new, not a copy of a loaded one (PREREG, amendment of 2026-12-26)
                "refs": refs,
            }
        )
    params["CM10"] = {"trials": 40, "id0": new0 + k + 1000}
    for op in ("CM01", "CM02", "CM03", "CM04", "CM07"):
        golden[op] = [{"exact": corpus.topk(b["q"], K, b.get("year"), b.get("court"))} for b in params[op]]
    params["CM11"], golden["CM11"] = draw_cm11(corpus, k, seed)
    rng12 = random.Random(f"{seed}/CM12")  # a generator of its own, so the other operations draw what they drew before
    params["CM12"] = [{"q": _query(rng12, corpus)} for _ in range(k)]
    golden["CM12"] = [{"exact": corpus.topk(b["q"], CM12_K)} for b in params["CM12"]]
    params["answers_sha256"] = hashlib.sha256(json.dumps(golden, sort_keys=True).encode()).hexdigest()
    if disjoint_tuning:
        rng = random.Random(f"{seed}/calibration")
        # Bound retries for a degenerate stand-in without changing the first draw.
        queries = ({"q": _query(rng, corpus)} for _ in range(2 * k * len(VECTOR_OPS)))

        def exact(op, bs):
            return [corpus.topk(b["q"], op_k(op), b.get("year"), b.get("court")) for b in bs]

        add_tuning(params, golden, queries, exact)
    return params, golden
