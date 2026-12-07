#!/usr/bin/env python3
"""REMOVE WHEN: the native-save-token-ab-laptop study (README in this folder) is finished. read_cost.py ARM: ONE fresh process, the figures of the study on a native wheel's tree (PYTHONPATH = arm A's tree = the wheel of main dd45b53947, or
arm B's tree = the wheel of aabcbb1 whose record meta carries a CRC32C token of every record row; ARM Z is A again). Two record sizes: small (5 properties) and medium (20 properties + a 768-d float32 vector); databases from build_dbs.py in $BENCH_DB.
Per size (SZ = small | medium), microseconds per operation (select10k and proj10k: per query of 10,000 rows):
  lookup_rid_SZ_us   db.lookup_by_rid(rid) + d.get("name"), NP random records                       (record: one row with meta)
  lookup_key_SZ_us   db.lookup_by_key("T", ["id"], [i]) + d.get("name"), NP random ids              (record)
  first_SZ_us        db.query("sql", "SELECT FROM T WHERE id = ?", i).first() + r.get("name")        (record row)
  select10k_SZ_us    db.query("sql", "SELECT FROM T LIMIT 10000").to_list()                          (10,000 record rows)
  proj10k_SZ_us      db.query("sql", "SELECT id, name FROM T LIMIT 10000").to_list()                 (CONTROL: projection rows carry no record meta)
  expand2_SZ_us      db.query("sql", "SELECT expand(out('E').out('E')) FROM V WHERE id = ?", i).to_list()   (2-hop traversal returning vertices as record rows)
  cypher2_SZ_us      db.query("opencypher", "MATCH (a:V {id: $id})-[:E]->(b)-[:E]->(c) RETURN DISTINCT c", {"id": i}).to_list()   (2-hop traversal returning vertices; whether its rows are record rows is printed as INFO meta)
Warm-up first (a fifth of the op counts of each kind). Env: BENCH_DB, NP (point ops, default 30000), NT (traversal ops, default 3000; medium: half), NS (select10k reps small, default 60; medium: NS/6), NJ (proj10k reps small, default 100; medium: 2*NJ/5).
Prints `RESULT <figure> <value> us` and `CHECK ok readcost` only when every lookup hit, every select returned 10,000 rows, the arm's code is the arm's (record meta has 4 members and a nonzero token in B, 3 members in A and Z; the tree is x/armB/ or x/armA/),
the projection control has no meta and the expand figure has. INFO lines: meta shape per figure, row totals (identical in A and B: same databases, same ids), the Cypher/expand cross-check."""
import os, random, sys, time
import arcadedb as a

ARM = sys.argv[1]
pc = time.perf_counter
root = os.environ["BENCH_DB"]
NP = int(os.environ.get("NP", 30_000)); NT = int(os.environ.get("NT", 3_000)); NS = int(os.environ.get("NS", 60)); NJ = int(os.environ.get("NJ", 100))
N = 100_000
NV = {"small": 50_000, "medium": 20_000}
LIM = 10_000
ok = True


def res(name, total, count):
    print(f"\nRESULT {name} {total / count * 1e6:.9g} us", flush=True)


def info(msg):
    print(f"INFO {msg}", flush=True)


def fail(why):
    global ok
    ok = False
    info(f"FAILED {ARM}: {why}")


want_dir = "x/armB/" if ARM == "B" else "x/armA/"
if a.__backend__ != "native" or os.path.realpath(a.__file__).count(want_dir) != 1:
    fail(f"tree {os.path.realpath(a.__file__)} is not {want_dir}")


def meta_shape(row):
    m = row._meta
    return "none" if not m else ("len%d" % len(m) + ("+token" if len(m) > 3 and m[3] else ""))


def arm_meta_ok(row, what):
    shape = meta_shape(row)
    info(f"meta {what} {shape}")
    if shape != ("len4+token" if ARM == "B" else "len3"):
        fail(f"{what}: record meta is {shape}")


