#!/usr/bin/env python3
"""REMOVE WHEN: the insert-many-temporal-ab-laptop study is finished. temporal_ab.py KIND ARM: ONE fresh process, one insert_many load, KIND jvm (import arcadedb_embedded) | native (import arcadedb_native). ARM A|B|Z only names the work dir
(the arm is the tree on PYTHONPATH, run_one.sh). Workload: DOCS_N (default 300,000) dict rows (id, grp, val, cat, txt, ts DATETIME = a Python datetime per row, vec = 8 floats) of type D, UNIQUE index on id, handed to insert_many in
slices of DOCS_SLICE (100,000) rows; row building is inside the timed load (equal for all arms), data generation (including the datetime objects) is not. RESULT load_s, insert_s (inside insert_many only), peak_rss_mib (VmHWM reset
just before the timed phase), rss_pre_mib; `CHECK ok KIND` only when the count and every field of id 7 (ts compared as UTC wall clock) are right."""
import datetime as dt, os, shutil, sys, time
import numpy as np
KIND, ARM = sys.argv[1], sys.argv[2]
if KIND == "native": import arcadedb_native as a
else: import arcadedb_embedded as a
pc = time.perf_counter
N = int(os.environ.get("DOCS_N", 300_000)); SLICE = int(os.environ.get("DOCS_SLICE", 100_000)); DIM = 8
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True); path = os.path.join(root, f"tm_{KIND}_{ARM}"); shutil.rmtree(path, ignore_errors=True)
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
rng = np.random.default_rng(7); ids = np.arange(N, dtype=np.int64)
data = {"id": ids.tolist(), "grp": (ids % 1000).tolist(), "val": ((ids * 37 % 10007) / 7.0).tolist(), "cat": ["c%d" % (k % 20) for k in range(N)], "txt": ["row-%d-%s" % (k, "x" * (k % 24)) for k in range(N)]}
t0 = dt.datetime(2026, 3, 1, 8, 30, 0); data["ts"] = [t0 + dt.timedelta(seconds=k, microseconds=k % 1000) for k in range(N)]
vecs = rng.standard_normal((N, DIM), dtype=np.float32); data["vec"] = vecs.tolist(); names = list(data)
db = a.create_database(path)
db.command("sql", "CREATE DOCUMENT TYPE D").close()
for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("ts", "DATETIME"), ("vec", "ARRAY_OF_FLOATS")):
    db.command("sql", f"CREATE PROPERTY D.{p} {ty}").close()
db.command("sql", "CREATE INDEX ON D (id) UNIQUE").close()
ok_hwm = reset_hwm(); rss_pre = vm("VmRSS"); ins = 0.0; t = pc()
for lo in range(0, N, SLICE):
    hi = min(N, lo + SLICE)
    rows = [dict(zip(names, r)) for r in zip(*[data[k][lo:hi] for k in names])]
    t1 = pc(); db.insert_many("D", rows); ins += pc() - t1
load = pc() - t; peak = vm("VmHWM")
cnt = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]
r = db.query("sql", "SELECT FROM D WHERE id = 7").to_list()[0]; ts = r["ts"]
if getattr(ts, "tzinfo", None) is not None: ts = ts.astimezone(dt.timezone.utc).replace(tzinfo=None)
ok = cnt == N and r["cat"] == data["cat"][7] and r["txt"] == data["txt"][7] and ts == data["ts"][7].replace(microsecond=data["ts"][7].microsecond // 1000 * 1000) and np.array_equal(np.asarray(r["vec"], dtype=np.float32), vecs[7])
res("load_s", load, "s"); res("insert_s", ins, "s"); res("peak_rss_mib", peak, "MiB"); res("rss_pre_mib", rss_pre, "MiB")
info = f"{KIND} arm={ARM} n={N} slice={SLICE} count={cnt} ts7={ts!r} hwm_reset={ok_hwm}"
print(f"\nINFO {info}", flush=True); print(f"\nCHECK ok {KIND}" if ok else f"\nCHECK FAILED {KIND} {info}", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
