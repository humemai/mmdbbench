"""Converter of the BGE-base-en-v1.5 vectors of BEIR NQ to the layout of the hybrid class T08 (humemai/mmdbbench#887).

Passages: Pyserini's prebuilt Faiss flat index `beir-v1.0.0-nq.bge-base-en-v1.5` (a tar.gz with `index`, an IndexFlatIP file, and `docid`). It is read with
numpy (no faiss): the 45-byte header is checked, the vectors are a memmap. Rows are matched to `corpus.jsonl` by id; a missing or extra id fails.
Queries: not published anywhere; every query of `queries.jsonl` is encoded on CPU with `BAAI/bge-base-en-v1.5` at a pinned revision, with the instruction,
CLS vector and L2 normalisation of Anserini's own `BgeBaseEn15Encoder`. The last step is exact search over all queries, scored with the harness's own
`evaluate`, which must agree with Anserini's published figures within 0.005.

Outputs, in a new folder `--out` (nothing that an existing kit reads is touched): vectors/corpus.f32, vectors/queries.f32, provenance.json.
Usage: nq_vectors.py convert --beir-dir D --out O --work W [--threads 3]    nq_vectors.py smoke --work W    (tiny synthetic data, fake encoder)
"""

import argparse
import hashlib
import json
import os
import struct
import sys
import tarfile
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
import text_search_data as tsd  # noqa: E402

DIM = 768
SOURCE = {
    "name": "beir-v1.0.0-nq.bge-base-en-v1.5",
    "url": "https://rgw.cs.uwaterloo.ca/pyserini/indexes/faiss/faiss-flat.beir-v1.0.0-nq.bge-base-en-v1.5.20240107.tar.gz",
    "md5": "b738bbbe7ca36532f25189b776d4e153",
    "size": 7630355859,
    "metadata": "https://github.com/castorini/prebuilt-indexes/blob/main/faiss/beir-faiss.json",
}
MODEL = {"id": "BAAI/bge-base-en-v1.5", "revision": "a5beb1e3e68b9ab74eb54cfd186867f64f240e1a"}
# Anserini's BgeBaseEn15Encoder: CLS, the instruction and the query, SEP, at most 512 tokens, the CLS vector of last_hidden_state, normalised
INSTRUCTION = "Represent this sentence for searching relevant passages: "
MAX_LEN = 512
# the figures Anserini publishes for this index on BEIR NQ (flat, ONNX query encoder, -removeQuery)
REFERENCE = {
    "page": "https://github.com/castorini/anserini/blob/master/docs/reproduce/from-document-collection/beir-v1.0.0-nq.bge-base-en-v1.5.parquet.flat.onnx.md",
    "ndcg_cut_10": 0.5415,
    "recall_100": 0.9414,
}
TOLERANCE = 0.005
NORM_TOL = 1e-3
HEADER = struct.Struct(
    "<4siqqqBiQ"
)  # fourcc, d, ntotal, two dummies, is_trained, metric_type, number of floats (faiss IndexFlatCodes, 45 bytes)


class Fail(Exception):
    """A check of the converter failed: the message says which and why; nothing is guessed."""


def sha256_file(path, chunk=1 << 24):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def md5_file(path, chunk=1 << 24):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def download(url, dest, size, md5):
    """Resumable download by range requests into `dest.part`; the size and the MD5 are checked on the `.part` and only then is it moved to `dest`
    (a wrong file is removed, so a retry downloads again)."""
    if os.path.exists(dest):
        if os.path.getsize(dest) != size or md5_file(dest) != md5:
            raise Fail(
                f"{dest}: size or md5 differ from the published ones ({size} bytes, {md5}); remove it to download again"
            )
        return dest
    part = dest + ".part"
    while True:
        done = os.path.getsize(part) if os.path.exists(part) else 0
        if done > size:
            os.remove(part)
            raise Fail(f"{part} was larger than the published size {size}; removed, run again")
        if done == size:
            break
        req = urllib.request.Request(url, headers={"Range": f"bytes={done}-"} if done else {})
        with urllib.request.urlopen(req, timeout=120) as resp, open(part, "ab") as out:
            if done and resp.status != 206:
                raise Fail(f"the server ignored the range request for {url}")
            for b in iter(lambda: resp.read(1 << 22), b""):
                out.write(b)
    got = md5_file(part)
    if got != md5:
        os.remove(part)
        raise Fail(f"{part}: md5 {got}, the published md5 is {md5}; removed, run again")
    os.replace(part, dest)
    return dest


