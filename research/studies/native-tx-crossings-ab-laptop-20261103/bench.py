#!/usr/bin/env python3
"""REMOVE WHEN: the study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 201 and folded into DECISIONS.
bench.py ARM: ONE fresh process. Builds its own small database in $BENCH_DB (the same SQL on every arm: texts that PR 201 does not touch), checks the arm is the arm
(tree, native backend, the PR marker '_begin_state' present in _native/database.py on B and absent on A, sha256 of that file), times the figures and prints RESULT name value us / CHECK / INFO lines."""
import gc, hashlib, os, sys, time
ARM = sys.argv[1]
os.environ["ARCADEDB_BACKEND"] = "native"
import arcadedb
import arcadedb._native.database as _m
tree = os.environ["EXPECT_TREE"]
assert os.path.realpath(arcadedb.__file__).startswith(os.path.realpath(tree)), (arcadedb.__file__, tree)
assert arcadedb.__backend__ == "native"
text = open(_m.__file__).read()
want = ARM == "B"
assert ('_begin_state' in text) == want, ("PR marker _begin_state", want)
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
    db.command("sql", "CREATE DOCUMENT TYPE T")
    db.command("sql", "CREATE PROPERTY T.id INTEGER")
    db.command("sql", "CREATE INDEX ON T (id) UNIQUE")
    with db.transaction():
        for i in range(2000):
            db.command("sql", "INSERT INTO T SET id = ?, v = 'x'", [i])
    def noop(): return None
    def raiser(): raise ValueError("boom")
    ctr = [10000]
    def ins1():
        ctr[0] += 1; db.command("sql", "INSERT INTO T SET id = ?, v = 'x'", [ctr[0]])
    def ins10():
        for _ in range(10):
            ctr[0] += 1; db.command("sql", "INSERT INTO T SET id = ?, v = 'x'", [ctr[0]])
    def rit_raise():
        try: db.run_in_transaction(raiser)
        except ValueError: pass
    def with_tx():
        with db.transaction(): pass
    ids = [i % 2000 for i in range(N)]
    it = iter(ids)
    def first():
        db.query("sql", "SELECT FROM T WHERE id = ?", next(it) if False else 7).first()
    plan = [("rit_empty_us", lambda: db.run_in_transaction(noop), N),
            ("rit_insert1_us", lambda: db.run_in_transaction(ins1), N // 4),
            ("rit_raise_us", rit_raise, N),
            ("rit_insert10_us", lambda: db.run_in_transaction(ins10), N // 20),
            ("ctl_with_tx_us", with_tx, N),
            ("ctl_first_us", first, N)]
    for name, fn, n in plan:
        out[name] = timeit(fn, n)
    return out

db = arcadedb.create_database(os.path.join(os.environ["BENCH_DB"], "db"))
try:
    res = figures(db, NP)
finally:
    db.close()
for k, v in res.items():
    print("RESULT %s %.4f us" % (k, v))
print("CHECK ok bench")
