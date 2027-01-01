"""Data of the text-search lane (design 3.7): the BEIR loader, the analyzer specification, the seeded query lists and the expected answers computed by our own
program, relevance scoring (nDCG@10 and recall@100), reciprocal rank fusion, and a tiny synthetic BEIR-shaped fixture for tests (stdlib only).

The real datasets (BEIR NQ and HotpotQA, the Cohere Wikipedia text) are never downloaded by this module. `unpack_beir_zip` checks a zip that the caller already
holds against the md5 of the design page and unpacks it; `adopt` hashes files that already sit in a data root. A synthetic root (`write_synthetic`) is for the
tests and the smoke only and says so in its manifest.

Rules from the design that the code carries:
  - one engine-independent tokenizer, a regex over the lowercased text (`tokenize`), builds the query lists and the expected sets, so no engine's index chooses a
    query and no engine is the oracle (3.7, "Queries", "How answers are compared");
  - scores and the order of the top 10 are never compared, sets and exact counts are (aligned configuration only);
  - the scored class is judged by `evaluate`, our own function, from a run of the top 100 per query.
"""

import array
import hashlib
import heapq
import json
import math
import os
import random
import re
import sys
import unicodedata
import uuid
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
if TL not in sys.path:
    sys.path.insert(0, TL)

import table_core as core  # noqa: E402

SEED = core.SEED
GENERATOR = "text_search_lane/1"
WARM_SHARE = 0.10
SET_STORE_MAX = 5000  # an expected set up to this size is stored in full, a larger one as its count and SHA-256 (decision, PREREG section 12)
SCORED_SAMPLE_N = 200  # judged questions that T02 and T08 time and score (mmdbbench#857): one fixed sample, drawn once with the seed, the same for every engine, configuration, pass and repetition; a dataset with fewer judged questions uses all of them
SET_SAMPLE = 10  # bindings per class whose whole match set is fetched and compared (untimed, in `qualify`)
FLOOR_CLASSES = ("T03", "T06")  # every binding of these matches at least `floor` passages (mmdbbench#922)

# ---------------------------------------------------------------- datasets of the design page (3.7)

# The scored sizes are used as published, never cut, with one exception that is part of the definition of the data set: `hybrid_passages` (humemai/mmdbbench#887), the
# number of passages that the store of the hybrid class T08 holds at the small size (`hybrid_ordinals`; the full set is the large size of T08). md5 values are the
# BEIR README's, as the design page records them (to verify at the source before the run).
DATASETS = {
    "nq": {
        "scale": "beir_nq_small",
        "name": "BEIR NQ",
        "scored": True,
        "size": "small",
        "passages": 2_681_468,
        "hybrid_passages": 250_000,
        "test_queries": 3_452,
        "md5": "d4d3d2e48787a744b6f6e691ff534307",
        "licence": "CC BY-SA 3.0, as the BEIR paper reports it (to verify before the run)",
        # The types without relevance judgments (mmdbbench#916) run on the NQ passages too, in the aligned configuration only, where the answers can be compared.
        "classes": ["T01", "T02", "T03", "T04", "T05", "T06", "T07", "T08"],
        "aligned_only": ["T01", "T03", "T04", "T05", "T06", "T07"],
    },
    "hotpotqa": {
        "scale": "beir_hotpotqa_large",
        "name": "BEIR HotpotQA",
        "scored": True,
        "size": "large",
        "passages": 5_233_329,
        "test_queries": 7_405,
        "md5": "f412724f78b0d91183a0e86805e16114",
        "licence": "CC BY-SA 4.0, as the BEIR paper reports it (to verify before the run)",
        "classes": ["T02"],
    },
    "cohere": {
        "scale": "cohere_text",
        "name": "Cohere Wikipedia text",
        "scored": False,
        "size": "small (1,000,000 rows)",
        "passages": 1_000_000,
        "test_queries": 0,
        "md5": None,
        "licence": "Wikipedia text under CC BY-SA; the dataset card names no licence of its own (text only, never the embeddings)",
        "classes": ["T01", "T03", "T04", "T05", "T06", "T07"],
    },
}
BY_SCALE = {d["scale"]: k for k, d in DATASETS.items()}


def classes_of(key, config):
    """The query classes that a dataset runs in a configuration: all of them in the aligned one, without its `aligned_only` ones in the vendor idiom."""
    d = DATASETS[key]
    skip = () if config == CONFIGS[0] else d.get("aligned_only", ())
    return [c for c in d["classes"] if c not in skip]


CHECK_SCALE = "beir_nq_small"  # the `strict` check cell runs at the small size, on one dataset (design 3.0)
# The row of design 6.6 that each backend's durability class is read from (`bounded_class.ROWS`). MongoDB Search and `$text` are one server, one row.
# SurrealDB is the served row of 6.6 (the text lane's class runs the pinned server image).
ENGINE_DESIGN_ROW = {
    "sqlite": "sqlite",
    "duckdb": "duckdb",
    "humemdb": "humemdb",
    "humemdb_server": "humemdb",
    "elasticsearch": "elasticsearch",
    "arcadedb_embedded": "arcadedb",
    "arcadedb_server": "arcadedb",
    "arcadedb_embedded_native": "arcadedb",
    "arcadedb_server_native": "arcadedb",
    "arangodb": "arangodb",
    "mongodb_search": "mongodb",
    "mongodb_text": "mongodb",
    "neo4j": "neo4j",
    "surrealdb": "surrealdb_served",
    "surrealdb_embedded": "surrealdb_embedded",
    "postgresql": "postgresql",
}
CORPUS, QUERIES, QRELS = "corpus.jsonl", "queries.jsonl", os.path.join("qrels", "test.tsv")
VECTORS = {"corpus": os.path.join("vectors", "corpus.f32"), "queries": os.path.join("vectors", "queries.f32")}

# Our own sizes, named by profile. `small` is the registered size (counts fixed by the registration, PREREG section 12); `smoke` is the tests and the smoke.
PROFILES = {
    "small": {
        "per_decile": 20,
        "per_class": 100,
        "k": 10,
        "share_lt": 10,
        "inserts": 1000,
        "insert_batch": 100,
        "t09_ops": 200,
        "min_df": 2,
        "sample": SET_SAMPLE,
        "floor": 20,
    },
    "smoke": {
        "per_decile": 2,
        "per_class": 6,
        "k": 10,
        "share_lt": 30,
        "inserts": 40,
        "insert_batch": 10,
        "t09_ops": 12,
        "min_df": 2,
        "sample": 4,
        "floor": 3,  # the synthetic corpus has a few hundred passages
        "hybrid_passages": 120,  # below the synthetic corpus, so tests and smoke draw a set as a study does
    },
}

