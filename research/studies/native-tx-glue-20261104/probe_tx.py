#!/usr/bin/env python3
"""REMOVE WHEN: the verdict of native-tx-glue-ab-laptop-20261104 is posted on ArcadeData/arcadedb-python PR 226 and folded into DECISIONS / BACKLOG-bindings (rank 3).
probe_tx.py: where the wall of a NATIVE transaction operation goes. UNTIMED (orientation only, one process, MEASURE 0): wall per op from an unwrapped pass, and a split from a wrapped pass.
Ops: empty (`with db.transaction(): pass`), begin_commit, insert1 (begin, one INSERT, commit), insert10 (`with db.transaction()` and ten INSERTs), rollback (begin + rollback), is_active (`db.is_transaction_active()` alone), ctl_query (a non-transactional
indexed point query + to_list, the control of the A/B study). Split of the wrapped pass, microseconds per op (medians): before (Python before the first crossing), crossing (inside lib.call / lib.cmd / lib.exec_query / lib.call_bin: ctypes call,
string_at, free), decode (json.loads and codec.loads), between (Python between two crossings), after (Python after the last crossing). A decode is placed by its time stamps. The wrappers cost time themselves: wall_wrapped_us is printed next to wall_us.
Crossings and decodes per op are exact counts (the wrapped pass). Lines: ENV, PATH, RESULT, SPLIT, CHECK, DONE. Env: PROBE_REPS_SCALE (default 1), BENCH_WORK, PROBE_SMOKE=1 (tiny, plumbing only)."""
import hashlib, json, os, shutil, statistics, sys, time
import arcadedb as a
import arcadedb._native.codec as codecmod
import arcadedb._native.database as dbmod
from arcadedb._native import lib

pc = time.perf_counter_ns
SCALE = float(os.environ.get("PROBE_REPS_SCALE", "1")) * (0.02 if os.environ.get("PROBE_SMOKE") == "1" else 1)
root = os.environ.get("BENCH_WORK") or os.path.join(os.path.expanduser("~/build-scratch/tmp"), "native-tx-glue-probe")
os.makedirs(root, exist_ok=True)
path = os.path.join(root, "tx_probe")
shutil.rmtree(path, ignore_errors=True)
failed = 0
checks = 0


def line(kind, msg):
    print(f"{kind} {msg}", flush=True)


def check(name, ok, detail=""):
    global failed, checks
    checks += 1
    failed += 0 if ok else 1
    line("CHECK", f"{name} ok={int(bool(ok))} {detail}")


sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
line("ENV", f"python {sys.version.split()[0]} arcadedb {a.__file__} backend {a.__backend__} database.py sha256 {sha(dbmod.__file__)} libarcadedb {sha(os.path.join(os.path.dirname(a.__file__), '_native', 'libarcadedb.so')) if os.path.exists(os.path.join(os.path.dirname(a.__file__), '_native', 'libarcadedb.so')) else 'n/a'}")
check("arm.native", a.__backend__ == "native", a.__backend__)
has_text = hasattr(dbmod.NativeDatabase, "_tx_text")
line("PATH", f"tx_text_path={has_text} (True: the build with PR 226's status read, False: main)")

db = a.create_database(path)
for s in ("CREATE DOCUMENT TYPE T", "CREATE PROPERTY T.id INTEGER", "CREATE PROPERTY T.v STRING", "CREATE INDEX ON T (id) UNIQUE_HASH"):
    db.command("sql", s).close()
db.insert_many("T", [{"id": j, "v": "seed"} for j in range(1000)], commit_every=1000)
nxt = [1000]  # next free id (the index is unique: every insert takes a new id)


def ins(i=None):
    k = nxt[0]
    nxt[0] += 1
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


# name, function, repetitions, expected crossings on main (None: not asserted), inserts per call
OPS = [("empty", op_empty, 3000, 3, 0), ("begin_commit", op_begin_commit, 3000, 2, 0), ("insert1", op_insert1, 1500, None, 1), ("insert10", op_insert10, 600, None, 10),
       ("rollback", op_rollback, 3000, 2, 0), ("is_active", op_is_active, 5000, 1, 0), ("ctl_query", op_ctl, 3000, None, 0)]
inserted = 0

# pass 1: wall, unwrapped, each op in its own loop after a warm-up of the same size
wall = {}
for name, fn, reps, _, per in OPS:
    n = max(5, int(reps * SCALE))
    for i in range(n):
        fn(i)
    t = []
    for i in range(n):
        t0 = pc()
        fn(i)
        t.append(pc() - t0)
    inserted += 2 * n * per
    wall[name] = statistics.median(t) / 1000
    line("RESULT", f"{name}_wall_us {wall[name]:.4g} reps {n}")

