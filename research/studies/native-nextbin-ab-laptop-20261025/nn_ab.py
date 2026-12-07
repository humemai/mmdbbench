#!/usr/bin/env python3
"""REMOVE WHEN: the native-nextbin-ab-laptop study is finished. nn_ab.py ARM: ONE fresh process, one arm, on the pinned image + Python tree (env.sh), over a copy of the database template (DB_PATH, made by run_ab.sh).
ARM A and Z: ARCADEDB_NATIVE_NEXT_BIN=0 (the batches after the first reply read as number text, as before PR #521); ARM B: the variable unset (float arrays of 8 or more elements in a float32 tail). Everything else is equal.
Per figure the loop is: warm-up iterations, Python gc.collect(), then the mean wall time of ITERS iterations of db.query(...).to_list() (what a user pays). Order: the guard queries first (small heap), then the wide ones.
Figures (RESULT lines; the unit is in the name):
  PRIMARY  wide10k_ms   SELECT id, grp, val, cat, txt, vec FROM D LIMIT 10000     (10,000 rows, 5 batches after the first 256-row reply)   20 iterations
           wide100k_ms  the same with LIMIT 100000                                                                                          6 iterations
  GUARDS   pt_sql_us    SELECT FROM D WHERE id = :id           (1 row, indexed)         20000 iterations
           pt_cypher_us MATCH (n:P {id: $id}) RETURN n.id, n.name, n.score (1 row)     10000
           hop2_us      MATCH (a:P {id: $id})-[:E]->(b)-[:E]->(c) RETURN c.id, c.name, c.score (100 rows)   1500
           agg_ms       SELECT grp, count(*), avg(val), max(val) FROM D GROUP BY grp (10 rows)  40
           smallvec_us  SELECT id, grp, val, cat, txt, vec FROM D LIMIT 200 (200 rows with vectors: ONE batch, the first batch already had the tail in both arms)   1500
  REPORTED peak_rss_mib (VmHWM reset to the current RSS just before wide10k, read after wide100k), rss_pre_mib.
After the timed phase (untimed): the decoded rows of every query are hashed (floats as the 8 bytes of the double, as digest.py of the untimed study) and `INFO digest <name> <hex>` is printed; the foreign calls of one wide10k
run are counted: A must use arcadedb_n_next and never arcadedb_n_next_bin, B the reverse (so the arms really took different paths). `CHECK ok nn` only when all counts, the arm's path, and EXPECT_DIGEST (if given) are right.
Env: DB_PATH (required), SCALE (multiplies the iteration counts; dry runs only), EXPECT_DIGEST (name=hex,...)."""
import collections, gc, hashlib, os, random, shutil, struct, sys, time
ARM = sys.argv[1]
os.environ["ARCADEDB_BACKEND"] = "native"
import arcadedb_native as a
from arcadedb_native._native import lib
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
WIDE = "SELECT id, grp, val, cat, txt, vec FROM D LIMIT %d"
# name, language, text, params(i) or None, expected rows, iterations, warm-up, figure, divisor to the figure's unit (ns -> us 1000, ns -> ms 1e6)
Q = [("pt_sql", "sql", "SELECT FROM D WHERE id = :id", lambda i: {"id": IDS[i % 5000]}, 1, 20000, 200, "pt_sql_us", 1e3),
     ("pt_cypher", "opencypher", "MATCH (n:P {id: $id}) RETURN n.id AS id, n.name AS name, n.score AS score", lambda i: {"id": PIDS[i % 5000]}, 1, 10000, 200, "pt_cypher_us", 1e3),
     ("hop2", "opencypher", "MATCH (a:P {id: $id})-[:E]->(b)-[:E]->(c) RETURN c.id AS id, c.name AS name, c.score AS score", lambda i: {"id": PIDS[i % 5000]}, 100, 1500, 50, "hop2_us", 1e3),
     ("agg", "sql", "SELECT grp, count(*) AS c, avg(val) AS m, max(val) AS mx FROM D GROUP BY grp", None, 10, 40, 3, "agg_ms", 1e6),
     ("smallvec", "sql", WIDE % 200, None, 200, 1500, 20, "smallvec_us", 1e3),
     ("wide10k", "sql", WIDE % 10000, None, 10000, 20, 3, "wide10k_ms", 1e6),
     ("wide100k", "sql", WIDE % 100000, None, 100000, 6, 2, "wide100k_ms", 1e6)]
