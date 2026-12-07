#!/usr/bin/env python3
"""REMOVE WHEN: ArcadeData/arcadedb-python issue 238 / PR 241 is closed and the numbers are folded into BACKLOG TA-4 / DECISIONS. Step 0 (U) probe of BACKLOG TA-4 (J-16): does the JVM async executor build one JPype proxy class per callback?
probe.py (no arguments; run through run.sh: ONE fresh process on a JVM wheel tree, cores 8-15; env EXPECT_TREE = the arm's tree, PROBE_N, PROBE_REPS, PROBE_SCALE):
  A  registration only (no database traffic): the executor's own `_create_new_record_callback` (the create_record proxy) is called 1 + 999 times, each result dropped at once, then all eight proxy kinds 1,000 times each.
     Counted around each block after gc.collect(): Python type objects (gc.get_objects, isinstance type), class definitions (a spy on jpype.JImplements), RSS (/proc/self/statm), JVM loaded classes (ClassLoadingMXBean, `n/a` when the jlinked JRE lacks java.management),
     microseconds per registration. The hypothesis of TA-4 holds when the 999 later registrations add about 999 type objects and 999 class definitions (here: >= 500 of each); the PR must show about 0.
  B  completions per second with and without callbacks, ONE writer (parallel level 1, commit every 1000), a fresh database per pass, one untimed warm-up pass, PROBE_REPS (5) timed passes, median:
     create_record (n 20,000 documents built before the timer; callback = list.append) and command (n 10,000 `INSERT INTO Item SET n = ?, s = ?`; callback = list.append), each as `cb` and `nocb` (the no-callback async path, the control).
CHECK lines: `CHECK ok <name>` per untimed check (package from the arm's tree, JVM backend, the spy saw the definitions the arm's code must make, every pass stored n rows, every cb pass fired n callbacks in submission order); a failure prints `CHECK FAIL ...`.
Last line SUMMARY (key=value). Every figure here is a hypothesis input (laptop, one process, no ab.py): the timed A/B study jvm-async-proxy-ab-laptop-20261104 decides, this probe only decides whether that study is worth its hours (STEP0: hypothesis holds or not)."""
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
N_REG = int(os.environ.get("PROBE_N", "1000"))
REPS = int(os.environ.get("PROBE_REPS", "5"))
SCALE = float(os.environ.get("PROBE_SCALE", "1"))
N_CR = max(200, int(20_000 * SCALE))
N_CMD = max(200, int(10_000 * SCALE))
WORK = os.environ.get("PROBE_WORK", tempfile.gettempdir())
ok = True
DEFS = {"n": 0}
OUT = {}


def check(cond, name, why=""):
    global ok
    if cond:
        print(f"CHECK ok {name}", flush=True)
    else:
        ok = False
        print(f"CHECK FAIL {name} {why}", flush=True)


def spy():
    real = jpype.JImplements

    def counting(*args, **kwargs):
        DEFS["n"] += 1
        return real(*args, **kwargs)

    jpype.JImplements = counting


def n_types():
    gc.collect()
    return sum(1 for o in gc.get_objects() if isinstance(o, type))


def rss_kb():
    with open("/proc/self/statm") as f:
        return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") // 1024


def java_classes():
    try:
        mx = jpype.JClass("java.lang.management.ManagementFactory").getClassLoadingMXBean()
        return int(mx.getLoadedClassCount())
    except Exception:  # noqa: BLE001
        return -1


def snap():
    return dict(types=n_types(), defs=DEFS["n"], rss=rss_kb(), jclasses=java_classes())


def show(label, s0, s1, n, wall):
    d = {k: s1[k] - s0[k] for k in s0}
    jc = "n/a" if s0["jclasses"] < 0 else d["jclasses"]
    d["us"] = wall / n * 1e6
    print(f"PROBE {label} registrations={n} type_objects_added={d['types']} class_definitions={d['defs']} rss_kb_added={d['rss']} jvm_classes_added={jc} us_per_registration={wall / n * 1e6:.2f}", flush=True)
    return d


def registration_blocks(ex):
    noop = lambda *_a: None  # noqa: E731
    one = lambda: ex._create_new_record_callback(noop)  # noqa: E731
    s0 = snap(); one(); s1 = snap()
    first = show("first_registration", s0, s1, 1, 1e-9)
    t0 = T()
    for _ in range(N_REG - 1):
        one()
    wall = T() - t0
    s2 = snap()
    later = show("create_record_proxy_later", s1, s2, N_REG - 1, wall)
    makers = [lambda: ex._create_new_record_callback(noop), lambda: ex._create_ok_callback(noop), lambda: ex._create_new_edge_callback(noop), lambda: ex._create_error_callback(noop),
              lambda: ex._create_result_callback(noop, noop), lambda: ex._create_document_callback(noop), lambda: ex._create_error_record_callback(noop), lambda: ex._create_transaction_scope(noop)]
    s3 = snap(); t0 = T()
    for mk in makers:
        for _ in range(N_REG):
            mk()
    wall = T() - t0
    s4 = snap()
    allk = show("all_eight_kinds", s3, s4, N_REG * len(makers), wall)
    return first, later, allk


def make_db(path):
    db = a.create_database(path)
    db.command("sql", "CREATE DOCUMENT TYPE Item")
    db.command("sql", "CREATE PROPERTY Item.n INTEGER")
    db.command("sql", "CREATE PROPERTY Item.s STRING")
    return db