def extract_members(tar_path, work):
    """`index` and `docid` of the tarball into `work` (streamed; only those two names, by basename), with the SHA-256 of each."""
    want = {"index": None, "docid": None}
    out = {}
    with tarfile.open(tar_path, "r|gz") as tf:
        for m in tf:
            base = os.path.basename(m.name)
            if not m.isfile() or base not in want:
                continue
            if want[base] is not None:
                raise Fail(f"the tarball has two members named {base}")
            dest = os.path.join(work, base)
            h = hashlib.sha256()
            with open(dest + ".part", "wb") as o:
                src = tf.extractfile(m)
                for b in iter(lambda: src.read(1 << 24), b""):
                    o.write(b)
                    h.update(b)
            os.replace(dest + ".part", dest)
            want[base] = dest
            out[base] = {"path": dest, "bytes": m.size, "sha256": h.hexdigest()}
    for k, v in want.items():
        if v is None:
            raise Fail(f"the tarball has no member named {k} (found nothing to read the vectors or the ids from)")
    return out


def open_flat_index(path, dim=DIM):
    """(memmap of shape (ntotal, dim), ntotal) of a Faiss IndexFlatIP file; anything else than the layout seen in the published file fails."""
    size = os.path.getsize(path)
    if size < HEADER.size:
        raise Fail(f"{path}: {size} bytes, shorter than the Faiss header")
    with open(path, "rb") as fh:
        magic, d, n, _d1, _d2, trained, metric, nfloat = HEADER.unpack(fh.read(HEADER.size))
    if magic != b"IxFI":
        raise Fail(
            f"{path}: the Faiss type tag is {magic!r}, expected b'IxFI' (IndexFlatIP); this converter reads nothing else"
        )
    if d != dim:
        raise Fail(f"{path}: dimension {d}, expected {dim}")
    if metric != 0:
        raise Fail(f"{path}: metric type {metric}, expected 0 (inner product)")
    if not trained:
        raise Fail(f"{path}: the index says it is not trained")
    if nfloat != n * d:
        raise Fail(f"{path}: the vector count says {nfloat} floats, the header says {n} x {d}")
    if size != HEADER.size + 4 * nfloat:
        raise Fail(f"{path}: {size} bytes, a header and {nfloat} floats make {HEADER.size + 4 * nfloat}")
    return np.memmap(path, dtype="<f4", mode="r", offset=HEADER.size, shape=(n, d)), n


def read_docids(path, ntotal):
    ids = []
    with open(path, encoding="utf-8") as fh:
        for ln in fh:
            ln = ln.rstrip("\r\n")
            if ln != "":
                ids.append(ln)
    if len(ids) != ntotal:
        raise Fail(f"{path}: {len(ids)} ids for {ntotal} vectors")
    if len(set(ids)) != len(ids):
        raise Fail(f"{path}: repeated ids")
    return ids


def match_ids(corpus_ids, docids):
    """Row of the source for every passage of the harness corpus, in corpus order; a missing or extra id fails with a count and examples."""
    row = {d: i for i, d in enumerate(docids)}
    if len(set(corpus_ids)) != len(corpus_ids):
        raise Fail("the harness corpus has repeated ids")
    missing = [d for d in corpus_ids if d not in row]
    cset = set(corpus_ids)
    extra = [d for d in docids if d not in cset]
    if missing or extra:
        raise Fail(
            f"ids differ: {len(missing)} of the corpus are not in the index (e.g. {missing[:3]}), {len(extra)} of the index are not in the corpus (e.g. {extra[:3]})"
        )
    return np.fromiter((row[d] for d in corpus_ids), dtype=np.int64, count=len(corpus_ids))


