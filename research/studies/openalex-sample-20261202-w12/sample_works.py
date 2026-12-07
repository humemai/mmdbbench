#!/usr/bin/env python3
"""Streaming seeded sample of the OpenAlex works snapshot (release 2026-10-14).

Selection rule (stable function of the work id, independent of file order):
    h(id) = first 8 bytes of SHA-256(SEED + "|" + id), read as a big-endian uint64
    keep the work iff h(id) < floor(p * 2**64)
A larger p keeps a superset, so sizes are nested. This script keeps the POOL
(p = pool_target / N); the small size is the sub-selection h < small threshold,
made by make_small.py. Records are copied byte for byte (the JSON line as published).

Each part is streamed over HTTPS (anonymous), decompressed in memory, never stored.
Per part a result JSON is written (compressed bytes and sha256 of the stream, line
counts, selected count, checks against the manifest). Parts with a result file are skipped
on restart, so the job can resume.

Run: python3 -I sample_works.py --manifest manifest.json --outdir DIR [--workers 3] [--parts i,j,k]
"""
import argparse, gzip, hashlib, json, os, sys, time, zlib
import urllib.request
from concurrent.futures import ProcessPoolExecutor, as_completed

SEED = "mmdbbench-next-openalex-2026-10-14"
BASE = "https://openalex.s3.amazonaws.com/"
PREFIX = b'{"id":"https://openalex.org/W'
CHUNK = 8 * 1024 * 1024


def threshold(target, total):
    return (target << 64) // total


def work_hash(id_str):
    d = hashlib.sha256((SEED + "|" + id_str).encode()).digest()
    return int.from_bytes(d[:8], "big")


def part_name(url):
    # s3://openalex/data/jsonl/works/updated_date=2016-06-24/part_0000.gz -> 2016-06-24_part_0000
    tail = url.split("/works/", 1)[1]
    d, p = tail.split("/")
    return d.split("=")[1] + "_" + p.replace(".gz", "")


def extract_id(line):
    if line.startswith(PREFIX):
        j = line.index(b'"', 27)
        return line[7:j].decode()
    return json.loads(line)["id"]


def process_part(args):
    url, expect_bytes, expect_records, thr, outdir = args
    name = part_name(url)
    resj = os.path.join(outdir, name + ".json")
    if os.path.exists(resj):
        return json.load(open(resj))
    key = url.replace("s3://openalex/", "")
    tmp = os.path.join(outdir, name + ".jsonl.gz.tmp")
    last_err = None
    for attempt in range(5):
        try:
            t0 = time.time()
            req = urllib.request.Request(BASE + key)
            resp = urllib.request.urlopen(req, timeout=120)
            sha = hashlib.sha256()
            nbytes = 0
            dec = zlib.decompressobj(31)
            carry = b""
            lines = sel = unprefixed = 0
            raw_all = raw_sel = 0
            members = 1
            finished = False
            with open(tmp, "wb") as raw_out:
                out = gzip.GzipFile(fileobj=raw_out, mode="wb", compresslevel=6, mtime=0)
                while True:
                    chunk = resp.read(CHUNK)
                    if not chunk:
                        break
                    sha.update(chunk)
                    nbytes += len(chunk)
                    while chunk:
                        data = dec.decompress(chunk)
                        if dec.eof:
                            finished = True
                            chunk = dec.unused_data
                            if chunk:
                                dec = zlib.decompressobj(31)
                                members += 1
                                finished = False
                        else:
                            finished = False
                            chunk = b""
                        if not data:
                            continue
                        buf = carry + data
                        parts = buf.split(b"\n")
                        carry = parts.pop()
                        for ln in parts:
                            if not ln:
                                continue
                            lines += 1
                            raw_all += len(ln) + 1
                            if ln.startswith(PREFIX):
                                j = ln.index(b'"', 27)
                                idb = ln[7:j]
                            else:
                                unprefixed += 1
                                idb = extract_id(ln).encode()
                            h = int.from_bytes(hashlib.sha256(SEED_B + idb).digest()[:8], "big")
                            if h < thr:
                                out.write(ln + b"\n")
                                sel += 1
                                raw_sel += len(ln) + 1
                if carry.strip():
                    raise RuntimeError("trailing partial line")
                if not finished:
                    raise RuntimeError("gzip stream not finished")
                out.close()
            res = dict(
                part=name, url=url, compressed_bytes=nbytes, compressed_sha256=sha.hexdigest(),
                lines=lines, selected=sel, unprefixed_lines=unprefixed, members=members,
                uncompressed_bytes=raw_all, selected_uncompressed_bytes=raw_sel,
                manifest_bytes=expect_bytes, manifest_records=expect_records,
                bytes_match=nbytes == expect_bytes, records_match=lines == expect_records,
                seconds=round(time.time() - t0, 1), attempts=attempt + 1,
            )
            if not (res["bytes_match"] and res["records_match"]):
                raise RuntimeError("mismatch with manifest: %r" % res)
            os.replace(tmp, os.path.join(outdir, name + ".jsonl.gz"))
            json.dump(res, open(resj + ".tmp", "w"))
            os.replace(resj + ".tmp", resj)
            return res
        except Exception as e:  # retry the whole part
            last_err = repr(e)
            print("retry", name, attempt, last_err, file=sys.stderr, flush=True)
            time.sleep(10 * (attempt + 1))
    raise RuntimeError("failed %s: %s" % (name, last_err))


SEED_B = (SEED + "|").encode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True, help="the snapshot's works manifest.json (pinned by sha256 in the kit)")
    ap.add_argument("--outdir", required=True, help="directory for the pool part files and per-part result JSON")
    ap.add_argument("--pool-target", type=int, default=4_200_000)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--parts", default="", help="comma list of manifest indexes: smoke and test runs only; empty = all parts")
    a = ap.parse_args()
    man = json.load(open(a.manifest))
    total = man["record_count"]
    thr = threshold(a.pool_target, total)
    jobs = list(enumerate(man["files"]))
    if a.parts:
        idx = {int(x) for x in a.parts.split(",")}
        jobs = [(i, f) for i, f in jobs if i in idx]
    outdir = a.outdir
    os.makedirs(outdir, exist_ok=True)
    print("seed", SEED, "pool_target", a.pool_target, "total", total, "thr", thr, "jobs", len(jobs), "workers", a.workers, flush=True)
    t0 = time.time()
    done_bytes = 0
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(process_part, (f["url"], f["meta"]["content_length"], f["meta"]["record_count"], thr, outdir)) for i, f in jobs]
        n = 0
        for fu in as_completed(futs):
            r = fu.result()
            n += 1
            done_bytes += r["compressed_bytes"]
            el = time.time() - t0
            print("done %d/%d %s lines=%d sel=%d %.1fs %.2f MB/s(cum)" % (n, len(jobs), r["part"], r["lines"], r["selected"], r["seconds"], done_bytes / el / 1e6), flush=True)
    print("ALL DONE", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()
