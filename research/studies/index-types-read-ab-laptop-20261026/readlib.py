#!/usr/bin/env python3
"""REMOVE WHEN: the index-types-read-ab-laptop study is finished. readlib.py: the shared generator and helpers of build_tpl.py (template builder) and read_ab.py (the timed program).
Data (closed form, no random state): N documents of type T, row i (0 <= i < N) holds the key k = (i * P) % N with P = 7919 (prime; N must not be a multiple of it), so k is a permutation of 0..N-1 stored in SCRAMBLED order
(not ascending, not random-looking per slice) and the record of key k is rec(k): k INTEGER, s STRING 'user-%08d' % k (the string key), grp INTEGER k % 1000 (low cardinality: 1000 values, N/1000 rows each), val DOUBLE, txt STRING (payload, 11..60 chars).
KINDS = the index set of each template kind: (when, index type on k, index type on s, index type on grp). A and Z (Z = A again) share one template."""
import os
N = int(os.environ.get("READ_N", 1_000_000)); P = 7919; SLICE = 100_000; G = 1000
assert N % P != 0 and N >= 4000, "READ_N must be >= 4000 and not a multiple of 7919"
KINDS = {"A": ("before", "UNIQUE", "UNIQUE", "NOTUNIQUE"), "B": ("before", "UNIQUE_HASH", "UNIQUE_HASH", "NOTUNIQUE_HASH"), "C": ("before", "NOTUNIQUE", "NOTUNIQUE", "NOTUNIQUE"),
         "D": (None, None, None, None), "E": ("after", "UNIQUE", "UNIQUE", "NOTUNIQUE"), "F": ("after", "UNIQUE_HASH", "UNIQUE_HASH", "NOTUNIQUE_HASH")}
def skey(k): return "user-%08d" % k
def rec(k): return {"k": k, "s": skey(k), "grp": k % G, "val": (k * 37 % 10007) / 7.0, "txt": "payload-%d-%s" % (k, "x" * (k % 40))}
def row(i): return rec((i * P) % N)
def slice_rows(lo, hi): return [row(i) for i in range(lo, hi)]
def eq(x, y):
    if isinstance(y, float): return x is not None and abs(float(x) - y) <= 1e-9 * max(1.0, abs(y))
    return x == y
def same_rec(r, k): return r is not None and all(eq(r.get(p), v) for p, v in rec(k).items())
def grp_count(g): return (N - 1 - g) // G + 1
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():  # Linux >= 4.0: writing 5 to clear_refs resets the peak RSS (VmHWM) to the current RSS
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
def heap_mib(a):
    if a.__backend__ != "jvm": return 0.0
    try:
        import jpype
        return int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
    except Exception: return -1.0
def file_sizes(path):
    out = {}
    for dp, _, fs in os.walk(path):
        for f in fs: out[os.path.relpath(os.path.join(dp, f), path)] = os.path.getsize(os.path.join(dp, f))
    return out
def sizes_summary(files):  # index files end in 'idx' (.umtidx, .hidx ...); data buckets end in .bucket (seen in this laptop's databases)
    tot = sum(files.values()); idx = sum(v for f, v in files.items() if f.endswith("idx")); bkt = sum(v for f, v in files.items() if f.endswith(".bucket"))
    return tot, idx, bkt
