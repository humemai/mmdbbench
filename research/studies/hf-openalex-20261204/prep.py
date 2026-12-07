#!/usr/bin/env python3
"""Build the stage of the Hugging Face dataset (hard links, no copy), verify every file and the selection rule
from the bytes, write stage/SHA256SUMS and results/stats.json. One failed check is FINAL FAIL (exit 4).
Run: prep.py --small DIR --pool DIR --small-root DIR --pool-root DIR --out RESULTS_DIR --workers N"""
import argparse, gzip, hashlib, json, os, re, resource, sys, time
from array import array
from concurrent.futures import ProcessPoolExecutor

ID_RE = re.compile(rb'^\{"id":"(https://openalex\.org/W[0-9]+)"')
FAIL = []
SEED = os.environ["OA_SEED"]


def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg, flush=True)
    if not ok:
        FAIL.append(msg)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(8 << 20):
            h.update(b)
    return h.hexdigest()


def scan(p):
    """sha256 of the file, then per work: id, rank (uint64), JSON bytes (line plus newline), 8-byte hash of the line"""
    sha = sha256_file(p)
    ids, ranks, lens, lh = [], array("Q"), array("I"), array("Q")
    seed = SEED.encode() + b"|"
    with gzip.open(p, "rb") as f:
        for line in f:
            m = ID_RE.match(line)
            if not m:
                return p, sha, None, None, None, None
            idb = m.group(1)
            ids.append(idb.decode())
            ranks.append(int.from_bytes(hashlib.sha256(seed + idb).digest()[:8], "big"))
            lens.append(len(line))
            lh.append(int.from_bytes(hashlib.sha256(line).digest()[:8], "big"))
    return p, sha, ids, ranks, lens, lh


def read_sums(p):
    d = {}
    for ln in open(p):
        h, n = ln.split(None, 1)
        d[n.strip()] = h
    return d


def tsv_rows(p):
    with gzip.open(p, "rt") as f:
        f.readline()
        for ln in f:
            yield ln.rstrip("\n").split("\t")


def gz_lines(p):
    with gzip.open(p, "rt") as f:
        for ln in f:
            yield ln.rstrip("\n")


def link(src, dst):
    try:
        os.link(src, dst)
    except OSError:
        os.symlink(os.path.abspath(src), dst)


def build_stage(st, small_dir, pool_dir, small_root):
    """hard links (a symlink if the file systems differ); the upload cache st/.cache is kept so a rerun resumes"""
    os.makedirs(st, exist_ok=True)
    for d in ("small", "large", "ids"):
        dd = f"{st}/{d}"
        if os.path.isdir(dd):
            for n in os.listdir(dd):
                os.unlink(f"{dd}/{n}")
        else:
            os.makedirs(dd)
    for n in ("SHA256SUMS", "README.md"):
        if os.path.lexists(f"{st}/{n}"):
            os.unlink(f"{st}/{n}")
    small = sorted(n for n in os.listdir(small_dir) if n.endswith(".jsonl.gz"))
    large = sorted(n for n in os.listdir(pool_dir) if n.endswith(".jsonl.gz"))
    for n in small:
        link(f"{small_dir}/{n}", f"{st}/small/{n}")
    for n in large:
        link(f"{pool_dir}/{n}", f"{st}/large/{n}")
    for n in ("ids_small.txt.gz", "ids_large.txt.gz", "small_ids.tsv.gz", "pool_ids.tsv.gz"):
        link(f"{small_root}/{n}", f"{st}/ids/{n}")
    return [f"{st}/small/{n}" for n in small], [f"{st}/large/{n}" for n in large]


def stats(lens):
    s = sorted(lens)
    n = len(s)
    q = lambda p: s[min(n - 1, int(p * n))]
    return dict(works=n, json_bytes=sum(s), mean=sum(s) / n, median=q(0.5), p90=q(0.9), p99=q(0.99), max=s[-1], min=s[0])


