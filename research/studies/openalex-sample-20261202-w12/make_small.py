#!/usr/bin/env python3
"""From the pool written by sample_works.py, make the SMALL size: the K works with the lowest
rank h(id) = uint64(SHA-256(SEED|id)[:8]), written in pool (snapshot file) order, 100,000 works per
gzip JSON-lines file, records byte for byte. Also writes ids.tsv.gz (id, rank hash, part) of the
whole pool, measures record sizes, and records sha256 of every output file.
Run: nice -n 19 uv run python -I make_small.py --root openalex-works --k 1000000"""
import argparse, gzip, hashlib, io, json, os, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops it; add explicitly (our own code)
from sample_works import SEED_B, PREFIX, part_name, extract_id, SEED  # noqa

def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

def pool_lines(root, man):
    for i, f in enumerate(man["files"]):
        n = part_name(f["url"]); p = os.path.join(root, "pool", n + ".jsonl.gz")
        if not os.path.exists(p): raise SystemExit("missing pool part " + n)
        with gzip.open(p, "rb") as g:
            for ln in g:
                yield n, ln.rstrip(b"\n")

def hid(ln):
    idb = ln[7:ln.index(b'"', 27)] if ln.startswith(PREFIX) else extract_id(ln).encode()
    return idb.decode(), int.from_bytes(hashlib.sha256(SEED_B + idb).digest()[:8], "big")

def pct(sorted_vals, q):
    return sorted_vals[min(len(sorted_vals) - 1, int(q * len(sorted_vals)))]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", required=True)
    ap.add_argument("--k", type=int, default=1_000_000); ap.add_argument("--per-file", type=int, default=100_000)
    a = ap.parse_args()
    man = json.load(open(os.path.join(a.root, "manifest.json")))
    outdir = os.path.join(a.root, "small"); os.makedirs(outdir, exist_ok=True)
    # pass 1: ids and hashes of the whole pool
    hs = []; ids_path = os.path.join(a.root, "pool_ids.tsv.gz")
    with gzip.GzipFile(ids_path, "wb", compresslevel=9, mtime=0) as idf:
        idf.write(b"id\trank_hash\tpart\n")
        for n, ln in pool_lines(a.root, man):
            i, h = hid(ln); hs.append(h)
            idf.write(("%s\t%016x\t%s\n" % (i, h, n)).encode())
    pool_n = len(hs)
    cutoff = sorted(hs)[a.k - 1]
    assert sorted(hs)[a.k] != cutoff, "tie at the cutoff"
    # pass 2: write the small size, measure
    sizes = []; keycount = {}; files = []; buf = []; fidx = 0; seen = set(); order_hash = 0
    def flush():
        nonlocal buf, fidx
        if not buf: return
        p = os.path.join(outdir, "works_small_%04d.jsonl.gz" % fidx)
        with open(p, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=6, mtime=0) as g:
            for b in buf: g.write(b + b"\n")
        files.append(dict(file="small/" + os.path.basename(p), works=len(buf), bytes=os.path.getsize(p), sha256=sha_file(p),
                          json_bytes=sum(len(b) for b in buf)))
        buf = []; fidx += 1
    sel_ids = []
    for n, ln in pool_lines(a.root, man):
        i, h = hid(ln)
        if h <= cutoff:
            assert i not in seen; seen.add(i); sel_ids.append((i, h))
            sizes.append(len(ln)); buf.append(ln)
            if len(buf) == a.per_file: flush()
    flush()
    ids_small = os.path.join(a.root, "small_ids.tsv.gz")
    with gzip.GzipFile(ids_small, "wb", compresslevel=9, mtime=0) as g:
        g.write(b"id\trank_hash\n")
        for i, h in sel_ids: g.write(("%s\t%016x\n" % (i, h)).encode())
    ss = sorted(sizes)
    st = dict(works=len(ss), json_bytes_total=sum(ss), mean=statistics.fmean(ss), median=statistics.median(ss),
              p90=pct(ss, .90), p99=pct(ss, .99), p999=pct(ss, .999), max=ss[-1], min=ss[0])
    res = dict(seed=SEED, rule="keep the K works with the lowest uint64(SHA-256(SEED|id)[:8]); written in snapshot part order",
               k=a.k, pool_works=pool_n, cutoff_rank_hash="%016x" % cutoff, files=files, size_stats=st,
               ids_small=dict(file="small_ids.tsv.gz", sha256=sha_file(ids_small)),
               ids_pool=dict(file="pool_ids.tsv.gz", sha256=sha_file(ids_path)))
    json.dump(res, open(os.path.join(a.root, "small_result.json"), "w"), indent=1)
    print(json.dumps(st))

if __name__ == "__main__": main()
