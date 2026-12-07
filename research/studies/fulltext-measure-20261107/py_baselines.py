#!/usr/bin/env python3
# REMOVE WHEN: the fulltext-measure-20261107 study is reported or dropped. WRITTEN 2026-11-07, NOT RUN. Group a and e baselines: SQLite FTS5 bm25() and Tantivy, same row format as Rel.java.
#   uv run --no-project --with tantivy==0.27.0 python -I py_baselines.py a   <fts5|tantivy> <std|en> <dsDir> <ds> <outDir> <sizes csv> <passes> <maxQ> <docLimit> <workDir>
#   uv run --no-project --with tantivy==0.27.0 python -I py_baselines.py mem <fts5|tantivy> <std|en> <dsDir> <ds> <outDir> <docLimit> <workDir>
#   python -I py_baselines.py check        (prints sqlite version and whether the FTS5 module is compiled in; exit 1 when it is not)
# std = FTS5 tokenizer unicode61 / Tantivy tokenizer "default" (no stemming, no stop words). en = FTS5 "porter unicode61" / Tantivy "en_stem" (Snowball English stemmer; no stop words in either: stated in the README).
import json
import math
import os
import re
import resource
import shutil
import sqlite3
import sys
import time

TOK = re.compile(r"[^\W_]+", re.UNICODE)  # alphanumeric runs: what unicode61 and Tantivy's SimpleTokenizer split on


def q_tokens(raw):
    return TOK.findall(raw.lower())


