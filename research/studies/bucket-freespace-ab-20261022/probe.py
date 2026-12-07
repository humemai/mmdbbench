#!/usr/bin/env python3
"""REMOVE WHEN: the bucket-freespace-ab study (README in this folder) is finished.
probe.py ARM: ONE fresh process per call. ARM A = the merge base 564fcc964f of ArcadeData/arcadedb#10577 (every bucket insert walks every slot of the page), ARM B = the PR head 733686c048 (a page the transaction keeps
appending to answers from a summary); only the engine jar differs (two hardlinked trees of one wheel). Prints `RESULT <figure> <value> ms` (lower is better), `INFO ...`, and `CHECK ok figures` / `CHECK ok integrity` / `CHECK ok arm`
only when every count and sum matches the value computed in Python (untimed, after each clock), CHECK DATABASE reports 0 errors at the end, and the engine really is the arm's (MutablePage has the field packedScanEnd in B only).
Types are `CREATE DOCUMENT TYPE T BUCKETS 1` (one bucket: every insert goes to the same page chain), fresh types per pass. Figures, wall ms of the call including its commit (pass 1 = *_1st_ms, last pass = *_warm_ms):
ins_many_tiny (db.insert_many, 4 small fields, ~1500 rows/page: the case the PR is about), ins_many_p30 (~800 rows/page), ins_many_p600 (~90 rows/page), ins_many_p6400 (~8 rows/page: CONTROL, page-bound, the PR should not matter),
save_tiny (db.new_document().set().save() in 10,000-row transactions: Python call cost dilutes), sql_tiny (INSERT INTO T SET ... in 10,000-row transactions), reinsert_tiny (after deleting 30% of the tiny rows at random, insert 0.3*N more through
insert_many: the hole path, which the PR does not change: CONTROL). Env: SCALE (divide every size, smoke only), PASSES (default 3), REQUIRE_FIX (default 1), BF_HEAP (default 4g)."""
import os, sys, time, random, shutil, tempfile, glob, hashlib
T = time.perf_counter
ARM = sys.argv[1]; assert ARM in ("A", "B"), ARM
SCALE = max(1, int(os.environ.get("SCALE", "1"))); PASSES = max(1, int(os.environ.get("PASSES", "3")))
REQ = os.environ.get("REQUIRE_FIX", "1") == "1"; HEAP = os.environ.get("BF_HEAP", "4g")
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/bucket-freespace-ab-work")); os.makedirs(WORK, exist_ok=True)
N_TINY, N_P30, N_P600, N_P6400, N_SAVE, N_SQL = 400_000 // SCALE, 200_000 // SCALE, 100_000 // SCALE, 20_000 // SCALE, 100_000 // SCALE, 50_000 // SCALE
d = tempfile.mkdtemp(prefix="bfab-", dir=WORK); db = None
def res(name, v): print(f"\nRESULT {name} {v:.9g} ms", flush=True)
def info(s): print(f"\nINFO {s}", flush=True)
def ms(t): return (T() - t) * 1000.0
def close(x):
    try:
        if x is not None: x.close()
    except Exception: pass
