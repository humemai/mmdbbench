#!/usr/bin/env python3
"""REMOVE WHEN: the native-colres-ab-laptop study is finished. cr_ab.py ARM: ONE fresh process, one arm, on the pinned image + Python tree (env.sh), over a copy of the database template (DB_PATH, made by run_ab.sh).
ARM A and Z: ARCADEDB_NATIVE_COLRES=0 (JSON text with the float32 tail of #521: the behaviour before PR #526); ARM B: the variable unset (columnar frames, ARCADEDB_NATIVE_COLRES_MIN 16). Everything else is equal.
Per figure the loop is: warm-up iterations, Python gc.collect(), then the mean wall time of ITERS iterations of db.query(...).to_list() (what a user pays). Order: point lookups, 2-hop, aggregation (small heap), then the wide ones.
Figures (RESULT lines; the unit is in the name; the query set and the iteration counts are those of probe_col.py of ../native-columnar-results-20261025):
  WIDE      wide10k_proj_ms   SELECT id, grp, val, cat, txt, vec FROM D LIMIT 10000   (10,000 rows)  20 iterations (3 warm-up)
            wide10k_star_ms   SELECT FROM D LIMIT 10000                                (record rows, @rid/@type)  20 (3)
            wide100k_proj_ms  SELECT id, grp, val, cat, txt, vec FROM D LIMIT 100000   6 (2)
  POINT     pt_sql_rec_us     SELECT FROM D WHERE id = :id                             (1 row, indexed)  20000 (200)
            pt_sql_scalar_us  SELECT id, cat, val FROM D WHERE id = :id                (1 row)           20000 (200)
            pt_cypher_us      MATCH (n:P {id: $id}) RETURN n.id, n.name, n.score       (1 row)          10000 (200)
  GUARDS    hop2_us           MATCH (a:P {id: $id})-[:E]->(b)-[:E]->(c) RETURN c.id, c.name, c.score  (100 rows)  1500 (50)
            agg_ms            SELECT grp, count(*), avg(val), max(val) FROM D GROUP BY grp (10 rows)  40 (3)
  REPORTED  peak_rss_mib      VmHWM reset to the current RSS just before wide100k_proj, read after it ("peak RSS on wide100k_proj"); rss_pre_mib is the RSS at the reset.
After the timed phase (untimed): every query runs again under counters. Path check: A must make no columnar call and count 0 frames / 0 json replies in lib.col_frames / lib.col_json for the WHOLE run; B must use
arcadedb_n_exec_col / arcadedb_n_next_col only (no arcadedb_n_exec* / arcadedb_n_next* through lib.call / lib.call_bin), frames > 0 on the wide queries and the 2-hop, and frames == 0 with json > 0 on the one-row and
10-row queries (batches under COLRES_MIN come back as JSON text in the reused buffer). The rows of that run are hashed (floats as the 8 bytes of the double, ints/bools/strings/RIDs with their type, record ids by exact text:
all arms are native; agg floats to 9 significant digits because avg() sums in an order the engine does not fix) and `INFO digest <query> <hex>` is printed. `CHECK ok cr` only when all of that and EXPECT_DIGEST (if given)
are right; a digest that differs from EXPECT_DIGEST prints `CHECK FAILED cr digest ...` (run_ab.sh stops the study on it).
Env: DB_PATH (required), SCALE (multiplies the iteration counts; dry runs only), EXPECT_DIGEST (name=hex,...)."""
import collections, gc, hashlib, os, random, shutil, struct, sys, time
ARM = sys.argv[1]
os.environ["ARCADEDB_BACKEND"] = "native"
import arcadedb_embedded as a
from arcadedb_embedded._native import lib
pc = time.perf_counter_ns
SCALE = float(os.environ.get("SCALE", "1")); path = os.environ["DB_PATH"]
ND, NP = 100_000, 5_000
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():  # Linux >= 4.0: writing 5 to clear_refs resets VmHWM to the current RSS
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
rng = random.Random(11); IDS = [rng.randrange(ND) for _ in range(5000)]; PIDS = [rng.randrange(NP) for _ in range(5000)]
# name, language, text, params(i) or None, expected rows, iterations, warm-up, figure, divisor to the figure's unit (ns -> us 1000, ns -> ms 1e6), expected reply form of B ("json": batches under the minimum; "cols": frames), digest repeats
Q = [("pt_sql_rec", "sql", "SELECT FROM D WHERE id = :id", lambda i: {"id": IDS[i % 5000]}, 1, 20000, 200, "pt_sql_rec_us", 1e3, "json", 20),
     ("pt_sql_scalar", "sql", "SELECT id, cat, val FROM D WHERE id = :id", lambda i: {"id": IDS[i % 5000]}, 1, 20000, 200, "pt_sql_scalar_us", 1e3, "json", 20),
     ("pt_cypher", "opencypher", "MATCH (n:P {id: $id}) RETURN n.id AS id, n.name AS name, n.score AS score", lambda i: {"id": PIDS[i % 5000]}, 1, 10000, 200, "pt_cypher_us", 1e3, "json", 20),
     ("hop2", "opencypher", "MATCH (a:P {id: $id})-[:E]->(b)-[:E]->(c) RETURN c.id AS id, c.name AS name, c.score AS score", lambda i: {"id": PIDS[i % 5000]}, 100, 1500, 50, "hop2_us", 1e3, "cols", 5),
     ("agg", "sql", "SELECT grp, count(*) AS c, avg(val) AS m, max(val) AS mx FROM D GROUP BY grp", None, 10, 40, 3, "agg_ms", 1e6, "json", 1),
     ("wide10k_proj", "sql", "SELECT id, grp, val, cat, txt, vec FROM D LIMIT 10000", None, 10000, 20, 3, "wide10k_proj_ms", 1e6, "cols", 1),
     ("wide10k_star", "sql", "SELECT FROM D LIMIT 10000", None, 10000, 20, 3, "wide10k_star_ms", 1e6, "cols", 1),
     ("wide100k_proj", "sql", "SELECT id, grp, val, cat, txt, vec FROM D LIMIT 100000", None, 100000, 6, 2, "wide100k_proj_ms", 1e6, "cols", 1)]