def corpus(ds_dir, limit):
    out = []
    with open(os.path.join(ds_dir, "corpus.jsonl"), encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            n = json.loads(line)
            title, text = n.get("title") or "", n.get("text") or ""
            out.append((n["_id"], (title + " " + text) if title else text))
            if 0 < limit <= len(out):
                break
    return out


def qrels(ds_dir):
    q = {}
    with open(os.path.join(ds_dir, "qrels", "test.tsv"), encoding="utf-8") as f:
        next(f)
        for line in f:
            if line.strip():
                a = line.rstrip("\n").split("\t")
                q.setdefault(a[0], {})[a[1]] = int(a[2])
    return q


def queries(ds_dir, qr, max_q):
    out = {}
    with open(os.path.join(ds_dir, "queries.jsonl"), encoding="utf-8") as f:
        for line in f:
            if line.strip():
                n = json.loads(line)
                if n["_id"] in qr:
                    out[n["_id"]] = n["text"]
                    if 0 < max_q <= len(out):
                        break
    return out


def dir_bytes(p):
    if os.path.isfile(p):
        return os.path.getsize(p)
    t = 0
    for r, _, fs in os.walk(p):
        for x in fs:
            t += os.path.getsize(os.path.join(r, x))
    return t


def pct(sorted_vals, p):
    if not sorted_vals:
        return float("nan")
    i = math.ceil(p * len(sorted_vals)) - 1
    return sorted_vals[max(0, min(len(sorted_vals) - 1, i))]


class Fts5:
    def __init__(self, work, analyzer):
        self.path = os.path.join(work, "fts5.db")
        for s in ("", "-wal", "-shm"):
            if os.path.exists(self.path + s):
                os.remove(self.path + s)
        self.tok = "porter unicode61" if analyzer == "en" else "unicode61"
        self.db = sqlite3.connect(self.path)

    def load(self, docs):
        self.db.execute(f"CREATE VIRTUAL TABLE docs USING fts5(did UNINDEXED, contents, tokenize='{self.tok}')")
        with self.db:
            self.db.executemany("INSERT INTO docs(did, contents) VALUES (?, ?)", docs)
        with self.db:
            self.db.execute("INSERT INTO docs(docs) VALUES ('optimize')")

    def search(self, raw, k):
        toks = q_tokens(raw)
        if not toks:
            return []
        m = " OR ".join('"' + t.replace('"', '""') + '"' for t in toks)
        rows = self.db.execute("SELECT did, bm25(docs) AS b FROM docs WHERE docs MATCH ? ORDER BY b LIMIT ?", (m, k)).fetchall()
        return [(r[0], -r[1]) for r in rows]  # bm25() is lower = better: negate so that higher = better like the other engines

    def bytes(self):
        self.db.commit()
        return dir_bytes(self.path)

    def close(self):
        self.db.close()


class Tantivy:
    def __init__(self, work, analyzer):
        import tantivy
        self.t = tantivy
        self.path = os.path.join(work, "tantivy")
        shutil.rmtree(self.path, ignore_errors=True)
        os.makedirs(self.path)
        sb = tantivy.SchemaBuilder()
        sb.add_text_field("did", stored=True, tokenizer_name="raw")
        sb.add_text_field("contents", stored=False, tokenizer_name="en_stem" if analyzer == "en" else "default")
        self.index = tantivy.Index(sb.build(), path=self.path)

    def load(self, docs):
        w = self.index.writer(heap_size=64_000_000, num_threads=1)
        for did, text in docs:
            w.add_document(self.t.Document(did=did, contents=text))
        w.commit()
        w.wait_merging_threads()
        self.index.reload()
        self.searcher = self.index.searcher()

    def search(self, raw, k):
        toks = q_tokens(raw)
        if not toks:
            return []
        q = self.index.parse_query(" ".join(toks), ["contents"])  # default operator OR
        res = self.searcher.search(q, k)
        return [(self.searcher.doc(addr)["did"][0], score) for score, addr in res.hits]

    def bytes(self):
        return dir_bytes(self.path)

    def close(self):
        pass


def make(engine, work, analyzer):
    os.makedirs(work, exist_ok=True)
    return Fts5(work, analyzer) if engine == "fts5" else Tantivy(work, analyzer)


def emit(rows, obj):
    line = json.dumps(obj)
    print(line, flush=True)
    with open(rows, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def run_a(a):
    engine, an, ds_dir, ds, out, sizes, passes, max_q, doc_limit, work = a[0], a[1], a[2], a[3], a[4], a[5].split(","), int(a[6]), int(a[7]), int(a[8]), a[9]
    os.makedirs(os.path.join(out, "runs"), exist_ok=True)
    rows = os.path.join(out, "rows.jsonl")
    docs_all = corpus(ds_dir, doc_limit)
    qr = qrels(ds_dir)
    qs = queries(ds_dir, qr, max_q)
    tag = "dry" if doc_limit > 0 else "full"
    done_full = False
    if engine == "fts5":
        emit(rows, {"part": "a-meta", "engine": engine, "analyzer": an, "dataset": ds, "sqlite_version": sqlite3.sqlite_version, "tokenizer": "porter unicode61" if an == "en" else "unicode61"})
    else:
        import tantivy
        emit(rows, {"part": "a-meta", "engine": engine, "analyzer": an, "dataset": ds, "tantivy_module": getattr(tantivy, "__version__", "n/a")})
    for sz in sizes:
        n = len(docs_all) if sz == "full" else int(sz)
        if n > len(docs_all):
            emit(rows, {"part": "a-skip", "engine": engine, "analyzer": an, "dataset": ds, "n_docs_asked": n, "corpus_size": len(docs_all), "reason": "subsample larger than corpus"})
            continue
        full = n == len(docs_all)
        if full and done_full:
            continue
        done_full |= full
        e = make(engine, os.path.join(work, f"{engine}-{an}-{ds}-{n}"), an)
        try:
            t0 = time.perf_counter()
            e.load(docs_all[:n])
            emit(rows, {"part": "a-build", "engine": engine, "analyzer": an, "dataset": ds, "n_docs": n, "build_ms": (time.perf_counter() - t0) * 1000, "disk_bytes": e.bytes()})
            if full:
                with open(os.path.join(out, "runs", f"{engine}-{an}-{ds}-{tag}.tsv"), "w", encoding="utf-8") as f:
                    for qid, text in qs.items():
                        for rank, (did, sc) in enumerate(e.search(text, 100), 1):
                            f.write(f"{qid}\t{did}\t{rank}\t{sc!r}\n")
            for _ in range(2):
                for text in qs.values():
                    e.search(text, 10)
            ms = []
            for _ in range(passes):
                for text in qs.values():
                    s = time.perf_counter_ns()
                    e.search(text, 10)
                    ms.append((time.perf_counter_ns() - s) / 1e6)
            so = sorted(ms)
            emit(rows, {"part": "a-lat", "engine": engine, "analyzer": an, "dataset": ds, "tag": tag, "n_docs": n, "k": 10, "variant": 1, "threads": 1, "samples": len(ms),
                        "p50_ms": pct(so, 0.5), "p99_ms": pct(so, 0.99), "mean_ms": sum(ms) / len(ms) if ms else float("nan"), "max_ms": so[-1] if so else float("nan")})
        finally:
            e.close()
            shutil.rmtree(os.path.join(work, f"{engine}-{an}-{ds}-{n}"), ignore_errors=True)


def run_mem(a):
    engine, an, ds_dir, ds, out, doc_limit, work = a[0], a[1], a[2], a[3], a[4], int(a[5]), a[6]
    os.makedirs(out, exist_ok=True)
    docs = corpus(ds_dir, doc_limit)
    wd = os.path.join(work, f"mem-{engine}-{an}-{ds}")
    e = make(engine, wd, an)
    try:
        t0 = time.perf_counter()
        e.load(docs)
        load_ms = (time.perf_counter() - t0) * 1000
        hwm_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0  # kB on Linux
        e.close() if engine == "fts5" else None
        emit(os.path.join(out, "rows.jsonl"), {"part": "e-mem", "engine": engine, "analyzer": an, "dataset": ds, "variant": "index", "n_docs": len(docs), "load_ms": load_ms,
                                               "docs_per_s_load": len(docs) / (load_ms / 1000), "ru_maxrss_mb": hwm_mb, "disk_bytes": e.bytes() if engine == "tantivy" else dir_bytes(e.path)})
    finally:
        shutil.rmtree(wd, ignore_errors=True)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "check":
        ok = True
        try:
            sqlite3.connect(":memory:").execute("CREATE VIRTUAL TABLE t USING fts5(x)")
        except sqlite3.Error as ex:
            ok = False
            print("FTS5 NOT AVAILABLE:", ex)
        print("sqlite", sqlite3.sqlite_version, "fts5", "yes" if ok else "no")
        sys.exit(0 if ok else 1)
    if mode == "a":
        run_a(sys.argv[2:])
    elif mode == "mem":
        run_mem(sys.argv[2:])
    else:
        print(__doc__ or "usage: see the header", file=sys.stderr)
        sys.exit(2)
