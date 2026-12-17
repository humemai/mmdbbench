"""BM25 baseline check of the text lane against the Pyserini anchors of the design (humemai/mmdbbench#338).

Loads one BEIR zip (NQ or HotpotQA, the pinned zips of `datasets/manifest.json`) into Elasticsearch, the engine class of the text lane, with BM25 at k1 0.9 and b 0.4 (Anserini's
setting) and the built-in `english` analyzer (stemming and stop words, the closest in the engine to Anserini's), over one shard so the term statistics are those of one Lucene index.
It runs the test queries of `qrels/test.tsv`, writes a TREC run file (top 100), and computes nDCG@10 and recall@100 as `pytrec_eval` does for BEIR (linear gain, log2 discount, the ideal
ranking from all judgements; recall over the judged relevant documents). The two figures are set against the published Pyserini BM25 flat and multifield baselines of
`docs/next-design.md` 3.7. The anchors are context, not a threshold: the check fails only when nDCG@10 is more than `--tolerance` (0.05) away from the flat anchor, which means a broken
harness or loader, not a tokenizer difference.

    uv run --no-project python -I experiments/tools/check_bm25_anchors.py --zip nq.zip --dataset nq --es http://127.0.0.1:9200 --out DIR [--limit-docs N]
"""

import argparse
import json
import math
import os
import sys
import time
import urllib.request
import zipfile

ANCHORS = {  # Pyserini BM25 of the design: (nDCG@10, recall@100)
    "nq": {"flat": (0.305, 0.751), "multifield": (0.329, 0.760)},
    "hotpotqa": {"flat": (0.633, 0.796), "multifield": (0.603, 0.740)},
}
INDEX = "bm25-anchor"


def read_zip(path, dataset, limit_docs=None):
    """(corpus iterator of (id, title, text), queries {id: text}, qrels {qid: {docid: rel}}) of the test split."""
    z = zipfile.ZipFile(path)
    root = [n for n in z.namelist() if n.endswith("/corpus.jsonl") or n == "corpus.jsonl"][0][: -len("corpus.jsonl")]
    qrels = {}
    with z.open(root + "qrels/test.tsv") as f:
        next(f)
        for line in f:
            q, d, r = line.decode("utf-8").rstrip("\n").split("\t")
            qrels.setdefault(q, {})[d] = int(r)
    queries = {}
    with z.open(root + "queries.jsonl") as f:
        for line in f:
            o = json.loads(line)
            if o["_id"] in qrels:
                queries[o["_id"]] = o["text"]

    def corpus():
        with z.open(root + "corpus.jsonl") as f:
            for i, line in enumerate(f):
                if limit_docs is not None and i >= limit_docs:
                    return
                o = json.loads(line)
                yield o["_id"], o.get("title", ""), o.get("text", "")

    return corpus(), queries, qrels


def ndcg_at(ranked, rels, k=10):
    """trec_eval ndcg_cut: gain = the relevance level, discount 1 / log2(rank + 1), ideal from all judged documents."""
    dcg = sum(rels.get(d, 0) / math.log2(i + 2) for i, d in enumerate(ranked[:k]))
    ideal = sorted((r for r in rels.values() if r > 0), reverse=True)[:k]
    idcg = sum(r / math.log2(i + 2) for i, r in enumerate(ideal))
    return dcg / idcg if idcg > 0 else 0.0


def recall_at(ranked, rels, k=100):
    rel = {d for d, r in rels.items() if r > 0}
    return len(rel & set(ranked[:k])) / len(rel) if rel else 0.0


def evaluate(run, qrels):
    """Means over the queries of `qrels`; a query with no result counts as 0."""
    n = len(qrels)
    return (
        sum(ndcg_at(run.get(q, []), r) for q, r in qrels.items()) / n,
        sum(recall_at(run.get(q, []), r) for q, r in qrels.items()) / n,
    )


def settings(k1, b, multifield):
    props = (
        {"title": {"type": "text", "analyzer": "english"}, "text": {"type": "text", "analyzer": "english"}}
        if multifield
        else {"contents": {"type": "text", "analyzer": "english"}}
    )
    return {
        "settings": {
            "number_of_shards": 1,
            "number_of_replicas": 0,
            "refresh_interval": "-1",
            "similarity": {"default": {"type": "BM25", "k1": k1, "b": b}},
        },
        "mappings": {"properties": props},
    }


def doc_of(title, text, multifield):
    return (
        {"title": title, "text": text} if multifield else {"contents": (title + " " + text).strip()}
    )  # Pyserini's flat index holds title and text as one field


def query_body(text, multifield):
    if multifield:
        return {
            "size": 100,
            "_source": False,
            "query": {"multi_match": {"query": text, "fields": ["title", "text"], "type": "most_fields"}},
        }
    return {"size": 100, "_source": False, "query": {"match": {"contents": {"query": text}}}}