# ---------------------------------------------------------------- the engine-independent tokenizer and the two configurations

TOKEN_RE = re.compile(
    r"[^\W_]+"
)  # letters and digits of any script; the underscore separates (the Unicode word of the aligned analyzer)


def lower(text):
    """Lowercase one code point at a time, as the engines' analyzers do (Lucene's `LowerCaseFilter`). Python's `str.lower` differs in two letters: it turns the capital I
    with a dot (U+0130) into "i" plus a combining dot, where the regex would cut the word, and it turns a capital sigma at the end of a word into the final sigma
    (mmdbbench#922)."""
    return text.replace("\u0130", "i").replace("\u03a3", "\u03c3").lower()


def tokenize(text):
    return TOKEN_RE.findall(lower(text))


def token_text(text):
    """The words of the rule joined by single spaces: what every engine whose aligned configuration indexes the lane's own tokens stores or indexes."""
    return " ".join(tokenize(text))


# Lucene's default English stop words: a vendor configuration that drops them may answer a query made only of them with nothing (`check_sets`).
STOP_WORDS = frozenset(
    "a an and are as at be but by for if in into is it no not of on or such that the their then there these they this to was will with".split()
)


DASH_RE = re.compile(
    "[-\u2010\u2013\u2014]"
)  # the hyphen and the dashes at which every vendor analyzer of the lane finds the parts of a word


def _trim(word):
    """A word without the punctuation and symbols at its two ends. `_` and combining marks (category M) stay: a mark is part of its letter."""
    a, b = 0, len(word)
    while a < b and not (word[a] == "_" or unicodedata.category(word[a])[0] in "LNM"):
        a += 1
    while b > a and not (word[b - 1] == "_" or unicodedata.category(word[b - 1])[0] in "LNM"):
        b -= 1
    return word[a:b]


def standalone_words(text):
    """The words of a text that stand alone: separated by white space, with the punctuation at their two ends removed. A term of the lane's tokenizer that is only a part
    of a longer word (`foo` in `foo_bar`, `000` in `1,000`) is not among them: an engine's own analyzer may keep that word whole and then, rightly, not find the term.
    A word of letters joined by hyphens or dashes (`Anglo-Saxon`) gives its parts, after a `None`: PostgreSQL also keeps the whole word, which takes a position of its
    own, so the word before is not next to the first part there and no phrase may run across the `None`."""
    out = []
    for x in lower(text).split():
        w = x if x.isalnum() else _trim(x)
        if not w:
            continue
        parts = DASH_RE.split(w) if not w.isalnum() else [w]
        if len(parts) > 1 and all(p.isalpha() for p in parts):
            out.append(None)
            out += parts
        else:
            out.append(w)
    return out


def only_stop_words(terms):
    return bool(terms) and all(t in STOP_WORDS for t in terms)


def dedupe(terms):
    return list(dict.fromkeys(terms))


CONFIGS = ("aligned", "vendor")
# Design 3.7, "Two configurations per engine". Both are published and the second never replaces the first. The text of each engine's own settings is in
# `text_search_engines.ENGINES[...].ANALYZER`; this table is the design's statement, which the registration repeats.
CONFIG_SPEC = {
    "aligned": {
        "analyzer": "lowercase, Unicode word tokens, no stop words, no stemming",
        "bm25": "k1 1.2 and b 0.75 where the engine allows them",
        "fields": "one field: title and text joined by a line break (the flat run of the Pyserini baselines)",
        "sets_checked": True,
    },
    "vendor": {
        "analyzer": "what the vendor's guide gives: English stemming and stop words where that is the documented path",
        "bm25": "the engine's default",
        "fields": "title and text as two fields where the engine takes several (the multifield run of the baselines)",
        "sets_checked": False,
    },
}


def flat_text(title, text):
    """What the aligned configuration indexes and the load digest covers: the title, a line break, the text (just the text when there is no title)."""
    return f"{title}\n{text}" if title else text


def lexical_matches(corpus_path, term_lists, aligned):
    """For each list of terms, whether any passage of the corpus holds one of them: a BM25 search may return nothing only where none does. The aligned
    configuration indexes the lane's tokens. A vendor analyzer may drop stop words and keep a longer word whole, so there only the other terms that stand alone
    as words count (the rule of `alone` in `expected_sets`)."""
    wanted = [set(t) if aligned else set(t) - STOP_WORDS for t in term_lists]
    found = [False] * len(wanted)
    for _, _, title, text in iter_corpus(corpus_path):
        if all(f or not w for f, w in zip(found, wanted)):
            break
        if aligned:
            words = set(tokenize(flat_text(title, text)))
        else:
            words = set(standalone_words(title)) | set(standalone_words(text))
        found = [f or not w.isdisjoint(words) for f, w in zip(found, wanted)]
    return found


def share_key(doc_id, seed=SEED):
    """The synthetic attribute of query class T06 (labelled synthetic): 0 to 99 from SHA-256(seed + id). Decided 2026-12-07 (PREREG section 2): this lane's own integer form of the
    design's `share_key` (a seeded share of every id), not the vector lane's column."""
    return int(hashlib.sha256(f"{seed}:{doc_id}".encode()).hexdigest()[:8], 16) % 100


def warm_of(n):
    return max(1, int(round(n * WARM_SHARE)))


# ---------------------------------------------------------------- the BEIR loader


def _lines(path):
    with open(path, "rb") as fh:
        for ln in fh:
            ln = ln.strip()
            if ln:
                yield ln


def iter_corpus(path):
    """(ordinal, id, title, text) in file order. BEIR corpus.jsonl: one object per line with `_id`, `title`, `text` (and `metadata`)."""
    for i, ln in enumerate(_lines(path)):
        d = json.loads(ln)
        yield i, str(d["_id"]), d.get("title") or "", d.get("text") or ""


def read_queries(path):
    """[(id, text)] of queries.jsonl in file order."""
    return [(str(d["_id"]), d.get("text") or "") for d in map(json.loads, _lines(path))]