def one_pass(unit, variant, n):
    pd = tempfile.mkdtemp(prefix="probe-", dir=WORK)
    db = make_db(os.path.join(pd, "db"))
    seen = []
    cb = seen.append if variant == "cb" else None
    try:
        ex = db.async_executor().set_parallel_level(1).set_commit_every(1000)
        docs = []
        if unit == "create_record":
            for i in range(n):
                d = db.new_document("Item"); d.set("n", i); d.set("s", "row-%d" % i); docs.append(d)
        gc.collect()
        t0 = T()
        if unit == "create_record":
            for d in docs:
                ex.create_record(d, callback=cb)
        else:
            for i in range(n):
                ex.command("sql", "INSERT INTO Item SET n = ?, s = ?", callback=cb, args=(i, "row-%d" % i))
        ex.wait_completion()
        dt = T() - t0
        ex.close()
        stored = int(db.count_type("Item"))
        in_order = variant != "cb" or (len(seen) == n and [x.get("n") for x in seen[::97]] == list(range(0, n, 97)))
        return dt, len(seen), in_order, stored
    finally:
        try:
            db.close()
        except Exception as e:  # noqa: BLE001
            print(f"INFO close failed: {type(e).__name__}: {e}", flush=True)
        shutil.rmtree(pd, ignore_errors=True)


def completions(unit, n):
    for variant in ("cb", "nocb"):
        one_pass(unit, variant, max(100, n // 10))
    res = {"cb": [], "nocb": []}
    bad = []
    for r in range(REPS):
        for variant in ("cb", "nocb") if r % 2 == 0 else ("nocb", "cb"):
            dt, fired, in_order, stored = one_pass(unit, variant, n)
            res[variant].append(n / dt)
            if stored != n or (variant == "cb" and (fired != n or not in_order)) or (variant == "nocb" and fired):
                bad.append(f"{variant} pass {r}: stored {stored}/{n} fired {fired} in_order {in_order}")
    check(not bad, f"{unit} stored n rows, cb fired n callbacks in order", "; ".join(bad[:2]))
    cb, nocb = statistics.median(res["cb"]), statistics.median(res["nocb"])
    print(f"PROBE {unit} n={n} cb_completions_per_s={cb:.0f} nocb_completions_per_s={nocb:.0f} cb_us={1e6 / cb:.2f} nocb_us={1e6 / nocb:.2f} cb_over_nocb_us={nocb / cb:.2f} passes_cb=" + ",".join(f"{v:.0f}" for v in res["cb"]), flush=True)
    return cb, nocb


def main():
    tree = os.path.dirname(a.__file__)
    want = os.environ.get("EXPECT_TREE", "")
    cfg = "new" if hasattr(ae, "_proxy_class") else "main"
    spy()
    check(bool(want) and os.path.realpath(tree) == os.path.realpath(want + "/arcadedb"), "package from the arm's tree", f"{tree} vs {want}")
    pd = tempfile.mkdtemp(prefix="probe-reg-", dir=WORK)
    db = make_db(os.path.join(pd, "db"))  # starts the JVM
    check(getattr(a, "__backend__", "") == "jvm", "JVM backend")
    print(f"INFO arm cfg={cfg} tree={tree} file={a.__file__} jpype={jpype.__version__} reps={REPS} n_reg={N_REG} n_create_record={N_CR} n_command={N_CMD}", flush=True)
    ex = db.async_executor()
    first, later, allk = registration_blocks(ex)
    ex.close(); db.close(); shutil.rmtree(pd, ignore_errors=True)
    # the spy must have seen what the arm's code does: a class per registration on main, at most eight classes on the PR
    if cfg == "main":
        check(first["defs"] == 1 and later["defs"] >= N_REG - 1 and allk["defs"] >= N_REG * 8, "spy: main defines a class per registration", f"{first['defs']}/{later['defs']}/{allk['defs']}")
    else:
        check(first["defs"] <= 1 and later["defs"] == 0 and allk["defs"] <= 8, "spy: the PR defines at most one class per kind", f"{first['defs']}/{later['defs']}/{allk['defs']}")
    holds = later["types"] >= (N_REG - 1) // 2 and later["defs"] >= (N_REG - 1) // 2
    print(f"STEP0 hypothesis {'holds' if holds else 'does not hold'} on cfg={cfg}: 999 later registrations added {later['types']} type objects and {later['defs']} class definitions (rule: both >= {(N_REG - 1) // 2})", flush=True)
    cr = completions("create_record", N_CR)
    cm = completions("command", N_CMD)
    print(f"SUMMARY cfg={cfg} types_per_1000={later['types'] * 1000 / (N_REG - 1):.0f} defs_per_1000={later['defs'] * 1000 / (N_REG - 1):.0f} rss_kb_per_1000={later['rss'] * 1000 / (N_REG - 1):.0f} reg_us={later['us']:.1f}"
          f" create_record_cb_per_s={cr[0]:.0f} create_record_nocb_per_s={cr[1]:.0f} command_cb_per_s={cm[0]:.0f} command_nocb_per_s={cm[1]:.0f}", flush=True)
    check(ok, "probe complete")


try:
    main()
except BaseException as e:  # noqa: BLE001
    import traceback

    traceback.print_exc()
    print(f"CHECK FAIL exception {type(e).__name__}: {e}", flush=True)
    sys.exit(1)