db = a.open_database(path)
def run(q, i):
    par = q[3](i) if q[3] else None
    return db.query(q[1], q[2], par).to_list() if par is not None else db.query(q[1], q[2]).to_list()
ok = True; why = []
def need(cond, msg):
    global ok
    if not cond: ok = False; why.append(msg)
first = run(Q[0], 0); need(len(first) == 1, "first query")
want_col = ARM == "B"
need(lib.COLRES is want_col, f"lib.COLRES is {lib.COLRES}, arm {ARM} wants {want_col}")
need(os.environ.get("ARCADEDB_NATIVE_COLRES") is None if want_col else os.environ.get("ARCADEDB_NATIVE_COLRES") == "0", "ARCADEDB_NATIVE_COLRES in the environment does not match the arm")
need(lib.COLRES_MIN == 16 and "ARCADEDB_NATIVE_COLRES_MIN" not in os.environ, f"COLRES_MIN is {lib.COLRES_MIN} / set in the environment: the default of 16 is the arm")
need(lib.NEXT_BIN is True, "lib.NEXT_BIN is off: the baseline must be #521's behaviour")
rss_pre = peak = 0.0; hwm_ok = None
for q in Q:
    name, lang, text, pf, expect, iters, warm, fig, div = q[:9]
    iters = max(3, int(iters * SCALE)); warm = max(2, int(warm * SCALE))
    if name == "wide100k_proj": hwm_ok = reset_hwm(); rss_pre = vm("VmRSS")
    for i in range(warm): r = run(q, i)
    need(len(r) == expect, f"{name}: {len(r)} rows, expected {expect}")
    del r; gc.collect()
    t = pc()
    for i in range(iters): run(q, i)
    d = pc() - t
    res(fig, d / iters / div, fig.rsplit("_", 1)[1])
    if name == "wide100k_proj": peak = vm("VmHWM")
res("peak_rss_mib", peak, "MiB"); res("rss_pre_mib", rss_pre, "MiB")
hwm_all = vm("VmHWM")
# ---- untimed: path check under counters, and the digests of the rows of that same run
need(lib.col_frames == 0 and lib.col_json == 0 if not want_col else lib.col_frames > 0, f"counters after the timed phase: frames={lib.col_frames} json={lib.col_json} for arm {ARM}")
RND = False   # agg: avg(val) sums doubles in an order the engine does not fix, so its floats are compared to 9 significant digits
def nrm(v):
    if v is None: return "N"
    if hasattr(v, "tolist") and not isinstance(v, (str, bytes)): v = v.tolist()
    if isinstance(v, bool): return f"b{v}"
    if isinstance(v, int): return f"i{v}"
    if isinstance(v, float): return "fnan" if v != v else "f" + ("%.9g" % v if RND else struct.pack("<d", v).hex())
    if isinstance(v, (list, tuple)): return "[" + ",".join(nrm(x) for x in v) + "]"
    if isinstance(v, dict): return "{" + ",".join(f"{k}:{nrm(x)}" for k, x in sorted(v.items())) + "}"
    if type(v).__name__.endswith("RID"): return "rid:" + str(v)   # exact text: every arm is native, so the buckets are the same (digest_mixed.py compares by shape only across the JVM wheel)
    return type(v).__name__ + ":" + str(v)
