"""Summarize the yardstick (yardstick.sh): per arm and rep, warm p50 / p99 (median over the five warm passes, the
published warm metric) and the cold pass; then, per rep, ArcadeDB against Milvus and Qdrant, and main against the pin;
then the medians of those per-rep ratios. Also prints each arm's run stamp (temperature, throttle, suspend gap).

    python yardstick_summary.py <out/yardstick dir> <worktree results/ys_sparse dir>
"""
import glob
import json
import os
import re
import statistics
import sys

ydir, cdir = sys.argv[1], sys.argv[2]
files = {}
for f in glob.glob(os.path.join(ydir, "ys_arc-*_r*.json")):
    m = re.search(r"ys_(arc-pin|arc-new)_r(\d+)\.json", f)
    files[(m.group(1), int(m.group(2)))] = f
for f in glob.glob(os.path.join(cdir, "ys_*_r*.json")) + glob.glob(os.path.join(ydir, "ys_milvus_r*.json")) + glob.glob(os.path.join(ydir, "ys_qdrant_r*.json")):
    m = re.search(r"ys_(milvus|qdrant)_r(\d+)\.json", f)
    if m:
        files.setdefault((m.group(1), int(m.group(2))), f)
res = {}
for (arm, rep), f in sorted(files.items()):
    d = json.load(open(f))
    warm = [r for r in d if r["pass"] == "warm"]
    cold = [r for r in d if r["pass"] == "cold"][0]
    res[(arm, rep)] = dict(
        w50=statistics.median(r["query_p50_ms"] for r in warm), w99=statistics.median(r["query_p99_ms"] for r in warm),
        c50=cold["query_p50_ms"], c99=cold["query_p99_ms"], recall=statistics.median(r["recall_at_10"] for r in warm),
        build=d[0].get("build_s"), n=len(warm))
    print(f"{arm:8s} r{rep}: warm p50 {res[(arm, rep)]['w50']:7.3f} p99 {res[(arm, rep)]['w99']:7.3f}  cold p50 {cold['query_p50_ms']:7.3f} "
          f"p99 {cold['query_p99_ms']:7.3f}  recall {res[(arm, rep)]['recall']}  build {d[0].get('build_s')} s  ({len(warm)} warm passes)")
log = open(os.path.join(ydir, "yardstick.log")).read()
for line in log.splitlines():
    if "rc=" in line:
        arm = line.split()[0]
        t = re.findall(r"pkgtemp_mC=(\d+)", line)
        print(f"  {arm:22s} {line.split()[1]} temp {t} {' '.join(re.findall(r'(throttle_delta.*?pkg5=\d+|suspend_gap_delta_s=\S+(?: SLEPT-VOID)?)', line))}")
reps = sorted({r for _, r in res})
print("\nper-rep ratios (warm p50 / warm p99 / cold p50 / cold p99)")
pairs = [("arc-pin", "milvus"), ("arc-pin", "qdrant"), ("arc-new", "milvus"), ("arc-new", "qdrant"), ("arc-new", "arc-pin")]
med = {}
for a, b in pairs:
    rs = []
    for r in reps:
        if (a, r) in res and (b, r) in res:
            x, y = res[(a, r)], res[(b, r)]
            rs.append((x["w50"] / y["w50"], x["w99"] / y["w99"], x["c50"] / y["c50"], x["c99"] / y["c99"]))
    if rs:
        med[(a, b)] = [statistics.median(v[i] for v in rs) for i in range(4)]
        print(f"  {a} / {b}: " + "; ".join(" ".join(f"{v:.2f}" for v in x) for x in rs)
              + f"  -> median {' '.join(f'{v:.2f}' for v in med[(a, b)])}")
