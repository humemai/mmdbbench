"""Data kit data-text-vector-20261204 (humemai/mmdbbench#338 text search lane, #342 vector, lifecycle and cross-model lanes).

    python dl.py PHASE RESULT_DIR          (run by run_ab.sh; PHASE = the OUT label)

Phases: verify-vectors, caselaw-aux, beir-nq, beir-hotpotqa, courtlistener, cold-ids, cold-full, join-probe, s2-sample, s2-listing, smoke.
The sources, sizes, expected checksums and counts are in manifest.json (written by gen_manifest.py from the source hosts and from earlier finished records).
Every file is written as NAME.part, resumed from its size with HTTP range requests, and moved into place only after its size and checks pass. The sha256 of every
file is recorded in RESULT_DIR/files.sha256 (sha256sum format) and RESULT_DIR/result.json. Exit: 0 pass, 1 a check failed, 4 a precondition failed (disk, a missing input),
2 usage. cold-ids and join-probe need pyarrow and numpy (run_ab.sh adds them with uv); every other phase is standard library only.
"""
import base64
import hashlib
import io
import json
import os
import shutil
import sys
import time
import urllib.error
from http.client import HTTPException
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
MAN = json.load(open(os.environ.get("DTV_MANIFEST") or os.path.join(HERE, "manifest.json")))  # DTV_MANIFEST: laptop test only
PH = MAN["phases"]
ROOT = os.environ.get("DATA_ROOT") or os.path.join(os.path.expanduser("~"), "build-scratch", "mmdb-data")
ROOTS = {"VEC": os.path.join(ROOT, "vectors"), "TEXT": os.path.join(ROOT, "text"), "GRAPH": os.path.join(ROOT, "graph")}
UA = {"User-Agent": "mmdbbench-data-kit/1"}
CHUNK = 1 << 20
DISK_FACTOR = 2  # refuse with less than 2x the free disk that the phase needs
RES = {}  # the result record, written at the end
ROWS = []


def say(*a):
    print(*a, flush=True)


def dest_of(key):
    head, _, rest = key.partition("/")
    return os.path.join(ROOTS[head], rest) if head in ROOTS else key


def http(url, headers=None, method="GET", timeout=120):
    return urllib.request.urlopen(urllib.request.Request(url, method=method, headers={**UA, **(headers or {})}), timeout=timeout)


def head(url):
    with http(url, method="HEAD", timeout=60) as r:
        return {k.lower(): v for k, v in r.headers.items()}


def sha_file(path, md5=False, prefix_at=None):
    s = hashlib.sha256()
    m = hashlib.md5() if md5 else None
    p = hashlib.sha256() if prefix_at else None
    n = 0
    pre = None
    with open(path, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            if p is not None and n < prefix_at:
                k = min(len(b), prefix_at - n)
                p.update(b[:k])
                if n + k == prefix_at:
                    pre = p.hexdigest()
            s.update(b)
            if m is not None:
                m.update(b)
            n += len(b)
    return s.hexdigest(), (m.hexdigest() if m else None), n, pre


def need_disk(path, need):
    os.makedirs(path, exist_ok=True)
    free = shutil.disk_usage(path).free
    ok = free >= DISK_FACTOR * need
    say(f"disk: {free / 1e9:.1f} GB free at {path}, phase needs {need / 1e9:.2f} GB, rule {DISK_FACTOR}x -> {'ok' if ok else 'REFUSED'}")
    if not ok:
        RES["refused"] = f"{free} bytes free, {DISK_FACTOR} x {need} needed"
        finish(4, "FINAL FAIL refused: less than 2x the needed free disk")
    return free


def fetch(url, part, want, start=0):
    """append the bytes [start, start+want) of url to `part`, resuming from its size; a broken connection is retried"""
    tries = 0
    while True:
        have = os.path.getsize(part) if os.path.exists(part) else 0
        if have >= want:
            return
        rng = f"bytes={start + have}-{start + want - 1}"
        try:
            with http(url, {"Range": rng}) as r:
                if r.status != 206:
                    if have > 0 or start > 0 or int(r.headers.get("Content-Length", want)) != want:
                        raise RuntimeError(f"the host answered {r.status} to a range request")
                    have = 0
                    mode = "wb"
                else:
                    mode = "ab"
                with open(part, mode) as f:
                    while True:
                        b = r.read(CHUNK)
                        if not b:
                            break
                        f.write(b)
            tries = 0
        except (OSError, RuntimeError, HTTPException) as e:  # URLError, a reset, a timeout, IncompleteRead: the next pass resumes
            tries += 1
            say(f"{part}: {e!r}, retry {tries}")
            if tries >= 20 or isinstance(e, RuntimeError):
                raise
            time.sleep(min(60, 5 * tries))


def record(row):
    ROWS.append(row)
    say(json.dumps(row))


def finish(code, verdict):
    RES["rows"] = ROWS
    RES["all_ok"] = code == 0
    RES["verdict"] = verdict
    out = RESULT_DIR
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "result.json"), "w") as f:
        json.dump(RES, f, indent=1)
    with open(os.path.join(out, "files.sha256"), "w") as f:
        for r in ROWS:
            if r.get("sha256") and r.get("path") and r.get("status") == "OK":
                f.write(f"{r['sha256']}  {r['path']}\n")
    say(verdict)
    sys.exit(code)