def write_corpus(src, order, out_path, chunk=65536):
    """vectors/corpus.f32 in corpus order from the memmap, in constant memory; returns the smallest and largest norm."""
    n = len(order)
    dst = np.memmap(out_path + ".part", dtype="<f4", mode="w+", shape=(n, src.shape[1]))
    lo, hi = np.inf, 0.0
    for i in range(0, n, chunk):
        block = np.asarray(src[order[i : i + chunk]], dtype=np.float32)
        nr = np.linalg.norm(block, axis=1)
        lo, hi = min(lo, float(nr.min())), max(hi, float(nr.max()))
        dst[i : i + chunk] = block
    dst.flush()
    del dst
    if lo < 1 - NORM_TOL or hi > 1 + NORM_TOL:
        raise Fail(f"passage norms are not 1 within {NORM_TOL}: smallest {lo}, largest {hi}")
    os.replace(out_path + ".part", out_path)
    return lo, hi


def encode_bge(texts, threads, batch=32):
    """The real query encoder (CPU): BGE-base-en-v1.5 at the pinned revision, instruction + query, CLS vector, L2 normalised. Needs torch and transformers."""
    import torch
    from transformers import AutoModel, AutoTokenizer

    torch.set_num_threads(threads)
    tok = AutoTokenizer.from_pretrained(MODEL["id"], revision=MODEL["revision"])
    model = AutoModel.from_pretrained(MODEL["id"], revision=MODEL["revision"]).eval()
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    out = np.zeros((len(texts), DIM), dtype=np.float32)
    with torch.inference_mode():
        for s in range(0, len(order), batch):
            idx = order[s : s + batch]
            enc = tok(
                [INSTRUCTION + texts[i] for i in idx],
                padding=True,
                truncation=True,
                max_length=MAX_LEN,
                return_tensors="pt",
            )
            cls = model(**enc).last_hidden_state[:, 0]
            cls = torch.nn.functional.normalize(cls, dim=-1)
            out[idx] = cls.numpy()
    return out


def write_queries(vecs, n, out_path):
    if vecs.shape != (n, DIM):
        raise Fail(f"the encoder returned {vecs.shape}, expected {(n, DIM)}")
    nr = np.linalg.norm(vecs, axis=1)
    if not np.isfinite(nr).all():
        raise Fail(f"{int((~np.isfinite(nr)).sum())} query vectors are not finite")
    if float(nr.min()) < 1 - NORM_TOL or float(nr.max()) > 1 + NORM_TOL:
        raise Fail(f"query norms are not 1 within {NORM_TOL}: smallest {float(nr.min())}, largest {float(nr.max())}")
    np.ascontiguousarray(vecs, dtype="<f4").tofile(out_path + ".part")
    os.replace(out_path + ".part", out_path)
    return float(nr.min()), float(nr.max())


def exact_top(qvecs, corpus_f32, n, k, chunk=20000):
    """Exact inner-product top k of every query over the corpus file: (indices, scores), rows by descending score; constant memory."""
    mm = np.memmap(corpus_f32, dtype="<f4", mode="r", shape=(n, qvecs.shape[1]))
    best_s = np.full((len(qvecs), k), -np.inf, dtype=np.float32)
    best_i = np.full((len(qvecs), k), -1, dtype=np.int64)
    for s in range(0, n, chunk):
        sc = qvecs @ np.asarray(mm[s : s + chunk]).T
        cand_s = np.concatenate([best_s, sc], axis=1)
        cand_i = np.concatenate([best_i, np.broadcast_to(np.arange(s, s + sc.shape[1]), sc.shape)], axis=1)
        top = np.argpartition(-cand_s, k - 1, axis=1)[:, :k]
        best_s = np.take_along_axis(cand_s, top, axis=1)
        best_i = np.take_along_axis(cand_i, top, axis=1)
    o = np.argsort(-best_s, axis=1, kind="stable")
    return np.take_along_axis(best_i, o, axis=1), np.take_along_axis(best_s, o, axis=1)


def sanity(corpus_f32, query_f32, corpus_ids, qids, qrels, reference=REFERENCE, tolerance=TOLERANCE):
    """nDCG@10 and recall@100 with the harness's own `evaluate` over the judged queries, an exact search, a hit whose id equals the query id dropped
    (Anserini's -removeQuery); fails when either differs from the published figure by more than `tolerance`."""
    n = len(corpus_ids)
    q = np.fromfile(query_f32, dtype="<f4").reshape(-1, DIM)
    idx, _ = exact_top(q, corpus_f32, n, 101)
    run = {}
    for qi, qid in enumerate(qids):
        ranked = [corpus_ids[j] for j in idx[qi] if corpus_ids[j] != qid]
        run[qid] = ranked[:100]
    res = tsd.evaluate(run, qrels)
    got = {"ndcg_cut_10": res["ndcg_cut_10"], "recall_100": res["recall_100"], "queries": res["queries"]}
    bad = [m for m in ("ndcg_cut_10", "recall_100") if abs(got[m] - reference[m]) > tolerance]
    return got, bad