def main():
    ap = argparse.ArgumentParser()
    for a in ("small", "pool", "small-root", "pool-root", "out"):
        ap.add_argument("--" + a, required=True)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    t0 = time.time()
    E = lambda k: int(os.environ[k])
    st = f"{a.out}/stage"
    man = json.load(open(f"{a.small_root}/sizes_manifest.json"))
    sres = json.load(open(f"{a.small_root}/small_result.json"))
    pool = json.load(open(f"{a.pool_root}/pool_summary.json"))
    check(man["seed"] == sres["seed"] == pool["seed"] == SEED, "seed equal in sizes_manifest, small_result, pool_summary and config")
    check(not pool["failures"], "pool_summary has no failures")
    small, large = build_stage(st, a.small, a.pool, a.small_root)
    check(len(small) == len(man["small_files"]) == E("EXPECT_SMALL_FILES"), f"small has {len(small)} files")
    check(len(large) == pool["parts"] == E("EXPECT_POOL_PARTS"), f"large has {len(large)} files, pool_summary parts {pool['parts']}")

    smf = {os.path.basename(f["file"]): f for f in man["small_files"]}
    ps = read_sums(f"{a.pool_root}/pool.sha256")
    K = E("EXPECT_SMALL_WORKS")
    s_ids, s_ranks, s_lh = [], array("Q"), array("Q")
    s_lens = array("I")
    l_ids, l_ranks, l_lens, l_lh, l_part = [], array("Q"), array("I"), array("Q"), array("H")
    parts = []
    bad_small, bad_large, bad_lines = [], [], []
    with ProcessPoolExecutor(a.workers) as ex:
        for i, (p, sha, ids, ranks, lens, lh) in enumerate(ex.map(scan, small + large, chunksize=1)):
            base = os.path.basename(p)
            if ids is None:
                bad_lines.append(base)
                continue
            if i < len(small):
                m = smf.get(base, {})
                if not (sha == m.get("sha256") and os.path.getsize(p) == m.get("bytes") and len(ids) == m.get("works") and sum(lens) - len(ids) == m.get("json_bytes")):  # the per-file json_bytes of sizes_manifest.json is the line WITHOUT its newline (build_sizes.py: jb += len(ln)); lens here include it
                    bad_small.append(base)
                s_ids += ids; s_ranks += ranks; s_lens += lens; s_lh += lh
            else:
                if sha != ps.get(base):
                    bad_large.append(base)
                parts.append(base[: -len(".jsonl.gz")])
                l_ids += ids; l_ranks += ranks; l_lens += lens; l_lh += lh
                l_part += array("H", [len(parts) - 1]) * len(ids)
    check(not bad_lines, f"every line of every file starts with a work id ({len(bad_lines)} files with another line)")
    check(not bad_small, f"small: sha256, bytes, works and json_bytes of all {len(small)} files match the run record (bad: {bad_small})")
    check(not bad_large and len(ps) == len(large), f"large: {len(large) - len(bad_large)} of {len(ps)} file sha256 match pool.sha256 (bad: {bad_large[:3]})")
    n = len(l_ids)
    check(len(s_ids) == sres["size_stats"]["works"] == K, f"small works {len(s_ids)}")
    check(n == pool["pool_works"] == E("EXPECT_POOL_WORKS"), f"large works {n}, pool_summary {pool['pool_works']}")
    check(sum(l_lens) == pool["pool_json_bytes"], "large json bytes equal pool_summary.pool_json_bytes")
    check(sum(s_lens) == sres["size_stats"]["bytes_total"], "small json bytes equal the run record")
    idx = {x: i for i, x in enumerate(l_ids)}
    check(len(idx) == n, "large ids unique")
    check(len(set(l_ranks)) == n, "large rank hashes unique")
    total = pool["snapshot_records_read"]
    thr = (E("POOL_TARGET") << 64) // total
    check(thr == pool["threshold"], f"pool threshold floor({E('POOL_TARGET')} * 2^64 / {total}) = {thr:016x} equals pool_summary")
    check(max(l_ranks) < thr, "every large rank is below the pool threshold")
    order = sorted(range(n), key=l_ranks.__getitem__)
    cut, nxt, mx = l_ranks[order[K - 1]], l_ranks[order[K]], l_ranks[order[-1]]
    check(f"{cut:016x}" == sres["cutoff_rank_hash"] == man["cutoff_rank_hash"]["small"], f"the {K}th lowest rank {cut:016x} equals the recorded cut-off")
    check(cut < nxt, "cut-off is strict (the next rank is higher)")
    check(f"{mx:016x}" == man["cutoff_rank_hash"]["large"], f"highest large rank {mx:016x} equals the recorded value")
    sset = set(s_ids)
    low = {l_ids[i] for i in order[:K]}
    check(len(sset) == K and sset == low, f"small = the {K} lowest-rank works of large (id set equal)")
    check(all(x in idx for x in s_ids), "small is a subset of large")
    check(all(l_lh[idx[x]] == s_lh[j] and l_ranks[idx[x]] == s_ranks[j] for j, x in enumerate(s_ids) if x in idx), "every small line equals the line of the same work in large (hash of the line bytes) with the same rank")
    del low

    rec = read_sums(f"{a.small_root}/ids.sha256")
    for nme in ("ids_small.txt.gz", "ids_large.txt.gz"):
        check(sha256_file(f"{st}/ids/{nme}") == rec[nme], f"ids/{nme} sha256 matches ids.sha256")
    check(sha256_file(f"{st}/ids/small_ids.tsv.gz") == sres["ids_small"]["sha256"], "ids/small_ids.tsv.gz sha256 matches the run record")
    check(sha256_file(f"{st}/ids/pool_ids.tsv.gz") == sres["ids_pool"]["sha256"], "ids/pool_ids.tsv.gz sha256 matches the run record")
    ids_sorted_s = sorted(s_ids)
    check(list(gz_lines(f"{st}/ids/ids_small.txt.gz")) == ids_sorted_s, "ids_small.txt.gz = the ids in small/, sorted as strings")
    del ids_sorted_s
    check(list(gz_lines(f"{st}/ids/ids_large.txt.gz")) == sorted(l_ids), "ids_large.txt.gz = the ids in large/, sorted as strings")
    seen, ok, rows = set(), True, 0
    for r in tsv_rows(f"{st}/ids/small_ids.tsv.gz"):
        rows += 1
        i = idx.get(r[0])
        if i is None or r[0] not in sset or f"{l_ranks[i]:016x}" != r[1] or r[0] in seen:
            ok = False
        seen.add(r[0])
    check(ok and rows == K and len(seen) == K, "small_ids.tsv.gz (id, rank_hash) equals the ranks recomputed from small/")
    seen, ok, rows = bytearray(n), True, 0
    for r in tsv_rows(f"{st}/ids/pool_ids.tsv.gz"):
        rows += 1
        i = idx.get(r[0])
        if i is None or f"{l_ranks[i]:016x}" != r[1] or parts[l_part[i]] != r[2] or seen[i]:
            ok = False
        elif i is not None:
            seen[i] = 1
    check(ok and rows == n and sum(seen) == n, "pool_ids.tsv.gz (id, rank_hash, part) equals the ranks and parts recomputed from large/")

    sz = {nme: os.path.getsize(f"{st}/ids/{nme}") for nme in os.listdir(f"{st}/ids")}
    out = dict(small=stats(s_lens), large=stats(l_lens), small_gz=sum(os.path.getsize(p) for p in small), large_gz=sum(os.path.getsize(p) for p in large),
               idsz=sz, small_files=len(small), large_files=len(large), thr=f"{thr:016x}", snapshot_records=total, snapshot_bytes=pool["snapshot_bytes_read"],
               cut=f"{cut:016x}", maxrank=f"{mx:016x}", large_pool_target=E("POOL_TARGET"), small_per_file=len(s_ids) // len(small), seconds=round(time.time() - t0))
    json.dump(out, open(f"{a.out}/stats.json", "w"), indent=1)
    sums = {}
    for p in small:
        sums[f"small/{os.path.basename(p)}"] = smf[os.path.basename(p)]["sha256"]
    for p in large:
        sums[f"large/{os.path.basename(p)}"] = ps[os.path.basename(p)]
    for nme in sorted(os.listdir(f"{st}/ids")):
        sums[f"ids/{nme}"] = sha256_file(f"{st}/ids/{nme}")
    open(f"{st}/SHA256SUMS", "w").write("".join(f"{h}  {k}\n" for k, h in sums.items()))
    print(f"peak RSS main {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB, largest worker {resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024} MB, {round(time.time() - t0)} s")
    print("FAILS:", len(FAIL))
    sys.exit(4 if FAIL else 0)


if __name__ == "__main__":
    main()
