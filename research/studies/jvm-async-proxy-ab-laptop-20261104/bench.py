#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-async-proxy-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 241 (issue 238).
bench.py UNIT: ONE fresh process on the JVM wheel (JPype). UNIT is one of two async insert shapes, both with ONE writer (parallel level 1, commit every 1000) so every row lands exactly and the callback order is the submission order:
  create_record  n 20,000 documents (Item: n INTEGER, s STRING) built before the timer, then `create_record(doc, callback=...)` per document   (proxy kind: new record)
  command        n 10,000 `INSERT INTO Item SET n = ?, s = ?` through `command("sql", ..., callback=..., args=...)` per row                         (proxy kind: result set)
Two variants per unit, each into a FRESH database: `cb` (every submission carries a Python callback that appends its argument to a list: the GATING path, one proxy per completion) and `nocb` (no callback: the CONTROL, the path the change must not move).
One untimed warm-up pass (both variants, n/10), then AP_REPS (5) timed passes; the variant order alternates between passes; gc.collect() before every timed pass. Figures (us per record, lower is better, median over the timed passes):
  cb_us      first submission to the return of wait_completion(), with callbacks (GATING)
  nocb_us    the same without callbacks (CONTROL)
INFO lines (never decide): the passes, completions per second, and `defs` = the number of jpype.JImplements class definitions during the timed cb passes (spy), which is about n per pass on main and 0 on the PR.
Every RESULT row ends with cfg=<new|main>, read inside the process: `new` when arcadedb.async_executor has the per-process proxy cache (`_proxy_class`, the PR), `main` when not. `CHECK ok <unit>` is printed only when (untimed): the package was imported from the arm's tree; every pass stored n rows; every cb pass fired its callback n times
and a sample (every 97th, in submission order) holds the expected values; and the DEFS proof holds: on `main` every cb submission defined a class (defs >= n x timed cb passes), on `new` none did (defs == 0 after the warm-up pass).
ab-r4 (2026-11-05): AP_CONTROL=sync_proc takes the control out of the callback units: `bench.py sync` is a third unit, one fresh process that runs ONLY the synchronous loop below (figure `sync_us`, n = AP_SYNC_N x AP_SCALE, no AsyncExecutor, no callback, no JImplements spy), and `create_record` and `command` run ONLY their `cb` variant (no sync loop in their process, no nocb). Reason: in ab-r3 the in-process sync_us moved with the PR (main's per-callback proxy classes pile up and slow even the synchronous loop), so it cannot control for the PR.
ab-r3 (2026-11-05): AP_CONTROL=sync replaces the `nocb` variant by `sync`: a SYNCHRONOUS insert loop that never touches async_executor.py (one `db.transaction()` per 1000 rows, `db.command("sql", "INSERT INTO Item SET n = ?, s = ?", i, "row-%d" % i)`), the same rows and schema, AP_SYNC_N (40,000 x AP_SCALE) records per pass, fresh database per pass; figure `sync_us` (CONTROL). In that mode `nocb` is not timed at all. AP_CONTROL unset = nocb = the behaviour of the runs ab and ab-r2.
Env: AP_SCALE (multiplies n; dry runs use 0.05), AP_REPS, AP_CONTROL (nocb|sync|sync_proc), AP_SYNC_N, AP_NOCB_SCALE, BENCH_WORK, EXPECT_TREE (set by py.sh)."""
import gc
import os
import shutil
import statistics
import sys
import tempfile
import time

import jpype

import arcadedb as a
from arcadedb import async_executor as ae

T = time.perf_counter
SCALE = float(os.environ.get("AP_SCALE", "1"))
REPS = int(os.environ.get("AP_REPS", "5"))
SHAPES = {"create_record": dict(n=20_000), "command": dict(n=10_000)}
UNIT = sys.argv[1] if len(sys.argv) > 1 else ""
if UNIT not in SHAPES and UNIT != "sync":
    raise SystemExit(f"bench.py: unit {UNIT!r} is not one of {sorted(SHAPES) + ['sync']}")
NOCB_SCALE = float(os.environ.get("AP_NOCB_SCALE", "1"))  # ab-r2 (2026-11-04): a longer timed region for the no-callback control only
CTRL = os.environ.get("AP_CONTROL", "nocb")  # the CONTROL: `nocb` (ab, ab-r2), `sync` (ab-r3: a synchronous insert loop outside async_executor.py, in each callback unit's process) or `sync_proc` (ab-r4: the same loop in its own process, unit `sync`)
if CTRL not in ("nocb", "sync", "sync_proc"):
    raise SystemExit(f"bench.py: AP_CONTROL {CTRL!r} is not nocb, sync or sync_proc")
if UNIT == "sync" and CTRL != "sync_proc":
    raise SystemExit("bench.py: unit sync needs AP_CONTROL=sync_proc")
N_SYNC = max(200, int(int(os.environ.get("AP_SYNC_N", "40000")) * SCALE))
N = N_SYNC if UNIT == "sync" else max(200, int(SHAPES[UNIT]["n"] * SCALE))
N_NOCB = max(200, int(N * NOCB_SCALE))
N_CTRL = N_SYNC if CTRL in ("sync", "sync_proc") else N_NOCB
# the variants this process runs, in the order of an even pass: ab, ab-r2, ab-r3 keep ("cb", CTRL); ab-r4 runs one variant per process
VARIANTS = ("sync",) if UNIT == "sync" else (("cb",) if CTRL == "sync_proc" else ("cb", CTRL))
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/jvm-async-proxy-ab-laptop-20261104/work/db"))
os.makedirs(WORK, exist_ok=True)
ok = True
CFG = "unset"
DEFS = {"n": 0}


def check(cond, what):
    global ok
    if not cond:
        ok = False
        print(f"\nCHECK FAIL {what}", flush=True)


def install_spy():
    real = jpype.JImplements

    def counting(*args, **kwargs):
        DEFS["n"] += 1
        return real(*args, **kwargs)

    jpype.JImplements = counting


def make_db(path):
    db = a.create_database(path)
    db.command("sql", "CREATE DOCUMENT TYPE Item")
    db.command("sql", "CREATE PROPERTY Item.n INTEGER")
    db.command("sql", "CREATE PROPERTY Item.s STRING")
    return db


def one_pass(variant, n):
    """One timed pass into a fresh database; returns (us per record, callbacks seen, sample ok, rows stored, definitions)."""
    pd = tempfile.mkdtemp(prefix="ap-", dir=WORK)
    db = make_db(os.path.join(pd, "db"))
    seen = []
    cb = seen.append if variant == "cb" else None
    try:
        if variant == "sync":  # ab-r3 control: no AsyncExecutor, one transaction per 1000 rows, the same SQL and rows as the command unit
            gc.collect()
            t0 = T()
            for s in range(0, n, 1000):
                with db.transaction():
                    for i in range(s, min(s + 1000, n)):
                        db.command("sql", "INSERT INTO Item SET n = ?, s = ?", i, "row-%d" % i)
            dt = T() - t0
            return dt / n * 1e6, 0, True, int(db.count_type("Item")), 0
        ex = db.async_executor().set_parallel_level(1).set_commit_every(1000)
        docs = []
        if UNIT == "create_record":
            for i in range(n):
                d = db.new_document("Item")
                d.set("n", i)
                d.set("s", "row-%d" % i)
                docs.append(d)
        gc.collect()
        d0 = DEFS["n"]
        t0 = T()
        if UNIT == "create_record":
            for d in docs:
                ex.create_record(d, callback=cb)
        else:
            for i in range(n):
                ex.command("sql", "INSERT INTO Item SET n = ?, s = ?", callback=cb, args=(i, "row-%d" % i))
        ex.wait_completion()
        dt = T() - t0
        defs = DEFS["n"] - d0
        ex.close()
        stored = int(db.count_type("Item"))
        sample_ok = True
        if variant == "cb":
            sample_ok = len(seen) == n and [x.get("n") for x in seen[::97]] == list(range(0, n, 97))
        return dt / n * 1e6, len(seen), sample_ok, stored, defs
    finally:
        try:
            db.close()
        except Exception as e:  # noqa: BLE001
            print(f"\nINFO close failed: {type(e).__name__}: {e}", flush=True)
        shutil.rmtree(pd, ignore_errors=True)


def main():
    global CFG
    if UNIT != "sync":  # the sync process defines nothing and counts nothing: no spy there
        install_spy()
    tree = os.path.dirname(a.__file__)
    want = os.environ.get("EXPECT_TREE", "")
    CFG = "new" if hasattr(ae, "_proxy_class") else "main"
    print(f"\nINFO arm tree={tree} backend={getattr(a, '__backend__', '?')} cfg={CFG} unit={UNIT} n={N} control={CTRL} n_ctrl={N_CTRL} reps={REPS} file={a.__file__}", flush=True)
    check(bool(want) and os.path.realpath(tree) == os.path.realpath(want + "/arcadedb"), f"package imported from {tree}, not from the arm's tree {want}")
    check(getattr(a, "__backend__", "jvm") == "jvm", "not the JVM backend")
    for variant in VARIANTS:  # warm-up: JIT, class loading, the proxy classes of the PR
        one_pass(variant, max(100, (N if variant == "cb" or CTRL == "nocb" else N_SYNC) // 10))
    figs = {v: [] for v in VARIANTS}
    defs_cb = 0
    for r in range(REPS):
        for variant in VARIANTS if r % 2 == 0 else VARIANTS[::-1]:
            n_v = N if variant == "cb" else N_CTRL
            us, fired, sample_ok, stored, defs = one_pass(variant, n_v)
            figs[variant].append(us)
            check(stored == n_v, f"{variant} pass {r}: stored {stored} of {n_v} rows")
            if variant == "cb":
                defs_cb += defs
                check(fired == N and sample_ok, f"cb pass {r}: callbacks fired {fired} of {N}, sample ok {sample_ok}")
            else:
                check(fired == 0, f"{variant} pass {r}: {fired} callbacks fired")
    if "cb" not in VARIANTS:
        pass  # sync unit: no callbacks, nothing to prove about definitions
    elif CFG == "main":
        check(defs_cb >= N * REPS, f"DEFS proof: main defined {defs_cb} classes in {REPS} cb passes of {N} callbacks")
    else:
        check(defs_cb == 0, f"DEFS proof: the PR defined {defs_cb} classes in the timed cb passes")
    for variant in VARIANTS:
        print(f"\nRESULT {variant}_us {statistics.median(figs[variant]):.9g} us cfg={CFG}", flush=True)
        print(f"\nINFO {variant} us passes: " + " ".join(f"{v:.2f}" for v in figs[variant]) + f"; completions/s median {1e6 / statistics.median(figs[variant]):.0f}", flush=True)
    if "cb" in VARIANTS:
        print(f"\nINFO defs timed cb passes={defs_cb} (spy on jpype.JImplements)", flush=True)
    if ok:
        print(f"\nCHECK ok {UNIT}", flush=True)


try:
    main()
except BaseException as e:  # noqa: BLE001
    import traceback

    traceback.print_exc()
    print(f"\nCHECK FAIL exception {type(e).__name__}: {e}", flush=True)
    sys.exit(1)