def read_qrels(path):
    """{query id: {corpus id: relevance}} of a BEIR qrels TSV (header `query-id corpus-id score`, tab separated)."""
    out, first = {}, True
    with open(path, encoding="utf-8") as fh:
        for ln in fh:
            ln = ln.rstrip("\r\n")
            if not ln:
                continue
            q, d, s = ln.split("\t")
            if first:
                first = False
                if q == "query-id":
                    continue
            out.setdefault(q, {})[d] = int(s)
    return out


def dataset_dir(root, key):
    return os.path.join(root, key)


def beir_files(key, scored=None):
    scored = DATASETS[key]["scored"] if scored is None else scored
    return [os.path.join(key, CORPUS)] + ([os.path.join(key, QUERIES), os.path.join(key, QRELS)] if scored else [])


def unpack_beir_zip(zip_path, dest, key):
    """Unpack a BEIR zip that the caller already holds. The zip's md5 must be the one the design records for the dataset (a different file stops here, before
    anything is written). Members are written flat under `dest/<key>/` as `corpus.jsonl`, `queries.jsonl` and `qrels/test.tsv`; a member path that leaves the
    folder is refused. Returns the md5 and SHA-256 of the zip, to be recorded beside each other in the manifest."""
    want = DATASETS[key]["md5"]
    md5, sha = hashlib.md5(), hashlib.sha256()
    with open(zip_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b""):
            md5.update(chunk)
            sha.update(chunk)
    if want and md5.hexdigest() != want:
        raise SystemExit(f"{zip_path}: md5 {md5.hexdigest()}, the design records {want} for {key}")
    out = os.path.join(dest, key)
    wanted = {CORPUS: CORPUS, QUERIES: QUERIES, "test.tsv": QRELS}
    with zipfile.ZipFile(zip_path) as z:
        for m in z.infolist():
            base = os.path.basename(m.filename)
            if m.is_dir() or base not in wanted:
                continue
            rel = wanted[base]
            if base == "test.tsv" and "qrels" not in m.filename.split("/"):
                continue
            target = os.path.realpath(os.path.join(out, rel))
            if not target.startswith(os.path.realpath(out) + os.sep):
                raise SystemExit(f"{m.filename}: leaves the dataset folder")
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with z.open(m) as src, open(target, "wb") as dst:
                for chunk in iter(lambda: src.read(1 << 22), b""):
                    dst.write(chunk)
    return {"zip_md5": md5.hexdigest(), "zip_sha256": sha.hexdigest(), "zip_bytes": os.path.getsize(zip_path)}


def write_manifest(root, keys, extra=None, synthetic=False, profile=None):
    """`inputs.json`: bytes and SHA-256 of every file (our hash), per dataset the design's record (md5 of the BEIR zip, licence, counts) and what was read
    from the files (document, query and judgement counts). `extra` is {key: {"zip_md5": ..., "zip_sha256": ...}} from `unpack_beir_zip`."""
    rels, datasets = [], {}
    for k in keys:
        d = DATASETS[k]
        scored = d["scored"]
        rs = beir_files(k, scored)
        rels += rs
        n_docs = sum(1 for _ in _lines(os.path.join(root, k, CORPUS)))
        info = {
            "scale": d["scale"],
            "name": d["name"],
            "scored": scored,
            "documents": n_docs,
            "beir_md5": d["md5"],
            "licence": d["licence"],
        }
        if scored:
            info["queries"] = len(read_queries(os.path.join(root, k, QUERIES)))
            info["judged_queries"] = len(read_qrels(os.path.join(root, k, QRELS)))
        for kind, rel in ((x, os.path.join(k, v)) for x, v in VECTORS.items()):
            if os.path.exists(os.path.join(root, rel)):
                rels.append(rel)
                info["vectors_" + kind] = rel
        info.update((extra or {}).get(k, {}))
        datasets[k] = info
    man = core.make_manifest(root, rels)
    man.update(
        {"datasets": datasets, "generator": GENERATOR, "seed": SEED, "synthetic": bool(synthetic), "profile": profile}
    )
    with open(os.path.join(root, "inputs.json"), "w") as fh:
        json.dump(man, fh, indent=1, sort_keys=True)
    return man


def adopt(root, keys):
    """Record files that already sit in a data root (the unpacked BEIR zips) in `inputs.json`."""
    return write_manifest(root, keys)


def check_manifest(root):
    """Problems of a data root against its `inputs.json` (our SHA-256 and sizes), and a missing recorded md5 for a scored dataset of the real kind."""
    with open(os.path.join(root, "inputs.json")) as fh:
        man = json.load(fh)
    probs = core.verify_inputs(root, man)
    if not man.get("synthetic"):
        for k, d in man["datasets"].items():
            if DATASETS[k]["md5"] and d.get("zip_md5") not in (None, DATASETS[k]["md5"]):
                probs.append(f"{k}: the recorded zip md5 {d['zip_md5']} is not the design's {DATASETS[k]['md5']}")
    return man, probs


# ---------------------------------------------------------------- relevance scoring (our own function, design 3.7 "Metrics")


def dcg(gains):
    return sum(g / math.log2(i + 2) for i, g in enumerate(gains))


def ndcg_at_k(ranked, qrel, k=10):
    """Linear gain, as trec_eval's `ndcg_cut`: DCG of the first k ranked ids over the DCG of the best ordering of the judged ids. 0 for a query without a
    positive judgement. A repeated id counts once, at its first rank."""
    seen, gains = set(), []
    for d in ranked:
        if d in seen:
            gains.append(0)
            continue
        seen.add(d)
        gains.append(max(0, qrel.get(d, 0)))
        if len(gains) == k:
            break
    ideal = sorted((r for r in qrel.values() if r > 0), reverse=True)[:k]
    best = dcg(ideal)
    return dcg(gains[:k]) / best if best > 0 else 0.0


def recall_at_k(ranked, qrel, k=100):
    """Relevant ids (judgement of at least 1) among the first k ranked ids (a repeated id takes a rank and counts once), over all relevant ids; 0 for a query without one."""
    rel = {d for d, r in qrel.items() if r >= 1}
    if not rel:
        return 0.0
    top = set(ranked[:k])
    return len(top & rel) / len(rel)