def dig(row_lists, srt=False, step=1):
    h = hashlib.sha256(); n = sum(len(r) for r in row_lists); h.update(f"{n}\n".encode())
    for rows in row_lists:
        lines = ["|".join(f"{k}={nrm(r.get(k))}" for k in sorted(r.keys())) for r in rows[::step]]
        if srt: lines.sort()
        for l in lines: h.update(l.encode()); h.update(b"\n")
        h.update(b"--\n")
    return h.hexdigest()[:20]
dg = {}; cnt = collections.Counter()
ocall, ocb, oec, onc = lib.call, lib.call_bin, lib.exec_col, lib.next_col
def c1(n, *x): cnt[n] += 1; return ocall(n, *x)
def c2(n, *x): cnt[n] += 1; return ocb(n, *x)
def c3(*x): cnt["exec_col"] += 1; return oec(*x)
def c4(*x): cnt["next_col"] += 1; return onc(*x)
for q in Q:
    name, expect, kind, reps = q[0], q[4], q[9], q[10]
    cnt.clear(); f0, j0 = lib.col_frames, lib.col_json
    lib.call, lib.call_bin, lib.exec_col, lib.next_col = c1, c2, c3, c4
    try: rows = [run(q, i) for i in range(reps)]
    finally: lib.call, lib.call_bin, lib.exec_col, lib.next_col = ocall, ocb, oec, onc
    fr, js = lib.col_frames - f0, lib.col_json - j0
    legacy = sum(v for k, v in cnt.items() if k.startswith("arcadedb_n_exec") or k.startswith("arcadedb_n_next"))
    need(all(len(r) == expect for r in rows), f"{name}: row counts {[len(r) for r in rows]}, expected {expect}")
    if want_col:
        need(cnt["exec_col"] > 0 and legacy == 0, f"{name}: arm B must go through arcadedb_n_exec_col only: {dict(cnt)}")
        need(fr > 0 if kind == "cols" else (fr == 0 and js > 0), f"{name}: arm B frames={fr} json={js}, expected {'frames' if kind == 'cols' else 'json only (under COLRES_MIN)'}")
    else:
        need(cnt["exec_col"] == 0 and cnt["next_col"] == 0 and fr == 0 and js == 0 and legacy > 0, f"{name}: arm {ARM} must not touch the columnar entry points: frames={fr} json={js} {dict(cnt)}")
    print(f"\nINFO calls arm={ARM} {name} frames={fr} json={js} exec_col={cnt['exec_col']} next_col={cnt['next_col']} legacy={legacy}", flush=True)
    RND = name == "agg"
    dg[name] = dig(rows, srt=name in ("agg", "hop2"), step=5 if name == "wide100k_proj" else 1); del rows
    print(f"\nINFO digest {name} {dg[name]}", flush=True)
need(lib.col_frames == 0 and lib.col_json == 0 if not want_col else True, f"arm {ARM}: counters after the path check: frames={lib.col_frames} json={lib.col_json}")
# record ids and types of the record rows (to_list() carries no @rid): the meta columns of the frames (the bug of the first probe run lived there); exact text, all arms are native
for key, q, reps in (("rids_pt", Q[0], 20), ("rids_star", Q[6], 1)):
    h = hashlib.sha256(); n = 0
    for i in range(reps):
        rs = db.query(q[1], q[2], q[3](i)) if q[3] else db.query(q[1], q[2])
        for x in rs: h.update(f"{x.get_rid()}|{getattr(x, 'get_type_name', lambda: None)()}\n".encode()); n += 1
    need(n == q[4] * reps, f"{key}: {n} records, expected {q[4] * reps}")
    dg[key] = h.hexdigest()[:20]; print(f"\nINFO digest {key} {dg[key]}", flush=True)
exp = dict(kv.split("=") for kv in os.environ.get("EXPECT_DIGEST", "").split(",") if kv)
for k, v in exp.items(): need(dg.get(k) == v, f"digest {k} {dg.get(k)} != expected {v}")
print(f"\nINFO cr arm={ARM} colres={lib.COLRES} min={lib.COLRES_MIN} next_bin={lib.NEXT_BIN} frames_total={lib.col_frames} json_total={lib.col_json} lib={os.environ.get('ARCADEDB_NATIVE_LIB')} hwm_reset={hwm_ok} hwm_all_mib={hwm_all:.0f} scale={SCALE}", flush=True)
print("\nCHECK ok cr" if ok else f"\nCHECK FAILED cr {'; '.join(why)}", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
