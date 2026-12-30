"""The registered data of the cross-model lane: the first 1,000,000 Caselaw cases joined to the CourtListener citation map (humemai/mmdbbench#335).

What it reads (all of it is a public file named in `datasets/manifest.json`; nothing is downloaded here, a missing file is an error that names it):
  caselaw_base_metadata.jsonl   entry `caselaw-aux`: row i is vector i of the vector lane (case id, `date_filed` as a Python proleptic ordinal, the court fields)
  caselaw_base_prefix1M.bin     entry `caselaw-1536`: the first 1,000,000 base vectors, fp32, 8-byte header, bytes as served
  caselaw_query_embeddings.bin  entry `caselaw-1536`: the 89,812 published queries (the bindings of the vector steps are drawn from them)
  caselaw_gt_1M.bin             entry `caselaw-1536`: the published top-100 of those queries over the first 1,000,000 rows (cross-check of our exact answers, never the oracle)
  edges_1000000.u32             entry `caselaw-courtlistener-join`: little-endian uint32 pairs (citing row, cited row), built by experiments/tools/build_caselaw_join.py from
                                COLD Cases (case id to opinion ids) and the CourtListener citation map of 2026-09-30

What it writes is the layout of cross_model_data.py (inputs.json, load/records.jsonl.gz, load/edges.jsonl.gz) with one difference: the vectors stay in the binary file of the
vector lane (`load/vectors.bin`, a hard link or a copy of the prefix file) because 1,000,000 x 1,536 values do not fit a list of Python floats (about 50 GB) or a sensible JSON
file. `cross_model_data.iter_vector_chunks` reads either layout in bounded memory.

Rows. id is the row of the vector lane (0 to 999,999). title is `case <Caselaw case id>` (the set has no title). year is the year of `date_filed`, court the full court name, cites the
in-degree in the edge file (a stored attribute, as the real citation count is). views and valid start at 0: the source has neither, and CM06 to CM08 set them, so a write that is
forgotten changes the post-state. Memory: the builder streams the metadata and the vectors; the oracle (`RealCorpus`) holds the records and the edges (about 0.5 GB) and reads the
vectors through a memory map, in chunks.

Resume: every output is written next to its name as `.part`, renamed when complete, and recorded in `load/build.json` with a fingerprint of its inputs; a second call skips what is
recorded. The result is deterministic: no time in any file, sorted keys, fixed gzip header.
"""

import datetime
import gzip
import hashlib
import json
import os
import random
import struct
from collections.abc import MutableMapping

import numpy as np

import cross_model_data as data

KIND = "caselaw-courtlistener-join"
SLICE_KIND = "caselaw-slice"  # the first rows of the same files, for tests: no pin applies, no result comes from it
NAME = "cross_model_lane-caselaw/1"
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MANIFEST = os.path.join(REPO, "datasets", "manifest.json")
HEADER = 8
SMALL_N = 1_000_000
DIM = 1536
CHUNK_ROWS = 32768  # 32768 x 1536 x 4 = 192 MB of the memory map per step
TOPK_KEEP = 24  # candidates the float32 scan keeps for a top 10 before the float64 re-score; a larger k keeps the same number above k

# the file name of each source in a sources folder, and where the manifest pins it: (manifest entry id, path in the entry)
SOURCES = {
    "metadata": ("caselaw_base_metadata.jsonl", "caselaw-aux", "caselaw-aux/caselaw_base_metadata.jsonl"),
    "vectors": ("caselaw_base_prefix1M.bin", "caselaw-1536", "caselaw-1536/caselaw_base_prefix1M.bin"),
    "queries": ("caselaw_query_embeddings.bin", "caselaw-1536", "caselaw-1536/caselaw_query_embeddings.bin"),
    "gt": ("caselaw_gt_1M.bin", "caselaw-1536", "caselaw-1536/caselaw_gt_1M.bin"),
    "edges": ("edges_1000000.u32", "caselaw-courtlistener-join", "caselaw-courtlistener-join/edges_1000000.u32"),
}
# the upstream inputs of the edge file, named in the data root so a reader sees where each edge comes from
UPSTREAM = ["courtlistener", "cold-cases", "caselaw-courtlistener-join"]


