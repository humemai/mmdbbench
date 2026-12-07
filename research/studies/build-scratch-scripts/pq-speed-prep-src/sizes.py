#!/usr/bin/env python3
"""sizes.py DBROOT [HEAP_MB]: per arm database, file sizes by class and the OUT-regime cap derived from them (README, 'Cap derivation'). stdlib only.
Class `records` = *.bucket files (the stored fp32 vectors live there); `index` = every other file (vector graph, ordinal/PQ side files, index pages)."""
import math, os, sys
root = sys.argv[1]; heap = float(sys.argv[2]) if len(sys.argv) > 2 else 1024.0
MB = 1048576.0
rows = {}
for arm in ("NONE", "PRODUCT", "FUSED"):
    d = os.path.join(root, arm, "db")
    if not os.path.isdir(d): continue
    rec = idx = 0; top = []
    for r, _, fs in os.walk(d):
        for f in fs:
            sz = os.path.getsize(os.path.join(r, f)); top.append((sz, f))
            if ".bucket" in f: rec += sz
            else: idx += sz
    rows[arm] = (rec / MB, idx / MB, sorted(top, reverse=True)[:6])
    print(f"{arm:8s} records {rec/MB:9.1f} MiB  index files {idx/MB:9.1f} MiB  total {(rec+idx)/MB:9.1f} MiB   largest: " + ", ".join(f"{f} {s/MB:.1f}" for s, f in sorted(top, reverse=True)[:4]))
if "PRODUCT" in rows and "NONE" in rows:
    hot_pq = rows["PRODUCT"][1]; fp32 = rows["NONE"][0]; native = 500.0
    cap = heap + native + 1.5 * hot_pq
    print(f"\nPQ hot set (PRODUCT index files) {hot_pq:.0f} MiB; fp32 record data {fp32:.0f} MiB; NONE hot set (records + index) {rows['NONE'][0] + rows['NONE'][1]:.0f} MiB")
    start = int(math.ceil(cap / 256.0) * 256); ladder = [max(1280, start - 256), start, start + 256, start + 512, start + 1024, start + 2048]
    open(os.path.join(root, "ladder.txt"), "w").write(" ".join(str(x) for x in ladder))
    print(f"cap ladder (MiB, captune.sh): {ladder}")
    print(f"start cap = heap {heap:.0f} + native/python/libs {native:.0f} + 1.5 x PQ hot set = {cap:.0f} MiB (captune.sh ladder starts here, rounded up to 256)")
    print(f"page-cache room at that cap if the JVM heap is full = cap - heap - native = {cap - heap - native:.0f} MiB; fp32 data does not fit if that is below {fp32:.0f} MiB: {'yes' if cap - heap - native < fp32 else 'NO'}")
if "FUSED" in rows and "PRODUCT" in rows:
    extra = rows["FUSED"][1] - rows["PRODUCT"][1]
    print(f"FUSED index files exceed PRODUCT by {extra:.1f} MiB" + ("  <-- 0: fusedPQ was NOT written (engine oddity, see README)" if abs(extra) < 1.0 else ""))