def docs(sz):
    db = a.open_database(os.path.join(root, "docs_" + sz))
    rng = random.Random(11)
    ids = [rng.randrange(N) for _ in range(NP)]
    rid_of = {}
    for r in db.query("sql", "SELECT id, @rid AS rid FROM T"):
        rid_of[r.get("id")] = str(r.get("rid"))
    if len(rid_of) != N:
        fail(f"{sz}: {len(rid_of)} ids in T")
    rids = [rid_of[i] for i in ids]
    w = max(1, NP // 5)
    arm_meta_ok(db.query("sql", "SELECT FROM T WHERE id = ?", ids[0]).first(), f"{sz}.first")
    if db.query("sql", "SELECT id, name FROM T WHERE id = ?", ids[0]).first()._meta:
        fail(f"{sz}: a projection row has meta")
    for k in range(w):
        db.lookup_by_rid(rids[k]); db.lookup_by_key("T", ["id"], [ids[k]]); db.query("sql", "SELECT FROM T WHERE id = ?", ids[k]).first()
    t = pc()
    for rid in rids:
        d = db.lookup_by_rid(rid)
        if d.get("name") is None:
            fail("lookup_by_rid miss")
    res(f"lookup_rid_{sz}_us", pc() - t, NP)
    t = pc()
    for i in ids:
        d = db.lookup_by_key("T", ["id"], [i])
        if d is None or d.get("name") is None:
            fail("lookup_by_key miss"); continue
    res(f"lookup_key_{sz}_us", pc() - t, NP)
    t = pc()
    for i in ids:
        r = db.query("sql", "SELECT FROM T WHERE id = ?", i).first()
        if r is None or r.get("name") is None:
            fail("first miss"); continue
    res(f"first_{sz}_us", pc() - t, NP)
    nsel = NS if sz == "small" else max(2, NS // 6)
    nprj = NJ if sz == "small" else max(2, NJ * 2 // 5)
    q_sel, q_prj = f"SELECT FROM T LIMIT {LIM}", f"SELECT id, name FROM T LIMIT {LIM}"
    for _ in range(2):
        db.query("sql", q_sel).to_list(); db.query("sql", q_prj).to_list()
    arm_meta_ok(db.query("sql", q_sel).first(), f"{sz}.select10k")
    if db.query("sql", q_prj).first()._meta:
        fail(f"{sz}: proj10k rows have meta")
    t = pc()
    for _ in range(nsel):
        if len(db.query("sql", q_sel).to_list()) != LIM:
            fail("select10k row count")
    res(f"select10k_{sz}_us", pc() - t, nsel)
    t = pc()
    for _ in range(nprj):
        if len(db.query("sql", q_prj).to_list()) != LIM:
            fail("proj10k row count")
    res(f"proj10k_{sz}_us", pc() - t, nprj)
    db.close()


def graph(db, sz):
    vt, et = ("VS", "ES") if sz == "small" else ("VM", "EM")
    nt = NT if sz == "small" else max(10, NT // 2)
    rng = random.Random(21)
    ids = [rng.randrange(NV[sz]) for _ in range(nt)]
    q_exp = f"SELECT expand(out('{et}').out('{et}')) FROM {vt} WHERE id = ?"
    q_cy = f"MATCH (a:{vt} {{id: $id}})-[:{et}]->(b)-[:{et}]->(c) RETURN DISTINCT c"
    probe = next((i for i in ids if db.query("sql", q_exp, i).first() is not None), None)
    if probe is None:
        fail(f"{sz}: no 2-hop result in the sample")
    else:
        arm_meta_ok(db.query("sql", q_exp, probe).first(), f"{sz}.expand2")
        c = db.query("opencypher", q_cy, {"id": probe}).first()
        info(f"meta {sz}.cypher2 {meta_shape(c) if c is not None else 'no row'}")
    bad = 0
    for i in ids[:100]:
        e = {r.get_rid() for r in db.query("sql", q_exp, i)}
        c = len(db.query("opencypher", q_cy, {"id": i}).to_list())
        bad += len(e) != c
    info(f"xcheck {sz} expand-vs-cypher distinct counts differ for {bad} of 100 ids")
    for i in ids[: max(1, nt // 10)]:
        db.query("sql", q_exp, i).to_list(); db.query("opencypher", q_cy, {"id": i}).to_list()
    tot = 0
    t = pc()
    for i in ids:
        tot += len(db.query("sql", q_exp, i).to_list())
    res(f"expand2_{sz}_us", pc() - t, nt)
    tot_cy = 0
    t = pc()
    for i in ids:
        tot_cy += len(db.query("opencypher", q_cy, {"id": i}).to_list())
    res(f"cypher2_{sz}_us", pc() - t, nt)
    info(f"totals {sz} expand_rows={tot} cypher_rows={tot_cy} ops={nt}")
    if tot == 0 or tot_cy == 0:
        fail(f"{sz}: a traversal returned no rows")


docs("small")
docs("medium")
gdb = a.open_database(os.path.join(root, "graph"))
graph(gdb, "small")
graph(gdb, "medium")
gdb.close()
info(f"arm={ARM} tree={os.path.dirname(os.path.realpath(a.__file__))} NP={NP} NT={NT} NS={NS} NJ={NJ}")
print("\nCHECK ok readcost" if ok else f"\nCHECK FAILED readcost arm={ARM}", flush=True)
sys.stdout.flush()
os._exit(0 if ok else 1)
