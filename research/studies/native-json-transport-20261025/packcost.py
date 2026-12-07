#!/usr/bin/env python3
"""Python-side cost of the pieces a binary columnar crossing would need, 1M rows, no database (indicative). Run inside quiet_build, cores 8-13.
Compares, per column kind, the JSON route (tolist + dict build + json.dumps) with the binary route (numpy tobytes; strings as one UTF-8 blob + int32 offsets)."""
import json, sys, time
import numpy as np
N = int(sys.argv[1]) if len(sys.argv) > 1 else 1_000_000; DIM = 32
pc = time.perf_counter; out = {}
def best(fn, reps=3):
    r = []
    for _ in range(reps):
        t = pc(); fn(); r.append(pc() - t)
    return round(min(r), 3)
ids = np.arange(N, dtype=np.int64); grp = ids % 1000; val = (ids * 37 % 10007) / 7.0
cat = ["c%d" % (k % 20) for k in range(N)]; txt = ["row-%d-%s" % (k, "x" * (k % 24)) for k in range(N)]
vec = np.random.default_rng(7).standard_normal((N, DIM), dtype=np.float32)
out["N"] = N; out["dim"] = DIM
# JSON route, whole mixed table in 10k-row chunks (what insert_many does after the 100k slices of dataframe.py)
cols = {"id": ids, "grp": grp, "val": val, "cat": cat, "txt": txt, "vec": vec}
names = list(cols)
def json_route(names=names, cols=cols):
    for lo in range(0, N, 10_000):
        lists = [(cols[k][lo:lo + 10_000].tolist() if hasattr(cols[k], "tolist") else cols[k][lo:lo + 10_000]) for k in names]
        rows = [dict(zip(names, r)) for r in zip(*lists)]
        json.dumps(rows, allow_nan=False)
out["json_route_all_columns_s"] = best(json_route, 2)
out["json_route_numvec_s"] = best(lambda: json_route(["id", "grp", "val", "vec"]), 2)
out["json_route_strings_only_s"] = best(lambda: json_route(["cat", "txt"]), 2)
# binary route
out["bin_numeric_tobytes_s"] = best(lambda: b"".join(np.ascontiguousarray(c).tobytes() for c in (ids, grp, val)))
out["bin_vector_tobytes_s"] = best(lambda: np.ascontiguousarray(vec).tobytes())
def pack_str_ascii(col):
    blob = "".join(col)
    if not blob.isascii(): raise ValueError
    off = np.zeros(N + 1, dtype=np.int32); np.cumsum(np.fromiter(map(len, col), dtype=np.int32, count=N), out=off[1:])
    return off.tobytes() + blob.encode("ascii")
out["bin_strings_ascii_join_s"] = best(lambda: (pack_str_ascii(cat), pack_str_ascii(txt)))
def pack_str_utf8(col):
    parts = [s.encode("utf-8") for s in col]
    off = np.zeros(N + 1, dtype=np.int32); np.cumsum(np.fromiter(map(len, parts), dtype=np.int32, count=N), out=off[1:])
    return off.tobytes() + b"".join(parts)
out["bin_strings_utf8_perstring_s"] = best(lambda: (pack_str_utf8(cat), pack_str_utf8(txt)))
out["bytes"] = {"numeric": 24 * N, "vector": 4 * DIM * N, "strings_blob_and_offsets": sum(len(s) for s in cat) + sum(len(s) for s in txt) + 8 * (N + 1)}
print(json.dumps(out, indent=1))