def evaluate(run, qrels, k_ndcg=10, k_recall=100):
    """{"ndcg_cut_10", "recall_100", "queries"}: means over the judged queries of `qrels` (the caller passes the scored sample of mmdbbench#857, or every judged query); a judged query that the run lacks scores 0. `run` is
    {query id: [corpus id in rank order]}. (BEIR's evaluator averages over the queries present in both; the two are equal for a run that answers every query.)"""
    nd = [ndcg_at_k(run.get(q, []), qrel, k_ndcg) for q, qrel in qrels.items()]
    rc = [recall_at_k(run.get(q, []), qrel, k_recall) for q, qrel in qrels.items()]
    n = len(nd)
    return {
        f"ndcg_cut_{k_ndcg}": sum(nd) / n if n else None,
        f"recall_{k_recall}": sum(rc) / n if n else None,
        "queries": n,
    }


def write_trec_run(path, run, tag, scores=None):
    """A TREC run file, `query Q0 doc rank score tag`, the input of `pytrec_eval` and `trec_eval` (design 3.7: one run file per engine, top 100 per query).
    A score is the reverse rank when the engine's own is not kept; the rank is the order of the list."""
    with open(path, "w", encoding="utf-8") as fh:
        for q in sorted(run):
            for r, d in enumerate(run[q], 1):
                s = scores[q][r - 1] if scores and q in scores else float(len(run[q]) - r + 1)
                fh.write(f"{q} Q0 {d} {r} {s:.6f} {tag}\n")


def rrf(lists, k=60, top=100):
    """Reciprocal rank fusion (design 3.7, "Fusion"): score(d) = sum over lists of 1 / (k + rank), ranks from 1, k = 60. Ties are broken by the id, ascending."""
    score = {}
    for lst in lists:
        for r, d in enumerate(dict.fromkeys(lst), 1):
            score[d] = score.get(d, 0.0) + 1.0 / (k + r)
    return [d for d, _ in sorted(score.items(), key=lambda t: (-t[1], t[0]))][:top]


# ---------------------------------------------------------------- vectors (hybrid class)


class VectorsMissing(Exception):
    """The vectors of the hybrid class are not there (no converted file in the data root, or a store loaded without them): the cell is `not run` with this reason, never `cannot express`."""


VECTORS_VERSION_FILE = "vectors.json"  # in a store: the state of its vector side, written by the load (breadth, recall, depth, tried), read by every cell
VECTOR_POOL = 60  # how many vector neighbours T08 asks for (and BM25 results), and so the depth at which the search effort is chosen and checked (mmdbbench#928)


def read_f32(path, dim, np=False):
    """A raw little-endian float32 matrix as a list of rows, or as a numpy array when `np` is set. The published vectors of the hybrid class arrive in this
    layout through an adopt step that this kit does not have yet (PREREG section 2: the Pyserini index layout of `beir-v1.0.0-nq.bge-base-en-v1.5` is converted
    outside the harness)."""
    if np:
        import numpy

        return numpy.fromfile(path, dtype="<f4").reshape(-1, dim)
    a = array.array("f")
    with open(path, "rb") as fh:
        a.frombytes(fh.read())
    if sys.byteorder == "big":
        a.byteswap()
    return [a[i : i + dim].tolist() for i in range(0, len(a), dim)]


def write_f32(path, rows):
    a = array.array("f")
    for r in rows:
        a.extend(r)
    if sys.byteorder == "big":
        a.byteswap()
    with open(path, "wb") as fh:
        fh.write(a.tobytes())


def cosine_top(qvec, matrix, ids, k):
    """Exact brute force: the ids of the k rows with the highest cosine to `qvec`, ties broken by the id (the oracle of the vector side of the hybrid class).
    `matrix` is a list of rows or a numpy array (the real sizes need numpy)."""
    if hasattr(matrix, "shape"):
        import numpy

        q = numpy.asarray(qvec, dtype="float32")
        sc = (matrix @ q) / ((numpy.linalg.norm(matrix, axis=1) * (numpy.linalg.norm(q) or 1.0)) + 1e-30)
        order = sorted(numpy.argpartition(-sc, min(k, len(sc) - 1))[:k].tolist(), key=lambda j: (-float(sc[j]), ids[j]))
        return [ids[j] for j in order]
    qn = math.sqrt(sum(x * x for x in qvec)) or 1.0
    sc = []
    for row, i in zip(matrix, ids):
        rn = math.sqrt(sum(x * x for x in row)) or 1.0
        sc.append((-sum(a * b for a, b in zip(qvec, row)) / (qn * rn), i))
    return [i for _, i in heapq.nsmallest(k, sc)]


def cosine_tops(qvecs, matrix, ids, k, rows_per_block=100_000):
    """`cosine_top` for several queries in one pass over the matrix: a numpy matrix is read once, in blocks of rows, so the extra memory is one block of scores (rows x queries
    float32) whatever the size of the corpus."""
    if not hasattr(matrix, "shape"):
        return [cosine_top(q, matrix, ids, k) for q in qvecs]
    import numpy

    q = numpy.asarray(qvecs, dtype="float32")
    qn = numpy.linalg.norm(q, axis=1)
    qn[qn == 0] = 1.0
    cands = [[] for _ in range(len(q))]  # per query, (-score, id) of the best k of every block
    for start in range(0, len(matrix), rows_per_block):
        block = matrix[start : start + rows_per_block]
        sc = (block @ q.T) / (numpy.linalg.norm(block, axis=1)[:, None] * qn + 1e-30)
        kk = min(k, len(block))
        top = numpy.argpartition(-sc, kk - 1, axis=0)[:kk]
        for n, out in enumerate(cands):
            out.extend((-float(sc[j, n]), ids[start + j]) for j in top[:, n].tolist())
    return [[i for _, i in heapq.nsmallest(k, out)] for out in cands]


# ---------------------------------------------------------------- the query lists and the expected answers

CLASS_OPS = {
    "T01": "term",
    "T02": "or",
    "T03": "and",
    "T04": "phrase",
    "T05": "count",
    "T06": "filtered",
    "T07": "prefix",
    "T08": "hybrid",
}