def convert(
    beir_dir,
    out_dir,
    work,
    threads,
    encoder=None,
    source=SOURCE,
    tarball=None,
    reference=REFERENCE,
    tolerance=TOLERANCE,
):
    t0 = time.time()
    os.makedirs(work, exist_ok=True)
    for rel in (tsd.VECTORS["corpus"], tsd.VECTORS["queries"], "provenance.json"):
        if os.path.exists(os.path.join(out_dir, rel)):
            raise Fail(f"{os.path.join(out_dir, rel)} exists: one folder holds one conversion, use a new --out")
    os.makedirs(os.path.join(out_dir, "vectors"), exist_ok=True)
    corpus_path = os.path.join(beir_dir, tsd.CORPUS)
    queries_path = os.path.join(beir_dir, tsd.QUERIES)
    qrels_path = os.path.join(beir_dir, tsd.QRELS)
    tar_path = tarball or download(
        source["url"], os.path.join(work, os.path.basename(source["url"])), source["size"], source["md5"]
    )
    if tarball:
        if md5_file(tar_path) != source["md5"] or os.path.getsize(tar_path) != source["size"]:
            raise Fail(f"{tar_path}: size or md5 differ from the published ones")
    tar_sha = sha256_file(tar_path)
    members = extract_members(tar_path, work)
    src, ntotal = open_flat_index(members["index"]["path"])
    docids = read_docids(members["docid"]["path"], ntotal)
    corpus_ids = [i for _, i, _t, _x in tsd.iter_corpus(corpus_path)]
    order = match_ids(corpus_ids, docids)
    queries = tsd.read_queries(queries_path)
    out_c = os.path.join(out_dir, tsd.VECTORS["corpus"])
    out_q = os.path.join(out_dir, tsd.VECTORS["queries"])
    cn = write_corpus(src, order, out_c)
    del src
    vecs = (encoder or (lambda texts: encode_bge(texts, threads)))([t for _i, t in queries])
    qn = write_queries(np.asarray(vecs, dtype=np.float32), len(queries), out_q)
    qrels = tsd.read_qrels(qrels_path)
    got, bad = sanity(out_c, out_q, corpus_ids, [i for i, _t in queries], qrels, reference, tolerance)
    prov = {
        "generator": "nq_vectors.py/1",
        "source": dict(
            source,
            tarball_sha256=tar_sha,
            members={k: {"bytes": v["bytes"], "sha256": v["sha256"]} for k, v in members.items()},
        ),
        "queries_encoder": dict(
            MODEL,
            instruction=INSTRUCTION,
            pooling="cls",
            normalised=True,
            max_length=MAX_LEN,
            threads=threads,
            device="cpu",
            versions=_versions(),
        ),
        "inputs": {
            k: {"path": os.path.relpath(p, beir_dir), "sha256": sha256_file(p)}
            for k, p in (("corpus", corpus_path), ("queries", queries_path), ("qrels", qrels_path))
        },
        "outputs": {
            "corpus": {
                "file": tsd.VECTORS["corpus"],
                "rows": len(corpus_ids),
                "dim": DIM,
                "bytes": os.path.getsize(out_c),
                "sha256": sha256_file(out_c),
                "norm_min": cn[0],
                "norm_max": cn[1],
            },
            "queries": {
                "file": tsd.VECTORS["queries"],
                "rows": len(queries),
                "dim": DIM,
                "bytes": os.path.getsize(out_q),
                "sha256": sha256_file(out_q),
                "norm_min": qn[0],
                "norm_max": qn[1],
            },
        },
        "sanity": {"reference": reference, "tolerance": tolerance, "measured": got, "failed": bad, "removeQuery": True},
        "seconds": round(time.time() - t0, 1),
    }
    with open(os.path.join(out_dir, "provenance.json"), "w") as fh:
        json.dump(prov, fh, indent=1, sort_keys=True)
    if bad:
        raise Fail(
            f"sanity check failed for {bad}: measured {got}, published {{{', '.join(f'{m}: {reference[m]}' for m in bad)}}}, tolerance {tolerance}"
        )
    return prov


