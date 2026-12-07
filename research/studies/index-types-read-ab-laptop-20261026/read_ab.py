#!/usr/bin/env python3
"""REMOVE WHEN: the index-types-read-ab-laptop study is finished. read_ab.py ARM: ONE fresh process, ONE copy of a template database (run_one.sh copies it; env BENCH_DB), one wheel (the one on PYTHONPATH; WANT_BACKEND says which).
ARM -> template kind: A = UNIQUE LSM on k and s, B = UNIQUE_HASH on k and s, C = NOTUNIQUE LSM on k and s, D = no index on k and s, E = UNIQUE built AFTER the load, F = UNIQUE_HASH built AFTER the load, Z = A again (A/A control).
grp (1000 values) has NOTUNIQUE (LSM) in A C E Z, NOTUNIQUE_HASH in B F (fallback NOTUNIQUE if the engine refuses it, see build_tpl.py), none in D. Shapes (each result CHECKed; figure = per-query mean in microseconds after warm-up, keys from fixed seeded pools, the same for every arm):
pt_int_lbk / pt_int_sql / pt_str_lbk / pt_str_sql (point lookup by integer / string key via lookup_by_key and via SELECT ... WHERE k = ?), miss_int_lbk / miss_int_sql (absent key), exists_int (count(*) WHERE k = ?), in_int / in_str (1,000-key IN list, one named list parameter),
range_int (k BETWEEN a AND a+999: 1,000 rows), order_asc / order_desc (ORDER BY k [DESC] LIMIT 100), like_str (s LIKE 'user-001234%': 100 rows), range_str (s >= lo AND s < hi: the same 100 rows), grp_eq (grp = ?: N/1000 rows) / grp_count (count(*) WHERE grp = ?),
ins_new (INSERT of a new key, one transaction per statement) and dup (INSERT of an existing k and s: refused on a UNIQUE arm, figure dup_us; accepted on C and D, figure dupacc_us). A shape that the engine refuses on an arm (lookup_by_key without an index raises on the JVM wheel) prints no figure (outcome in INFO).
Per shape: 3 untimed verifying calls with full content checks, a warm-up on other keys, then calls until REPS calls or TMAX seconds (at least 3). Peak RSS = VmHWM reset right after the open. CHECK ok read only when: backend = WANT_BACKEND, count(*) = N at the start and the expected count at the end,
every verifying call and every cheap per-call check passed, EXPLAIN of k = ?, s = ? and grp = ? uses an index on every arm except D and none on D, dup behaves as the arm should (refused on A B E F Z, accepted on C D).
Env: BENCH_DB (the copy), TPL_INFO (the template json), READ_N, READ_QUICK=1 (dry runs: 1/20 of the repetitions, short windows), WANT_BACKEND."""
import os, random, sys, time, json
import arcadedb as a
from readlib import *
ARM = sys.argv[1]; KIND = "A" if ARM == "Z" else ARM; NOIDX = KIND == "D"; REFUSES = KIND in "ABEF"
QUICK = os.environ.get("READ_QUICK") == "1"; pc = time.perf_counter; T00 = pc()
path = os.environ["BENCH_DB"]; tinfo = json.load(open(os.environ["TPL_INFO"])) if os.environ.get("TPL_INFO") else {}
files = file_sizes(path); db_bytes, idx_bytes, bucket_bytes = sizes_summary(files)
t = pc(); db = a.open_database(path); open_s = pc() - t; rss_open = vm("VmRSS"); hwm_reset = reset_hwm()
OK = True; RES = {}; OUT = {}; NQ = {}; PLANS = {}; NOTES = []; QS = [0.0]
def fail(msg):
    global OK
    OK = False; NOTES.append(msg)
def Q(sql, *args): return db.query("sql", sql, *args).to_list()
def cmd(sql, *args):
    r = db.command("sql", sql, *args)
    try: r.close()
    except Exception: pass
def wcmd(sql, *args):  # one statement = one transaction, committed at the end (the bindings refuse a bare write: "Transaction not begun"; this is the per-statement autocommit the study means)
    with db.transaction(): cmd(sql, *args)