def _decile_of(rank, n):
    return min(10, 1 + rank * 10 // max(1, n))


def corpus_stats(corpus_path, seed, pivots):
    """Pass 1 over the corpus: the id list, the document frequency of every token, and the token lists of the `pivots` documents with the lowest
    SHA-256(seed + id) (a stable function of the id, not of the file order). Returns (ids, df, pivot docs [(id, tokens)] by ascending hash)."""
    ids, df, heap = [], {}, []
    for _, i, title, text in iter_corpus(corpus_path):
        toks = tokenize(flat_text(title, text))
        ids.append(i)
        for t in set(toks):
            df[t] = df.get(t, 0) + 1
        h = int(hashlib.sha256(f"{seed}:{i}".encode()).hexdigest()[:16], 16)
        if len(heap) < pivots:
            heapq.heappush(heap, (-h, i, toks))
        elif -h > heap[0][0]:
            heapq.heapreplace(heap, (-h, i, toks))
    return ids, df, [(i, toks) for _, i, toks in sorted(heap, key=lambda t: (-t[0], t[1]))]


def term_deciles(df, min_df):
    """{term: decile 1..10} over the distinct tokens with at least `min_df` documents, ranked by document frequency then by the token (decile 1 is the rarest)."""
    terms = sorted((t for t, n in df.items() if n >= min_df), key=lambda t: (df[t], t))
    n = len(terms)
    return {t: _decile_of(r, n) for r, t in enumerate(terms)}, terms


def scored_sample(queries, n=None, seed=SEED):
    """The fixed sample of judged questions that T02 and T08 time and score (mmdbbench#857). `queries` is [(row, id, text)] in file order; the result is the `n` of
    them with the lowest SHA-256 of `<seed>/score-sample:<id>`, in file order (a stable function of the id, not of the order, the process or the hash seed of Python).
    Fewer than `n` judged questions: all of them."""
    n = SCORED_SAMPLE_N if n is None else n
    if len(queries) <= n:
        return list(queries)
    key = {q[1]: hashlib.sha256(f"{seed}/score-sample:{q[1]}".encode()).hexdigest() for q in queries}
    keep = set(sorted(key, key=lambda i: (key[i], i))[:n])
    return [q for q in queries if q[1] in keep]


def sample_sha256(qids):
    """The identity of a sample: SHA-256 of its question ids, in file order, one per line. It is on every scored row, so two rows with different samples are never compared silently."""
    return hashlib.sha256("\n".join(qids).encode()).hexdigest()


def draw_bindings(ids, df, pivots, seed, prof, queries=None, qvec_rows=None):
    """The bindings of every class, drawn by one seeded program (design 3.7, "Queries"). The rules are fixed here before any engine runs:
    T01  `per_decile` single terms from each document-frequency decile of the tokens with df >= min_df
    T02  the BEIR queries of the fixed scored sample (`scored_sample`, 200 judged queries, all of them when fewer) as the OR of their distinct tokens (queries.jsonl order)
    T03  two distinct tokens of a pivot document, both in deciles 4 to 10 and no stop word; the AND matches at least `floor` passages
    T04  two adjacent tokens of a pivot document, both df >= min_df (a two-word phrase that occurs at least once)
    T05  the OR of two tokens of a pivot document in deciles 6 to 10, with the exact total hit count
    T06  one token of a pivot document in deciles 5 to 10, no stop word, and the filter share_key < `share_lt`; at least `floor` passages match both
    T07  the first 3 characters of a token of 4 or more characters of a pivot document (distinct prefixes)
    T08  the same sample again, with the row of the query vector
    For T03 and T06 this returns a candidate of every pivot; `expected_sets` counts them and keeps the first `per_class` that reach the floor."""
    dec, terms = term_deciles(df, prof["min_df"])
    out = {c: [] for c in CLASS_OPS}
    k = prof["k"]
    rng = random.Random(f"{seed}/T01")
    for d in range(1, 11):
        pool = [t for t in terms if dec[t] == d]
        for t in rng.sample(pool, min(prof["per_decile"], len(pool))) if pool else []:
            out["T01"].append({"op": "term", "terms": [t], "k": k, "decile": d})
    for row, qid, text in queries or []:  # (row in queries.jsonl, id, text) of the judged queries, in file order
        toks = dedupe(tokenize(text))
        out["T02"].append({"op": "or", "terms": toks, "k": k, "qid": qid})
        out["T08"].append(
            {"op": "hybrid", "terms": toks, "k": k, "qid": qid, "qvec": row, "pool": VECTOR_POOL, "rrf_k": 60}
        )

    def pick(cls, make):
        cap = None if cls in FLOOR_CLASSES else prof["per_class"]
        rng = random.Random(f"{seed}/{cls}")
        seen = set()
        for pid, toks in pivots:
            if cap is not None and len(out[cls]) >= cap:
                break
            b = make(rng, toks)
            if b is None:
                continue
            key = json.dumps(b, sort_keys=True)
            if key not in seen:
                seen.add(key)
                out[cls].append(b)

    def in_deciles(toks, lo, hi):
        return dedupe(t for t in toks if t in dec and lo <= dec[t] <= hi)

    def q3(rng, toks):
        c = [t for t in in_deciles(toks, 4, 10) if t not in STOP_WORDS]
        return {"op": "and", "terms": rng.sample(c, 2), "k": k} if len(c) >= 2 else None

    def q4(rng, toks):
        pairs = [(a, b) for a, b in zip(toks, toks[1:]) if a in dec and b in dec]
        return {"op": "phrase", "terms": list(rng.choice(pairs)), "k": k} if pairs else None

    def q5(rng, toks):
        c = in_deciles(toks, 6, 10)
        return {"op": "count", "terms": rng.sample(c, 2), "k": k, "count": True} if len(c) >= 2 else None

    def q6(rng, toks):
        c = [t for t in in_deciles(toks, 5, 10) if t not in STOP_WORDS]
        return (
            {"op": "filtered", "terms": [rng.choice(c)], "k": k, "filter": {"share_lt": prof["share_lt"]}}
            if c
            else None
        )

    def q7(rng, toks):
        c = [t for t in dedupe(toks) if len(t) >= 4]
        return {"op": "prefix", "terms": [rng.choice(c)[:3]], "k": k} if c else None

    for cls, mk in (("T03", q3), ("T04", q4), ("T05", q5), ("T06", q6), ("T07", q7)):
        pick(cls, mk)
    return out


def expected_sets(corpus_path, ids, df, bindings, seed, sample, floor=0, per_class=None):
    """The expected match set of every binding of T02 (the first `sample` queries only) and of T01 and T03 to T07, computed from the corpus by our own program
    with the tokenizer of this module. One pass builds the postings of the terms and prefixes that the bindings need and checks the adjacency of every phrase in
    the passage at hand, so no passage is kept (the NQ corpus has 2.7 million). Postings are 4-byte arrays and one binding's set is built at a time.
    Returns {class: [{"total", "sha256", "ids" or None}]} in binding order (T02: the first `sample` only). Every class but T02 also has `alone`: the number of matching
    passages in which the terms stand alone as words (`standalone_words`), which `check_results` needs for the vendor configuration. A phrase stands within the title or
    within the text; the union of a `term`, `or` or `count` binding leaves its stop words out.
    With a `floor`, `bindings` of T03 and T06 (the candidates of `draw_bindings`) are replaced by the first `per_class` of them that match at least `floor` passages,
    counted here; fewer than `per_class` such candidates stop the run."""
    todo = {
        c: (bindings[c][:sample] if c == "T02" else bindings[c])
        for c in ("T01", "T02", "T03", "T04", "T05", "T06", "T07")
    }
    post, prefixes, phrases = {}, {}, {}
    for bs in todo.values():
        for b in bs:
            if b["op"] == "prefix":
                prefixes[b["terms"][0]] = array.array("i")
            elif b["op"] == "phrase":
                phrases[tuple(b["terms"])] = array.array("i")
            else:
                for t in b["terms"]:
                    post[t] = array.array("i")
    # the same postings over the standalone words, for the classes other than T02 (a judged question has several words, and the postings of its stop words are long)
    one = [b for c, bs in todo.items() if c != "T02" for b in bs]
    alone_post = {t: array.array("i") for b in one if b["op"] not in ("prefix", "phrase") for t in b["terms"]}
    alone_prefixes = {p: array.array("i") for p in prefixes}
    alone_phrases = {p: array.array("i") for p in phrases}
    lengths = sorted({len(p) for p in prefixes})
    by_first = {}
    for p in phrases:
        by_first.setdefault(p[0], []).append(p)
    for o, _, title, text in iter_corpus(corpus_path):
        toks = tokenize(flat_text(title, text))
        seen = set(toks)
        for t in seen & post.keys():
            post[t].append(o)
        for p in {t[:n] for t in seen for n in lengths if len(t) >= n} & prefixes.keys():
            prefixes[p].append(o)
        if seen & by_first.keys():
            found = set()
            for i, t in enumerate(toks):
                for p in by_first.get(t, ()):
                    if tuple(toks[i : i + len(p)]) == p:
                        found.add(p)
            for p in found:
                phrases[p].append(o)
        if not one:  # a data set with T02 only
            continue
        fields = [
            standalone_words(title),
            standalone_words(text),
        ]  # apart: a vendor index keeps the two fields, so no phrase runs from one into the other
        whole = {w for words in fields for w in words if w is not None}
        for t in whole & alone_post.keys():
            alone_post[t].append(o)
        for p in {w[:n] for w in whole for n in lengths if len(w) >= n} & alone_prefixes.keys():
            alone_prefixes[p].append(o)
        for p in {
            p
            for words in fields
            for i, w in enumerate(words)
            for p in by_first.get(w, ())
            if tuple(words[i : i + len(p)]) == p
        }:
            alone_phrases[p].append(o)

    def pack(ords):
        got = sorted(ids[o] for o in ords)
        return {
            "total": len(got),
            "sha256": hashlib.sha256("\n".join(got).encode()).hexdigest(),
            "ids": got if len(got) <= SET_STORE_MAX else None,
        }

    def matches(b, post=post, prefixes=prefixes, phrases=phrases, skip=frozenset()):
        op, terms = b["op"], b["terms"]
        if op == "prefix":
            return prefixes[terms[0]]
        if op == "phrase":
            return phrases[tuple(terms)]
        if op == "and":
            return set(post[terms[0]]).intersection(*(post[t] for t in terms[1:]))
        if op == "filtered":
            return [o for o in post[terms[0]] if share_key(ids[o], seed) < b["filter"]["share_lt"]]
        return set().union(*(post[t] for t in terms if t not in skip))  # term, or, count: the union of the postings

    def entry(c, b, found):
        e = pack(found)
        if c != "T02":
            # a stop word of an `or` is no reason to expect an answer: an engine that drops it is left with the other terms
            e["alone"] = len(matches(b, alone_post, alone_prefixes, alone_phrases, STOP_WORDS))
        return e

    out = {}
    for c, bs in todo.items():
        if not floor or c not in FLOOR_CLASSES:
            out[c] = [entry(c, b, matches(b)) for b in bs]
            continue
        kept, out[c] = [], []
        for b in bs:
            if len(kept) == per_class:
                break
            found = matches(b)
            if len(found) >= floor:
                kept.append(b)
                out[c].append(entry(c, b, found))
        if len(kept) < per_class:
            raise SystemExit(
                f"{c}: {len(kept)} of {len(bs)} candidates match at least {floor} passages, {per_class} needed"
            )
        bindings[c] = kept
    return out


def set_sha(id_list):
    return hashlib.sha256("\n".join(sorted(id_list)).encode()).hexdigest()


LOAD_ID_FILE = (
    "load_id"  # in a store: a new random id of every load, which ties the whole-set check of `qualify` to this store
)


def forget_load_id(store):
    path = os.path.join(store, LOAD_ID_FILE)
    if os.path.exists(path):
        os.remove(path)


def new_load_id(store):
    os.makedirs(store, exist_ok=True)
    with open(os.path.join(store, LOAD_ID_FILE), "w") as fh:
        fh.write(uuid.uuid4().hex)


def sets_sha256(store, form, bindings, expected):
    """The identity of one whole-set check: the load of the store (`load_id`), the form, and the bindings and expected sets of the class in params.json. A store that
    was loaded again, or params that were prepared differently, give another hash."""
    with open(os.path.join(store, LOAD_ID_FILE)) as fh:
        load_id = fh.read()
    blob = json.dumps([load_id, form, bindings, expected], sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


def table_digest(rows):
    """An order-independent digest of (id, share, flat text) rows: the sum of the first 16 bytes of SHA-256 of each row, as 32 hex digits. Two loads of one
    state have one digest whatever the insertion order (design 3.0: the bulk-loaded state is checked against the oracle's digest)."""
    total, n = 0, 0
    for i, share, flat in rows:
        total = (total + int.from_bytes(hashlib.sha256(f"{i}\x1f{share}\x1f{flat}".encode()).digest()[:16], "big")) % (
            1 << 128
        )
        n += 1
    return {"rows": n, "digest": f"{total:032x}"}


def prep_docs(corpus_path, seed=SEED):
    """The documents of a corpus file as [(id, share, title, text)] in file order, read before any clock starts."""
    return [(i, share_key(i, seed), t, x) for _, i, t, x in iter_corpus(corpus_path)]


def expected_digest(corpus_path, seed=SEED):
    return table_digest((i, share_key(i, seed), flat_text(t, x)) for _, i, t, x in iter_corpus(corpus_path))


# ---------------------------------------------------------------- the passages of the hybrid class (T08)

HYBRID_SET_DIR = "hybrid_set"  # in the study folder: `<key>/corpus.jsonl` and `<key>/vectors/corpus.f32` of the passages that the T08 store holds
SET_FIELDS = (
    "passages",
    "ids_sha256",
    "vectors_sha256",
)  # what identifies a set: in params.json, on the store, and on the row


def hybrid_ordinals(ids, judged, n, seed=SEED):
    """The positions in `corpus.jsonl` (ascending, so file order) of the `n` passages of the T08 set: every id of `judged` (every passage with a judgement in the qrels)
    and, up to `n`, those of the other ids with the lowest SHA-256 of `<seed>/hybrid-set:<id>` (a function of the id and the seed only). A corpus of `n` passages or
    fewer is taken whole."""
    missing = set(judged).difference(ids)
    if missing:
        raise ValueError(f"{len(missing)} judged passages are not in the corpus, e.g. {sorted(missing)[:3]}")
    if len(ids) <= n:
        return list(range(len(ids)))
    keep = [o for o, i in enumerate(ids) if i in judged]
    if len(keep) > n:
        raise ValueError(f"{len(keep)} judged passages do not fit in a set of {n}")
    rest = (
        (hashlib.sha256(f"{seed}/hybrid-set:{i}".encode()).digest(), o) for o, i in enumerate(ids) if i not in judged
    )
    keep += [o for _, o in heapq.nsmallest(n - len(keep), rest)]
    return sorted(keep)


def make_hybrid_set(work, key, corpus_path, vectors_path, dim, ids, qrels, n, seed=SEED):
    """Write the T08 set into the study folder: the lines of its passages as they are in `corpus.jsonl`, and the matching rows of `vectors/corpus.f32` (copied,
    never encoded again). Returns its record for `params.json`; `root`, `corpus` and `vectors` are relative to the study folder."""
    judged = {d for rel in qrels.values() for d in rel}
    ords = hybrid_ordinals(ids, judged, n, seed)
    rel_c, rel_v = os.path.join(HYBRID_SET_DIR, key, CORPUS), os.path.join(HYBRID_SET_DIR, key, VECTORS["corpus"])
    out_c, out_v = os.path.join(work, rel_c), os.path.join(work, rel_v)
    os.makedirs(os.path.dirname(out_v), exist_ok=True)
    want = set(ords)
    with open(out_c, "wb") as fh:
        for o, ln in enumerate(_lines(corpus_path)):
            if o in want:
                fh.write(ln + b"\n")
    width = 4 * dim
    if os.path.getsize(vectors_path) != width * len(ids):
        raise ValueError(f"{vectors_path}: not {len(ids)} rows of {dim} float32")
    with open(vectors_path, "rb") as src, open(out_v, "wb") as fh:
        for o in ords:
            src.seek(o * width)
            fh.write(src.read(width))
    return {
        "passages": len(ords),
        "judged_passages": len(judged),
        "ids_sha256": sample_sha256([ids[o] for o in ords]),
        "corpus_sha256": core.sha256_file(out_c),
        "vectors_sha256": core.sha256_file(out_v),
        "digest": expected_digest(out_c, seed),
        "root": HYBRID_SET_DIR,
        "corpus": rel_c,
        "vectors": rel_v,
    }


def hybrid_view(ds):
    """The one place that says which passages the T08 store holds: `ds` (the context of a data set) with its corpus, passage vectors, and load digest replaced by
    those of its T08 set, and `set_root`, the folder the store is loaded from. A data set without `hybrid_passages` keeps the full corpus. The queries, the qrels,
    and the query vectors never change."""
    h = ds.get("hybrid")
    if h is None:
        if ds.get("hybrid_passages") and ds.get("vectors"):
            raise RuntimeError("params.json records no passage set for the hybrid class: run `prepare` again")
        return ds
    return dict(
        ds,
        set_root=h["root"],
        corpus=h["corpus"],
        digest=h["digest"],
        vectors=dict(ds["vectors"], corpus=h["vectors"], passage_set={k: h[k] for k in SET_FIELDS}),
    )


# ---------------------------------------------------------------- the documents of the incremental cells


def marker(n):
    """A token that no corpus word equals and that every analyzer keeps whole: letters only (the vendor idiom of DuckDB drops digits), a fixed start and a
    fixed end so that English stemming cannot merge two of them, the index in base 16 written with the letters a to p."""
    return "zqx" + "".join(chr(ord("a") + int(c, 16)) for c in f"{n:04x}") + "q"


def insert_docs(corpus_path, n, seed=SEED):
    """`n` new passages for the write cells: copies of the passages with the lowest SHA-256(seed + id), each with a new id `ins-<i>` and its own marker token
    appended to the text. The scored corpus is never altered: the cells write to a copy of the store. Decision, PREREG section 12."""
    heap = []
    for _, i, title, text in iter_corpus(corpus_path):
        h = int(hashlib.sha256(f"{seed}/ins:{i}".encode()).hexdigest()[:16], 16)
        if len(heap) < n:
            heapq.heappush(heap, (-h, i, title, text))
        elif -h > heap[0][0]:
            heapq.heapreplace(heap, (-h, i, title, text))
    rows = sorted(heap, key=lambda t: (-t[0], t[1]))
    return [
        {
            "id": f"ins-{k}",
            "title": t,
            "text": f"{x} {marker(k)}",
            "marker": marker(k),
            "share": share_key(f"ins-{k}", seed),
        }
        for k, (_, _, t, x) in enumerate(rows)
    ]


def alike(a, b):
    """Whether English stemming could give two words the same term: the same first four letters (`y` as `i`: copy, copies), or a word of three letters that starts the other (run, running; die, dying)."""
    a, b = sorted((w.lower().replace("ying", "ie").replace("y", "i") for w in (a, b)), key=len)
    return b.startswith(a[:4]) if len(a) >= 3 else a == b


def change_docs(corpus_path, df, n, seed=SEED):
    """`n` loaded passages for T10 and T11 (mmdbbench#897), by ascending SHA-256(seed/chg:id). Each has `old`, the rarest word of its text (ASCII letters, 4 or more, whitespace
    delimited so every analyzer keeps it whole, not `alike` any title word), and for T10 `text`, the text of another passage (words `alike` `old` removed) with a marker of its own."""
    heap = []
    for _, i, title, text in iter_corpus(corpus_path):
        h = int(hashlib.sha256(f"{seed}/chg:{i}".encode()).hexdigest()[:16], 16)
        if len(heap) < 4 * n:
            heapq.heappush(heap, (-h, i, title, text))
        elif -h > heap[0][0]:
            heapq.heapreplace(heap, (-h, i, title, text))
    rows = [t[1:] for t in sorted(heap, key=lambda t: (-t[0], t[1]))]
    targets, donors = [], []
    for i, title, text in rows:
        if len(targets) < n:
            of_title = tokenize(title)
            words = [
                w
                for w in text.split()
                if len(w) >= 4
                and w.isascii()
                and w.isalpha()
                and w.lower() in df
                and not any(alike(w, t) for t in of_title)
            ]
            if words:
                targets.append((i, title, min(words, key=lambda w: (df[w.lower()], w.lower())).lower()))
                continue
        donors.append(text)
    if len(targets) < n or len(donors) < n:
        raise RuntimeError(
            f"the corpus gives {len(targets)} passages to change and {len(donors)} new texts, {n} needed"
        )
    out = []
    for k, ((i, title, old), new) in enumerate(zip(targets, donors)):
        m = marker(0x8000 + k)  # apart from the markers of the inserted passages
        kept = TOKEN_RE.sub(lambda x: "" if alike(x[0], old) else x[0], new)
        out.append(
            {"id": i, "title": title, "text": f"{kept} {m}", "old": old, "marker": m, "share": share_key(i, seed)}
        )
    return out


# ---------------------------------------------------------------- a synthetic BEIR-shaped root (tests and smoke, never a study input)

_STOP = ["the", "of", "and", "in", "to"]
_SPECIAL = ["café", "naïve", "Zoë", "42", "3d", "foo_bar", "Berlin"]
_PHRASES = [("new", "york"), ("quick", "fox"), ("deep", "sea"), ("old", "town")]


def _vocab(n):
    syl = ["ka", "to", "mi", "re", "su", "no", "la", "vi", "pe", "do", "an", "el"]
    words = []
    for i in range(n):
        w, x = "", i + 1
        while x:
            w += syl[x % len(syl)]
            x //= len(syl)
        words.append(w)
    return words


def _synthetic_docs(n, seed, vocab):
    rng = random.Random(f"{seed}/syn-docs")
    words = vocab + _SPECIAL
    weights = [1.0 / (r + 1) for r in range(len(words))]
    docs = []
    for i in range(n):
        toks = rng.choices(words, weights, k=rng.randint(12, 40)) + rng.choices(_STOP, k=rng.randint(2, 6))
        if rng.random() < 0.4:
            a, b = rng.choice(_PHRASES)
            toks.insert(rng.randrange(len(toks)), f"{a} {b}")
        rng.shuffle(toks)
        text = " ".join(toks)
        text = text[0].upper() + text[1:] + rng.choice([".", "!", "; (see below)"])
        title = " ".join(rng.choices(words, weights, k=rng.randint(1, 3))).title() if rng.random() < 0.8 else ""
        docs.append({"_id": f"d{i:05d}", "title": title, "text": text, "metadata": {}})
    return docs


def _embed(text, dim, seed):
    v = [0.0] * dim
    for t in tokenize(text):
        r = random.Random(f"{seed}/emb/{t}")
        for j in range(dim):
            v[j] += r.uniform(-1, 1)
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def write_synthetic(root, profile="smoke", seed=SEED, n_docs=200, n_queries=12, dim=8):
    """A tiny BEIR-shaped data root with two datasets under the names of the design, `nq` (scored, with vectors for the hybrid class) and `cohere` (unscored).
    The words, the passages and the judgements are made up: the manifest says `synthetic`."""
    vocab = _vocab(150)
    for key, n, scored in (("nq", n_docs, True), ("cohere", n_docs + 50, False)):
        d = os.path.join(root, key)
        os.makedirs(os.path.join(d, "qrels"), exist_ok=True)
        docs = _synthetic_docs(n, seed if key == "nq" else seed + 1, vocab)
        with open(os.path.join(d, CORPUS), "w", encoding="utf-8") as fh:
            for x in docs:
                fh.write(json.dumps(x, ensure_ascii=False) + "\n")
        if not scored:
            continue
        rng = random.Random(f"{seed}/syn-queries")
        qs, qrels = [], []
        for qi in range(n_queries):
            rel = rng.sample(docs, 2)
            toks = dedupe(tokenize(flat_text(rel[0]["title"], rel[0]["text"])))
            text = " ".join(rng.sample(toks, min(len(toks), rng.randint(3, 6))) + [rng.choice(vocab)])
            qs.append({"_id": f"q{qi}", "text": text, "metadata": {}})
            qrels.append((f"q{qi}", rel[0]["_id"], 1))
            qrels.append((f"q{qi}", rel[1]["_id"], 2 if qi % 3 == 0 else 0))
        for xi in range(
            8
        ):  # queries without a judgment: never in the sample, so the queries that choose the search effort of T08 are not among the timed ones
            toks = dedupe(tokenize(flat_text(docs[xi]["title"], docs[xi]["text"])))
            qs.append({"_id": f"x{xi}", "text": " ".join(rng.sample(toks, min(len(toks), 4))), "metadata": {}})
        with open(os.path.join(d, QUERIES), "w", encoding="utf-8") as fh:
            for x in qs:
                fh.write(json.dumps(x, ensure_ascii=False) + "\n")
        with open(os.path.join(d, QRELS), "w", encoding="utf-8") as fh:
            fh.write("query-id\tcorpus-id\tscore\n")
            for q, c, s in qrels:
                fh.write(f"{q}\t{c}\t{s}\n")
        os.makedirs(os.path.join(d, "vectors"), exist_ok=True)
        write_f32(
            os.path.join(d, VECTORS["corpus"]), [_embed(flat_text(x["title"], x["text"]), dim, seed) for x in docs]
        )
        write_f32(os.path.join(d, VECTORS["queries"]), [_embed(x["text"], dim, seed) for x in qs])
    man = write_manifest(root, ["nq", "cohere"], synthetic=True, profile=profile)
    man["vector_dim"] = dim
    with open(os.path.join(root, "inputs.json"), "w") as fh:
        json.dump(man, fh, indent=1, sort_keys=True)
    return man
