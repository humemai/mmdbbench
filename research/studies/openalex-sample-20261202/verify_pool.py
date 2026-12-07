"""Verify the pool written by sample_works.py against the pinned snapshot manifest and write the part verification log.
For every part: stream bytes and records equal the manifest (checked when the part was read), the pool file re-reads, every selected
line has rank hash below the pool threshold, ids are unique in the whole pool. Writes OUT/verify.log (one line per part), OUT/pool.sha256,
OUT/pool_summary.json and ends with one FINAL line (also printed). Exit 0 PASS, 4 FAIL.
Run: python3 -I verify_pool.py --manifest manifest.json --pool DIR --out DIR [--parts i,j] [--pool-target N]"""
import argparse, gzip, hashlib, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sample_works as sw  # noqa: E402  (our own pinned code)

ap = argparse.ArgumentParser()
ap.add_argument("--manifest", required=True); ap.add_argument("--pool", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--parts", default=""); ap.add_argument("--pool-target", type=int, default=4_200_000)
a = ap.parse_args()
man = json.load(open(a.manifest)); thr = sw.threshold(a.pool_target, man["record_count"])
jobs = list(enumerate(man["files"]))
if a.parts:
    keep = {int(x) for x in a.parts.split(",")}; jobs = [(i, f) for i, f in jobs if i in keep]
fails = []; seen = set(); tot = dict(lines=0, selected=0, gz=0, sel_raw=0)
log = open(os.path.join(a.out, "verify.log"), "w"); sums = open(os.path.join(a.out, "pool.sha256"), "w")
for i, f in jobs:
    n = sw.part_name(f["url"]); rj = os.path.join(a.pool, n + ".json"); pf = os.path.join(a.pool, n + ".jsonl.gz")
    ok = True; why = []
    if not (os.path.exists(rj) and os.path.exists(pf)):
        fails.append(n); log.write("%04d %s MISSING\n" % (i, n)); continue
    r = json.load(open(rj)); h = hashlib.sha256(); lines = 0
    if not (r["bytes_match"] and r["records_match"] and r["manifest_bytes"] == f["meta"]["content_length"] and r["manifest_records"] == f["meta"]["record_count"]):
        ok = False; why.append("manifest-mismatch")
    with open(pf, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""): h.update(b)
    with gzip.open(pf, "rb") as g:
        for ln in g:
            ln = ln.rstrip(b"\n"); lines += 1
            idb = ln[7:ln.index(b'"', 27)] if ln.startswith(sw.PREFIX) else sw.extract_id(ln).encode()
            if int.from_bytes(hashlib.sha256(sw.SEED_B + idb).digest()[:8], "big") >= thr: ok = False; why.append("rank-above-threshold")
            if idb in seen: ok = False; why.append("duplicate-id")
            seen.add(idb)
    if lines != r["selected"]: ok = False; why.append("selected-count")
    sums.write("%s  %s\n" % (h.hexdigest(), os.path.basename(pf)))
    log.write("%04d %s %s stream_bytes=%d records=%d selected=%d stream_sha256=%s pool_file_sha256=%s%s\n" % (
        i, n, "OK" if ok else "FAIL", r["compressed_bytes"], r["lines"], r["selected"], r["compressed_sha256"], h.hexdigest(), "" if ok else " " + ",".join(sorted(set(why)))))
    tot["lines"] += r["lines"]; tot["selected"] += r["selected"]; tot["gz"] += r["compressed_bytes"]; tot["sel_raw"] += r["selected_uncompressed_bytes"]
    if not ok: fails.append(n)
want = (sum(f["meta"]["record_count"] for _, f in jobs), sum(f["meta"]["content_length"] for _, f in jobs))
if (tot["lines"], tot["gz"]) != want: fails.append("totals")
summ = dict(parts=len(jobs), snapshot_records_read=tot["lines"], snapshot_bytes_read=tot["gz"], pool_works=tot["selected"], pool_json_bytes=tot["sel_raw"],
            expected_records=want[0], expected_bytes=want[1], pool_target=a.pool_target, seed=sw.SEED, threshold=thr, failures=fails)
json.dump(summ, open(os.path.join(a.out, "pool_summary.json"), "w"), indent=1)
final = "FINAL %s parts=%d records=%d bytes=%d pool_works=%d failures=%d" % ("PASS" if not fails else "FAIL", len(jobs), tot["lines"], tot["gz"], tot["selected"], len(fails))
log.write(final + "\n"); log.close(); sums.close(); print(final)
sys.exit(0 if not fails else 4)