cnt0 = Q("SELECT count(*) AS c FROM T")[0]["c"]
if cnt0 != N: fail(f"count at start {cnt0} != {N}")
rng = random.Random(20261026); M = min(N, 20000)
KP = rng.sample(range(N), M); MISS = [N + 10 + i for i in range(M)]
INL = [rng.sample(range(N), 1000) for _ in range(16)]; INS_ = [[skey(k) for k in l] for l in INL]
RS = [rng.randrange(0, N - 1000) for _ in range(64)]; PP = [rng.randrange(0, N // 100) for _ in range(64)]; GG = [rng.randrange(G) for _ in range(64)]
def run(name, call, chk, warm, reps, tmax, verify=None, nver=3, refuse_ok=False):
    if QUICK: reps, warm, tmax, wmax = max(3, reps // 20), max(1, warm // 20), 1.0, 0.3
    else: wmax = 2.0
    try:
        if verify:
            for j in range(nver):
                if not verify(j, call(j)): fail(f"{name}: verifying call {j} gave a wrong result"); return
    except Exception as e:
        if refuse_ok: OUT[name] = "refused:" + type(e).__name__; return
        fail(f"{name} raised {type(e).__name__}: {str(e)[:150]}"); return
    OUT[name] = "ran"; t = pc(); n = 0
    while n < warm and (n < 1 or pc() - t < wmax): call(1000 + n); n += 1
    bad = 0; n = 0; t0 = pc()
    while n < reps and (n < 3 or pc() - t0 < tmax):
        if not chk(call(2000 + n)): bad += 1
        n += 1
    dt = pc() - t0; QS[0] += dt
    if bad: fail(f"{name}: {bad} of {n} timed calls failed the cheap check")
    RES[name + "_us"] = dt / n * 1e6; NQ[name] = n
def plan(name, sql, *args):
    try: p = str(db.query("sql", "EXPLAIN " + sql, *args).to_list()[0].get("executionPlanAsString", ""))
    except Exception as e: p = "EXPLAIN raised " + type(e).__name__ + " " + str(e)[:100]
    PLANS[name] = "INDEX" in p.upper(); print(f"\nPLAN {name} index={int(PLANS[name])} {' | '.join(x.strip() for x in p.splitlines() if x.strip())[:300]}", flush=True)
sk = lambda j: KP[j % M]
# ---- point lookups
run("pt_int_lbk", lambda j: db.lookup_by_key("T", ["k"], [sk(j)]), lambda r: r is not None, 1000, 10000, 6, lambda j, r: same_rec(r, sk(j)), refuse_ok=NOIDX)
run("pt_int_sql", lambda j: Q("SELECT FROM T WHERE k = ?", sk(j)), lambda r: len(r) == 1, 1000, 10000, 6, lambda j, r: len(r) == 1 and same_rec(r[0], sk(j)))
run("pt_str_lbk", lambda j: db.lookup_by_key("T", ["s"], [skey(sk(j))]), lambda r: r is not None, 1000, 10000, 6, lambda j, r: same_rec(r, sk(j)), refuse_ok=NOIDX)
run("pt_str_sql", lambda j: Q("SELECT FROM T WHERE s = ?", skey(sk(j))), lambda r: len(r) == 1, 1000, 10000, 6, lambda j, r: len(r) == 1 and same_rec(r[0], sk(j)))
run("miss_int_lbk", lambda j: db.lookup_by_key("T", ["k"], [MISS[j % M]]), lambda r: r is None, 1000, 10000, 6, lambda j, r: r is None, refuse_ok=NOIDX)
run("miss_int_sql", lambda j: Q("SELECT FROM T WHERE k = ?", MISS[j % M]), lambda r: len(r) == 0, 1000, 10000, 6, lambda j, r: len(r) == 0)
run("exists_int", lambda j: Q("SELECT count(*) AS c FROM T WHERE k = ?", sk(j)), lambda r: r[0]["c"] == 1, 1000, 10000, 6, lambda j, r: r[0]["c"] == 1)
# ---- 1,000-key IN lists, one list bound as ONE named parameter
run("in_int", lambda j: Q("SELECT FROM T WHERE k IN :ids", {"ids": INL[j % 16]}), lambda r: len(r) == 1000, 5, 60, 6, lambda j, r: len(r) == 1000 and sorted(x["k"] for x in r) == sorted(INL[j % 16]))
run("in_str", lambda j: Q("SELECT FROM T WHERE s IN :ids", {"ids": INS_[j % 16]}), lambda r: len(r) == 1000, 5, 60, 6, lambda j, r: len(r) == 1000 and sorted(x["s"] for x in r) == sorted(INS_[j % 16]))
# ---- range, order, prefix: what the index kind can answer
run("range_int", lambda j: Q("SELECT FROM T WHERE k BETWEEN ? AND ?", RS[j % 64], RS[j % 64] + 999), lambda r: len(r) == 1000, 5, 100, 8, lambda j, r: len(r) == 1000 and sorted(x["k"] for x in r) == list(range(RS[j % 64], RS[j % 64] + 1000)))
run("order_asc", lambda j: Q("SELECT FROM T ORDER BY k LIMIT 100"), lambda r: len(r) == 100 and r[0]["k"] == 0, 5, 200, 8, lambda j, r: [x["k"] for x in r] == list(range(100)))
run("order_desc", lambda j: Q("SELECT FROM T ORDER BY k DESC LIMIT 100"), lambda r: len(r) == 100 and r[0]["k"] == N - 1, 5, 200, 8, lambda j, r: [x["k"] for x in r] == list(range(N - 1, N - 101, -1)))
pre = lambda j: ("user-%08d" % (PP[j % 64] * 100))[:11]
run("like_str", lambda j: Q("SELECT FROM T WHERE s LIKE ?", pre(j) + "%"), lambda r: len(r) == 100, 3, 30, 8, lambda j, r: sorted(x["k"] for x in r) == list(range(PP[j % 64] * 100, PP[j % 64] * 100 + 100)))
run("range_str", lambda j: Q("SELECT FROM T WHERE s >= ? AND s < ?", skey(PP[j % 64] * 100), skey(PP[j % 64] * 100 + 100)), lambda r: len(r) == 100, 3, 30, 8, lambda j, r: sorted(x["k"] for x in r) == list(range(PP[j % 64] * 100, PP[j % 64] * 100 + 100)))
# ---- low-cardinality attribute
run("grp_eq", lambda j: Q("SELECT FROM T WHERE grp = ?", GG[j % 64]), lambda r: len(r) >= 1, 5, 50, 6, lambda j, r: len(r) == grp_count(GG[j % 64]) and all(x["grp"] == GG[j % 64] for x in r))
run("grp_count", lambda j: Q("SELECT count(*) AS c FROM T WHERE grp = ?", GG[j % 64]), lambda r: r[0]["c"] > 0, 5, 500, 6, lambda j, r: r[0]["c"] == grp_count(GG[j % 64]))
for nm, sql, args in (("pt_int_sql", "SELECT FROM T WHERE k = ?", (7,)), ("pt_str_sql", "SELECT FROM T WHERE s = ?", (skey(7),)), ("grp_eq", "SELECT FROM T WHERE grp = ?", (7,)), ("range_int", "SELECT FROM T WHERE k BETWEEN ? AND ?", (7, 1006)),
                      ("order_asc", "SELECT FROM T ORDER BY k LIMIT 100", ()), ("like_str", "SELECT FROM T WHERE s LIKE ?", ("user-000000%",)), ("range_str", "SELECT FROM T WHERE s >= ? AND s < ?", (skey(0), skey(100))), ("in_int", "SELECT FROM T WHERE k IN :ids", ({"ids": [1, 2, 3]},))):
    plan(nm, sql, *args)
# ---- writes last: a new key, then a duplicate (the engine refuses on a UNIQUE index)
INSN = [0]; DUPA = [0]; DUPERR = [""]
INS_SQL = "INSERT INTO T SET k = ?, s = ?, grp = ?, val = 0.5, txt = 'n'"
def ins_call(j):
    k = N + 1000 + INSN[0]; INSN[0] += 1; wcmd(INS_SQL, k, skey(k), k % G); return True
def dup_call(j):
    k = sk(j)
    try: wcmd(INS_SQL, k, skey(k), k % G); DUPA[0] += 1; return 0
    except Exception as e: DUPERR[0] = type(e).__name__ + ": " + str(e)[:120].replace("\n", " "); return 1
run("ins_new", ins_call, lambda r: r is True, 20, 300, 6)
run("dup" if REFUSES else "dupacc", dup_call, (lambda r: r == 1) if REFUSES else (lambda r: r == 0), 20, 300, 6)
want = N + INSN[0] + DUPA[0]; cnt1 = Q("SELECT count(*) AS c FROM T")[0]["c"]
if cnt1 != want: fail(f"count at the end {cnt1} != {want} (new {INSN[0]}, duplicates accepted {DUPA[0]})")
for nm in ("pt_int_sql", "pt_str_sql", "grp_eq"):
    if PLANS.get(nm) == NOIDX: fail(f"plan {nm}: index use = {PLANS.get(nm)} on kind {KIND}")
peak = vm("VmHWM"); hp = heap_mib(a); backend_ok = a.__backend__ == os.environ.get("WANT_BACKEND", a.__backend__)
db.close()
for k_, v_ in RES.items(): print(f"\nRESULT {k_} {v_:.9g} us", flush=True)
for k_, v_, u_ in (("peak_rss_mib", peak, "MiB"), ("rss_open_mib", rss_open, "MiB"), ("open_s", open_s, "s"), ("query_s", QS[0], "s"), ("db_bytes", db_bytes, "B"), ("idx_bytes", idx_bytes, "B"), ("bucket_bytes", bucket_bytes, "B"), ("jvm_heap_max_mib", hp, "MiB"), ("wall_s", pc() - T00, "s")):
    print(f"\nRESULT {k_} {v_:.9g} {u_}", flush=True)
ok = OK and backend_ok and hp != -1.0 and len(RES) >= 10
info = (f"read arm={ARM} kind={KIND} n={N} backend={a.__backend__} version={a.__version__} heap_max_mib={hp} hwm_reset={hwm_reset} outcomes={json.dumps(OUT, separators=(',', ':'))} nq={json.dumps(NQ, separators=(',', ':'))} "
        f"dup_error={DUPERR[0]!r} grp_index={tinfo.get('grp_index_used')} fallback={tinfo.get('grp_fallback_error')!r} notes={NOTES}")
print(f"\nINFO {info}", flush=True)
print("\nCHECK ok read" if ok else f"\nCHECK FAILED read {info}", flush=True)
sys.stdout.flush(); os._exit(0 if ok else 1)
