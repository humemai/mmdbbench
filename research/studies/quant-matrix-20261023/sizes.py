#!/usr/bin/env python3
"""sizes.py DBROOT [OUT.json]: on-disk bytes per database and file class, for NONE INT8 BINARY PRODUCT FUSED (stdlib). Classes: records (*.bucket: the user's fp32 vectors live here in EVERY arm), vecgraph (the HNSW graph file; with
fusedPQ it also carries PQ codes of the neighbours), vecordmap, vecpq (PQ codebooks + codes), lsmvecidx (index pages: vector id -> record location and, for INT8/BINARY, the quantized vector rows), other. Extra = total minus NONE."""
import json, os, sys
root = sys.argv[1]; MB = 1048576.0
def cls(f):
    if ".bucket" in f: return "records"
    if f.endswith(".vecordmap"): return "vecordmap"
    if f.endswith(".vecgraphfp"): return "other"
    if ".vecgraph" in f or f.endswith(".vecgraph"): return "vecgraph"
    if f.endswith(".vecpq"): return "vecpq"
    if ".lsmvecidx" in f: return "lsmvecidx"
    return "other"
CL = ["records", "vecgraph", "vecordmap", "vecpq", "lsmvecidx", "other"]; rows = {}
for arm in ("NONE", "ENC8", "INT8", "BINARY", "PRODUCT", "FUSED"):
    d = os.path.join(root, arm, "db")
    if not os.path.isdir(d): continue
    t = dict.fromkeys(CL, 0)
    for r, _, fs in os.walk(d):
        for f in fs: t[cls(f)] += os.path.getsize(os.path.join(r, f))
    rows[arm] = t
print("MiB per file class".ljust(10) + "".join(c.rjust(11) for c in CL) + "total".rjust(10) + "extra vs NONE".rjust(15))
for arm, t in rows.items():
    tot = sum(t.values()); ex = tot - sum(rows["NONE"].values()) if "NONE" in rows else 0
    print(arm.ljust(10) + "".join(f"{t[c]/MB:11.1f}" for c in CL) + f"{tot/MB:10.1f}" + f"{ex/MB:+15.1f}")
if len(sys.argv) > 2: json.dump(rows, open(sys.argv[2], "w"), indent=1)
