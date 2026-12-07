#!/usr/bin/env python3
"""Make the SMALL size of the OpenAlex works from the finished POOL (sample pass openalex-sample-20261202), freeze the LARGE size, measure both.

Rank of a work (the sample pass's rule, imported from the sealed copy of sample_works.py): h(id) = uint64(SHA-256(SEED|id)[:8]).
  large = the whole pool (every work with h below the pool threshold)
  small = the K works of the pool with the lowest h, written in pool (snapshot part) order, 100,000 works per gzip JSON-lines file, records byte for byte.
So small is a strict prefix of large in rank order; the checks below prove it on the written files, not by claim.

Stages (parts are read in parallel, nothing is held but ids, ranks and sizes):
  0 precondition  pool_summary.json, verify.log, pool.sha256 against the files on disk
  A rank pass     ids, rank hashes and line sizes of every pool work; the cut-off rank of the small size; the id lists
  B stats pass    every work parsed once: field states, type distribution, binding counters for each size; the selected lines go to temporary shards
  C chunks        shards -> small/works_small_NNNN.jsonl.gz (100,000 works each, gzip level 6, no file name or time in the header)
  D read back     the written small files are read again and compared with the pool (ids, order, bytes as an order-free hash of every line)
Writes below --out: small/, pool_ids.tsv.gz, small_ids.tsv.gz, small_result.json (same layout as the earlier make_small.py), ids_small.txt.gz, ids_large.txt.gz,
ids.sha256, sizes_result.json (every number), sizes_manifest.json, analysis.txt (analyze.py), and the FINAL line as the last line of stdout.
Exit 0 PASS, 4 a precondition or an integrity check failed. Run via run_ab.sh (python -I, the kit folder is added to sys.path here).
"""
import argparse, array, bisect, collections, gzip, hashlib, json, multiprocessing as mp, os, random, resource, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # -I drops it; our own sealed code
import sample_works as sw  # noqa: E402
import analyze  # noqa: E402

PREFIX, SEED_B = sw.PREFIX, sw.SEED_B
U64 = 1 << 64
FIELDS = [
    ("type", ("type",)), ("language", ("language",)), ("publication_year", ("publication_year",)), ("cited_by_count", ("cited_by_count",)),
    ("authorships", ("authorships",)), ("abstract_inverted_index", ("abstract_inverted_index",)), ("primary_location", ("primary_location",)),
    ("open_access.oa_status", ("open_access", "oa_status")), ("ids.doi", ("ids", "doi")), ("topics", ("topics",)), ("concepts", ("concepts",)),
    ("keywords", ("keywords",)),
]
STATES = ["missing", "null", "empty", "present"]


# ------------------------------------------------------------------ small helpers

def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def line_id(ln):
    return ln[7:ln.index(b'"', 27)] if ln.startswith(PREFIX) else sw.extract_id(ln).encode()


def rank(idb):
    return int.from_bytes(hashlib.sha256(SEED_B + idb).digest()[:8], "big")


def line_mh(ln):
    return int.from_bytes(hashlib.sha256(ln).digest()[:8], "big")


def read_lines(path):
    with gzip.open(path, "rb") as g:
        for ln in g:
            ln = ln.rstrip(b"\n")
            if ln:
                yield ln


def gz_writer(path, level):
    raw = open(path, "wb")
    return raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", compresslevel=level, mtime=0)


def pct(sorted_vals, q):
    return sorted_vals[min(len(sorted_vals) - 1, int(q * len(sorted_vals)))]


