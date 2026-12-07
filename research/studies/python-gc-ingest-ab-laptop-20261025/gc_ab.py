#!/usr/bin/env python3
"""REMOVE WHEN: the python-gc-ingest-ab-laptop study is finished. gc_ab.py KIND ARM: ONE fresh process, one insert_many load of N dict rows (id, grp, val, cat, txt, 32-float vec; UNIQUE index on id), in slices.
KIND jvm = the arcadedb-jvm wheel (JPype), KIND native = the arcadedb wheel (GraalVM image); both `import arcadedb` (re-pinned 2026-10-29), `arcadedb.__backend__` must equal KIND. Same row generator and slice loop as bindings-profile-20261025/profile_workloads.py ingest_docs.
ARM A = default (the cyclic GC enabled, as shipped); B = USER-SIDE: gc.disable() around each insert_many call, re-enabled in finally (the documentation tip, no wheel change); C = LIBRARY-SIDE: the same driver code as A, but the
tree on PYTHONPATH carries a patched insert_many that pauses the collector for the call (run_one.sh picks the tree; this script checks that the patch marker GCPAUSE-ARM-C is present in the loaded insert_many iff ARM == C);
Z = A again (the A/A control).
Each slice: the rows are built (timed in docs_load_s, not in docs_insert_s), then ONE insert_many call per slice (docs_insert_s = the time inside those calls only, the gating figure).
Env: BENCH_WORK (required), DOCS_N (default 500000), SLICE (default 100000), DOCS_N / SLICE are shrunk by dry runs.
Prints `RESULT <figure> <value> <unit>`: docs_insert_s (GATE), docs_load_s (GATE 2: the whole slice loop, row building included: shows whether time only moved out of the call), docs_peak_rss_mib (VmHWM reset just before
the loop, read right after it), docs_gc_s (all Python GC time in the loop, gc.callbacks; informational), docs_gc_insert_s (the part inside insert_many calls), docs_gc_build_s (the part while rows are built), docs_gc_insert_n;
`INFO` lines with the collection counts by generation; `CHECK ok docs` only when the count, two stored records, the patch marker and the GC state at the end are right."""
import gc, inspect, os, shutil, sys, time
import numpy as np
KIND, ARM = sys.argv[1], sys.argv[2]
assert KIND in ("jvm", "native") and ARM in ("A", "B", "C", "Z"), (KIND, ARM)
import arcadedb as a                              # both wheels (arcadedb-jvm, arcadedb) import as arcadedb; run_one.sh puts one tree on PYTHONPATH
assert a.__backend__ == KIND, (a.__backend__, KIND)
pc = time.perf_counter
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True)
path = os.path.join(root, f"gc_{KIND}_{ARM}"); shutil.rmtree(path, ignore_errors=True)
N = int(os.environ.get("DOCS_N", 500_000)); SLICE = int(os.environ.get("SLICE", 100_000)); DIM = 32
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():  # Linux >= 4.0: writing 5 to clear_refs resets the peak RSS (VmHWM) to the current RSS; if it fails the peak covers the whole process (still equal for all arms)
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
# Python GC accounting: gc.callbacks, split by window (build = row building, insert = inside insert_many, other = between). Time per collection by generation + counts.
W = ["other"]; GCT = {w: [0.0, 0.0, 0.0] for w in ("build", "insert", "other")}; GCN = {w: [0, 0, 0] for w in GCT}; _t = [0.0]
def _cb(phase, info):
    if phase == "start": _t[0] = pc()
    else:
        g = info["generation"]; GCT[W[0]][g] += pc() - _t[0]; GCN[W[0]][g] += 1
db = a.create_database(path)
rng = np.random.default_rng(7); ids = np.arange(N, dtype=np.int64)
data = {"id": ids, "grp": ids % 1000, "val": (ids * 37 % 10007) / 7.0, "cat": ["c%d" % (k % 20) for k in range(N)],
        "txt": ["row-%d-%s" % (k, "x" * (k % 24)) for k in range(N)], "vec": rng.standard_normal((N, DIM), dtype=np.float32)}
names = list(data)
db.command("sql", "CREATE DOCUMENT TYPE D").close()
for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("vec", "ARRAY_OF_FLOATS")):
    db.command("sql", f"CREATE PROPERTY D.{p} {ty}").close()
db.command("sql", "CREATE INDEX ON D (id) UNIQUE").close()
src = inspect.getsource(type(db).insert_many); patched = "GCPAUSE-ARM-C" in src
gc.collect()                                   # the same clean start for every arm (outside the timed phase)
gc.callbacks.append(_cb)
ok_hwm = reset_hwm(); rss_pre = vm("VmRSS"); ins = 0.0
t = pc()
for lo in range(0, N, SLICE):
    hi = min(N, lo + SLICE)
    W[0] = "build"
    lists = [data[k][lo:hi].tolist() if hasattr(data[k], "tolist") else data[k][lo:hi] for k in names]
    rows = [dict(zip(names, r)) for r in zip(*lists)]
    W[0] = "insert"
    t1 = pc()
    if ARM == "B":
        was = gc.isenabled(); gc.disable()
        try: db.insert_many("D", rows)
        finally:
            if was: gc.enable()
    else:
        db.insert_many("D", rows)
    ins += pc() - t1
    W[0] = "other"
load = pc() - t
peak = vm("VmHWM")
gc.callbacks.remove(_cb)
cnt = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]
ok = cnt == N
for i in (7, N - 1):
    r = db.query("sql", "SELECT FROM D WHERE id = %d" % i).to_list()[0]
    ok = ok and r["cat"] == data["cat"][i] and r["txt"] == data["txt"][i] and np.array_equal(np.asarray(r["vec"], dtype=np.float32), data["vec"][i])
ok = ok and (patched == (ARM == "C")) and gc.isenabled()
tot = lambda w: sum(GCT[w])
res("docs_insert_s", ins, "s"); res("docs_load_s", load, "s"); res("docs_peak_rss_mib", peak, "MiB"); res("docs_rss_pre_mib", rss_pre, "MiB")
print(f"\nINFO wheel arcadedb {a.__version__} backend={a.__backend__} file={a.__file__} engine={getattr(a, 'ENGINE_VERSION', '') or (__import__('jpype').JClass('com.arcadedb.Constants').getBuildNumber() if KIND == 'jvm' else '')} commit={getattr(a, 'SOURCE_COMMIT', '')}", flush=True)
res("docs_gc_s", tot("build") + tot("insert") + tot("other"), "s"); res("docs_gc_insert_s", tot("insert"), "s"); res("docs_gc_build_s", tot("build"), "s"); res("docs_gc_insert_n", sum(GCN["insert"]), "n")
for w in ("build", "insert"): print(f"\nINFO gc {w}: collections gen0/1/2 {GCN[w]} seconds gen0/1/2 {[round(x, 4) for x in GCT[w]]}", flush=True)
print(f"\nINFO {KIND} arm={ARM} n={N} slice={SLICE} count={cnt} patched={patched} gc_enabled_end={gc.isenabled()} gc_threshold={gc.get_threshold()} hwm_reset={ok_hwm} gc_share_of_insert={tot('insert') / ins:.4f}", flush=True)
print(f"\nCHECK ok docs" if ok else f"\nCHECK FAILED docs {KIND} {ARM} count={cnt} patched={patched}", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