def get_one(e, dest, smoke=False):
    """download one manifest entry into dest, check size, host md5 and the expected sha256; returns the row"""
    rel, url = e["rel"], e["url"]
    path = os.path.join(dest, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    row = {"file": rel, "url": url, "path": path, "bytes_wanted": e["bytes"]}
    try:
        h = head(url)
    except (OSError, urllib.error.URLError) as ex:
        row["status"] = f"FAIL: HEAD {ex!r}"
        return row
    row["host_content_length"], row["host_etag"], row["host_last_modified"] = h.get("content-length"), h.get("etag"), h.get("last-modified")
    if int(h.get("content-length", -1)) != e["bytes"]:
        row["status"] = f"FAIL: the host reports {h.get('content-length')} bytes, the manifest has {e['bytes']} (the source changed)"
        return row
    if e.get("host", {}).get("etag") and h.get("etag") != e["host"]["etag"]:
        row["note_etag_changed"] = f"manifest {e['host']['etag']}, now {h.get('etag')}"
    part = path + ".part"
    t0 = time.time()
    if smoke:
        n = min(65536, e["bytes"])
        if os.path.exists(part):
            os.remove(part)
        fetch(url, part, n)
        row.update(smoke_bytes=os.path.getsize(part), status="OK")
        os.remove(part)
        return row
    if os.path.exists(path) and os.path.getsize(path) == e["bytes"]:
        row["note"] = "already in place, hashed again"
    else:
        before = os.path.getsize(part) if os.path.exists(part) else 0
        fetch(url, part, e["bytes"])
        os.replace(part, path)
        dt = max(1e-9, time.time() - t0)
        row.update(resumed_from_bytes=before, download_seconds=round(dt, 1), download_mb_per_s=round((e["bytes"] - before) / 1e6 / dt, 1))
    sha, md5, n, _ = sha_file(path, md5=True)
    row.update(bytes=n, sha256=sha, md5=md5)
    st = "OK"
    if n != e["bytes"]:
        st = f"FAIL: {n} bytes"
    if st == "OK" and e.get("sha256") and e["sha256"] != sha:
        st = "FAIL: sha256 differs from the expected one"
    want_md5 = e.get("md5") or e.get("host", {}).get("md5_hex")
    if st == "OK" and want_md5:
        row["md5_expected"] = want_md5
        if want_md5 != md5:
            st = "FAIL: md5 differs from the one the source publishes"
        else:
            row["md5_matches_source"] = True
    row["status"] = st
    return row


# ---------------------------------------------------------------------------------------------------------------------------------------------------
def phase_verify():
    """read-only: every file already on the host is checked against its recorded size and sha256; a base file's header against its size; a large base file's first
    rows against the small prefix file; a small whole file's md5 against the source's published md5"""
    P = PH["verify-vectors"]
    base = ROOTS["VEC"]
    ents = {e["rel"]: e for e in P["files"]}
    ok = True
    for rel, e in ents.items():
        path = os.path.join(base, rel)
        row = {"file": rel, "path": path, "bytes_wanted": e["bytes"], "sha256_expected": e["sha256"], "source": e.get("source")}
        if not os.path.exists(path):
            row["status"] = "FAIL: missing"
            ok = False
            record(row)
            continue
        size = os.path.getsize(path)
        row["bytes"] = size
        if size != e["bytes"]:
            row["status"] = f"FAIL: {size} bytes, expected {e['bytes']}"
            ok = False
            record(row)
            continue
        small = None
        if rel.endswith("wikipedia_base_prefix10M.bin"):
            small = ents.get("wiki-cohere-768/wikipedia_base_prefix1M.bin")
        elif rel.endswith("caselaw_base_embeddings.bin"):
            small = ents.get("caselaw-1536/caselaw_base_prefix1M.bin")
        want_md5 = e.get("host_md5") if "range" not in e else None
        if want_md5 is None and e.get("host_md5_header") and size < (1 << 30):  # base64 of the md5 of the whole file, as the host sent it
            want_md5 = base64.b64decode(e["host_md5_header"]).hex()
        if size >= (1 << 30) and "range" not in e:
            want_md5 = None  # the host's md5 of a whole 100 GB blob says nothing about a prefix
        sha, md5, n, pre = sha_file(path, md5=bool(want_md5), prefix_at=small["bytes"] if small else None)
        row.update(sha256=sha, bytes_read=n)
        st = "OK" if sha == e["sha256"] else "FAIL: sha256 differs"
        if want_md5:
            row.update(md5=md5, host_md5=want_md5, md5_matches_source=md5 == want_md5)
            if md5 != want_md5:
                st = "FAIL: md5 differs from the one the source publishes"
        if small:
            row["prefix_sha256"] = pre
            row["prefix_equals_small_size_file"] = pre == small["sha256"]
            if pre != small["sha256"]:
                st = "FAIL: the first rows differ from the small-size prefix file"
        if "base" in rel and rel.endswith(".bin"):  # header: npts, dim (uint32 each); the file holds 8 + rows x dim x 4 bytes, the header keeps the whole file's count
            with open(path, "rb") as f:
                npts, dim = int.from_bytes(f.read(4), "little"), int.from_bytes(f.read(4), "little")
            rows_in_file = (size - 8) // (dim * 4)
            row.update(header_npts=npts, header_dim=dim, rows_in_file=rows_in_file, size_is_whole_rows=(size - 8) % (dim * 4) == 0)
            if (size - 8) % (dim * 4) != 0 or rows_in_file > npts:
                st = "FAIL: the size does not fit the header"
        row["status"] = st
        ok = ok and st == "OK"
        record(row)
    finish(0 if ok else 1, f"FINAL {'PASS' if ok else 'FAIL'} verify-vectors: {len(ents)} files, {sum(1 for r in ROWS if r['status'] == 'OK')} ok")


def phase_fetch(phase, smoke=False):
    P = PH[phase]
    dest = dest_of(P["dest"])
    ents = P["files"]
    todo = 0
    for e in ents:
        p = os.path.join(dest, e["rel"])
        have = os.path.getsize(p) if os.path.exists(p) else 0
        todo += 0 if have == e["bytes"] else e["bytes"] - (os.path.getsize(p + ".part") if os.path.exists(p + ".part") else 0)
    RES.update(phase=phase, dest=dest, bytes_to_fetch=todo, source_files=len(ents))
    if not smoke:
        need_disk(dest, todo)
    ok = True
    for e in ents:
        r = get_one(e, dest, smoke)
        ok = ok and r["status"] == "OK"
        record(r)
    if ok and not smoke:
        ok = extra_checks(phase, dest)
    finish(0 if ok else 1, f"FINAL {'PASS' if ok else 'FAIL'} {phase}: {len(ROWS)} files")


def count_lines(path):
    n = 0
    with open(path, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            n += b.count(b"\n")
    return n


def extra_checks(phase, dest):
    ok = True
    if phase == "caselaw-aux":
        exp = {"caselaw_base_metadata.jsonl": int(os.environ.get("DTV_CASELAW_ROWS", "7414023")), "caselaw_query_metadata.jsonl": int(os.environ.get("DTV_CASELAW_QROWS", "89812"))}  # rows of the single-vector set (docs/next-design.md 3.6)
        for rel, n in exp.items():
            p = os.path.join(dest, rel)
            got = count_lines(p)
            with open(p) as f:
                first = json.loads(f.readline())
            keys_ok = {"doc_id", "case_id", "date_filed", "court_jurisdiction", "court_type", "court_full_name"} <= set(first)
            chk = {"check": f"{rel} lines", "expected": n, "got": got, "keys_ok": keys_ok, "first_keys": sorted(first)}
            chk["status"] = "OK" if got == n and keys_ok else "FAIL"
            ok = ok and chk["status"] == "OK"
            record(chk)
        for rel in ("caselaw_query_filters.jsonl",):
            record({"check": f"{rel} lines (recorded, not asserted)", "got": count_lines(os.path.join(dest, rel)), "status": "OK"})
        for rel in ("caselaw_gt_filtered.bin", "caselaw_gt_filtered_1M.bin", "caselaw_gt_filtered_100K.bin"):
            with open(os.path.join(dest, rel), "rb") as f:
                hdr = [int.from_bytes(f.read(4), "little") for _ in range(2)]
            record({"check": f"{rel} header (npts, total results)", "got": hdr, "status": "OK"})
    return ok


def phase_beir(name):
    phase = f"beir-{name}"
    P = PH[phase]
    dest = dest_of(P["dest"])
    e = P["files"][0]
    RES.update(phase=phase, dest=dest, md5_expected=P["md5_expected"])
    need_disk(dest, e["bytes"] * 4)  # the zip and its extracted files (the corpus is several times the zip)
    r = get_one(e, dest)
    record(r)
    if r["status"] != "OK":
        finish(1, f"FINAL FAIL {phase}: download or md5 ({r['status']})")
    ex = os.path.join(dest, name)
    zpath = r["path"]
    with zipfile.ZipFile(zpath) as z:
        names = z.namelist()
        for nm in names:
            if nm.startswith("/") or ".." in nm.split("/"):
                finish(1, f"FINAL FAIL {phase}: unsafe name in the zip: {nm}")
        for nm in names:
            if nm.endswith("/"):
                continue
            tgt = os.path.join(dest, nm)
            os.makedirs(os.path.dirname(tgt), exist_ok=True)
            with z.open(nm) as src, open(tgt + ".part", "wb") as out:
                shutil.copyfileobj(src, out, CHUNK)
            os.replace(tgt + ".part", tgt)
    exp = P["expect"]
    files = {}
    for nm in names:
        if nm.endswith("/"):
            continue
        tgt = os.path.join(dest, nm)
        sha, _, n, _ = sha_file(tgt)
        files[nm] = n
        record({"file": nm, "path": tgt, "bytes": n, "sha256": sha, "status": "OK", "from": "extracted from the zip"})
    ok = True

    def check(label, got, want=None):
        nonlocal ok
        st = "OK" if want is None or got == want else "FAIL"
        ok = ok and st == "OK"
        record({"check": label, "got": got, "expected": want, "status": st})

    corpus = os.path.join(ex, "corpus.jsonl")
    ids = set()
    n = 0
    with open(corpus, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            ids.add(d["_id"])
            n += 1
    check("corpus.jsonl lines", n, exp["corpus_lines"])
    check("corpus ids unique", len(ids), n)
    qids = set()
    with open(os.path.join(ex, "queries.jsonl"), encoding="utf-8") as f:
        for line in f:
            qids.add(json.loads(line)["_id"])
    check("queries.jsonl lines (recorded)", len(qids))
    test_q, miss_c, miss_q, pairs = set(), 0, 0, 0
    with open(os.path.join(ex, "qrels", "test.tsv"), encoding="utf-8") as f:
        hdr = f.readline().rstrip("\n").split("\t")
        check("qrels/test.tsv header", hdr, ["query-id", "corpus-id", "score"])
        for line in f:
            a, b, _ = line.rstrip("\n").split("\t")
            pairs += 1
            test_q.add(a)
            miss_c += b not in ids
            miss_q += a not in qids
    check("qrels/test.tsv distinct test queries", len(test_q), exp["test_queries"])
    check("qrels/test.tsv judged pairs (recorded)", pairs)
    check("qrels corpus-ids missing from the corpus", miss_c, 0)
    check("qrels query-ids missing from queries.jsonl", miss_q, 0)
    RES["unpacked_files"] = files
    finish(0 if ok else 1, f"FINAL {'PASS' if ok else 'FAIL'} {phase}: md5 equals the BEIR README, counts and qrels checked")


# ---------------------------------------------------------------------------------------------------------------------------------------------------
class HttpRange(io.RawIOBase):
    """a read-only file over HTTP range requests with a small block cache, for pyarrow to read the footer and chosen columns of a parquet file"""
    BLOCK = 4 << 20

    def __init__(self, url, size):
        self.url, self.size, self.pos, self.cache, self.bytes, self.reqs = url, size, 0, {}, 0, 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def _block(self, i):
        b = self.cache.get(i)
        if b is None:
            lo, hi = i * self.BLOCK, min(self.size, (i + 1) * self.BLOCK) - 1
            for k in range(8):
                try:
                    with http(self.url, {"Range": f"bytes={lo}-{hi}"}) as r:
                        b = r.read()
                    break
                except (OSError, urllib.error.URLError, HTTPException):  # IncompleteRead is not an OSError (cold-ids failed on it, 2026-12-04)
                    if k == 7:
                        raise
                    time.sleep(3 * (k + 1))
            self.reqs += 1
            self.bytes += len(b)
            if len(self.cache) > 16:
                self.cache.pop(next(iter(self.cache)))
            self.cache[i] = b
        return b

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        n = min(n, self.size - self.pos)
        out = []
        while n > 0:
            i, o = divmod(self.pos, self.BLOCK)
            b = self._block(i)[o:o + n]
            out.append(b)
            self.pos += len(b)
            n -= len(b)
        return b"".join(out)

    def readinto(self, buf):
        d = self.read(len(buf))
        buf[:len(d)] = d
        return len(d)


def phase_cold_ids(smoke=False):
    """case id and opinion ids of every COLD case, read by range requests from the pinned revision (about 90 MB per part, the sources are not downloaded whole)"""
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq
    P = PH["cold-ids"]
    dest = dest_of(P["dest"])
    out = os.path.join(dest, "ids")
    need_disk(out if not smoke else RESULT_DIR, 4 * 10**9)
    parts = P["files"][:1] if smoke else P["files"]
    RES.update(phase="cold-ids", revision=P["revision"], dest=out, note="columns id and opinions.opinion_id only; the source parts are not hashed here, their pinned LFS sha256 is in the manifest")
    ok = True
    total_rows = total_ops = 0
    for e in parts:
        t0 = time.time()
        stem = e["rel"].split("-")[1]
        of = os.path.join(out if not smoke else RESULT_DIR, f"cold_ids_{stem}.parquet")
        os.makedirs(os.path.dirname(of), exist_ok=True)
        if os.path.exists(of) and not smoke:  # a finished part of an earlier pass of this phase: read back, not fetched again
            t_old = pq.read_metadata(of)
            sha, _, n, _ = sha_file(of)
            record({"file": e["rel"], "path": of, "bytes": n, "sha256": sha, "opinion_rows": t_old.num_rows, "note": "already in place", "status": "OK"})
            total_ops += t_old.num_rows
            continue
        f = HttpRange(e["url"], e["bytes"])
        pf = pq.ParquetFile(f)
        nrows = pf.metadata.num_rows
        tabs = []
        for g in range(pf.metadata.num_row_groups):
            tb = pf.read_row_group(g, columns=["id", "opinions.list.element.opinion_id"])
            ops = tb.column("opinions").combine_chunks()
            parent = pc.list_parent_indices(ops)
            flat = pc.list_flatten(ops).field("opinion_id")
            case = pc.take(tb.column("id").combine_chunks(), parent)
            tabs.append(pa.table({"case_id": case.cast(pa.int32()), "opinion_id": flat.cast(pa.int32())}))
        t = pa.concat_tables(tabs)
        pq.write_table(t, of + ".part", compression="zstd")
        os.replace(of + ".part", of)
        sha, _, n, _ = sha_file(of)
        st = "OK"
        ids_seen = pc.count_distinct(t.column("case_id")).as_py()
        total_rows += nrows
        total_ops += t.num_rows
        row = {"file": e["rel"], "path": of, "bytes": n, "sha256": sha, "source_rows": nrows, "opinion_rows": t.num_rows, "cases_with_opinions": ids_seen,
               "source_bytes_read": f.bytes, "requests": f.reqs, "seconds": round(time.time() - t0, 1), "source_sha256_pinned": e["sha256"], "status": st}
        record(row)
    RES.update(source_rows=total_rows, opinion_rows=total_ops)
    finish(0 if ok else 1, f"FINAL {'PASS' if ok else 'FAIL'} cold-ids: {len(parts)} parts, {total_rows} cases, {total_ops} opinion ids")


def phase_join_probe():
    """the measurement the design asks for before the cross-model dataset is fixed: how well the Caselaw ids join to the CourtListener citation map, and the density
    of the case-to-case graph inside the full single-vector set and its 1M and 3M prefixes. A finding is never a FAIL; a missing input is exit 4."""
    import numpy as np
    import pyarrow as pa
    import pyarrow.csv as pcsv
    import pyarrow.parquet as pq
    meta = os.path.join(ROOTS["VEC"], "caselaw-1536", "caselaw_base_metadata.jsonl")
    cold = os.path.join(dest_of(PH["cold-ids"]["dest"]), "ids")
    cmap = os.path.join(dest_of(PH["courtlistener"]["dest"]), f"citation-map-{PH['courtlistener']['dest'].split('-', 1)[1]}.csv.bz2")
    miss = [p for p in (meta, cmap) if not os.path.exists(p)] + ([] if os.path.isdir(cold) else [cold])
    n_cold = len([f for f in os.listdir(cold) if f.startswith("cold_ids_") and f.endswith(".parquet")]) if os.path.isdir(cold) else 0
    if n_cold != len(PH["cold-ids"]["files"]):  # a partial id set gives a wrong share (the first run passed on 10 of 32 parts)
        miss.append(f"{cold}: {n_cold} of {len(PH['cold-ids']['files'])} id parts")
    if miss:
        RES["missing_inputs"] = miss
        finish(4, f"FINAL FAIL join-probe: missing inputs {miss} (run caselaw-aux, courtlistener and cold-ids first)")
    need_disk(RESULT_DIR, 10**9)
    t0 = time.time()
    n_expected = int(os.environ.get("DTV_CASELAW_ROWS", "7414023"))  # the env is for the laptop test only
    case = np.empty(n_expected, dtype=np.int64)
    bad_doc_id = 0
    n = 0
    with open(meta, "rb") as f:
        for i, line in enumerate(f):
            d = json.loads(line)
            case[i] = d["case_id"]
            bad_doc_id += d["doc_id"] != i
            n += 1
    assert n == n_expected, n
    say(f"metadata read: {n} rows, doc_id != line number in {bad_doc_id}, {time.time() - t0:.0f}s")
    order = np.argsort(case, kind="stable")
    cs = case[order]
    dup_case = int((cs[1:] == cs[:-1]).sum())
    parts = sorted(p for p in os.listdir(cold) if p.endswith(".parquet"))
    tb = pa.concat_tables([pq.read_table(os.path.join(cold, p)) for p in parts])
    cc, oo = tb.column("case_id").to_numpy().astype(np.int64), tb.column("opinion_id").to_numpy().astype(np.int64)
    pos = np.searchsorted(cs, cc)
    pos[pos >= n] = n - 1
    inset = cs[pos] == cc
    row_of_pair = order[pos[inset]]
    op_ids = oo[inset]
    o2 = np.argsort(op_ids, kind="stable")
    op_sorted, op_row = op_ids[o2], row_of_pair[o2]
    dup_op = int((op_sorted[1:] == op_sorted[:-1]).sum())
    rows_with_op = np.zeros(n, dtype=bool)
    rows_with_op[row_of_pair] = True
    say(f"COLD pairs {len(cc)}, in the Caselaw set {int(inset.sum())}, caselaw rows with an opinion id {int(rows_with_op.sum())}, {time.time() - t0:.0f}s")
    rd = pcsv.open_csv(cmap, read_options=pcsv.ReadOptions(block_size=64 << 20))
    names = rd.schema.names
    need = {"cited_opinion_id", "citing_opinion_id"}
    if not need <= set(names):
        RES["citation_map_header"] = names
        finish(4, f"FINAL FAIL join-probe: the citation map header is {names}, expected cited_opinion_id and citing_opinion_id")
    conv = pcsv.ConvertOptions(include_columns=sorted(need), column_types={k: pa.int64() for k in need})
    rd = pcsv.open_csv(cmap, read_options=pcsv.ReadOptions(block_size=64 << 20), convert_options=conv)
    tot = both = self_loops = 0
    keys = []
    nkeys = 0
    N = np.int64(n)

    def merge():
        nonlocal keys
        if len(keys) > 1:
            keys = [np.unique(np.concatenate(keys))]

    for batch in rd:
        a = batch.column("citing_opinion_id").to_numpy()
        b = batch.column("cited_opinion_id").to_numpy()
        tot += len(a)
        pa_, pb_ = np.searchsorted(op_sorted, a), np.searchsorted(op_sorted, b)
        pa_[pa_ >= len(op_sorted)] = len(op_sorted) - 1
        pb_[pb_ >= len(op_sorted)] = len(op_sorted) - 1
        m = (op_sorted[pa_] == a) & (op_sorted[pb_] == b)
        both += int(m.sum())
        ra, rb = op_row[pa_[m]], op_row[pb_[m]]
        sl = ra == rb
        self_loops += int(sl.sum())
        k = ra[~sl].astype(np.int64) * N + rb[~sl]
        keys.append(np.unique(k))
        nkeys += len(keys[-1])
        if len(keys) >= 16:
            merge()
    merge()
    K = keys[0] if keys else np.empty(0, dtype=np.int64)
    A, B = K // N, K % N
    res = {"caselaw_rows": n, "doc_id_not_equal_line_number": bad_doc_id, "duplicate_case_ids_in_metadata": dup_case, "cold_opinion_rows": int(len(cc)),
           "cold_opinion_rows_in_caselaw_set": int(inset.sum()), "caselaw_rows_with_opinion_id": int(rows_with_op.sum()),
           "share_caselaw_rows_with_opinion_id": float(rows_with_op.mean()), "opinion_ids_shared_by_two_cases": dup_op,
           "citation_map_edges": tot, "edges_with_both_ends_in_caselaw_set": both, "self_loop_case_edges": self_loops, "case_to_case_unique_edges": int(len(K)),
           "seconds": round(time.time() - t0)}
    for P_ in sorted({min(1_000_000, n), min(3_000_000, n), n}):
        m = (A < P_) & (B < P_)
        a, b = A[m], B[m]
        outd, ind = np.bincount(a, minlength=P_)[:P_], np.bincount(b, minlength=P_)[:P_]
        deg = outd + ind
        res[f"prefix_{P_}"] = {"edges": int(m.sum()), "share_nodes_with_an_edge": float((deg > 0).mean()), "share_nodes_with_out_edge": float((outd > 0).mean()),
                               "median_out_degree_all_nodes": float(np.median(outd)), "median_out_degree_of_nodes_with_out_edge": float(np.median(outd[outd > 0])) if (outd > 0).any() else None,
                               "median_in_degree_all_nodes": float(np.median(ind)), "mean_out_degree": float(outd.mean()), "max_in_degree": int(ind.max()), "max_out_degree": int(outd.max())}
    RES["join"] = res
    with open(os.path.join(RESULT_DIR, "join_probe.json"), "w") as f:
        json.dump(res, f, indent=1)
    with open(os.path.join(RESULT_DIR, "analysis.txt"), "w") as f:
        f.write("join of the Caselaw single-vector ids to the CourtListener citation map (via COLD opinion ids); every number is written by dl.py\n")
        for k, v in res.items():
            f.write(f"{k}: {json.dumps(v)}\n")
    finish(0, f"FINAL PASS join-probe: {res['share_caselaw_rows_with_opinion_id']:.3f} of the Caselaw rows have an opinion id, {res['case_to_case_unique_edges']} case-to-case edges")


# ---------------------------------------------------------------------------------------------------------------------------------------------------
def phase_s2_listing():
    """lists the sizes of the Semantic Scholar dataset files of the pinned release WITHOUT downloading any data. Needs an API key file (S2_API_KEY_FILE): the Datasets API
    answers 401 without one. The key is read from the file, sent only in the x-api-key header to api.semanticscholar.org, and never printed or written. Stops at a
    401 or at the fourth 429 of one dataset (waits 30, 60 and 120 s between tries)."""
    kf = os.environ.get("S2_API_KEY_FILE", "")
    if not kf or not os.path.isfile(kf):
        finish(4, "FINAL FAIL s2-listing: S2_API_KEY_FILE is not set or not a file. The Semantic Scholar Datasets API needs an API key; the owner provides it and says so first")
    key = open(kf).read().strip()
    P = PH["s2-listing"]
    rel = MAN["s2_release"]
    api = "https://api.semanticscholar.org/datasets/v1"
    stop = None
    for ds in P["datasets"]:
        d = None
        for wait in (0, 30, 60, 120):
            # the key allows 1 request per second; the Datasets API also answers 429 now and then and passes after a wait (seen 2026-12-04): at most 3 retries, then stop
            time.sleep(wait or 1.5)
            try:
                with http(f"{api}/release/{rel}/dataset/{ds}", {"x-api-key": key}) as r:
                    d = json.load(r)
                break
            except urllib.error.HTTPError as ex:
                if ex.code != 429 or wait == 120:
                    stop = f"{ds}: HTTP {ex.code}"
                    record({"dataset": ds, "status": f"STOP {ex.code}"})
                    break
        if d is None:
            break
        sizes = []
        for u in d.get("files", []):
            time.sleep(0.5)
            try:
                with http(u, {"Range": "bytes=0-0"}) as r:
                    cr = r.headers.get("Content-Range", "")
                    sizes.append(int(cr.rsplit("/", 1)[1]) if "/" in cr else -1)
            except (OSError, urllib.error.URLError):
                sizes.append(-1)
        record({"dataset": ds, "release": rel, "files": len(sizes), "bytes_total": sum(s for s in sizes if s > 0), "unreadable": sum(1 for s in sizes if s < 0),
                "readme_first_200": (d.get("README") or "")[:200], "status": "OK"})
    if stop:
        finish(1, f"FINAL FAIL s2-listing: stopped at {stop}")
    finish(0, "FINAL PASS s2-listing: file counts and sizes recorded, nothing downloaded")


def phase_smoke():
    """no big I/O: HEAD every source URL once (drift against the manifest), range-read 64 KB from the first file of each fetch phase, check the existing files'
    sizes on this host, read part 0's footer and one row group of the COLD parquet"""
    ok = True
    for ph, P in PH.items():
        if ph in ("verify-vectors", "join-probe", "s2-listing", "cold-full"):
            continue
        for e in P["files"][:2] if ph == "cold-ids" else P["files"]:
            r = get_one(e, os.path.join(RESULT_DIR, "scratch", ph), smoke=True)
            r["phase"] = ph
            ok = ok and r["status"] == "OK"
            record(r)
    for e in PH["verify-vectors"]["files"]:
        p = os.path.join(ROOTS["VEC"], e["rel"])
        st = os.path.exists(p) and os.path.getsize(p) == e["bytes"]
        ok = ok and st
        record({"phase": "verify-vectors", "file": e["rel"], "path": p, "exists_with_size": st, "status": "OK" if st else "FAIL"})
    shutil.rmtree(os.path.join(RESULT_DIR, "scratch"), ignore_errors=True)
    finish(0 if ok else 1, f"FINAL {'PASS' if ok else 'FAIL'} smoke: sources answer with the manifest's sizes, existing files have their sizes")


RESULT_DIR = ""


def main():
    global RESULT_DIR
    if len(sys.argv) != 3:
        say(__doc__)
        return 2
    phase, RESULT_DIR = sys.argv[1], sys.argv[2]
    os.makedirs(RESULT_DIR, exist_ok=True)
    RES.update(kit=MAN["kit"], phase=phase, started=time.strftime("%Y-%m-%dT%H:%M:%S%z"), data_root=ROOT)
    if phase == "verify-vectors":
        phase_verify()
    elif phase in ("caselaw-aux", "courtlistener", "s2-sample"):
        phase_fetch(phase)
    elif phase == "cold-full":
        phase_fetch("cold-full")
    elif phase in ("beir-nq", "beir-hotpotqa"):
        phase_beir(phase.split("-", 1)[1])
    elif phase == "cold-ids":
        phase_cold_ids(smoke=bool(os.environ.get("DTV_SMOKE_COLD")))
    elif phase == "join-probe":
        phase_join_probe()
    elif phase == "s2-listing":
        phase_s2_listing()
    elif phase == "smoke":
        phase_smoke()
    else:
        say(f"unknown phase {phase}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
