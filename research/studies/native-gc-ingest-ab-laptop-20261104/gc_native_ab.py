#!/usr/bin/env python3
"""REMOVE WHEN: the native-gc-ingest-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python issue 237 / PR 240 and folded into DECISIONS.
gc_native_ab.py ARM: ONE fresh process on the NATIVE build (ARM A|B|Z only names the work dir and the expected tree: A and Z run tree x/armA = the main CI native wheel, B runs tree x/armB = the same wheel with only
_native/database.py of PR 240). Workload = the TA-2 workload (../python-gc-ingest-ab-laptop-20261025/gc_ab.py, same row generator and slice loop, `ingest_docs` of ../bindings-profile-20261025): insert_many of DOCS_N dict rows
(id, grp INTEGER; val DOUBLE; cat, txt STRING; vec ARRAY_OF_FLOATS 32 x float32, seed 7; UNIQUE index on id) in slices of SLICE, one insert_many call per slice, default commit_every, the collector enabled (as shipped) in every arm.
Figures: docs_insert_s (time inside the insert_many calls only; GATING), docs_load_s (the whole slice loop, row building included; GATING), docs_peak_rss_mib (VmHWM after /proc/self/clear_refs, read right after the loop; trade-off gate),
informational: docs_gc_s, docs_gc_insert_s, docs_gc_build_s, docs_gc_insert_n (gc.callbacks; the mechanism reading: collections INSIDE the call). CONTROL: a second load into a fresh database, CTL_N rows of the same data in the same slices,
with the collector already DISABLED by the caller (gc.disable() before the loop, enabled again after it): the change must not matter there (insert_many sees a disabled collector, pauses nothing and restores nothing): ctl_insert_s (CONTROL), ctl_load_s (reported).
`CHECK ok nativegc` only when: arcadedb is the arm's tree (x/armA/ or x/armB/) with database.py sha256 = EXPECT_DATABASE_SHA; the pause is in insert_many's own source iff ARM == B (`gc.isenabled()` in `inspect.getsource(NativeDatabase.insert_many)`; nothing wraps it); an untimed probe with a chunk hook sees the collector
ENABLED inside the call on A and Z and DISABLED on B (list input) and ENABLED on B for a generator input; the count and two stored records (id 7 and the last id, with the float vector) of both loads are right; the collector is enabled after the main load and
still disabled (as the caller left it) after every control call, then enabled again at the end. Env: BENCH_WORK (required), EXPECT_DATABASE_SHA (required), DOCS_N (default 1000000), SLICE (default 100000), CTL_N (default 400000; a dry run shrinks all three)."""
import gc, hashlib, inspect, os, shutil, sys, time
import numpy as np
ARM = sys.argv[1]
assert ARM in ("A", "B", "Z"), ARM
import arcadedb as a
import arcadedb._native.database as dbmod
assert a.__backend__ == "native", a.__backend__
pc = time.perf_counter
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True)
path = os.path.join(root, f"gcn_{ARM}"); path2 = os.path.join(root, f"gcn_ctl_{ARM}")
for p_ in (path, path2): shutil.rmtree(p_, ignore_errors=True)
N = int(os.environ.get("DOCS_N", 1_000_000)); SLICE = int(os.environ.get("SLICE", 100_000)); CTL_N = int(os.environ.get("CTL_N", 400_000)); DIM = 32
assert CTL_N <= N, (CTL_N, N)
want_dir = "x/armB/" if ARM == "B" else "x/armA/"; want_db = os.environ["EXPECT_DATABASE_SHA"]
ok = True
def info(msg): print(f"\nINFO {msg}", flush=True)
def fail(why):
    global ok
    ok = False; info(f"FAILED {ARM}: {why}")
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():  # Linux >= 4.0: writing 5 to clear_refs resets the peak RSS (VmHWM) to the current RSS; if it fails the peak covers the whole process (still equal for all arms)
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
got_db = hashlib.sha256(open(dbmod.__file__, "rb").read()).hexdigest()
info(f"arm={ARM} tree={os.path.dirname(os.path.dirname(a.__file__))}/ database.py {dbmod.__file__} sha256 {got_db}")
if want_dir not in a.__file__: fail(f"arcadedb is {a.__file__}, not under {want_dir}")
if got_db != want_db: fail(f"database.py sha256 {got_db} is not the pinned {want_db}")
im = dbmod.NativeDatabase.insert_many
paused = "gc.isenabled()" in inspect.getsource(im) and getattr(im, "__wrapped__", None) is None
info(f"arm={ARM} insert_many gc_pause_in_source={paused} defaults={im.__defaults__} qualname={im.__qualname__} wheel arcadedb {a.__version__} backend={a.__backend__} commit={getattr(a, 'SOURCE_COMMIT', '')} engine={getattr(a, 'ENGINE_VERSION', '')}")
if paused != (ARM == "B"): fail(f"insert_many gc_pause_in_source={paused} on arm {ARM}")
# Python GC accounting: gc.callbacks, split by window (build = row building, insert = inside insert_many, other = between). Time per collection by generation + counts.
W = ["other"]; GCT = {w: [0.0, 0.0, 0.0] for w in ("build", "insert", "other")}; GCN = {w: [0, 0, 0] for w in GCT}; _t = [0.0]
def _cb(phase, info_):
    if phase == "start": _t[0] = pc()
    else:
        g = info_["generation"]; GCT[W[0]][g] += pc() - _t[0]; GCN[W[0]][g] += 1
