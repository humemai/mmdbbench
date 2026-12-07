#!/usr/bin/env python3
"""sift_table.py [LOGDIR]: recall and size tables (markdown) from the SIFT lines of nvq-sift.sh logs (default ~/build-scratch/nvq-sift-full). Nothing is typed by hand: every number comes from a log line."""
import os, re, sys
d = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/build-scratch/nvq-sift-full")
ARMS = [("NONE", "NONE"), ("PRODUCT", "PRODUCT"), ("FUSED", "PRODUCT + fusedPQ"), ("FUSEDNVQ", "PRODUCT + fusedPQ + nvq"), ("NVQ", "PRODUCT + nvq")]
recall, sizes, feats = {}, {}, {}
for arm, _ in ARMS:
    p = os.path.join(d, arm + ".log")
    if not os.path.exists(p): continue
    for l in open(p, errors="replace"):
        m = re.search(r"SIFT arm=(\S+) ef=(\d+) recall@10=([\d.]+) short=(\d+) dup=(\d+) queries=(\d+)", l)
        if m: recall.setdefault(arm, {})[int(m[2])] = (m[3], m[4], m[5], m[6])
        m = re.search(r"SIFT arm=(\S+) FILE (\S+) (\d+)", l)
        if m: sizes.setdefault(arm, {})[m[2]] = int(m[3])
        m = re.search(r"SIFT arm=(\S+) features=(.*)", l)
        if m: feats[arm] = m[2]
efs = [10, 50, 100, 200, 400]
print("UNTIMED. SIFT-1M, 10000 queries, k=10, default rerank (PRODUCT arms: rerankOversample 10, 32 subspaces, 256 clusters), recall@10 against the exact neighbours of the dataset; SQL vectorNeighbors, fresh session after close.\n")
print("| arm | " + " | ".join(f"ef {e}" for e in efs) + " | short / dup answers (all ef) | graph features |")
print("|---|" + "---|" * (len(efs) + 2))
for arm, label in ARMS:
    r = recall.get(arm)
    if not r: print(f"| {label} | " + " | ".join("PENDING" for _ in efs) + " | | |"); continue
    sh = sum(int(v[1]) for v in r.values()); du = sum(int(v[2]) for v in r.values())
    print(f"| {label} | " + " | ".join(r[e][0] if e in r else "-" for e in efs) + f" | {sh} / {du} | {feats.get(arm, '?')} |")
def kind(n):
    if n.endswith(".vecgraph") or ".vecgraph" in n: return "graph"
    if ".vecpq" in n: return "pq"
    if ".bucket" in n: return "records"
    if "vec" in n and ("idx" in n or "ord" in n or "loc" in n): return "vec-index-other"
    return "other"
print("\n| arm | records (bucket files) MB | .vecgraph MB | .vecpq MB | other vector index files MB | other MB | database total MB |")
print("|---|---|---|---|---|---|---|")
MB = 1048576
for arm, label in ARMS:
    s = sizes.get(arm)
    if not s: print(f"| {label} | PENDING | | | | | |"); continue
    tot = s.get("TOTAL", sum(v for k, v in s.items() if k != "TOTAL")); by = {}
    for n, v in s.items():
        if n != "TOTAL": by[kind(n)] = by.get(kind(n), 0) + v
    print(f"| {label} | " + " | ".join(f"{by.get(k, 0) / MB:.1f}" for k in ("records", "graph", "pq", "vec-index-other", "other")) + f" | {tot / MB:.1f} |")
print("\nFiles per arm (bytes), as logged:")
for arm, label in ARMS:
    if arm in sizes: print(f"- {label}: " + ", ".join(f"{n}={v}" for n, v in sorted(sizes[arm].items())))
