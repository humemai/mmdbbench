#!/usr/bin/env python3
"""REMOVE WHEN: the g1 regression (README.md here) is fixed. Diagnostic of the JVM vector vertex load: per call of 10,000 rows (to_java_float_array vectors, dim 96), the Java heap bytes allocated (used heap before and after, in calls where no GC ran) and the RssAnon change, split into split_float_vectors and the rest of create_vertices.
usage: python -I mem_phases.py --tree DIR --db NEWDIR [--calls N]"""
import argparse, gc, os, sys, time
sys.dont_write_bytecode = True
ap = argparse.ArgumentParser()
ap.add_argument("--tree", required=True); ap.add_argument("--db", required=True); ap.add_argument("--calls", type=int, default=8)
args = ap.parse_args()
sys.path.insert(0, os.path.abspath(args.tree))
import numpy as np
import jpype
import arcadedb as a
from arcadedb import graph_batch as gbm

def status(key):
    for line in open("/proc/self/status"):
        if line.startswith(key + ":"):
            return int(line.split()[1]) / 1024.0
rt = None
def heap():
    global rt
    if rt is None:
        rt = jpype.JClass("java.lang.Runtime").getRuntime()
    return (rt.totalMemory() - rt.freeMemory()) / 1048576.0
mx = None
def gcs():
    global mx
    if mx is None:
        mx = jpype.JClass("java.lang.management.ManagementFactory")
    return sum(int(g.getCollectionCount()) for g in mx.getGarbageCollectorMXBeans())

db = a.create_database(args.db)
db.command("sql", "CREATE VERTEX TYPE Article"); db.command("sql", "CREATE PROPERTY Article.vid INTEGER"); db.command("sql", "CREATE PROPERTY Article.embedding ARRAY_OF_FLOATS")
rows_n, dim = 10000, 96
rec = {}
real = gbm.split_float_vectors
def wrapped(*x, **k):
    h0, g0, r0 = heap(), gcs(), status("RssAnon")
    out = real(*x, **k)
    rec["split"] = (heap() - h0, gcs() - g0, status("RssAnon") - r0)
    return out
gbm.split_float_vectors = wrapped
gbc = db.graph_batch(batch_size=rows_n, commit_every=rows_n, use_wal=True)
gb = gbc.__enter__()
print(f"RESULT backend={a.__backend__} tree={args.tree}")
for k in range(args.calls):
    r = np.arange(k * rows_n, (k + 1) * rows_n, dtype=np.int64)
    mat = (((r[:, None] * 257 + np.arange(dim)[None, :] * 17) % 1000).astype(np.float32)) / np.float32(1000.0)
    rows = [{"vid": int(v), "embedding": a.to_java_float_array(mat[j])} for j, v in enumerate(r)]
    del mat
    rec.clear()
    time.sleep(0.05)
    h0, g0, r0 = heap(), gcs(), status("RssAnon")
    t0 = time.perf_counter()
    rids = gb.create_vertices("Article", rows)
    dt = time.perf_counter() - t0
    h1, g1, r1 = heap(), gcs(), status("RssAnon")
    sp = rec.get("split", (float("nan"), 0, float("nan")))
    print(f"CALL k={k} wall_ms={1000 * dt:.1f} heap_delta_mib={h1 - h0:.1f} gc_during={g1 - g0} anon_delta_mib={r1 - r0:.1f} | split: heap_delta_mib={sp[0]:.1f} gc={sp[1]} anon_delta_mib={sp[2]:.1f}")
    del rows, rids
gbc.__exit__(None, None, None)
db.close()