# pass 2: the split, wrapped
ev = []  # (kind, start, end) of the current op
CROSS = ("call", "call_bin", "cmd", "exec_query")
real = {k: getattr(lib, k) for k in CROSS}


def wrap_cross(k):
    f = real[k]

    def w(*args, **kw):
        s = pc()
        try:
            return f(*args, **kw)
        finally:
            ev.append(("c", s, pc()))
    return w


def wrap_dec(f):
    def w(*args, **kw):
        s = pc()
        try:
            return f(*args, **kw)
        finally:
            ev.append(("d", s, pc()))
    return w


for k in CROSS:
    setattr(lib, k, wrap_cross(k))
real_loads, real_codec_loads, real_dbmod_loads = json.loads, codecmod.loads, dbmod.loads
json.loads = wrap_dec(real_loads)
codecmod.loads = wrap_dec(real_codec_loads)
dbmod.loads = wrap_dec(real_dbmod_loads)
counts = {}
try:
    for name, fn, reps, want_cross, per in OPS:
        n = max(5, int(reps * SCALE) // 2)
        for i in range(n):
            fn(i)
        parts = {k: [] for k in ("before", "crossing", "decode", "between", "after", "total")}
        ncross, ndec = [], []
        for i in range(n):
            ev.clear()
            t0 = pc()
            fn(i)
            t1 = pc()
            cs = [e for e in ev if e[0] == "c"]
            ds = [e for e in ev if e[0] == "d"]
            if not cs:
                continue
            first, last = cs[0][1], cs[-1][2]
            cross = sum(e[2] - e[1] for e in cs)
            # decodes outside every crossing, and not nested in another decode
            outside = [d for d in ds if not any(c[1] <= d[1] and d[2] <= c[2] for c in cs) and not any(o is not d and o[1] <= d[1] and d[2] <= o[2] and (o[1], o[2]) != (d[1], d[2]) for o in ds)]  # codec.loads calls json.loads: count the outer one only
            dec = sum(d[2] - d[1] for d in outside)
            tot = t1 - t0
            parts["before"].append(first - t0 - sum(d[2] - d[1] for d in outside if d[2] <= first))
            parts["after"].append(t1 - last - sum(d[2] - d[1] for d in outside if d[1] >= last))
            parts["crossing"].append(cross)
            parts["decode"].append(dec)
            parts["between"].append(tot - (first - t0) - (t1 - last) - cross - sum(d[2] - d[1] for d in outside if d[1] >= first and d[2] <= last))
            parts["total"].append(tot)
            ncross.append(len(cs))
            ndec.append(len(outside))
        inserted += 2 * n * per
        counts[name] = (min(ncross), max(ncross), min(ndec), max(ndec))
        med = {k: statistics.median(v) / 1000 for k, v in parts.items()}
        py = med["before"] + med["between"] + med["after"] + med["decode"]
        line("SPLIT", f"{name} wall_wrapped_us {med['total']:.4g} before_us {med['before']:.4g} crossing_us {med['crossing']:.4g} decode_us {med['decode']:.4g} between_us {med['between']:.4g} after_us {med['after']:.4g} "
                      f"python_glue_share_pct {100 * py / med['total']:.1f} crossings {counts[name][0]}-{counts[name][1]} decodes {counts[name][2]}-{counts[name][3]} (wrapper cost is inside every figure)")
finally:
    for k in CROSS:
        setattr(lib, k, real[k])
    json.loads, codecmod.loads, dbmod.loads = real_loads, real_codec_loads, real_dbmod_loads

for name, fn, reps, want_cross, per in OPS:
    lo, hi, dlo, dhi = counts[name]
    check(f"crossings.{name}", lo == hi and (want_cross is None or lo == want_cross), f"per op {lo}-{hi}" + (f" want {want_cross}" if want_cross is not None else ""))
    check(f"decodes.{name}", dlo == dhi, f"per op {dlo}-{dhi} (main: begin_commit 2, empty 3, rollback 2, is_active 1; the PR: 0, 1, 0, 0)")
n_rows = db.query("sql", "SELECT count(*) AS c FROM T").first().get("c")
check("rows", n_rows == 1000 + inserted, f"count {n_rows} want {1000 + inserted}")
check("state", db.is_transaction_active() is False, "no transaction open after the last op")
db.close()
shutil.rmtree(path, ignore_errors=True)
line("DONE", f"checks={checks} failed={failed}")
sys.stdout.flush()
os._exit(1 if failed else 0)