def pins():
    """{source name: manifest file entry} and {entry id: entry}, read from datasets/manifest.json."""
    with open(MANIFEST, encoding="utf-8") as fh:
        entries = {d["id"]: d for d in json.load(fh)["datasets"]}
    out = {}
    for k, (_, eid, path) in SOURCES.items():
        out[k] = [f for f in entries[eid]["files"] if f["path"] == path][0]
    return out, entries


def missing_sources(folder):
    """(source name, path) of every source file that is not in `folder`."""
    return [
        (k, os.path.join(folder, v[0])) for k, v in SOURCES.items() if not os.path.isfile(os.path.join(folder, v[0]))
    ]


def refuse_missing(folder):
    miss = missing_sources(folder)
    if not miss:
        return
    pin, entries = pins()
    lines = []
    for k, path in miss:
        f = pin[k]
        lines.append(f"  {k}: {path} ({f['bytes']:,} bytes; {f.get('url') or 'generated: ' + f.get('command', '')})")
    raise SystemExit(
        f"the Caselaw and CourtListener join needs {len(miss)} source file(s) that are not in {folder}:\n"
        + "\n".join(lines)
        + "\nfetch them as the manifest says (datasets/manifest.json, entries caselaw-aux, caselaw-1536 and caselaw-courtlistener-join; the edge file is built by "
        "experiments/tools/build_caselaw_join.py) and call again; nothing was written"
    )


# ---------------------------------------------------------------- files


def read_header(path):
    with open(path, "rb") as fh:
        return struct.unpack("<II", fh.read(HEADER))


def n_rows(path, dim):
    """Rows of a vector file by its size (the header of the published prefix file still says 7,414,023)."""
    return (os.path.getsize(path) - HEADER) // (dim * 4)


def open_vectors(path, n=None, dim=DIM):
    """The memory map of a vector file: (n, dim) float32, read-only."""
    n = n_rows(path, dim) if n is None else n
    return np.memmap(path, dtype="<f4", mode="r", offset=HEADER, shape=(n, dim))


def read_edges(path, n):
    """(src, dst) int64 arrays of an edge file; checks: pairs, every id below n, strictly ascending by (src, dst), no self loop."""
    size = os.path.getsize(path)
    if size % 8:
        raise ValueError(f"{path}: {size} bytes is not a whole number of uint32 pairs")
    arr = np.fromfile(path, dtype="<u4").reshape(-1, 2).astype(np.int64)
    a, b = arr[:, 0], arr[:, 1]
    if len(a) and (a.max() >= n or b.max() >= n):
        raise ValueError(f"{path}: an id is not below {n}")
    if len(a) and (a == b).any():
        raise ValueError(f"{path}: a self loop")
    key = a * np.int64(n) + b
    if len(key) > 1 and not (key[1:] > key[:-1]).all():
        raise ValueError(f"{path}: pairs are not strictly ascending (sorted by citing row, then cited row, no repeat)")
    return a, b


def metadata_rows(path, n):
    """Yield (row, case id, year, court) of the first n rows of the metadata; checks doc_id equals the row and that `date_filed` is a date."""
    with open(path, "rb") as fh:
        for i in range(n):
            line = fh.readline()
            if not line:
                raise ValueError(f"{path}: {i} rows, {n} wanted")
            d = json.loads(line)
            if d["doc_id"] != i:
                raise ValueError(f"{path}: line {i} has doc_id {d['doc_id']}")
            try:
                year = datetime.date.fromordinal(int(d["date_filed"])).year
            except ValueError as e:
                raise ValueError(f"{path}: row {i} has date_filed {d['date_filed']}: {e}") from None
            yield i, int(d["case_id"]), year, d["court_full_name"]