def call(es, method, path, body=None, ndjson=False):
    data = body if isinstance(body, bytes) else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(
        es + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/x-ndjson" if ndjson else "application/json"},
    )
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())


def ranking_of(qid, resp):
    """The ranked ids of one _msearch response item. An item with an error, `timed_out: true` or failed shards carries partial or empty hits: scoring it as a complete
    ranking could leave the average within the tolerance and print OK, so it ends the run and names the query. A complete search with no hits is accepted."""
    if resp.get("error") or resp.get("timed_out") or (resp.get("_shards") or {}).get("failed"):
        raise SystemExit(
            f"incomplete search for query {qid}: error={resp.get('error')!r} timed_out={resp.get('timed_out')!r} shards={resp.get('_shards')!r}"
        )
    return [h["_id"] for h in resp["hits"]["hits"]]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", required=True)
    ap.add_argument("--dataset", required=True, choices=sorted(ANCHORS))
    ap.add_argument("--es", default="http://127.0.0.1:9200")
    ap.add_argument("--out", required=True)
    ap.add_argument("--k1", type=float, default=0.9)
    ap.add_argument("--b", type=float, default=0.4)
    ap.add_argument("--fields", choices=["flat", "multifield"], default="flat")
    ap.add_argument("--tolerance", type=float, default=0.05)
    ap.add_argument(
        "--limit-docs",
        type=int,
        default=None,
        help="load only the first N passages (a smoke run; the anchors do not apply and are not compared)",
    )
    a = ap.parse_args(argv)
    multi = a.fields == "multifield"
    os.makedirs(a.out, exist_ok=True)
    corpus, queries, qrels = read_zip(a.zip, a.dataset, a.limit_docs)
    try:
        call(a.es, "DELETE", "/" + INDEX)
    except Exception:  # noqa: BLE001 - no index yet
        pass
    call(a.es, "PUT", "/" + INDEX, settings(a.k1, a.b, multi))
    t0, n, buf = time.time(), 0, []

    def flush():
        r = call(a.es, "POST", "/_bulk", "".join(buf).encode(), ndjson=True)
        if r.get("errors"):
            raise SystemExit("bulk errors: " + json.dumps([i for i in r["items"] if "error" in i["index"]][:2]))
        buf.clear()

    for did, title, text in corpus:
        buf.append(
            json.dumps({"index": {"_index": INDEX, "_id": did}}) + "\n" + json.dumps(doc_of(title, text, multi)) + "\n"
        )
        n += 1
        if len(buf) >= 2000:
            flush()
            if n % 200000 == 0:
                print(f"indexed {n} passages, {time.time() - t0:.0f} s", flush=True)
    if buf:
        flush()
    call(a.es, "POST", f"/{INDEX}/_refresh")
    t_index = time.time() - t0
    run, t1 = {}, time.time()
    ids = list(queries)
    for i in range(0, len(ids), 100):
        chunk = ids[i : i + 100]
        lines = "".join(
            json.dumps({"index": INDEX}) + "\n" + json.dumps(query_body(queries[q], multi)) + "\n" for q in chunk
        )
        for q, r in zip(chunk, call(a.es, "POST", "/_msearch", lines.encode(), ndjson=True)["responses"]):
            run[q] = ranking_of(q, r)
    with open(os.path.join(a.out, f"run-{a.dataset}-{a.fields}.trec"), "w", encoding="utf-8") as f:
        for q, docs in run.items():
            for rank, d in enumerate(docs):
                f.write(f"{q} Q0 {d} {rank + 1} {100 - rank} bm25-{a.fields}\n")
    ndcg, rec = evaluate(run, qrels)
    anchor = ANCHORS[a.dataset][a.fields]
    res = {
        "dataset": a.dataset,
        "fields": a.fields,
        "k1": a.k1,
        "b": a.b,
        "passages": n,
        "queries": len(qrels),
        "ndcg_at_10": round(ndcg, 4),
        "recall_at_100": round(rec, 4),
        "anchor_ndcg_at_10": anchor[0],
        "anchor_recall_at_100": anchor[1],
        "delta_ndcg_at_10": round(ndcg - anchor[0], 4),
        "delta_recall_at_100": round(rec - anchor[1], 4),
        "index_seconds": round(t_index),
        "query_seconds": round(time.time() - t1),
        "es_version": call(a.es, "GET", "/")["version"]["number"],
    }
    with open(os.path.join(a.out, "result.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res, indent=1))
    if a.limit_docs is not None:
        print("smoke run: the anchors are not compared")
        return 0
    if abs(res["delta_ndcg_at_10"]) > a.tolerance:
        print(
            f"FAIL: nDCG@10 {res['ndcg_at_10']} is more than {a.tolerance} from the anchor {anchor[0]}: the loader or the harness is broken, not only the tokenizer"
        )
        return 1
    print("OK: within the tolerance of the anchor (the anchors are context, not a threshold)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