db = a.open_database(path)
def run(q, i):
    par = q[3](i) if q[3] else None
    return db.query(q[1], q[2], par).to_list() if par is not None else db.query(q[1], q[2]).to_list()
ok = True; why = []
def need(cond, msg):
    global ok
    if not cond: ok = False; why.append(msg)
first = run(Q[0], 0); need(len(first) == 1, "first query")
want_bin = ARM == "B"
need(lib.NEXT_BIN == want_bin, f"lib.NEXT_BIN is {lib.NEXT_BIN}, arm {ARM} wants {want_bin}")
need(os.environ.get("ARCADEDB_NATIVE_NEXT_BIN", "1") != "0" if want_bin else os.environ.get("ARCADEDB_NATIVE_NEXT_BIN") == "0", "ARCADEDB_NATIVE_NEXT_BIN in the environment does not match the arm")
rss_pre = peak = 0.0; hwm_ok = None
for q in Q:
    name, lang, text, pf, expect, iters, warm, fig, div = q
    iters = max(3, int(iters * SCALE)); warm = max(2, int(warm * SCALE))
    if name == "wide10k": hwm_ok = reset_hwm(); rss_pre = vm("VmRSS")
    for i in range(warm): r = run(q, i)
    need(len(r) == expect, f"{name}: {len(r)} rows, expected {expect}")
    del r; gc.collect()
    t = pc()
    for i in range(iters): run(q, i)
    d = pc() - t
    res(fig, d / iters / div, fig.rsplit("_", 1)[1])
    if name == "wide100k": peak = vm("VmHWM")
res("peak_rss_mib", peak, "MiB"); res("rss_pre_mib", rss_pre, "MiB")
# ---- untimed: digests of the decoded rows and the foreign-call counts
RND = False   # agg: avg(val) sums doubles in an order the engine does not fix (the last bits differ between runs of the SAME arm: dry run 2026-10-25), so its floats are compared to 9 significant digits
def norm(v):
    if v is None: return "N"
    if isinstance(v, float): return "nan" if v != v else "%.9g" % v if RND else struct.pack("<d", v).hex()
    if isinstance(v, (list, tuple)) or (hasattr(v, "__iter__") and not isinstance(v, (str, bytes, dict))): return "[" + ",".join(norm(float(x)) for x in v) + "]"
    return repr(v)
def dig(rows, srt=False, step=1):
    lines = ["|".join(f"{k}={norm(r.get(k))}" for k in sorted(r.keys())) for r in rows[::step]]
    if srt: lines.sort()
    return hashlib.sha256((str(len(rows)) + "\n" + "\n".join(lines)).encode()).hexdigest()[:20]
dg = {}
for q in Q:
    name = q[0]
    if name == "wide10k":
        cnt = collections.Counter(); ocb, oc = lib.call_bin, lib.call
        def cb(n, *x): cnt[n] += 1; return ocb(n, *x)
        def c(n, *x): cnt[n] += 1; return oc(n, *x)
        lib.call_bin, lib.call = cb, c
        try: r = run(q, 0)
        finally: lib.call_bin, lib.call = ocb, oc
        nb, nt = cnt["arcadedb_n_next_bin"], cnt["arcadedb_n_next"]
        need(len(r) == q[4], "wide10k digest run")
        need((nb > 0 and nt == 0) if want_bin else (nt > 0 and nb == 0), f"foreign calls do not match arm {ARM}: next={nt} next_bin={nb} all={dict(cnt)}")
        print(f"\nINFO calls arm={ARM} next={nt} next_bin={nb}", flush=True)
    else: r = run(q, 0)
    RND = name == "agg"
    dg[name] = dig(r, srt=name in ("agg", "hop2"), step=997 if name == "wide100k" else 1); del r
    print(f"\nINFO digest {name} {dg[name]}", flush=True)
exp = dict(kv.split("=") for kv in os.environ.get("EXPECT_DIGEST", "").split(",") if kv)
for k, v in exp.items(): need(dg.get(k) == v, f"digest {k} {dg.get(k)} != expected {v}")
print(f"\nINFO nn arm={ARM} next_bin={lib.NEXT_BIN} lib={os.environ.get('ARCADEDB_NATIVE_LIB')} hwm_reset={hwm_ok} scale={SCALE}", flush=True)
print("\nCHECK ok nn" if ok else f"\nCHECK FAILED nn {'; '.join(why)}", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