def make_db(p_):
    db = a.create_database(p_)
    db.command("sql", "CREATE DOCUMENT TYPE D").close()
    for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("vec", "ARRAY_OF_FLOATS")):
        db.command("sql", f"CREATE PROPERTY D.{p} {ty}").close()
    db.command("sql", "CREATE INDEX ON D (id) UNIQUE").close()
    return db
rng = np.random.default_rng(7); ids = np.arange(N, dtype=np.int64)
data = {"id": ids, "grp": ids % 1000, "val": (ids * 37 % 10007) / 7.0, "cat": ["c%d" % (k % 20) for k in range(N)],
        "txt": ["row-%d-%s" % (k, "x" * (k % 24)) for k in range(N)], "vec": rng.standard_normal((N, DIM), dtype=np.float32)}
names = list(data)
def rows_of(lo, hi):
    lists = [data[k][lo:hi].tolist() if hasattr(data[k], "tolist") else data[k][lo:hi] for k in names]
    return [dict(zip(names, r)) for r in zip(*lists)]
def verify(db, n):
    cnt = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]; good = cnt == n
    for i in (7, n - 1):
        r = db.query("sql", "SELECT FROM D WHERE id = %d" % i).to_list()[0]
        good = good and r["cat"] == data["cat"][i] and r["txt"] == data["txt"][i] and np.array_equal(np.asarray(r["vec"], dtype=np.float32), data["vec"][i])
    return cnt, good
# ---- the main load: the collector enabled, as shipped
db = make_db(path)
# untimed probe (before the timed phase): what the collector's state is INSIDE the call, observed from a chunk hook that runs the real chunk insert
db.command("sql", "CREATE DOCUMENT TYPE P").close()
seen = []; real = dbmod.NativeDatabase._insert_chunk
def hook(self, *args, **kw):
    seen.append(gc.isenabled()); return real(self, *args, **kw)
gc.enable(); dbmod.NativeDatabase._insert_chunk = hook
try:
    db.insert_many("P", [{"id": i} for i in range(5)]); in_list = list(seen); del seen[:]
    db.insert_many("P", iter([{"id": i} for i in range(5, 10)])); in_gen = list(seen)
finally:
    dbmod.NativeDatabase._insert_chunk = real
info(f"probe in_call_enabled list={in_list} generator={in_gen} gc_enabled_after={gc.isenabled()}")
if in_list != [ARM != "B"] or in_gen != [True] or not gc.isenabled(): fail(f"probe: collector state inside the call list={in_list} generator={in_gen} after={gc.isenabled()}")
gc.collect()                                   # the same clean start for every arm (outside the timed phase)
gc.callbacks.append(_cb)
ok_hwm = reset_hwm(); rss_pre = vm("VmRSS"); ins = 0.0
t = pc()
for lo in range(0, N, SLICE):
    hi = min(N, lo + SLICE)
    W[0] = "build"
    rows = rows_of(lo, hi)
    W[0] = "insert"
    t1 = pc()
    db.insert_many("D", rows)
    ins += pc() - t1
    W[0] = "other"
load = pc() - t
peak = vm("VmHWM")
gc.callbacks.remove(_cb)
cnt, good = verify(db, N)
if not good or not gc.isenabled(): fail(f"main load count={cnt} (want {N}) records ok={good} gc_enabled={gc.isenabled()}")
tot = lambda w: sum(GCT[w])
res("docs_insert_s", ins, "s"); res("docs_load_s", load, "s"); res("docs_peak_rss_mib", peak, "MiB"); res("docs_rss_pre_mib", rss_pre, "MiB")
res("docs_gc_s", tot("build") + tot("insert") + tot("other"), "s"); res("docs_gc_insert_s", tot("insert"), "s"); res("docs_gc_build_s", tot("build"), "s"); res("docs_gc_insert_n", sum(GCN["insert"]), "n")
for w in ("build", "insert"): info(f"gc {w}: collections gen0/1/2 {GCN[w]} seconds gen0/1/2 {[round(x, 4) for x in GCT[w]]}")
info(f"arm={ARM} n={N} slice={SLICE} count={cnt} gc_threshold={gc.get_threshold()} hwm_reset={ok_hwm} gc_share_of_insert={(tot('insert') / ins) if ins else 0:.4f}")
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True)
# ---- the control: a load whose caller disabled the collector (the change must not matter): fresh database, CTL_N rows, the same slices
db2 = make_db(path2)
gc.collect(); gc.disable(); stay = True; cins = 0.0
try:
    t = pc()
    for lo in range(0, CTL_N, SLICE):
        hi = min(CTL_N, lo + SLICE)
        rows = rows_of(lo, hi)
        t1 = pc(); db2.insert_many("D", rows); cins += pc() - t1
        stay = stay and not gc.isenabled()
    cload = pc() - t
finally:
    gc.enable()
ccnt, cgood = verify(db2, CTL_N)
if not (cgood and stay and gc.isenabled()): fail(f"control load count={ccnt} (want {CTL_N}) records ok={cgood} disabled_after_every_call={stay} gc_enabled_end={gc.isenabled()}")
res("ctl_insert_s", cins, "s"); res("ctl_load_s", cload, "s")
info(f"control n={CTL_N} count={ccnt} caller_disabled_stayed_disabled={stay}")
print("\nCHECK ok nativegc" if ok else f"\nCHECK FAILED nativegc {ARM}", flush=True)
try: db2.close()
except Exception: pass
shutil.rmtree(path2, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
