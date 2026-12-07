#!/usr/bin/env python3
"""REMOVE WHEN: the bulk-update-delete-ab-laptop study is finished. bulk_ab.py WL ARM: ONE fresh process, one WRITE PATTERN that changes (WL upd) or removes (WL del) many existing records of the template database copy at $BENCH_DB, on the wheel the caller put on PYTHONPATH
(jvm or native; WANT_BACKEND says which). Template (bulk_gen.py): type T, TPL_N documents, id INTEGER UNIQUE, g INTEGER NOTUNIQUE (100 groups of N/100 rows, scattered), six payload properties (v INTEGER is the one the update arms change).
Selector of the touched rows: g < SHARE (SHARE 50 unless the arm says otherwise; `g = ?` would reach one 1% group only, so one predicate serves the whole share sweep). Update = v := v + 1 (a read-modify-write in every arm).
ARM A  one statement  UPDATE T SET v = v + 1 WHERE g < 50   |  DELETE FROM T WHERE g < 50       (one transaction, 50% of the rows)
ARM B  SQL loop by key: UPDATE T SET v = v + 1 WHERE id = ?  |  DELETE FROM T WHERE id = ?, in transactions of CHUNK (10,000) statements, ids ascending
ARM C  record API loop: lookup_by_key('T',['id'],[i]).modify(); set('v', get('v') + 1); save()  |  lookup_by_key(...).delete(), in transactions of CHUNK
ARM D  (upd only) UPSERT loop: UPDATE T SET v = v + 1 UPSERT WHERE id = ?, transactions of CHUNK
ARM E  the B loop in ONE transaction for all rows
ARM Z  = A again (the A/A control)
ARM F / G / H  = the statement A with SHARE 1 / 10 / 100 (the share sweep)
LOOP_ROWS > 0 caps the loop arms B C D E at the first LOOP_ROWS touched ids (then the figure us_per_row, wall per touched row, is the comparable one; the README says if it is used).
Timed phase: reset VmHWM, then t0 .. pattern (the last commit included) .. t1, then db.close() (close_s); wall_s = pattern + close (GATING); peak_rss_mib = VmHWM after the close; db_bytes = all files of the database directory right after the close (nowal: without *.wal).
CHECK ok <WL> only when: the backend is WANT_BACKEND; before the pattern the count is N, EXPLAIN of `id = 7` uses the index and ~70 stored records (first/last touched and untouched ids, 60 seeded ids) equal the generator; the pattern did every touched row;
after it the database is REOPENED and (1) the count is N (upd) or N - touched (del), (2) per group g the row count and sum(v) equal the expected arrays, (3) the sampled records read through lookup_by_key (the UNIQUE index) are the expected ones (changed, unchanged or gone), (4) count(*) WHERE g = k read through the NOTUNIQUE index is right for four groups.
Env: BENCH_DB (the copy, required), TPL_N, CHUNK (default 10000), LOOP_ROWS (default 0), WANT_BACKEND."""
import os, sys, time
import numpy as np
import arcadedb as a
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bulk_gen as G
WL, ARM = sys.argv[1], sys.argv[2]
assert WL in ("upd", "del") and ARM in tuple("ABCDEZFGH") and not (WL == "del" and ARM == "D"), "bad WL/ARM"
pc = time.perf_counter
DB = os.environ["BENCH_DB"]; N = int(os.environ["TPL_N"]); CHUNK = int(os.environ.get("CHUNK", 10000)); CAP = int(os.environ.get("LOOP_ROWS", 0))
SHARE = {"A": 50, "B": 50, "C": 50, "D": 50, "E": 50, "Z": 50, "F": 1, "G": 10, "H": 100}[ARM]
KIND = {"A": "stmt", "Z": "stmt", "F": "stmt", "G": "stmt", "H": "stmt", "B": "sql", "C": "rec", "D": "upsert", "E": "sql"}[ARM]
def res(name, v, unit): print(f"\nRESULT {name} {v:.12g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():  # Linux >= 4.0: writing 5 to clear_refs resets the peak RSS (VmHWM) to the current RSS
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
def heap_mib():
    if a.__backend__ != "jvm": return 0.0
    try:
        import jpype
        return int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
    except Exception: return -1.0
def same(x, y):
    if isinstance(y, float): return x is not None and abs(float(x) - y) <= 1e-9 * max(1.0, abs(y))
    return x == y
def rec_ok(r, exp): return r is not None and all(same(r.get(k), v) for k, v in exp.items())
# expected state (all numpy, untimed)
g = G.groups(N); v0 = G.v0(N); stmt_mask = g < SHARE
tid = np.nonzero(stmt_mask)[0]                       # touched ids, ascending
if KIND != "stmt" and CAP > 0: tid = tid[:CAP]
mask = stmt_mask if KIND == "stmt" else np.isin(np.arange(N), tid) if len(tid) < N else np.ones(N, dtype=bool)
n_touch = int(mask.sum()); ids_list = tid.tolist() if KIND != "stmt" else []
alive = ~mask if WL == "del" else np.ones(N, dtype=bool)
vexp = v0 + (mask.astype(np.int64) if WL == "upd" else 0)
cnt_g = np.bincount(g[alive], minlength=100); sum_g = np.bincount(g[alive], weights=vexp[alive].astype(np.float64), minlength=100)
rng = np.random.default_rng(99)
sample = sorted({0, 7 % N, N // 2, N - 1, int(tid[0]), int(tid[-1])} | set(rng.integers(0, N, 60).tolist()) | ({int(np.nonzero(~mask)[0][0]), int(np.nonzero(~mask)[0][-1])} if n_touch < N else set()))
def exp_rec(i):
    r = G.row(i, g)
    if mask[i] and WL == "upd": r["v"] = r["v"] + 1
    return r
# before
db = a.open_database(DB)
cnt0 = db.query("sql", "SELECT count(*) AS c FROM T").to_list()[0]["c"]
pre_ok = cnt0 == N and all(rec_ok(db.lookup_by_key("T", ["id"], [i]), G.row(i, g)) for i in sample)
plan_id = str(db.query("sql", "EXPLAIN SELECT FROM T WHERE id = 7").to_list()[0].get("executionPlanAsString", "")); uses_index = "FETCH FROM INDEX" in plan_id
plan_g = str(db.query("sql", f"EXPLAIN SELECT FROM T WHERE g < {SHARE}").to_list()[0].get("executionPlanAsString", "")); g_index = "FETCH FROM INDEX" in plan_g
first = int(tid[0]); v_before = db.lookup_by_key("T", ["id"], [first]).get("v")
UPD_G = "UPDATE T SET v = v + 1 WHERE g < ?"; DEL_G = "DELETE FROM T WHERE g < ?"
UPD_I = "UPDATE T SET v = v + 1 WHERE id = ?"; UPS_I = "UPDATE T SET v = v + 1 UPSERT WHERE id = ?"; DEL_I = "DELETE FROM T WHERE id = ?"
done = 0
def one_rec_upd(i):
    r = db.lookup_by_key("T", ["id"], [i]).modify(); r.set("v", r.get("v") + 1); r.save()
def one_rec_del(i): db.lookup_by_key("T", ["id"], [i]).delete()
def loop(fn, step):
    global done
    n = len(ids_list); step = step if step > 0 else n
    for s in range(0, n, step):
        with db.transaction():
            for i in ids_list[s:s + step]: fn(i); done += 1
ok_hwm = reset_hwm(); t0 = pc()
if KIND == "stmt":
    with db.transaction(): db.command("sql", UPD_G if WL == "upd" else DEL_G, SHARE)
    done = n_touch
elif KIND == "sql":
    sql = UPD_I if WL == "upd" else DEL_I; loop(lambda i: db.command("sql", sql, i), CHUNK if ARM == "B" else 0)
elif KIND == "upsert": loop(lambda i: db.command("sql", UPS_I, i), CHUNK)
else: loop(one_rec_upd if WL == "upd" else one_rec_del, CHUNK)
phase = pc() - t0; t1 = pc(); db.close(); close_s = pc() - t1; wall = pc() - t0
peak = vm("VmHWM")
nbytes = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(DB) for f in fs)
nowal = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(DB) for f in fs if not f.endswith(".wal"))
hp = heap_mib(); backend_ok = a.__backend__ == os.environ.get("WANT_BACKEND", a.__backend__)
# after: reopen from disk, untimed
db = a.open_database(DB)
cnt1 = db.query("sql", "SELECT count(*) AS c FROM T").to_list()[0]["c"]; cnt_ok = cnt1 == int(alive.sum())
rows = db.query("sql", "SELECT g, count(*) AS c, sum(v) AS s FROM T GROUP BY g").to_list()
got = {int(r["g"]): (int(r["c"]), int(round(float(r["s"])))) for r in rows}; want = {k: (int(cnt_g[k]), int(round(sum_g[k]))) for k in range(100) if cnt_g[k] > 0}
groups_ok = got == want
samp_ok = True
for i in sample:
    r = db.lookup_by_key("T", ["id"], [i])
    samp_ok = samp_ok and ((r is None) if (WL == "del" and mask[i]) else rec_ok(r, exp_rec(i)))
gk = sorted({0, SHARE - 1, min(SHARE, 99), 99}); gcnt_ok = all(db.query("sql", f"SELECT count(*) AS c FROM T WHERE g = {k}").to_list()[0]["c"] == int(cnt_g[k]) for k in gk)
v_after = "gone" if WL == "del" else db.lookup_by_key("T", ["id"], [first]).get("v")
db.close()
ok = backend_ok and pre_ok and uses_index and cnt_ok and groups_ok and samp_ok and gcnt_ok and done == n_touch and n_touch > 0 and hp != -1.0 and nbytes > 0
res("phase_s", phase, "s"); res("close_s", close_s, "s"); res("wall_s", wall, "s"); res("us_per_row", wall * 1e6 / max(n_touch, 1), "us"); res("rows_touched", n_touch, "rows"); res("rows_total", N, "rows")
res("peak_rss_mib", peak, "MiB"); res("db_bytes", nbytes, "B"); res("db_bytes_nowal", nowal, "B"); res("jvm_heap_max_mib", hp, "MiB")
info = (f"{WL} arm={ARM} kind={KIND} share={SHARE} n={N} touched={n_touch} done={done} chunk={CHUNK if ARM in 'BCD' else 0} cap={CAP} count_after={cnt1} pre_ok={pre_ok} groups_ok={groups_ok} samples_ok={samp_ok} gcount_ok={gcnt_ok} "
        f"id_index={uses_index} g_index_for_selector={g_index} first_id={first} v_before={v_before} v_after={v_after} hwm_reset={ok_hwm} backend={a.__backend__} version={a.__version__} heap_max_mib={hp}")
print(f"\nINFO {info}", flush=True)
print(f"\nCHECK ok {WL}" if ok else f"\nCHECK FAILED {WL} {info} plan_id={plan_id!r}", flush=True)
sys.stdout.flush(); os._exit(0 if ok else 1)