def _versions():
    out = {"numpy": np.__version__}
    for m in ("torch", "transformers"):
        try:
            out[m] = __import__(m).__version__
        except ImportError:
            out[m] = None
    return out


# ---------------------------------------------------------------- synthetic fixture (tests and the kit's smoke label)


def write_fake_tarball(path, ids, vecs, shuffle_seed=0, top="faiss-flat.fake"):
    """A tar.gz shaped like the published one (`<top>/index` as IndexFlatIP, `<top>/docid`), with the ids in a shuffled order."""
    import io
    import random

    n, d = vecs.shape
    perm = list(range(n))
    random.Random(shuffle_seed).shuffle(perm)
    body = (
        HEADER.pack(b"IxFI", d, n, 1048576, 1048576, 1, 0, n * d)
        + np.ascontiguousarray(vecs[perm], dtype="<f4").tobytes()
    )
    docid = ("\n".join(ids[i] for i in perm) + "\n").encode()
    with tarfile.open(path, "w:gz") as tf:
        di = tarfile.TarInfo(top)
        di.type = tarfile.DIRTYPE
        tf.addfile(di)
        for name, data in (("index", body), ("docid", docid)):
            ti = tarfile.TarInfo(f"{top}/{name}")
            ti.size = len(data)
            tf.addfile(ti, io.BytesIO(data))


def synthetic(root, n_docs=300, n_queries=20, seed=1):
    """Unit-norm random vectors of dimension 768 and a BEIR-shaped folder where query i judges the passage whose vector is its own (so the metrics are 1)."""
    rng = np.random.default_rng(seed)
    v = rng.standard_normal((n_docs, DIM)).astype(np.float32)
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    ids = [f"d{i}" for i in range(n_docs)]
    os.makedirs(os.path.join(root, "qrels"), exist_ok=True)
    with open(os.path.join(root, tsd.CORPUS), "w") as fh:
        for i in ids:
            fh.write(json.dumps({"_id": i, "title": "t " + i, "text": "text of " + i}) + "\n")
    with open(os.path.join(root, tsd.QUERIES), "w") as fh:
        for j in range(n_queries):
            fh.write(json.dumps({"_id": f"q{j}", "text": f"question {j}"}) + "\n")
    with open(os.path.join(root, tsd.QRELS), "w") as fh:
        fh.write("query-id\tcorpus-id\tscore\n")
        for j in range(n_queries):
            fh.write(f"q{j}\td{j}\t1\n")
    qv = v[:n_queries].copy()

    def encoder(texts):
        assert len(texts) == n_queries
        return qv

    return ids, v, encoder


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("convert")
    c.add_argument("--beir-dir", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--work", required=True)
    c.add_argument("--threads", type=int, default=3)
    c.add_argument("--tarball", help="a tarball already on disk (its size and md5 are still checked)")
    s = sub.add_parser("smoke", help="tiny synthetic data, a fake encoder, no download, no model")
    s.add_argument("--work", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "smoke":
            root = os.path.join(a.work, "beir")
            ids, v, enc = synthetic(root)
            tb = os.path.join(a.work, "fake.tar.gz")
            write_fake_tarball(tb, ids, v)
            src = dict(SOURCE, md5=md5_file(tb), size=os.path.getsize(tb), url="synthetic")
            ref = {"page": "synthetic", "ndcg_cut_10": 1.0, "recall_100": 1.0}
            prov = convert(
                root,
                os.path.join(a.work, "out"),
                os.path.join(a.work, "w"),
                1,
                encoder=enc,
                source=src,
                tarball=tb,
                reference=ref,
            )
        else:
            prov = convert(a.beir_dir, a.out, a.work, a.threads, tarball=a.tarball)
    except Fail as e:
        print(f"FAIL {e}", file=sys.stderr)
        return 1
    print(json.dumps({"sanity": prov["sanity"]["measured"], "outputs": prov["outputs"]}, indent=1))
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
