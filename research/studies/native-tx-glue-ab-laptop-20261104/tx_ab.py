#!/usr/bin/env python3
"""REMOVE WHEN: the native-tx-glue-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python issue 225 / PR 226. tx_ab.py ARM: ONE fresh process on the NATIVE build (ARM A|B|Z only names the work dir and the expected tree; the arm is the tree on PYTHONPATH, run_one.sh).
Workload (the transaction shapes of the probe ../native-tx-glue-20261104/probe_tx.py): a document type T(id INTEGER unique-hash indexed, v STRING) with 1000 seed rows. Figures: median microseconds per call over TX_REPS_SCALE x the repetitions below, after a warm-up of the same size, each op in its own loop:
tx_empty_us = `with db.transaction(): pass` (GATING), tx_begin_commit_us = db.begin(); db.commit() (GATING), tx_insert10_us = `with db.transaction():` and ten `INSERT INTO T SET id = ?, v = ?` (GATING, non-inferiority only: the commit and the inserts dominate it),
ctl_query_us = a non-transactional indexed point query + to_list (CONTROL: the change must not move it), tx_rollback_us (begin + rollback), tx_is_active_us (db.is_transaction_active()), tx_insert1_us (begin, one INSERT, commit): reported.
`CHECK ok txglue` only when the code is the arm's (arcadedb under the arm's tree, database.py sha256 = EXPECT_DATABASE_SHA), an untimed pass shows the crossings per op (lib.call count: begin 1, commit 1, rollback 1, is_transaction_active 1, empty `with` 3 on EVERY arm) and the json decodes per op (arms A and Z: 1, 1, 1, 1 and 3;
arm B: 0, 0, 0, 0 and 1), the row count equals the inserts, and no transaction is open at the end. INFO lines (arm identity, crossings, decodes) are what release.sh greps."""
import hashlib, json, os, shutil, statistics, sys, time
import arcadedb as a
import arcadedb._native.database as dbmod
from arcadedb._native import lib

ARM = sys.argv[1]
pc = time.perf_counter_ns
SCALE = float(os.environ.get("TX_REPS_SCALE", 1))
root = os.environ["BENCH_WORK"]
os.makedirs(root, exist_ok=True)
path = os.path.join(root, f"tx_{ARM}")
shutil.rmtree(path, ignore_errors=True)
want_dir = "x/armB/" if ARM == "B" else "x/armA/"
want_db = os.environ["EXPECT_DATABASE_SHA"]
ok = True


def info(msg):
    print(f"\nINFO {msg}", flush=True)


def fail(why):
    global ok
    ok = False
    info(f"FAILED {ARM}: {why}")


def res(name, v, unit):
    print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)


sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
got_db = sha(dbmod.__file__)
info(f"arm={ARM} tree={os.path.dirname(os.path.dirname(a.__file__))}/ database.py {dbmod.__file__} sha256 {got_db}")
if want_dir not in a.__file__:
    fail(f"arcadedb is {a.__file__}, not under {want_dir}")
if got_db != want_db:
    fail(f"database.py sha256 {got_db} is not the pinned {want_db}")
if a.__backend__ != "native":
    fail(f"backend {a.__backend__}")

db = a.create_database(path)
for s in ("CREATE DOCUMENT TYPE T", "CREATE PROPERTY T.id INTEGER", "CREATE PROPERTY T.v STRING", "CREATE INDEX ON T (id) UNIQUE_HASH"):
    db.command("sql", s).close()
db.insert_many("T", [{"id": j, "v": "seed"} for j in range(1000)], commit_every=1000)
nxt = [1000]
inserted = [0]


def ins():
    k = nxt[0]
    nxt[0] += 1
    inserted[0] += 1
    db.command("sql", "INSERT INTO T SET id = ?, v = ?", k, "x").close()


def op_empty(i):
    with db.transaction():
        pass


def op_begin_commit(i):
    db.begin()
    db.commit()


def op_insert1(i):
    db.begin()
    ins()
    db.commit()


def op_insert10(i):
    with db.transaction():
        for _ in range(10):
            ins()


def op_rollback(i):
    db.begin()
    db.rollback()


def op_is_active(i):
    db.is_transaction_active()


def op_ctl(i):
    db.query("sql", "SELECT FROM T WHERE id = ?", (i * 7919) % 1000).to_list()


# figure, function, repetitions
OPS = [("tx_empty_us", op_empty, 3000), ("tx_begin_commit_us", op_begin_commit, 3000), ("tx_insert10_us", op_insert10, 600), ("ctl_query_us", op_ctl, 3000),
       ("tx_rollback_us", op_rollback, 3000), ("tx_is_active_us", op_is_active, 5000), ("tx_insert1_us", op_insert1, 1500)]

# untimed pass: crossings and decodes per op (the counts are the checks; the arm decides the decodes)
calls = [0]
dec = [0]
real_call, real_loads, real_dbloads = lib.call, json.loads, dbmod.loads


def counting_call(name, *args):
    calls[0] += 1
    return real_call(name, *args)


def counting_loads(*args, **kw):
    dec[0] += 1
    return real_loads(*args, **kw)


def counting_dbloads(*args, **kw):
    dec[0] += 1
    return real_dbloads(*args, **kw)


WANT = {"empty": (3, 3 if ARM != "B" else 1), "begin": (1, 1 if ARM != "B" else 0), "commit": (1, 1 if ARM != "B" else 0), "rollback": (1, 1 if ARM != "B" else 0), "is_active": (1, 1 if ARM != "B" else 0)}
STEPS = [("empty", lambda: op_empty(0)), ("begin", db.begin), ("commit", db.commit), ("begin", db.begin), ("rollback", db.rollback), ("is_active", db.is_transaction_active)]
lib.call, json.loads, dbmod.loads = counting_call, counting_loads, counting_dbloads
try:
    for name, fn in STEPS:
        calls[0] = dec[0] = 0
        fn()
        c, d = calls[0], dec[0]
        info(f"crossings op={name} n={c} decodes={d}")
        if (c, d) != WANT[name]:
            fail(f"{name}: {c} crossings and {d} decodes, the arm's {WANT[name]}")
finally:
    lib.call, json.loads, dbmod.loads = real_call, real_loads, real_dbloads

for fig, fn, reps in OPS:
    n = max(5, int(reps * SCALE))
    for i in range(n):
        fn(i)
    t = []
    for i in range(n):
        t0 = pc()
        fn(i)
        t.append(pc() - t0)
    res(fig, statistics.median(t) / 1000, "us")

rows = db.query("sql", "SELECT count(*) AS c FROM T").first().get("c")
if rows != 1000 + inserted[0]:
    fail(f"row count {rows}, want {1000 + inserted[0]}")
if db.is_transaction_active():
    fail("a transaction is still open")
info(f"{ARM} rows={rows} scale={SCALE}")
print("\nCHECK ok txglue" if ok else f"\nCHECK FAILED txglue {ARM}", flush=True)
try:
    db.close()
except Exception:
    pass
shutil.rmtree(path, ignore_errors=True)
sys.stdout.flush()
os._exit(0 if ok else 1)