# ---------------------------------------------------------------- the join, measured


def _hist(deg):
    edges = [0, 1, 2, 3, 5, 9, 17, 33]
    labels = ["0", "1", "2", "3-4", "5-8", "9-16", "17-32", "33+"]
    idx = np.searchsorted(edges, deg, side="right") - 1
    c = np.bincount(idx, minlength=len(edges))
    return {lab: int(x) for lab, x in zip(labels, c)}


def _dist(deg):
    pos = deg[deg > 0]
    pct = {f"p{q}": float(np.percentile(pos, q)) for q in (50, 90, 99, 99.9)} if len(pos) else {}
    return {
        "nodes_with_degree": int(len(pos)),
        "mean_of_nodes_with_degree": round(float(pos.mean()), 4) if len(pos) else 0.0,
        "max": int(deg.max()) if len(deg) else 0,
        "percentiles_of_nodes_with_degree": pct,
        "histogram": _hist(deg),
    }


def join_report(a, b, n):
    """The join measured on an edge list: shares of nodes with an edge, and the degree distribution out and in. Pure numpy over arrays; the result is a JSON-able dict."""
    out_d, in_d = np.bincount(a, minlength=n)[:n], np.bincount(b, minlength=n)[:n]
    both = (out_d > 0) | (in_d > 0)
    # the two-hop reach of a node with an outgoing edge: how many distinct cases a CM04 from one seed can see
    return {
        "nodes": int(n),
        "edges": int(len(a)),
        "share_nodes_with_an_edge": round(float(both.mean()), 6),
        "share_nodes_with_out_edge": round(float((out_d > 0).mean()), 6),
        "share_nodes_with_in_edge": round(float((in_d > 0).mean()), 6),
        "share_nodes_with_neither": round(float((~both).mean()), 6),
        "out_degree": _dist(out_d),
        "in_degree": _dist(in_d),
    }


def check_report(rep, pin_rows=None):
    """Problems of a report against the pinned row count (the edge file's `rows` in the manifest)."""
    if pin_rows is not None and rep["edges"] != pin_rows:
        return [f"{rep['edges']} edges, the manifest pins {pin_rows}"]
    return []


# ---------------------------------------------------------------- build


def _sha_file(path):
    return data.sha256_file(path)