def size_stats(sizes):
    ss = sorted(sizes)
    n = len(ss)
    mid = ss[n // 2] if n % 2 else (ss[n // 2 - 1] + ss[n // 2]) / 2
    return dict(works=n, bytes_total=sum(ss), mean=sum(ss) / n, median=mid, p90=pct(ss, .90), p99=pct(ss, .99), p999=pct(ss, .999), max=ss[-1], min=ss[0])


# ------------------------------------------------------------------ the aggregate of one size (field states and the counters of the bindings)

def new_agg():
    C = collections.Counter
    return {"n": 0, "fields": {name: [0, 0, 0, 0] for name, _ in FIELDS}, "type": C(), "type_year": C(), "status_year": C(), "topics_el": C(), "topics_w": C(),
            "concepts_w": C(), "doi": C(), "cbc": C(), "tyc": C()}


def state(d, path):
    for k in path[:-1]:
        d = d.get(k) if isinstance(d, dict) else None
        if d is None:
            return 0
    if not isinstance(d, dict) or path[-1] not in d:
        return 0
    v = d[path[-1]]
    if v is None:
        return 1
    if isinstance(v, (list, dict, str)) and len(v) == 0:
        return 2
    return 3


def g(d, *path):
    for k in path:
        d = d.get(k) if isinstance(d, dict) else None
        if d is None:
            return None
    return d


def doi_registrant(d):
    """`https://doi.org/10.1016/` of a work's DOI (inside `ids`), the anchored prefix of D13, or None (as the harness)."""
    doi = g(d, "ids", "doi")
    if not isinstance(doi, str):
        return None
    parts = doi.split("/")
    return "/".join(parts[:4]) + "/" if len(parts) >= 5 else None


def agg_add(a, d):
    a["n"] += 1
    f = a["fields"]
    for name, path in FIELDS:
        f[name][state(d, path)] += 1
    t, y, c = d.get("type"), d.get("publication_year"), d.get("cited_by_count")
    a["type"][t if (t is None or isinstance(t, str)) else repr(t)] += 1
    if t is not None and y is not None:
        a["type_year"][(t, y)] += 1
        if isinstance(c, int):
            a["tyc"][(t, y, c)] += 1
    s = g(d, "open_access", "oa_status")
    if s is not None and y is not None:
        a["status_year"][(s, y)] += 1
    seen = set()
    for tp in d.get("topics") or []:
        if isinstance(tp, dict) and tp.get("id"):
            a["topics_el"][tp["id"]] += 1
            seen.add(tp["id"])
    a["topics_w"].update(seen)
    seen = set()
    for cp in d.get("concepts") or []:
        if isinstance(cp, dict) and cp.get("id"):
            seen.add(cp["id"])
    a["concepts_w"].update(seen)
    r = doi_registrant(d)
    if r:
        a["doi"][r] += 1
    if isinstance(c, int):
        a["cbc"][c] += 1


def agg_merge(a, b):
    a["n"] += b["n"]
    for name in a["fields"]:
        for i in range(4):
            a["fields"][name][i] += b["fields"][name][i]
    for k in a:
        if k not in ("n", "fields"):
            a[k].update(b[k])


# ------------------------------------------------------------------ the bindings of the harness (a mirror of document_data.draw_params, checked by check_mirror.py)

def _pick(rng, items, k):
    items = sorted(items)
    if not items:
        return []
    return [items[rng.randrange(len(items))] for _ in range(k)] if len(items) < k else rng.sample(items, k)


def draw_bindings(agg, K, n_d07a, seed, floors, d07a_range):
    """The bindings the harness draws from the loaded works (same seed, same call order, same floors), from the counters of one size."""
    b = random.Random(f"{seed}/bind")

    def popular(counter, k, floor):
        keep = [x for x, c in counter.items() if c >= floor] or list(counter)
        return _pick(b, keep, k)

    out = {}
    out["D08"] = [{"type": t, "year": y} for t, y in popular(agg["type_year"], K, floors["D08"])]
    vals = sorted(agg["cbc"].items())
    cum, run = [], 0
    for v, c in vals:
        run += c
        cum.append(run)
    allc = max(run, 1)

    def at(q):
        return vals[min(len(vals) - 1, bisect.bisect_left(cum, q * allc))][0]
    rng_ = []
    for _ in range(K):
        q = b.random() * 0.9
        lo, hi = at(q), at(q + 0.02)
        rng_.append({"lo": lo, "hi": hi if hi > lo else lo + 1})
    out["D09"] = rng_
    out["D10"] = [{"status": s, "year": y} for s, y in popular(agg["status_year"], K, floors["D10"])]
    out["D11"] = [{"topic": t} for t in popular(agg["topics_el"], K, floors["D11"])]
    out["D13"] = [{"prefix": x} for x in popular(agg["doi"], K, floors["D13"])]
    out["D07a"] = draw_d07a(agg, b, n_d07a, d07a_range)
    return out


def by_ty(agg):
    d = {}
    for (t, y, c), n in agg["tyc"].items():
        d.setdefault((t, y), {})[c] = n
    return d


def d07a_pick(cnts, lo, hi):
    """The harness's choice for one (type, year): the cited_by_count cut whose match count is at most hi (and at least lo if it can be). `cnts` is {value: works}."""
    vs = sorted((v for v, n in cnts.items() for _ in range(n)), reverse=True)
    negs = [-x for x in vs]
    pick = None
    for m in range(min(len(vs), hi), 0, -1):
        c = vs[m - 1]
        cnt = bisect.bisect_right(negs, -c)
        if cnt <= hi:
            pick = (c, cnt)
            if cnt >= lo:
                break
    return pick


def draw_d07a(agg, b, n_d07a, d07a_range):
    lo, hi = d07a_range
    tys = by_ty(agg)
    combos = sorted(tys)
    b.shuffle(combos)
    out, used = [], set()
    for key in combos:
        if len(out) >= n_d07a:
            break
        pick = d07a_pick(tys[key], lo, hi)
        if pick and key not in used:
            used.add(key)
            out.append({"year": key[1], "type": key[0], "cbc_min": pick[0]})
    return out


class Matcher:
    """Matching works per binding, from the counters of one size (distinct works; a work with a topic listed twice counts once)."""

    def __init__(self, agg):
        self.a = agg
        self.cbc_vals = sorted(agg["cbc"].items())
        self.cbc_keys = [v for v, _ in self.cbc_vals]
        self.cbc_cum = [0]
        for _, n in self.cbc_vals:
            self.cbc_cum.append(self.cbc_cum[-1] + n)
        self.sy = {}
        for (s, y), n in agg["status_year"].items():
            self.sy.setdefault(s, []).append((y, n))
        self.sy_idx = {}
        for s, rows in self.sy.items():
            rows.sort()
            suf, run = [], 0
            for y, n in reversed(rows):
                run += n
                suf.append(run)
            self.sy_idx[s] = ([y for y, _ in rows], list(reversed(suf)))
        self.tys = by_ty(agg)
        self._tyc = {}

    def d08(self, b):
        return self.a["type_year"].get((b["type"], b["year"]), 0)

    def d09(self, b):
        i, j = bisect.bisect_left(self.cbc_keys, b["lo"]), bisect.bisect_left(self.cbc_keys, b["hi"])
        return self.cbc_cum[j] - self.cbc_cum[i]

    def d10(self, b):
        ys, suf = self.sy_idx.get(b["status"], ([], []))
        i = bisect.bisect_left(ys, b["year"])
        return suf[i] if i < len(suf) else 0

    def d11(self, b, which="topics_w"):
        return self.a[which].get(b["topic"], 0)

    def d13(self, b):
        return self.a["doi"].get(b["prefix"], 0)

    def d07a(self, b):
        key = (b["type"], b["year"])
        if key not in self._tyc:
            items = sorted(self.tys.get(key, {}).items())
            keys = [v for v, _ in items]
            cum = [0]
            for _, n in items:
                cum.append(cum[-1] + n)
            self._tyc[key] = (keys, cum)
        keys, cum = self._tyc[key]
        i = bisect.bisect_left(keys, b["cbc_min"])
        return cum[-1] - cum[i]

    def match(self, q, b):
        return {"D08": self.d08, "D09": self.d09, "D10": self.d10, "D11": self.d11, "D13": self.d13, "D07a": self.d07a}[q](b)


def families(agg, mt, a_min, d07a_range):
    """Per value space of the bindings: how many values there are and how many have at least a_min matching works."""
    ge = lambda counter, m: sum(1 for c in counter.values() if c >= m)  # noqa: E731
    out = {}
    ty = agg["type_year"]
    out["D08 (type, year)"] = dict(values=len(ty), ge_min=ge(ty, a_min), works_in_ge_min=sum(c for c in ty.values() if c >= a_min))
    ge10 = 0
    n10 = 0
    for s, (ys, suf) in mt.sy_idx.items():
        for s_ in suf:
            n10 += 1
            ge10 += s_ >= a_min
    out["D10 (oa_status, year >= Y)"] = dict(values=n10, ge_min=ge10, works_in_ge_min=None)
    out["D11 topics"] = dict(values=len(agg["topics_w"]), ge_min=ge(agg["topics_w"], a_min), works_in_ge_min=None, ge_5=ge(agg["topics_w"], 5))
    out["D11 concepts"] = dict(values=len(agg["concepts_w"]), ge_min=ge(agg["concepts_w"], a_min), works_in_ge_min=None, ge_5=ge(agg["concepts_w"], 5))
    out["D13 DOI registrants"] = dict(values=len(agg["doi"]), ge_min=ge(agg["doi"], a_min), works_in_ge_min=sum(c for c in agg["doi"].values() if c >= a_min), ge_5=ge(agg["doi"], 5))
    out["D09 cited_by_count"] = dict(values=len(agg["cbc"]), ge_min=ge(agg["cbc"], a_min), works_in_ge_min=sum(c for c in agg["cbc"].values() if c >= a_min))
    lo, hi = d07a_range
    ok = none = 0
    for key, cnts in mt.tys.items():
        p = d07a_pick(cnts, lo, hi)
        if p is None:
            none += 1
        elif lo <= p[1] <= hi:
            ok += 1
    out["D07a (type, year) with a predicate of %d to %d works" % (lo, hi)] = dict(values=len(mt.tys), ge_min=ok, works_in_ge_min=None, no_predicate=none)
    return out


# ------------------------------------------------------------------ workers

def part_file(root, name):
    return os.path.join(root, "pool", name + ".jsonl.gz")


def stage0_hash(args):
    root, name, want = args
    p = part_file(root, name)
    return name, sha_file(p) == want if want else None, os.path.getsize(p)


def stage_a(args):
    idx, root, name = args
    ids, hs, sz = [], array.array("Q"), array.array("I")
    for ln in read_lines(part_file(root, name)):
        idb = line_id(ln)
        ids.append(idb.decode())
        hs.append(rank(idb))
        sz.append(len(ln) + 1)
    return idx, ids, hs.tobytes(), sz.tobytes(), os.path.getsize(part_file(root, name))


def stage_b(args):
    idx, root, name, cutoff, shard_dir = args
    small, large = new_agg(), new_agg()
    sel = 0
    mh = 0
    raw = out = None
    try:
        for ln in read_lines(part_file(root, name)):
            d = json.loads(ln)
            agg_add(large, d)
            if rank(line_id(ln)) <= cutoff:
                agg_add(small, d)
                if raw is None:
                    raw, out = gz_writer(os.path.join(shard_dir, name + ".jsonl.gz"), 1)
                out.write(ln + b"\n")
                sel += 1
                mh = (mh + line_mh(ln)) % U64
    finally:
        if out is not None:
            out.close()
            raw.close()
    return idx, name, small, large, sel, mh


def stage_c(args):
    c, plan, shard_dir, outdir = args
    path = os.path.join(outdir, "works_small_%04d.jsonl.gz" % c)
    works = jb = 0
    raw, out = gz_writer(path, 6)
    try:
        for name, skip, take in plan:
            i = 0
            for ln in read_lines(os.path.join(shard_dir, name + ".jsonl.gz")):
                if i >= skip + take:
                    break
                if i >= skip:
                    out.write(ln + b"\n")
                    works += 1
                    jb += len(ln)
                i += 1
    finally:
        out.close()
        raw.close()
    return c, dict(file="small/" + os.path.basename(path), works=works, bytes=os.path.getsize(path), sha256=sha_file(path), json_bytes=jb)


def stage_d(args):
    c, path = args
    ids, mh = [], 0
    for ln in read_lines(path):
        ids.append(line_id(ln).decode())
        mh = (mh + line_mh(ln)) % U64
    return c, ids, mh


# ------------------------------------------------------------------ main

def expand(spec):
    out = []
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-")
            out += list(range(int(a), int(b) + 1))
        elif part:
            out.append(int(part))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="the finished pool's folder: pool/, pool_summary.json, pool.sha256, verify.log")
    ap.add_argument("--out", required=True)
    ap.add_argument("--manifest", default=os.path.join(HERE, "manifest.json"))
    ap.add_argument("--label", required=True)
    ap.add_argument("--k", type=int, required=True)
    ap.add_argument("--parts", default="", help="restrict to these manifest indexes (smoke and tests); empty = all")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    env = os.environ
    CH = int(env["CHUNK_WORKS"])
    A_MIN = int(env["MIN_BINDING"])
    d07a_range = (int(env["D07A_MIN"]), int(env["D07A_MAX"]))
    floors = {"D08": int(env["FLOOR_D08"]), "D10": int(env["FLOOR_D10"]), "D11": int(env["FLOOR_D11"]), "D13": int(env["FLOOR_D13"])}
    full = a.label == "main"
    t_start = time.time()
    timings = {}
    checks = []  # (name, ok, detail): integrity checks; one False makes the run FINAL FAIL

    def check(name, ok, detail=""):
        checks.append(dict(name=name, ok=bool(ok), detail=detail))
        log(("ok   " if ok else "FAIL ") + name + ((" " + detail) if detail else ""))
        return ok

    def stop(msg):
        print("PRECONDITION: " + msg, file=sys.stderr, flush=True)
        print("FINAL FAIL precondition: " + msg, flush=True)
        sys.exit(4)

    man = json.load(open(a.manifest))
    total_records = man["record_count"]
    jobs = list(enumerate(man["files"]))
    if a.parts:
        keep = set(expand(a.parts))
        jobs = [(i, f) for i, f in jobs if i in keep]
    names = [sw.part_name(f["url"]) for _, f in jobs]
    root, out = a.root, a.out
    os.makedirs(out, exist_ok=True)

    # ---- stage 0: the finished pool, as the sample pass's verification left it
    try:
        summ = json.load(open(os.path.join(root, "pool_summary.json")))
        vlog = open(os.path.join(root, "verify.log")).read().splitlines()
    except OSError as e:
        stop("cannot read the pool's pool_summary.json or verify.log: %s" % e)
    if summ.get("failures"):
        stop("pool_summary.json lists failures: %r" % (summ["failures"],))
    if not vlog or not vlog[-1].startswith("FINAL PASS"):
        stop("the last line of verify.log is not FINAL PASS: %r" % (vlog[-1:] ,))
    if summ.get("seed") != sw.SEED or summ.get("threshold") != sw.threshold(summ["pool_target"], total_records):
        stop("pool_summary.json seed or threshold differs from the sealed sampler's")
    if full:
        want = dict(parts=int(env["EXPECT_PARTS"]), pool_works=int(env["EXPECT_POOL_WORKS"]), pool_json_bytes=int(env["EXPECT_POOL_JSON_BYTES"]))
        for k, v in want.items():
            if summ.get(k) != v:
                stop("pool_summary.%s is %r, the kit expects %r" % (k, summ.get(k), v))
        if len(jobs) != want["parts"]:
            stop("the manifest lists %d parts, the kit expects %d" % (len(jobs), want["parts"]))
    vstat = {}
    for ln in vlog:
        w = ln.split()
        if len(w) >= 3 and w[0].isdigit():
            vstat[w[1]] = w[2]
    bad = [n for n in names if vstat.get(n) != "OK"]
    if bad:
        stop("verify.log has no OK line for %d parts, first %s" % (len(bad), bad[0]))
    sums = {}
    for ln in open(os.path.join(root, "pool.sha256")):
        w = ln.split()
        if len(w) == 2:
            sums[w[1]] = w[0]
    missing = [n for n in names if not os.path.exists(part_file(root, n)) or n + ".jsonl.gz" not in sums]
    if missing:
        stop("%d pool files are missing or not in pool.sha256, first %s" % (len(missing), missing[0]))
    extra = sorted(set(f for f in os.listdir(os.path.join(root, "pool")) if f.endswith(".jsonl.gz")) - {n + ".jsonl.gz" for n in names}) if not a.parts else []
    if extra:
        stop("the pool folder holds %d .jsonl.gz files that are not manifest parts, first %s" % (len(extra), extra[0]))
    ctx = mp.get_context("fork")
    t0 = time.time()
    with ctx.Pool(a.workers) as pool:
        res = pool.map(stage0_hash, [(root, n, sums[n + ".jsonl.gz"]) for n in names], chunksize=4)
    badh = [n for n, ok, _ in res if not ok]
    if badh:
        stop("%d pool files differ from pool.sha256, first %s" % (len(badh), badh[0]))
    pool_gz_bytes = sum(s for _, _, s in res)
    timings["stage0_s"] = round(time.time() - t0, 1)
    log("stage 0: %d pool files match pool.sha256 (%d bytes) in %.0fs" % (len(names), pool_gz_bytes, timings["stage0_s"]))
    free = shutil.disk_usage(out).free / 1e9
    if free < float(env["MIN_FREE_GB"]) and full:
        stop("only %.0f GB free below %s, need %s" % (free, out, env["MIN_FREE_GB"]))

    # clean the outputs of an earlier run of this label (explicit names, never through the pool symlink)
    for f in ("pool_ids.tsv.gz", "small_ids.tsv.gz", "small_result.json", "ids_small.txt.gz", "ids_large.txt.gz", "ids.sha256", "sizes_result.json", "sizes_manifest.json", "analysis.txt"):
        if os.path.exists(os.path.join(out, f)):
            os.unlink(os.path.join(out, f))
    for d in ("small", "work"):
        shutil.rmtree(os.path.join(out, d), ignore_errors=True)
    small_dir, shard_dir = os.path.join(out, "small"), os.path.join(out, "work", "shards")
    os.makedirs(small_dir)
    os.makedirs(shard_dir)
    link = os.path.join(out, "pool")
    if a.label == "main" and not os.path.lexists(link):
        os.symlink(os.path.join(root, "pool"), link)  # the harness reads the kit folder as DL_KIT: small/, pool/, pool_ids.tsv.gz

    # ---- stage A: ids, ranks, line sizes
    t0 = time.time()
    with ctx.Pool(a.workers) as pool:
        ra = sorted(pool.imap_unordered(stage_a, [(i, root, n) for (i, _), n in zip(jobs, names)], chunksize=1))
    ids, parts_of, H, S = [], [], array.array("Q"), array.array("I")
    count_part = []
    for (idx, pids, ph, ps, _gz), n in zip(ra, names):
        ids += pids
        count_part.append(len(pids))
        parts_of += [n] * len(pids)
        H.frombytes(ph)
        S.frombytes(ps)
    N = len(ids)
    timings["stageA_s"] = round(time.time() - t0, 1)
    log("stage A: %d works in %.0fs" % (N, timings["stageA_s"]))
    check("pool: every id is unique", len(set(ids)) == N, "%d works" % N)
    check("pool: every rank hash is unique (no tie anywhere)", len(set(H)) == N)
    if not a.parts:
        check("pool: pool_summary.pool_works equals the works read", summ["pool_works"] == N, "pool_summary %d, read %d" % (summ["pool_works"], N))
    check("pool: every rank is below the pool threshold of the sampler", max(H) < summ["threshold"], "max rank %016x, threshold %016x" % (max(H), summ["threshold"]))
    K = a.k
    if K >= N:
        stop("K=%d is not below the %d works of the pool" % (K, N))
    order = sorted(range(N), key=H.__getitem__)
    cutoff = H[order[K - 1]]
    in_small = bytearray(N)
    for i in order[:K]:
        in_small[i] = 1
    check("small: the cut-off rank is strict (the K-th and the K+1-th ranks differ)", H[order[K]] != cutoff)
    check("small: every small rank is below every other pool rank", max(H[i] for i in order[:K]) < min(H[i] for i in order[K:]),
          "small max %016x < rest min %016x" % (cutoff, H[order[K]]))
    sel_part = collections.Counter(p for p, f in zip(parts_of, in_small) if f)
    # rank-prefix table (raw bytes by rank): what the choice of the large size is measured on
    ks = sorted({k for k in (100_000, 250_000, 500_000, 1_000_000, 2_000_000, 3_000_000, 4_000_000, N, K) if k <= N})
    rank_table, run = [], 0
    for r, i in enumerate(order, 1):
        run += S[i]
        if r in ks:
            rank_table.append(dict(k=r, raw_bytes=run, mean_bytes=run / r))
    stats = {"small": size_stats([S[i] for i in range(N) if in_small[i]]), "large": size_stats(list(S))}
    if not a.parts:
        check("large: raw JSON bytes (line plus newline) equal pool_summary.pool_json_bytes", stats["large"]["bytes_total"] == summ["pool_json_bytes"],
              "%d, pool_summary %d" % (stats["large"]["bytes_total"], summ["pool_json_bytes"]))

    # ---- stage B: parse every work once
    t0 = time.time()
    agg = {"small": new_agg(), "large": new_agg()}
    sel_total = mh_b = 0
    got_part = {}
    with ctx.Pool(a.workers) as pool:
        for n_done, (idx, name, sm, lg, sel, mh) in enumerate(pool.imap_unordered(stage_b, [(i, root, n, cutoff, shard_dir) for (i, _), n in zip(jobs, names)], chunksize=1), 1):
            agg_merge(agg["small"], sm)
            agg_merge(agg["large"], lg)
            sel_total += sel
            mh_b = (mh_b + mh) % U64
            got_part[name] = sel
            if n_done % 200 == 0:
                log("stage B: %d/%d parts" % (n_done, len(jobs)))
    timings["stageB_s"] = round(time.time() - t0, 1)
    check("stage B parsed every work and selected the same works as stage A", agg["large"]["n"] == N and sel_total == K and agg["small"]["n"] == K
          and all(got_part[n] == sel_part.get(n, 0) for n in names), "parsed %d, selected %d" % (agg["large"]["n"], sel_total))

    # ---- stage C: chunks of CH works
    t0 = time.time()
    plan, c, filled, cur = [], 0, 0, []
    for n in names:
        c_n = sel_part.get(n, 0)
        pos = 0
        while pos < c_n:
            take = min(CH - filled, c_n - pos)
            cur.append((n, pos, take))
            pos += take
            filled += take
            if filled == CH:
                plan.append((c, cur, shard_dir, small_dir))
                c, filled, cur = c + 1, 0, []
    if cur:
        plan.append((c, cur, shard_dir, small_dir))
    with ctx.Pool(min(a.workers, len(plan))) as pool:
        files = [f for _, f in sorted(pool.imap_unordered(stage_c, plan, chunksize=1))]
    timings["stageC_s"] = round(time.time() - t0, 1)
    log("stage C: %d small files in %.0fs" % (len(files), timings["stageC_s"]))

    # ---- stage D: read the written files back and compare with the pool
    t0 = time.time()
    with ctx.Pool(min(a.workers, len(files))) as pool:
        rd = sorted(pool.imap_unordered(stage_d, [(i, os.path.join(out, f["file"])) for i, f in enumerate(files)], chunksize=1))
    small_ids_files = [x for _, ids_, _ in rd for x in ids_]
    mh_d = sum(m for _, _, m in rd) % U64
    timings["stageD_s"] = round(time.time() - t0, 1)
    pool_ids_set = set(ids)
    want_order = [ids[i] for i in range(N) if in_small[i]]
    want_set = {ids[i] for i in order[:K]}
    check("prefix: the small files hold exactly the K lowest-rank works of the pool (set equal, recomputed from the ranks)", set(small_ids_files) == want_set and len(small_ids_files) == K,
          "%d works in the files, K=%d" % (len(small_ids_files), K))
    check("prefix: every small id is in the pool, so small is a subset of large", set(small_ids_files) <= pool_ids_set)
    check("prefix: the small files are in pool (snapshot) order", small_ids_files == want_order)
    check("prefix: the lines in the small files equal the pool's lines byte for byte (order-free hash of every line)", mh_d == mh_b, "line hash %016x" % mh_d)
    check("small: %d works per file, the last one the rest" % CH, all(f["works"] == CH for f in files[:-1]) and 0 < files[-1]["works"] <= CH)
    max_file_rank = max(rank(x.encode()) for x in small_ids_files)
    check("small: the ranks recomputed from the ids in the small files have the recorded cut-off as their maximum", max_file_rank == cutoff, "%016x" % max_file_rank)
    gz_small = sum(f["bytes"] for f in files)
    stats["small"]["gzip_bytes"], stats["large"]["gzip_bytes"] = gz_small, pool_gz_bytes
    stats["small"]["gzip_note"], stats["large"]["gzip_note"] = "the small/ files (gzip level 6, 100,000 works per file)", "the pool part files of the sample pass (gzip level 6, one file per snapshot part)"

    # ---- id lists, ids tsv, small_result.json
    t0 = time.time()
    id_info = {}
    for size, sel in (("small", sorted(want_set)), ("large", sorted(ids))):
        p = os.path.join(out, "ids_%s.txt.gz" % size)
        h_txt = hashlib.sha256()
        raw, gz = gz_writer(p, 9)
        for x in sel:
            b = (x + "\n").encode()
            h_txt.update(b)
            gz.write(b)
        gz.close()
        raw.close()
        id_info[size] = dict(file="ids_%s.txt.gz" % size, works=len(sel), sha256_gz=sha_file(p), sha256_text=h_txt.hexdigest(), order="sorted by byte value (LC_ALL=C sort), one id per line")
    with open(os.path.join(out, "ids.sha256"), "w") as fh:
        for size in ("small", "large"):
            fh.write("%s  %s\n" % (id_info[size]["sha256_gz"], id_info[size]["file"]))
    p_ids, p_small = os.path.join(out, "pool_ids.tsv.gz"), os.path.join(out, "small_ids.tsv.gz")
    raw, gz = gz_writer(p_ids, 6)
    gz.write(b"id\trank_hash\tpart\n")
    for i in range(N):
        gz.write(("%s\t%016x\t%s\n" % (ids[i], H[i], parts_of[i])).encode())
    gz.close()
    raw.close()
    raw, gz = gz_writer(p_small, 6)
    gz.write(b"id\trank_hash\n")
    for i in range(N):
        if in_small[i]:
            gz.write(("%s\t%016x\n" % (ids[i], H[i])).encode())
    gz.close()
    raw.close()
    json.dump(dict(seed=sw.SEED, rule="keep the K works with the lowest uint64(SHA-256(SEED|id)[:8]); written in snapshot part order", k=K, pool_works=N,
                   cutoff_rank_hash="%016x" % cutoff, files=files, size_stats=stats["small"], ids_small=dict(file="small_ids.tsv.gz", sha256=sha_file(p_small)),
                   ids_pool=dict(file="pool_ids.tsv.gz", sha256=sha_file(p_ids))), open(os.path.join(out, "small_result.json"), "w"), indent=1)
    timings["ids_s"] = round(time.time() - t0, 1)

    # ---- bindings
    mt = {s: Matcher(agg[s]) for s in agg}
    fam = {s: families(agg[s], mt[s], A_MIN, d07a_range) for s in agg}
    drawn = {}
    for s in agg:
        bd = draw_bindings(agg[s], int(env["BIND_K"]), int(env["BIND_D07A"]), int(env["BIND_SEED"]), floors, d07a_range)
        rows = []
        for q in ("D07a", "D08", "D09", "D10", "D11", "D13"):
            for b in bd[q]:
                rows.append(dict(query=q, binding=b, small=mt["small"].match(q, b), large=mt["large"].match(q, b)))
        crng = random.Random(f"{env['BIND_SEED']}/bind-concepts")
        for t in _pick(crng, [x for x, c in agg[s]["concepts_w"].items() if c >= floors["D11"]] or list(agg[s]["concepts_w"]), int(env["BIND_K"])):
            b = {"topic": t}
            rows.append(dict(query="D11 (concepts variant)", binding=b, small=mt["small"].d11(b, "concepts_w"), large=mt["large"].d11(b, "concepts_w")))
        drawn[s] = rows
    fld = {s: agg[s]["fields"] for s in agg}
    elig = {s: dict(works=agg[s]["n"], authorships_present=fld[s]["authorships"][3], keywords_present=fld[s]["keywords"][3], type_present=fld[s]["type"][3]) for s in agg}
    insert = dict(small_outside=N - K, large_outside=0, need=int(env["INSERT_NEED"]))
    tdist = {s: sorted(agg[s]["type"].items(), key=lambda kv: (-kv[1], str(kv[0]))) for s in agg}
    for s in agg:
        stats[s]["fields"] = {k: dict(zip(STATES, v)) for k, v in fld[s].items()}
        stats[s]["types"] = [[("null" if k is None else k), n] for k, n in tdist[s]]
        stats[s]["families"] = fam[s]
        stats[s]["eligible"] = elig[s]
    timings["total_s"] = round(time.time() - t_start, 1)
    ru = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    ruc = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    sha_kit = {f: sha_file(os.path.join(HERE, f)) for f in ("build_sizes.py", "analyze.py", "sample_works.py", "manifest.json", "config.env")}
    result = dict(label=a.label, release=env["OA_RELEASE"], seed=sw.SEED, pool_threshold="%016x" % summ["threshold"], pool_target=summ["pool_target"], pool_parts=len(names),
                  k_small=K, cutoff_rank_hash=dict(small="%016x" % cutoff, large="%016x" % max(H)), sizes=stats, rank_table=rank_table, checks=checks, drawn=drawn,
                  min_binding=A_MIN, d07a_range=list(d07a_range), insert=insert, keys_needed=int(env["KEYS_NEEDED"]), id_lists=id_info,
                  timings_s=timings, peak_rss_main_mb=round(ru / 1024), peak_rss_worker_mb=round(ruc / 1024), workers=a.workers, kit_sha256=sha_kit,
                  bind=dict(seed=int(env["BIND_SEED"]), K=int(env["BIND_K"]), d07a=int(env["BIND_D07A"]), floors=floors), partial=bool(a.parts))
    json.dump(result, open(os.path.join(out, "sizes_result.json"), "w"), indent=1)
    man_out = dict(kit="openalex-small-20261204", label=a.label, release=env["OA_RELEASE"], seed=sw.SEED, pool_threshold="%016x" % summ["threshold"], k_small=K,
                   cutoff_rank_hash=result["cutoff_rank_hash"], pool_works=N, large_works=N, small_works=K, large_rule="the whole pool", script_sha256=sha_kit,
                   pool_summary_sha256=sha_file(os.path.join(root, "pool_summary.json")), pool_sha256_sha256=sha_file(os.path.join(root, "pool.sha256")),
                   small_files=files, ids=id_info, pool_ids=dict(file="pool_ids.tsv.gz", sha256=sha_file(p_ids)), small_ids=dict(file="small_ids.tsv.gz", sha256=sha_file(p_small)),
                   raw_json_bytes=dict(small=stats["small"]["bytes_total"], large=stats["large"]["bytes_total"]), min_binding=A_MIN,
                   scale_names=dict(small="openalex_small", large="openalex_large"), partial=bool(a.parts))
    json.dump(man_out, open(os.path.join(out, "sizes_manifest.json"), "w"), indent=1)
    with open(os.path.join(out, "analysis.txt"), "w") as fh:
        fh.write(analyze.render(result))
    nbad = sum(1 for s in ("small", "large") for r in drawn[s] if not analyze.binding_ok(r, s, A_MIN, d07a_range))
    fails = [c for c in checks if not c["ok"]]
    if not fails:
        shutil.rmtree(os.path.join(out, "work"), ignore_errors=True)  # the shards are scratch; kept on a failure for the diagnosis
    log("finished in %.0fs, peak RSS main %d MB, workers %d MB" % (timings["total_s"], result["peak_rss_main_mb"], result["peak_rss_worker_mb"]))
    final = "FINAL %s works_pool=%d small=%d checks=%d failed=%d bindings_below_min=%d" % ("PASS" if not fails else "FAIL", N, K, len(checks), len(fails), nbad)
    print(final, flush=True)
    sys.exit(0 if not fails else 4)


if __name__ == "__main__":
    main()
