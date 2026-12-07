#!/usr/bin/env python3
"""REMOVE WHEN: the insert-many-temporal-ab-laptop-20261104 study is finished. insert_ab.py ARM: ONE fresh process, one insert_many load on the NATIVE build (import arcadedb, ARCADEDB_BACKEND=native). ARM A|B|Z only names the work dir and the expected tree (the arm is the tree on PYTHONPATH, run_one.sh).
Workload (the 20261025 study's, native only): DOCS_N (default 300,000) dict rows (id, grp, val, cat, txt, ts DATETIME = a Python datetime per row, vec = 8 floats) of type D, UNIQUE index on id, handed to insert_many (default commit_every = 1000 on the native build, so chunks of 1000 rows) in slices of DOCS_SLICE
(100,000); row building is inside the timed load (equal for all arms), data generation (including the datetime objects) is not. RESULT load_s (gating), insert_s (inside insert_many only), peak_rss_mib (VmHWM reset just before the timed phase), rss_pre_mib, and ctl_load_s: the same rows WITHOUT ts into a second type
(the columnar entry on both arms; reported, not gating: B must not slow the path it does not change), measured after peak_rss_mib. `CHECK ok insertmany` only when the arm's code is the arm's (arcadedb under the arm's tree, database.py sha256 = EXPECT_DATABASE_SHA), the entries crossed are the arm's (A: arcadedb_n_exec_many once per chunk and no
arcadedb_n_insert_rows; B: arcadedb_n_insert_rows once per chunk and no exec_many), the count is right and every field of id 7 is right (ts compared as UTC wall clock at DATETIME's millisecond precision)."""
import datetime as dt, hashlib, os, shutil, sys, time
import numpy as np
import arcadedb as a
from arcadedb._native import lib
import arcadedb._native.database as dbmod
ARM = sys.argv[1]; pc = time.perf_counter
N = int(os.environ.get("DOCS_N", 300_000)); SLICE = int(os.environ.get("DOCS_SLICE", 100_000)); DIM = 8
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True); path = os.path.join(root, f"im_{ARM}"); shutil.rmtree(path, ignore_errors=True)
want_dir = "x/armB/" if ARM == "B" else "x/armA/"; want_sha = os.environ["EXPECT_DATABASE_SHA"]
ok = True
def info(msg): print(f"\nINFO {msg}", flush=True)
def fail(why):
    global ok
    ok = False; info(f"FAILED {ARM}: {why}")
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
counts = {}; _o = lib.call
def _c(name, *args): counts[name] = counts.get(name, 0) + 1; return _o(name, *args)
lib.call = _c
def entries(): return {k: counts.get(k, 0) for k in ("arcadedb_n_exec_many", "arcadedb_n_insert_rows", "arcadedb_n_insert_colp")}
dbfile = dbmod.__file__; got_sha = hashlib.sha256(open(dbfile, "rb").read()).hexdigest()
info(f"arm={ARM} tree={os.path.dirname(os.path.dirname(a.__file__))}/ database.py {dbfile} sha256 {got_sha}")
if want_dir not in a.__file__: fail(f"arcadedb is {a.__file__}, not under {want_dir}")
if got_sha != want_sha: fail(f"database.py sha256 {got_sha} is not the pinned {want_sha}")
chunk = min(10_000, dbmod.DEFAULT_INSERT_MANY_COMMIT_EVERY)
nchunks = sum(-(-(min(N, lo + SLICE) - lo) // chunk) for lo in range(0, N, SLICE))
rng = np.random.default_rng(7); ids = np.arange(N, dtype=np.int64)
data = {"id": ids.tolist(), "grp": (ids % 1000).tolist(), "val": ((ids * 37 % 10007) / 7.0).tolist(), "cat": ["c%d" % (k % 20) for k in range(N)], "txt": ["row-%d-%s" % (k, "x" * (k % 24)) for k in range(N)]}
t0 = dt.datetime(2026, 3, 1, 8, 30, 0); data["ts"] = [t0 + dt.timedelta(seconds=k, microseconds=k % 1000) for k in range(N)]
vecs = rng.standard_normal((N, DIM), dtype=np.float32); data["vec"] = vecs.tolist(); names = list(data); plain = [n for n in names if n != "ts"]
db = a.create_database(path)
for t, props in (("D", names), ("P", plain)):
    db.command("sql", f"CREATE DOCUMENT TYPE {t}").close()
    for p in props:
        ty = {"id": "INTEGER", "grp": "INTEGER", "val": "DOUBLE", "cat": "STRING", "txt": "STRING", "ts": "DATETIME", "vec": "ARRAY_OF_FLOATS"}[p]
        db.command("sql", f"CREATE PROPERTY {t}.{p} {ty}").close()
    db.command("sql", f"CREATE INDEX ON {t} (id) UNIQUE").close()
counts.clear(); ok_hwm = reset_hwm(); rss_pre = vm("VmRSS"); ins = 0.0; t = pc()
for lo in range(0, N, SLICE):
    hi = min(N, lo + SLICE)
    rows = [dict(zip(names, r)) for r in zip(*[data[k][lo:hi] for k in names])]
    t1 = pc(); db.insert_many("D", rows); ins += pc() - t1
load = pc() - t; peak = vm("VmHWM"); used = entries()
want = {"arcadedb_n_exec_many": nchunks, "arcadedb_n_insert_rows": 0, "arcadedb_n_insert_colp": 0} if ARM != "B" else {"arcadedb_n_exec_many": 0, "arcadedb_n_insert_rows": nchunks, "arcadedb_n_insert_colp": 0}
info(f"entries main load {used} (chunk {chunk} rows, {nchunks} chunks)")
if used != want: fail(f"entries {used} are not the arm's {want}")
cnt = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]
r = db.query("sql", "SELECT FROM D WHERE id = 7").to_list()[0]; ts = r["ts"]
if getattr(ts, "tzinfo", None) is not None: ts = ts.astimezone(dt.timezone.utc).replace(tzinfo=None)
good = cnt == N and r["cat"] == data["cat"][7] and r["txt"] == data["txt"][7] and ts == data["ts"][7].replace(microsecond=data["ts"][7].microsecond // 1000 * 1000) and np.array_equal(np.asarray(r["vec"], dtype=np.float32), vecs[7])
if not good: fail(f"count {cnt} (want {N}) or a field of id 7 is wrong: ts {ts!r}")
res("load_s", load, "s"); res("insert_s", ins, "s"); res("peak_rss_mib", peak, "MiB"); res("rss_pre_mib", rss_pre, "MiB")
counts.clear(); t = pc()   # control: the same rows without ts, into type P (columnar entry on both arms)
for lo in range(0, N, SLICE):
    hi = min(N, lo + SLICE)
    rows = [dict(zip(plain, r)) for r in zip(*[data[k][lo:hi] for k in plain])]
    db.insert_many("P", rows)
res("ctl_load_s", pc() - t, "s"); info(f"entries control load {entries()}")
cntp = db.query("sql", "SELECT count(*) AS c FROM P").to_list()[0]["c"]
if cntp != N: fail(f"control count {cntp} (want {N})")
info(f"{ARM} n={N} slice={SLICE} count={cnt} ts7={ts!r} hwm_reset={ok_hwm}")
print("\nCHECK ok insertmany" if ok else f"\nCHECK FAILED insertmany {ARM}", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