def _fingerprint(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


class Stages:
    """Resume: `run(name, fingerprint, outfile, writer)` skips a stage whose output exists and whose recorded fingerprint is the same."""

    def __init__(self, root):
        self.path = os.path.join(root, "load", "build.json")
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.state = json.load(open(self.path)) if os.path.exists(self.path) else {}
        self.log = []

    def run(self, name, fp, outfile, writer):
        part = outfile + ".part"
        if os.path.exists(part):  # a call that stopped half way: never taken for a finished output
            os.remove(part)
        if self.state.get(name) == fp and os.path.exists(outfile):
            self.log.append(f"{name}: resumed (kept)")
            return
        if os.path.exists(outfile):
            os.remove(outfile)
        writer(part)
        os.replace(part, outfile)
        self.state[name] = fp
        tmp = self.path + ".part"
        json.dump(self.state, open(tmp, "w"), sort_keys=True)
        os.replace(tmp, self.path)
        self.log.append(f"{name}: written")


def _gz_writer(rows):
    def w(path):
        with gzip.GzipFile(path, "wb", mtime=0) as fh:
            for r in rows():
                fh.write((json.dumps(r, separators=(",", ":")) + "\n").encode())

    return w


def _link_or_copy(src, dst):
    def w(path):
        try:
            os.link(src, path)
        except OSError:
            import shutil

            shutil.copyfile(src, path)

    return w


def build(root, sources, n=SMALL_N, dim=DIM, pinned=True):
    """Build the data root `root` from the folder `sources`. `pinned` (the registered set) checks every source's size and SHA-256 against datasets/manifest.json and the edge count;
    `pinned=False` is the slice of the tests (kind `caselaw-slice`). Returns the manifest."""
    refuse_missing(sources)
    pin, entries = pins()
    src = {k: os.path.join(sources, v[0]) for k, v in SOURCES.items()}
    probs = []
    shas = {}
    for k, path in src.items():
        if pinned:
            if os.path.getsize(path) != pin[k]["bytes"]:
                probs.append(f"{k}: {os.path.getsize(path)} bytes, the manifest pins {pin[k]['bytes']}")
                continue
            shas[k] = _sha_file(path)
            if shas[k] != pin[k]["sha256"]:
                probs.append(f"{k}: sha256 {shas[k]}, the manifest pins {pin[k]['sha256']}")
        else:
            shas[k] = _sha_file(path)
    if probs:
        raise SystemExit("a source differs from its pin, nothing was written:\n  " + "\n  ".join(probs))
    if n_rows(src["vectors"], dim) < n:
        raise SystemExit(f"{src['vectors']}: {n_rows(src['vectors'], dim)} rows, {n} needed")
    a, b = read_edges(src["edges"], n)
    if pinned and len(a) != pin["edges"]["rows"]:
        raise SystemExit(f"{src['edges']}: {len(a)} edges, the manifest pins {pin['edges']['rows']}")
    indeg = np.bincount(b, minlength=n)[:n]
    rep = join_report(a, b, n)
    os.makedirs(os.path.join(root, "load"), exist_ok=True)
    st = Stages(root)
    L = lambda f: os.path.join(root, "load", f)  # noqa: E731
    fp_meta = _fingerprint("records", shas["metadata"], shas["edges"], n)

    def records():
        for i, case_id, year, court in metadata_rows(src["metadata"], n):
            yield [i, f"case {case_id}", year, court, int(indeg[i]), 0, 0]

    st.run("records", fp_meta, L("records.jsonl.gz"), _gz_writer(records))

    def edge_rows():
        for s, d in zip(a.tolist(), b.tolist()):
            yield [s, d]

    st.run("edges", _fingerprint("edges", shas["edges"], n), L("edges.jsonl.gz"), _gz_writer(edge_rows))
    st.run(
        "vectors",
        _fingerprint("vectors", shas["vectors"]),
        L("vectors.bin"),
        _link_or_copy(src["vectors"], L("vectors.bin")),
    )
    st.run(
        "queries",
        _fingerprint("queries", shas["queries"]),
        L("queries.bin"),
        _link_or_copy(src["queries"], L("queries.bin")),
    )
    st.run("gt", _fingerprint("gt", shas["gt"]), L("gt_1M.bin"), _link_or_copy(src["gt"], L("gt_1M.bin")))
    with open(L("join_report.json"), "w") as fh:
        json.dump(rep, fh, indent=1, sort_keys=True)
    rels = ["records.jsonl.gz", "edges.jsonl.gz", "vectors.bin", "queries.bin", "gt_1M.bin", "join_report.json"]
    paths = {r: L(r) for r in rels}
    files = {
        f"load/{r}": {
            "bytes": os.path.getsize(p),
            "sha256": shas["vectors"]
            if r == "vectors.bin"
            else shas["queries"]
            if r == "queries.bin"
            else shas["gt"]
            if r == "gt_1M.bin"
            else _sha_file(p),
        }
        for r, p in paths.items()
    }
    kind = KIND if pinned else SLICE_KIND
    with open(
        os.path.join(root, "inputs.json"), "w"
    ) as fh:  # the row count of the binary vector file is read from here by table_digests
        json.dump({"generator": {"kind": kind, "n": n, "dim": dim}}, fh)
    tables = data.table_digests(data.files_of(root))
    man = {
        "files": files,
        "generator": {
            "kind": kind,
            "name": NAME,
            "n": n,
            "dim": dim,
            "rows": "id = row of the vector lane; title `case <Caselaw case id>`; year of date_filed; court_full_name; cites = in-degree; views = valid = 0",
        },
        "profile": "small" if pinned else "slice",
        "sources": {
            k: {
                "file": SOURCES[k][0],
                "bytes": os.path.getsize(src[k]),
                "sha256": shas[k],
                "manifest_entry": SOURCES[k][1],
            }
            for k in SOURCES
        },
        "upstream": {
            e: {
                "revision": entries[e].get("revision"),
                "licence": entries[e].get("licence"),
                "name": entries[e]["name"],
            }
            for e in UPSTREAM
        },
        "tables": tables,
        "join": {k: rep[k] for k in ("edges", "share_nodes_with_an_edge", "share_nodes_with_out_edge")},
    }
    with open(os.path.join(root, "inputs.json"), "w") as fh:
        json.dump(
            man, fh, indent=1, sort_keys=True
        )  # what the build did (written or resumed) is not part of the data's identity: returned, never stored
    return {**man, "stages": st.log}


# ---------------------------------------------------------------- the oracle


class VecStore(MutableMapping):
    """id -> vector (a list of floats) over a memory map, with the writes of CM08 (a new vector) and CM09 (a deleted one) held beside it."""

    def __init__(self, mm, rows):
        self.mm, self.rows = mm, rows
        self.extra, self.gone = {}, set()

    def __getitem__(self, i):
        if i in self.gone:
            raise KeyError(i)
        if i in self.extra:
            return self.extra[i]
        if 0 <= i < self.rows:
            return [float(x) for x in self.mm[i]]
        raise KeyError(i)

    def __setitem__(self, i, v):
        self.gone.discard(i)
        self.extra[i] = list(v)

    def __delitem__(self, i):
        if i not in self:
            raise KeyError(i)
        self.extra.pop(i, None)
        if 0 <= i < self.rows:
            self.gone.add(i)

    def __contains__(self, i):
        return i not in self.gone and (i in self.extra or (isinstance(i, int) and 0 <= i < self.rows))

    def __iter__(self):
        yield from (i for i in range(self.rows) if i not in self.gone)
        yield from sorted(i for i in self.extra if not 0 <= i < self.rows)

    def __len__(self):
        return self.rows - len(self.gone) + len([i for i in self.extra if not 0 <= i < self.rows])

    def copy(self):
        c = VecStore(self.mm, self.rows)
        c.extra, c.gone = dict(self.extra), set(self.gone)
        return c


def topk_batch(mm, queries, k=data.K, years=None, year_of=None, chunk=CHUNK_ROWS):
    """Exact top-k by inner product for every row of `queries` (q, dim) over the memory map `mm`, bounded memory: a float32 scan of `chunk` rows at a time keeps TOPK_KEEP - 10 candidates
    more than k per query, then the candidates are re-scored in float64 and ordered by (-score, id). `years` is a list of (lo, hi) or None per query, `year_of` the year of each row (an int array).
    Returns a list of id lists."""
    q32 = np.ascontiguousarray(queries, dtype=np.float32)
    nq = len(q32)
    keep = k + (TOPK_KEEP - data.K)  # the same margin above any k: 24 for the top 10, 114 for the top 100
    best_s = [
        np.empty(0, dtype=np.float32) for _ in range(nq)
    ]  # per query: the candidates, every tie at the cutoff kept (the float64 re-score orders them)
    best_i = [np.empty(0, dtype=np.int64) for _ in range(nq)]
    n = len(mm)
    for lo in range(0, n, chunk):
        block = np.asarray(mm[lo : lo + chunk])
        sc = block @ q32.T  # (rows, nq)
        if years is not None:
            yr = year_of[lo : lo + chunk]
            for j, rng_ in enumerate(years):
                if rng_ is not None:
                    sc[(yr < rng_[0]) | (yr > rng_[1]), j] = -np.inf
        for j in range(nq):
            col = sc[:, j]
            if (
                len(col) > keep
            ):  # every row at or above the keep-th best score stays, so a tie at the cutoff never drops a lower id
                cut = np.partition(col, len(col) - keep)[len(col) - keep]
                idx = np.flatnonzero(col >= cut)
            else:
                idx = np.arange(len(col))
            s_all = np.concatenate([best_s[j], col[idx]])
            i_all = np.concatenate([best_i[j], idx.astype(np.int64) + lo])
            o = np.lexsort((i_all, -s_all))
            if len(o) > keep:  # cut at the keep-th score, keeping everything equal to it in float32
                o = o[s_all[o] >= s_all[o[keep - 1]]]
            best_s[j], best_i[j] = s_all[o], i_all[o]
    out = []
    for j in range(nq):
        cand = [int(i) for i, s in zip(best_i[j], best_s[j]) if s > -np.inf]
        q64 = queries[j].astype(np.float64)
        scored = sorted((-float(np.asarray(mm[i], dtype=np.float64) @ q64), i) for i in cand)
        out.append([i for _, i in scored[:k]])
    return out


class RealCorpus(data.Corpus):
    """data.Corpus over the real root: records and edges in memory, the vectors through a memory map (VecStore). Same operations, same answers' shapes."""

    def __init__(self, root):
        p = data.files_of(root)
        man = json.load(open(os.path.join(root, "inputs.json")))
        self.rec = {r[0]: tuple(r[1:]) for r in data.read_gz(p["records"])}
        self.out, self.inn = {}, {}
        for s, d in data.read_gz(p["edges"]):
            self.out.setdefault(s, []).append(d)
            self.inn.setdefault(d, []).append(s)
        self.dim = man["generator"]["dim"]
        n = man["generator"]["n"]
        self.mm = open_vectors(p["vectors"], n, self.dim)
        self.vec = VecStore(self.mm, n)
        self.years = np.array([self.rec[i][1] for i in range(n)], dtype=np.int32)

    def copy(self):
        c = object.__new__(RealCorpus)
        c.rec, c.out, c.inn, c.vec = (
            dict(self.rec),
            {k: list(v) for k, v in self.out.items()},
            {k: list(v) for k, v in self.inn.items()},
            self.vec.copy(),
        )
        c.dim, c.mm, c.years = self.dim, self.mm, self.years
        return c

    def topk(self, q, k=data.K, year=None, court=None):
        if court is not None:
            raise NotImplementedError(
                "the real oracle has no court filter: CM02 filters on the year only (params 'court' is None)"
            )
        if self.vec.extra or self.vec.gone:
            raise NotImplementedError(
                "topk is the exact answer on the loaded state: call it before the write operations are applied"
            )
        return topk_batch(self.mm, np.asarray([q], dtype=np.float32), k, [tuple(year) if year else None], self.years)[0]


def read_gt(path):
    """(ids, nq, k) of the published ground truth: uint32 header (nq, k), then nq x k uint32 ids, then the scores."""
    nq, k = read_header(path)
    ids = np.fromfile(path, dtype="<u4", count=nq * k, offset=HEADER).reshape(nq, k)
    return ids


def distinct_query_ids(qmm, candidates, params):
    """Keep the first eligible ID per vector without retaining all the embeddings in memory."""

    def fingerprint(q):
        values = np.array(q, dtype="<f4")
        values[values == 0] = 0  # positive and negative zero compare equal
        return hashlib.sha256(values).digest()

    seen = {fingerprint(q) for q in data.used_vectors(params)}
    for i in candidates:
        key = fingerprint(qmm[i])
        if key not in seen:
            seen.add(key)
            yield i


def draw_params_real(root, profile="small", seed=data.SEED, *, disjoint_tuning=False):
    """The seeded bindings and the exact answers (the golden file) of the real set. The query vectors are published queries of the vector lane drawn without repeat; the exact
    top-10 (top-100 for CM12) is OUR brute-force scan (float32 scan, float64 re-score, ties by id) of the loaded vectors, cross-checked against the published top-100 of the same queries (descriptive: the
    overlap is stored under `published_gt`, and a mean overlap under 0.99 is an error because it means a wrong file or a wrong metric)."""
    pr = data.PROFILES.get(profile, data.PROFILES["small"])
    corpus = RealCorpus(root)
    man = json.load(open(os.path.join(root, "inputs.json")))
    dim = man["generator"]["dim"]
    qpath = os.path.join(root, "load", "queries.bin")
    qmm = open_vectors(qpath, n_rows(qpath, dim), dim)
    nq = len(qmm)
    # seven groups of queries are drawn without repeat: five here, CM12, and the inserts of CM08
    ops = min(pr["ops"], nq // 7)
    rng = random.Random(seed)
    ids = sorted(corpus.rec)
    years_sorted = sorted(r[1] for r in corpus.rec.values())

    def quantile(u):
        return years_sorted[min(len(years_sorted) - 1, int(u * len(years_sorted)))]

    params = {
        "profile": man["profile"],
        "seed": seed,
        "dim": dim,
        "n": len(ids),
        "k": data.K,
        "query_source": "published queries (caselaw_query_embeddings.bin), drawn without repeat",
    }
    drawn = rng.sample(range(nq), min(nq, 5 * ops))  # five groups of `ops` queries: CM01, CM03, CM04, CM07, CM02
    groups = {op: drawn[j * ops : (j + 1) * ops] for j, op in enumerate(("CM01", "CM03", "CM04", "CM07", "CM02"))}
    for op in ("CM01", "CM03", "CM04", "CM07"):
        params[op] = [{"q": [float(x) for x in qmm[qi]], "query_index": int(qi)} for qi in groups[op]]
    params["CM02"] = []
    for qi in groups["CM02"]:
        u = rng.random() * 0.5
        params["CM02"].append(
            {
                "q": [float(x) for x in qmm[qi]],
                "query_index": int(qi),
                "year": [quantile(u), quantile(u + 0.5)],
                "court": None,
            }
        )
    # CM12 draws with a generator of its own, from the queries the other operations did not take (from all of them when too few are left)
    rest = [i for i in range(nq) if i not in set(drawn)]
    rng12 = random.Random(f"{seed}/CM12")
    drawn12 = rng12.sample(rest if len(rest) >= ops else range(nq), ops)
    params["CM12"] = [{"q": [float(x) for x in qmm[qi]], "query_index": int(qi)} for qi in drawn12]
    for b in params["CM04"]:
        b["year_min"] = quantile(rng.random() * 0.5)
    pool = list(ids)
    rng.shuffle(pool)
    params["CM06"] = [{"id": pool.pop()} for _ in range(ops)]
    params["CM09"] = [{"id": pool.pop()} for _ in range(ops)]
    new0 = max(ids) + 1
    params["CM08"] = []
    year_new = max(years_sorted) + 1
    courts = sorted({r[2] for r in corpus.rec.values()})
    # a vector that the loaded set does not have (PREREG, amendment of 2026-12-26): a published query that no other operation took. Every loaded
    # vector has to score lower with it than it scores with itself, so it is no copy and its own exact top-10 holds the inserted id; else it is skipped and the next one taken
    rng08 = random.Random(f"{seed}/CM08")
    left = [i for i in rest if i not in set(drawn12)]
    rng08.shuffle(left)
    chosen = []
    for at in range(0, min(len(left), 40 * ops), 2 * ops):
        cand = left[at : at + 2 * ops]
        qv = np.asarray(qmm[cand], dtype=np.float32)
        for c, top in zip(cand, topk_batch(corpus.mm, qv, data.K)):
            v = np.asarray(qmm[c], dtype=np.float64)
            if float(np.dot(np.asarray(corpus.mm[top[0]], dtype=np.float64), v)) < float(np.dot(v, v)) - 1e-6:
                chosen.append(c)
        if len(chosen) >= ops:
            break
    if len(chosen) < ops:
        raise SystemExit(
            f"only {len(chosen)} of {ops} queries left for the inserts of CM08 are no copy of a loaded vector"
        )
    for j in range(ops):
        refs = sorted(rng.sample(ids, min(5, len(ids))))
        params["CM08"].append(
            {
                "id": new0 + j,
                "record": [f"case new{new0 + j}", year_new, courts[rng.randrange(len(courts))], 0, 0, 1],
                "vector": [float(x) for x in qmm[chosen[j]]],
                "refs": refs,
            }
        )
    params["CM10"] = {"trials": 40, "id0": new0 + ops + 1000}
    golden = {}
    published = {}
    gt = read_gt(os.path.join(root, "load", "gt_1M.bin"))
    for op in ("CM01", "CM03", "CM04", "CM07", "CM02", "CM12"):
        k = data.op_k(op)
        qs = np.asarray([b["q"] for b in params[op]], dtype=np.float32)
        yrs = [tuple(b["year"]) for b in params[op]] if op == "CM02" else None
        res = topk_batch(corpus.mm, qs, k, yrs, corpus.years)
        golden[op] = [{"exact": r} for r in res]
        if gt is not None and op != "CM02":
            ov = [len(set(r) & set(int(x) for x in gt[b["query_index"]][:k])) / len(r) for r, b in zip(res, params[op])]
            published[op] = {f"mean_overlap_at_{k}": round(sum(ov) / len(ov), 4), f"min_overlap_at_{k}": min(ov)}
    if published:
        params["published_gt"] = published
        worst = min(v[f"mean_overlap_at_{data.op_k(op)}"] for op, v in published.items())
        if worst < 0.99:
            raise SystemExit(
                f"our exact answers and the published top-100 agree on {worst:.3f} of the ids: a wrong file or metric ({published})"
            )
    # the share of bindings whose hop is not empty, as the design asks every cross-model table to print (design 3.10, the graph is thin at this size)
    hop = {}
    for op in ("CM03", "CM04", "CM07", "CM12"):
        with_hop = [any(corpus.out.get(s) for s in g["exact"]) for g in golden[op]]
        hop[op] = round(sum(with_hop) / len(with_hop), 4)
    params["hop_nonempty_share"] = hop
    params["CM11"], golden["CM11"] = data.draw_cm11(corpus, ops, seed)
    params["answers_sha256"] = hashlib.sha256(json.dumps(golden, sort_keys=True).encode()).hexdigest()
    if disjoint_tuning:
        # Keep the entire CM08 candidate pool out, including candidates the insert check skipped.
        available = list(distinct_query_ids(qmm, sorted(left[40 * ops :]), params))
        count = ops * len(data.VECTOR_OPS)
        if len(available) < count:
            raise SystemExit(f"need {count} unused queries for disjoint tuning, have {len(available)}")
        selected = random.Random(f"{seed}/calibration").sample(available, count)
        queries = ({"q": qmm[i].tolist(), "query_index": i} for i in selected)

        def exact(op, bs):
            qs = np.asarray([b["q"] for b in bs], dtype=np.float32)
            yrs = [tuple(b["year"]) for b in bs] if op == "CM02" else None
            return topk_batch(corpus.mm, qs, data.op_k(op), yrs, corpus.years)

        data.add_tuning(params, golden, queries, exact)
    return params, golden


def iter_vector_chunks(root, size=4096):
    """Yield (first id, float32 array (rows, dim)) of the real root in order, bounded memory."""
    man = json.load(open(os.path.join(root, "inputs.json")))
    mm = open_vectors(data.files_of(root)["vectors"], man["generator"]["n"], man["generator"]["dim"])
    for lo in range(0, len(mm), size):
        yield lo, np.asarray(mm[lo : lo + size])


def is_real(root):
    p = os.path.join(root, "inputs.json")
    if not os.path.exists(p):
        return False
    return json.load(open(p))["generator"]["kind"] in (KIND, SLICE_KIND)
