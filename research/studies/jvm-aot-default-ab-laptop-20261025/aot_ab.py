#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-aot-default-ab-laptop study (README.md in this folder) is finished and its verdict is folded into DECISIONS (JVM wheel AOT default).
aot_ab.py MODE [path]: ONE fresh process per call. The wheel tree is on PYTHONPATH (run_one.sh), the JVM flags come from ARCADEDB_JVM_ARGS, the AOT cache from the bindings' own flow
(ARCADEDB_AOT / ARCADEDB_AOT_CACHE, set by run_one.sh for arm B only). EXPECT_AOT=1|0 says what the arm must look like: the run prints its CHECK only if the JVM's input arguments and /proc/self/maps agree
(1: -XX:AOTCache=... in the arguments AND a mapped *.aot file; 0: neither), so an arm that silently ran without its cache is left out of the score instead of diluting it.
  mkdb PATH   build the small graph DB (CNV vertices, CNE edges) the cold runs open. Not timed.
  cold PATH   a first-script run: import arcadedb, start_jvm(), open_database(PATH), the first SQL read by id, the first openCypher 2-hop; RESULT cold_total_ms (= all five), cold_import_ms, cold_jvm_ms,
              cold_open_ms, first_sql_ms, first_cypher_ms, cold_peak_rss_mib. CHECK ok cold.
  steady      insert_many of DOCS_N documents (unique index, commit_every 5000), LK point reads (half lookup_by_key, half SQL by id), a graph (NV vertices, NE edges, graph_batch), CYW warm-up openCypher 2-hop
              queries (cypher_2hop_warmup_ms, reported only), then CY timed queries (half count form, half row form) = cypher_2hop_ms; peak_rss_mib = VmHWM at the end. CHECK ok steady.
  train       the same program at a small scale (TRAIN_SCALE, default 1/15), the cold part first, and a NORMAL exit (the JVM writes a training cache only when the process exits normally).
Timed modes end with os._exit(0) (no JVM shutdown), as the earlier study's probe did. RESULT <name> <value> <unit>; INFO lines are not scored."""
import os, sys, time, tempfile, shutil, random
T = time.perf_counter
mode = sys.argv[1]
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def geti(name, d): return int(os.environ.get(name, d))
TRAIN = mode == "train"; SC = float(os.environ.get("TRAIN_SCALE", 1 / 15)) if TRAIN else 1.0
def sc(n): return max(50, int(n * SC)) if TRAIN else n
DOCS_N, LK, CY, CYW, NV, NE = (sc(geti("DOCS_N", 300000)), sc(geti("LK", 100000)), sc(geti("CY", 5000)), sc(geti("CYW", 500)), sc(geti("NV", 20000)), sc(geti("NE", 60000)))
CNV, CNE = geti("CNV", 5000), geti("CNE", 15000)
Q_CNT = "MATCH (a:V {id: $id})-[:E]->(b)-[:E]->(c) RETURN count(DISTINCT c) AS n"
Q_ROWS = "MATCH (a:V {id: $id})-[:E]->(b)-[:E]->(c) RETURN c.id AS cid, c.grp AS g LIMIT 100"
def make_graph(db, nv, ne, seed):
    for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE PROPERTY V.grp INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"): db.command("sql", s)
    rng = random.Random(seed)
    with db.graph_batch(expected_edge_count=ne, parallel_flush=True) as gb:
        rids = gb.create_vertices("V", [{"id": k, "grp": k % 100} for k in range(nv)])
        gb.new_edges([rids[rng.randrange(nv)] for _ in range(ne)], "E", [rids[rng.randrange(nv)] for _ in range(ne)])
def aot_state():
    import jpype
    args = [str(x) for x in jpype.JClass("java.lang.management.ManagementFactory").getRuntimeMXBean().getInputArguments()]
    mapped = sum(1 for l in open("/proc/self/maps") if ".aot" in l.split(None, 5)[-1])
    return args, mapped
def expect_ok(args, mapped):
    has = any(a.startswith("-XX:AOTCache=") for a in args); want = os.environ.get("EXPECT_AOT", "")
    if want == "1": return has and mapped > 0
    if want == "0": return not has and mapped == 0 and not any(a.startswith("-XX:AOTCacheOutput=") for a in args)
    return True