try:
    from arcadedb_embedded.jvm import start_jvm
    start_jvm(heap_size=HEAP)
    import jpype, arcadedb_embedded as adb
    jar = glob.glob(os.path.join(os.path.dirname(adb.__file__), "jars", "arcadedb-engine-*.jar"))[0]
    sha = hashlib.sha256(open(jar, "rb").read()).hexdigest(); want = os.environ.get("PROBE_EXPECT_ENGINE_SHA", "")
    assert not want or sha == want, f"engine jar {sha} is not the pinned {want}"
    try: jpype.JClass("com.arcadedb.engine.MutablePage").class_.getDeclaredField("packedScanEnd"); has_fix = True
    except Exception: has_fix = False
    ja = list(jpype.JClass("java.lang.management.ManagementFactory").getRuntimeMXBean().getInputArguments())
    info(f"arm={ARM} engine_sha256={sha[:16]} has_packedScanEnd={has_fix} heap={HEAP} SCALE={SCALE} PASSES={PASSES} jvm_args=" + " ".join(map(str, ja)))
    arm_ok = (has_fix == (ARM == "B"))
    if REQ: assert arm_ok, f"arm {ARM} has_packedScanEnd={has_fix}: the engine jar is not this arm's"
    db = adb.create_database(os.path.join(d, "db"))
    def cmd(sql, *a):
        r = db.command("sql", sql, *a)
        if r is not None: r.close()
    def scalar(sql, col): return db.query("sql", sql).to_list()[0][col]
    figs = {}; ok = True
    def rec(name, v): figs.setdefault(name, []).append(v)
    def check(what, got, want):
        global ok
        if int(got) != int(want): ok = False; print(f"\nCHECKFAIL {what}: got {got}, want {want}", flush=True)
    def docs(n, pad, off=0): p = "x" * pad; return [{"a": off + i, "b": (off + i) * 7, "c": p, "d": (off + i) % 1000} for i in range(n)]
    def fill(t, n, pad, key):
        data = docs(n, pad); t0 = T(); db.insert_many(t, data); rec(key, ms(t0))   # insert_many owns its transactions
        check(key + " count", scalar(f"SELECT count(*) AS c FROM {t}", "c"), n)
    for p in range(1, PASSES + 1):
        for t, n, pad, key in ((f"Tt{p}", N_TINY, 0, "ins_many_tiny"), (f"Tp{p}", N_P30, 30, "ins_many_p30"), (f"Tq{p}", N_P600, 600, "ins_many_p600"), (f"Tr{p}", N_P6400, 6400, "ins_many_p6400")):
            cmd(f"CREATE DOCUMENT TYPE {t} BUCKETS 1"); fill(t, n, pad, key)
            if key == "ins_many_tiny":
                check("tiny sum a", scalar(f"SELECT sum(a) AS s FROM {t}", "s"), sum(range(n)))
                # hole path (untimed delete, timed reinsert): delete 30% (a % 10 < 3), then insert 0.3*n more
                gone = [i for i in range(n) if i % 10 < 3]   # 30% of the rows, spread evenly over every page
                with db.transaction(): cmd(f"DELETE FROM {t} WHERE a % 10 < 3")
                check("tiny count after delete", scalar(f"SELECT count(*) AS c FROM {t}", "c"), n - len(gone))
                more = docs(int(n * 0.3), 0, off=n); t0 = T(); db.insert_many(t, more); rec("reinsert_tiny", ms(t0))
                check("reinsert count", scalar(f"SELECT count(*) AS c FROM {t}", "c"), n - len(gone) + len(more))
                check("reinsert sum a", scalar(f"SELECT sum(a) AS s FROM {t}", "s"), sum(range(n)) - sum(gone) + sum(range(n, n + len(more))))
        t = f"Ts{p}"; cmd(f"CREATE DOCUMENT TYPE {t} BUCKETS 1"); t0 = T()
        for lo in range(0, N_SAVE, 10_000):
            with db.transaction():
                for i in range(lo, min(N_SAVE, lo + 10_000)): db.new_document(t).set("a", i).set("b", i * 7).set("c", "").set("d", i % 1000).save()
        rec("save_tiny", ms(t0)); check("save count", scalar(f"SELECT count(*) AS c FROM {t}", "c"), N_SAVE); check("save sum a", scalar(f"SELECT sum(a) AS s FROM {t}", "s"), sum(range(N_SAVE)))
        t = f"Tl{p}"; cmd(f"CREATE DOCUMENT TYPE {t} BUCKETS 1"); q = f"INSERT INTO {t} SET a = ?, b = ?, c = ?, d = ?"; t0 = T()
        for lo in range(0, N_SQL, 10_000):
            with db.transaction():
                for i in range(lo, min(N_SQL, lo + 10_000)): db.command("sql", q, i, i * 7, "", i % 1000).close()
        rec("sql_tiny", ms(t0)); check("sql count", scalar(f"SELECT count(*) AS c FROM {t}", "c"), N_SQL); check("sql sum a", scalar(f"SELECT sum(a) AS s FROM {t}", "s"), sum(range(N_SQL)))
        info(f"pass {p} " + " ".join(f"{k}={v[-1]:.1f}" for k, v in figs.items()))
    for name, vals in figs.items():
        res(name + "_1st_ms", vals[0]); res(name + "_warm_ms", vals[-1])
    info("passes_ms " + " ".join(f"{k}:" + "/".join(f"{x:.0f}" for x in v) for k, v in figs.items()))
    if ok: print("\nCHECK ok figures", flush=True)
    r = db.command("sql", "CHECK DATABASE").to_list()[0]; te = int(r["totalErrors"]); info(f"CHECK DATABASE totalErrors={te}")
    if te == 0: print("\nCHECK ok integrity", flush=True)
    else: print(f"\nCHECKFAIL integrity: totalErrors={te}", flush=True)
    if arm_ok: print("\nCHECK ok arm", flush=True)
    else: print(f"\nCHECKFAIL arm {ARM}: has_packedScanEnd={has_fix}", flush=True)
finally:
    close(db)
    shutil.rmtree(d, ignore_errors=True)
