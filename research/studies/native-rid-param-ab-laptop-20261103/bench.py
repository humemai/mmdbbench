#!/usr/bin/env python3
"""REMOVE WHEN: the study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 202 and folded into DECISIONS.
bench.py ARM: ONE fresh process. Builds its own small database in $BENCH_DB (the same SQL on every arm: texts that PR 202 does not touch), checks the arm is the arm
(tree, native backend, the PR marker 'DELETE FROM :rid' present in _native/records.py on B and absent on A, sha256 of that file), times the figures and prints RESULT name value us / CHECK / INFO lines."""
import gc, hashlib, os, sys, time
ARM = sys.argv[1]
os.environ["ARCADEDB_BACKEND"] = "native"
import arcadedb
import arcadedb._native.records as _m
tree = os.environ["EXPECT_TREE"]
assert os.path.realpath(arcadedb.__file__).startswith(os.path.realpath(tree)), (arcadedb.__file__, tree)
assert arcadedb.__backend__ == "native"
text = open(_m.__file__).read()
want = ARM == "B"
assert ('DELETE FROM :rid' in text) == want, ("PR marker DELETE FROM :rid", want)
assert hashlib.sha256(text.encode()).hexdigest() == os.environ["EXPECT_FILE_SHA"], "file sha"
print("\nINFO arm=%s tree=%s version=%s" % (ARM, os.path.dirname(arcadedb.__file__), getattr(arcadedb, "__version__", "?")))
NP = int(os.environ.get("NP", "20000"))

def timeit(fn, n):
    for _ in range(max(50, n // 20)): fn()          # warm-up (JIT-less image: caches, allocation)
    gc.collect(); gc.disable()
    t0 = time.perf_counter()
    for _ in range(n): fn()
    dt = time.perf_counter() - t0
    gc.enable()
    return dt / n * 1e6

def figures(db, N):
    out = {}
    K = 1000
    db.command("sql", "CREATE VERTEX TYPE P")
    db.command("sql", "CREATE PROPERTY P.id INTEGER")
    db.command("sql", "CREATE INDEX ON P (id) UNIQUE")
    db.command("sql", "CREATE EDGE TYPE Knows")
    rids = []
    with db.transaction():
        for i in range(K + 1):
            rids.append(str(db.command("sql", "CREATE VERTEX P SET id = ?, n = 0", [i]).first().get_rid()))
        for i in range(K):
            db.command("sql", "CREATE EDGE Knows FROM " + rids[i] + " TO " + rids[i + 1])
    verts = [db.lookup_by_rid(r) for r in rids[:K]]
    edges = [v.get_out_edges("Knows")[0] for v in verts]
    pos = [0]
    def nxt():
        pos[0] = (pos[0] + 1) % K; return pos[0]
    def f_lookup(): db.lookup_by_rid(rids[nxt()])
    def f_out(): verts[nxt()].get_out_edges("Knows")
    def f_ends(): edges[nxt()].get_in()
    cnt = [0]
    def f_save():
        c = cnt[0] = cnt[0] + 1
        if c % 100 == 1: db.begin()
        r = db.lookup_by_rid(rids[nxt()]).modify(); r.set("n", c); r.save()
        if c % 100 == 0: db.commit()
    def f_first(): db.query("sql", "SELECT FROM P WHERE id = ?", nxt()).first()
    def f_count(): db.query("sql", "SELECT count(*) AS c FROM P").first()
    plan = [("lookup_rid_us", f_lookup, N), ("out_edges_us", f_out, N), ("edge_ends_us", f_ends, N),
            ("save_us", f_save, N // 2), ("ctl_first_us", f_first, N), ("ctl_count_us", f_count, N // 4)]
    for name, fn, n in plan:
        out[name] = timeit(fn, n)
    if cnt[0] % 100: db.commit()
    return out

db = arcadedb.create_database(os.path.join(os.environ["BENCH_DB"], "db"))
try:
    res = figures(db, NP)
finally:
    db.close()
for k, v in res.items():
    print("RESULT %s %.4f us" % (k, v))
print("CHECK ok bench")