def cold(path):
    t0 = T()
    import arcadedb as adb
    from arcadedb.jvm import start_jvm
    t1 = T(); start_jvm(); t2 = T()
    db = adb.open_database(path); t3 = T()
    r = db.query("sql", "SELECT FROM V WHERE id = ?", 7).first(); t4 = T()
    c = db.query("opencypher", Q_CNT, {"id": 7}).to_list(); t5 = T()
    assert r is not None and len(c) == 1, (r, c)
    db.close()
    return dict(cold_total_ms=(t5 - t0) * 1000, cold_import_ms=(t1 - t0) * 1000, cold_jvm_ms=(t2 - t1) * 1000, cold_open_ms=(t3 - t2) * 1000, first_sql_ms=(t4 - t3) * 1000, first_cypher_ms=(t5 - t4) * 1000)
def steady(d):
    import arcadedb as adb
    from arcadedb.jvm import start_jvm
    start_jvm(); out = {}
    with adb.create_database(os.path.join(d, "docs")) as db:
        db.command("sql", "create document type Doc"); db.command("sql", "create property Doc.id integer"); db.command("sql", "create index on Doc (id) unique")
        rows = [{"id": i, "name": f"row_{i}", "v": i % 97} for i in range(DOCS_N)]
        t = T(); db.insert_many("Doc", rows, commit_every=5000); out["insert_300k_ms"] = (T() - t) * 1000
        ids = random.Random(1).sample(range(DOCS_N), min(LK, DOCS_N)); h = len(ids) // 2; n = 0
        t = T()
        for i in ids[:h]:
            x = db.lookup_by_key("Doc", ["id"], [i]); n += x is not None
        for i in ids[h:]: n += db.query("sql", "SELECT FROM Doc WHERE id = ?", i).first() is not None
        out["lookups_ms"] = (T() - t) * 1000; assert n == len(ids), n
        assert db.query("sql", "SELECT count(*) AS c FROM Doc").to_list()[0]["c"] == DOCS_N
    with adb.create_database(os.path.join(d, "graph")) as db:
        make_graph(db, NV, NE, 100)
        rng = random.Random(6); ids = [rng.randrange(NV) for _ in range(CYW + CY)]; tot = 0
        t = T()
        for i in ids[:CYW]: tot += len(db.query("opencypher", Q_CNT, {"id": i}).to_list())
        out["cypher_2hop_warmup_ms"] = (T() - t) * 1000
        t = T()
        for j, i in enumerate(ids[CYW:]): tot += len(db.query("opencypher", Q_CNT if j % 2 == 0 else Q_ROWS, {"id": i}).to_list())
        out["cypher_2hop_ms"] = (T() - t) * 1000; assert tot > 0
    return out
if mode == "mkdb":
    import arcadedb as adb
    from arcadedb.jvm import start_jvm
    start_jvm(); shutil.rmtree(sys.argv[2], ignore_errors=True)
    with adb.create_database(sys.argv[2]) as db: make_graph(db, CNV, CNE, 99)
    print("\nCHECK ok mkdb", flush=True); os._exit(0)
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/jvm-aot-default-ab/work")); os.makedirs(WORK, exist_ok=True); d = tempfile.mkdtemp(prefix="jad-", dir=WORK)
try:
    out = {}
    if mode in ("cold", "train"):
        cdb = os.path.join(d, "cold-db"); shutil.copytree(sys.argv[2], cdb)
        out.update(cold(cdb)); out["cold_peak_rss_mib"] = vm("VmHWM")
    if mode in ("steady", "train"): out.update(steady(d)); out["peak_rss_mib"] = vm("VmHWM")
    args, mapped = aot_state()
    print("\nINFO jvm_args " + " ".join(args) + f"\nINFO aot_mapped {mapped}", flush=True)
    if not expect_ok(args, mapped): print(f"\nINFO aot_expectation_failed EXPECT_AOT={os.environ.get('EXPECT_AOT')}", flush=True); sys.exit(0)
    print(f"\nCHECK ok {'steady' if mode == 'steady' else mode}", flush=True)
    for k, v in out.items(): res(k, v, "MiB" if k.endswith("rss_mib") else "ms")
finally:
    shutil.rmtree(d, ignore_errors=True); sys.stdout.flush()
if not TRAIN: os._exit(0)
