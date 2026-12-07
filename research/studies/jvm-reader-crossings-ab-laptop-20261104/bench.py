#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-reader-crossings-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 233 (issue 227).
bench.py UNIT: ONE fresh process on the JVM wheel (JPype) that times the readers of records, rows and result sets. UNIT is one of
  doc3       1,000 records of a 3-property type (a INTEGER, b STRING, c DOUBLE): Document.to_dict (GATING), Result.to_dict, Document.get_property_names (INFO), to_json_list (CONTROL)
  doc12      1,000 records of a 12-property type (6 integers, 4 strings, a double, a boolean): the same figures
  iter100    100 rows of the 3-property type: `[r.to_dict() for r in rs]` (GATING), `for r in rs: pass` (INFO), to_json_list (CONTROL)
  iter10000  10,000 rows of the 3-property type: the same figures
Figures (us per record or row, lower is better, median over BV_REPS timed passes after one untimed warm-up pass; the order of the figures alternates between passes; wrappers are rebuilt untimed before every pass, so no names cache is warm):
  doc_to_dict_us (doc units)      [d.to_dict() for d in docs], docs = fresh Document wrappers of the 1,000 rows        GATING
  result_to_dict_us (doc units)   [r.to_dict() for r in rows], rows = fresh Result wrappers                            INFO
  names_us (doc units)            [d.get_property_names() for d in docs], fresh wrappers                               INFO
  iter_dict_us (iter units)       [r.to_dict() for r in db.query(SELECT FROM R3)], the query start included              GATING
  iter_only_us (iter units)       for r in db.query(SELECT FROM R3): pass                                                INFO
  json_list_us (every unit)       db.query(SELECT FROM R3).to_json_list() over the same rows (a path the PR does not touch)   CONTROL when BV_CONTROL=json (the default, ab and ab-r2), INFO when BV_CONTROL=conv
  conv_ctl_us (only BV_CONTROL=conv, every unit)  json.dumps(ctl_rows) repeated CTL_K[unit] times, ctl_rows = the unit's rows as plain dicts, fetched ONCE untimed by to_json_list and checked against the generated values; us per serialized row. No query, no cursor, no JPype call, no code of the PR in the timed region: it moves only with arm-wide state (interpreter, JVM threads, machine)   CONTROL (ab-r3)
Every RESULT row ends with cfg=<new|main>, read inside the process: `new` when arcadedb.results has the PR's `_loads_typed_row`, `main` when not. `CHECK ok <unit>` is printed only when (untimed): the package was imported from the arm's tree; every figure's output
equals the values the rows were generated from (keys, key order, Python types and values; to_json_list the same rows by id); and the PATH proof holds (spies on the bridge classes during one untimed pass: on `new` ReaderCalls.rowJson / documentJson / nextOrNull
run once per record, row, and row plus the end; on `main` RowAccess.namesAndValues runs once per row and ReaderCalls is absent).
Env: BV_SCALE (multiplies the row counts; dry runs use 0.1), BV_REPS, BV_CONTROL (json | conv, default json), BENCH_WORK, EXPECT_TREE (set by py.sh)."""
import collections
import gc
import json
import os
import shutil
import statistics
import sys
import tempfile
import time

import arcadedb as a
from arcadedb import results

T = time.perf_counter
SCALE = float(os.environ.get("BV_SCALE", "1"))
REPS = int(os.environ.get("BV_REPS", "7"))
CONTROL = os.environ.get("BV_CONTROL", "json")
if CONTROL not in ("json", "conv"):
    raise SystemExit(f"bench.py: BV_CONTROL {CONTROL!r} is not json or conv")
# repeats of json.dumps(ctl_rows) per timed pass of conv_ctl_us: fixed per unit (never adaptive, so both arms do the same work), sized so that a pass lasts about 0.5 s
# (json.dumps on a laptop core: about 0.27 us per 3-property row, 0.69 us per 12-property row; model, the INFO passes line of round 0 shows the real length)
CTL_K = {"doc3": 2000, "doc12": 750, "iter100": 20_000, "iter10000": 200}
CTL_ROWS = None
UNITS = {
    "doc3": dict(kind="doc", props=3, n=1000),
    "doc12": dict(kind="doc", props=12, n=1000),
    "iter100": dict(kind="iter", props=3, n=100),
    "iter10000": dict(kind="iter", props=3, n=10_000),
}
UNIT = sys.argv[1] if len(sys.argv) > 1 else ""
if UNIT not in UNITS:
    raise SystemExit(f"bench.py: unit {UNIT!r} is not one of {sorted(UNITS)}")
SH = dict(UNITS[UNIT])
SH["n"] = max(10, int(SH["n"] * SCALE))
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/jvm-reader-crossings-ab-laptop-20261104/work/db"))
os.makedirs(WORK, exist_ok=True)
ok = True
CFG = "main"


def check(cond, what):
    global ok
    if not cond:
        ok = False
        print(f"\nCHECK FAIL {what}", flush=True)


def expected(i):
    if SH["props"] == 3:
        return {"a": i, "b": f"s{i}", "c": i * 0.5}
    d = {f"p{k}": i + k for k in range(6)}
    d.update({f"p{k}": f"v{k}-{i}" for k in range(6, 10)})
    d["p10"] = i * 0.25 + 1
    d["p11"] = i % 2 == 0
    return d


def make_db(path):
    db = a.create_database(path)  # starts the JVM on the first call
    db.command("sql", "CREATE DOCUMENT TYPE R")
    if SH["props"] == 3:
        db.command("sql", "CREATE PROPERTY R.a INTEGER")
        db.command("sql", "CREATE PROPERTY R.b STRING")
        db.command("sql", "CREATE PROPERTY R.c DOUBLE")
    else:
        for k in range(6):
            db.command("sql", f"CREATE PROPERTY R.p{k} INTEGER")
        for k in range(6, 10):
            db.command("sql", f"CREATE PROPERTY R.p{k} STRING")
        db.command("sql", "CREATE PROPERTY R.p10 DOUBLE")
        db.command("sql", "CREATE PROPERTY R.p11 BOOLEAN")
    with db.transaction():
        for i in range(SH["n"]):
            doc = db.new_document("R")
            for k, v in expected(i).items():
                doc.set(k, v)
            doc.save()
    return db


def key_of(row):
    return row["a"] if SH["props"] == 3 else row["p0"]


def rows_ok(rows, what):
    """Every row equals the one it was generated from (keys in order, types, values), each id once."""
    n = SH["n"]
    good = len(rows) == n
    seen = set()
    for r in rows:
        i = key_of(r) if r else -1
        if i < 0 or i >= n or i in seen:
            good = False
            break
        seen.add(i)
        if r != expected(i) or list(r) != list(expected(i)) or any(type(r[k]) is not type(v) for k, v in expected(i).items()):
            good = False
            break
    check(good, f"{what}: rows differ from the generated values (n={len(rows)}/{n})")


def fresh_results(db):
    return list(db.query("sql", "SELECT FROM R"))


def figure_doc_to_dict(db, n):
    docs = [r.get_element() for r in fresh_results(db)]
    t = T(); out = [d.to_dict() for d in docs]; dt = T() - t
    return dt / n * 1e6, out


def figure_result_to_dict(db, n):
    rows = fresh_results(db)
    t = T(); out = [r.to_dict() for r in rows]; dt = T() - t
    return dt / n * 1e6, out


def figure_names(db, n):
    docs = [r.get_element() for r in fresh_results(db)]
    t = T(); out = [d.get_property_names() for d in docs]; dt = T() - t
    return dt / n * 1e6, out


def figure_iter_dict(db, n):
    t = T(); out = [r.to_dict() for r in db.query("sql", "SELECT FROM R")]; dt = T() - t
    return dt / n * 1e6, out


def figure_iter_only(db, n):
    t = T(); c = 0
    for _ in db.query("sql", "SELECT FROM R"):
        c += 1
    dt = T() - t
    return dt / n * 1e6, c


def figure_json_list(db, n):
    t = T(); out = db.query("sql", "SELECT FROM R").to_json_list(); dt = T() - t
    return dt / n * 1e6, out


def json_rows_ok(out):
    """to_json_list output = the generated rows, matched by id."""
    n = SH["n"]
    ids = {key_of(r): r for r in out}
    return len(out) == n and all(ids.get(i) is not None and ids[i] == expected(i) for i in range(n))


def figure_conv_ctl(db, n):
    """CONTROL of ab-r3: pure-Python JSON serialization of rows already fetched (CTL_ROWS, plain dicts). No query, no cursor, no JPype call in the timed region."""
    rows, k, dumps = CTL_ROWS, CTL_K[UNIT], json.dumps
    t = T()
    for _ in range(k):
        s = dumps(rows)
    dt = T() - t
    return dt / (k * len(rows)) * 1e6, s


FIGS = {
    "doc": [("doc_to_dict_us", figure_doc_to_dict), ("result_to_dict_us", figure_result_to_dict), ("names_us", figure_names), ("json_list_us", figure_json_list)],
    "iter": [("iter_dict_us", figure_iter_dict), ("iter_only_us", figure_iter_only), ("json_list_us", figure_json_list)],
}[SH["kind"]]
TIMED = FIGS + [("conv_ctl_us", figure_conv_ctl)] if CONTROL == "conv" else FIGS   # FIGS alone = the figures of the PATH proof


class Spy:
    """Counts the calls made on a bridge class (PATH proof, untimed pass only)."""

    def __init__(self, real):
        self._real = real
        self.n = collections.Counter()

    def __getattr__(self, name):
        fn = getattr(self._real, name)

        def call(*args):
            self.n[name] += 1
            return fn(*args)

        return call


def path_proof(db):
    """One untimed pass of every reader under spies: the PR's reader class on `new`, RowAccess on `main`."""
    n = SH["n"]
    spies = {}
    for name in ("ReaderCalls", "RowAccess"):
        real = results._BRIDGE_CLASSES.get(name) or (results._bridge_class(name) if (name == "RowAccess" or CFG == "new") else None)
        if real is not None:
            spies[name] = Spy(real)
    saved = dict(results._BRIDGE_CLASSES)
    try:
        for name, sp in spies.items():
            results._BRIDGE_CLASSES[name] = sp
        proof = {}
        for fname, fn in FIGS:
            for sp in spies.values():
                sp.n.clear()
            fn(db, n)
            proof[fname] = {k: dict(v.n) for k, v in spies.items()}
    finally:
        results._BRIDGE_CLASSES.clear()
        results._BRIDGE_CLASSES.update(saved)
    return proof


def expect_path(proof):
    n = SH["n"]
    reader = lambda f, m: proof[f].get("ReaderCalls", {}).get(m, 0)  # noqa: E731
    rowacc = lambda f: proof[f].get("RowAccess", {}).get("namesAndValues", 0)  # noqa: E731
    if CFG == "new":
        if SH["kind"] == "doc":
            check(reader("doc_to_dict_us", "documentJson") == n, f"PATH doc_to_dict: documentJson {reader('doc_to_dict_us', 'documentJson')} != {n}")
            check(reader("result_to_dict_us", "rowJson") == n, f"PATH result_to_dict: rowJson {reader('result_to_dict_us', 'rowJson')} != {n}")
            check(reader("names_us", "documentNames") == n, f"PATH names: documentNames {reader('names_us', 'documentNames')} != {n}")
        else:
            check(reader("iter_dict_us", "nextOrNull") == n + 1 and reader("iter_dict_us", "rowJson") == n, f"PATH iter_dict: nextOrNull {reader('iter_dict_us', 'nextOrNull')} rowJson {reader('iter_dict_us', 'rowJson')} for n={n}")
            check(reader("iter_only_us", "nextOrNull") == n + 1, f"PATH iter_only: nextOrNull {reader('iter_only_us', 'nextOrNull')} != {n + 1}")
        check(all(rowacc(f) == 0 for f, _ in FIGS), "PATH new: RowAccess.namesAndValues ran")
    else:
        if SH["kind"] == "doc":
            check(rowacc("result_to_dict_us") == n, f"PATH result_to_dict on main: namesAndValues {rowacc('result_to_dict_us')} != {n}")
        else:
            check(rowacc("iter_dict_us") == n, f"PATH iter_dict on main: namesAndValues {rowacc('iter_dict_us')} != {n}")
        check(not any("ReaderCalls" in proof[f] for f, _ in FIGS), "PATH main: ReaderCalls was used")


def main():
    global CFG, CTL_ROWS
    tree = os.path.dirname(a.__file__)
    want = os.environ.get("EXPECT_TREE", "")
    CFG = "new" if hasattr(results, "_loads_typed_row") else "main"
    d = tempfile.mkdtemp(prefix=f"bv-{UNIT}-", dir=WORK)
    db = None
    try:
        db = make_db(os.path.join(d, "db"))
        print(f"\nINFO arm tree={tree} backend={getattr(a, '__backend__', '?')} cfg={CFG} unit={UNIT} n={SH['n']} props={SH['props']} reps={REPS} control={CONTROL} file={a.__file__}", flush=True)
        check(bool(want) and os.path.realpath(tree) == os.path.realpath(want + "/arcadedb"), f"package imported from {tree}, not from the arm's tree {want}")
        check(getattr(a, "__backend__", "jvm") == "jvm", "not the JVM backend")
        n = SH["n"]
        if CONTROL == "conv":  # untimed, once: the rows of the conv_ctl_us control as plain dicts (a path the PR does not touch)
            CTL_ROWS = db.query("sql", "SELECT FROM R").to_json_list()
            check(json_rows_ok(CTL_ROWS), "control rows (to_json_list) differ from the generated values")
        vals = {f: [] for f, _ in TIMED}
        for p in range(REPS + 1):
            order = TIMED[p % len(TIMED):] + TIMED[: p % len(TIMED)]
            for fname, fn in order:
                gc.collect()
                us, out = fn(db, n)
                if fname == "json_list_us":
                    check(json_rows_ok(out), f"pass {p} {fname}: the JSON rows differ from the generated values")
                elif fname == "conv_ctl_us":
                    check(json.loads(out) == CTL_ROWS, f"pass {p} {fname}: the serialized rows differ from the control rows")
                elif fname == "iter_only_us":
                    check(out == n, f"pass {p} {fname}: {out} rows != {n}")
                elif fname == "names_us":
                    check(len(out) == n and all(sorted(x) == sorted(expected(0)) for x in out), f"pass {p} {fname}: property names differ")
                else:
                    rows_ok(out, f"pass {p} {fname}")
                if p > 0:  # pass 0 is the warm-up
                    vals[fname].append(us)
        proof = path_proof(db)
        expect_path(proof)
        print(f"\nPATH {UNIT} cfg={CFG} " + " ".join(f"{f}:{sorted((k, sorted(v.items())) for k, v in proof[f].items())}" for f, _ in FIGS), flush=True)
        for fname, _ in TIMED:
            print(f"\nRESULT {fname} {statistics.median(vals[fname]):.9g} us cfg={CFG}", flush=True)
        for fname, _ in TIMED:
            print(f"\nINFO {fname} passes: " + " ".join(f"{v:.2f}" for v in vals[fname]), flush=True)
        if ok:
            print(f"\nCHECK ok {UNIT}", flush=True)
    finally:
        if db is not None:
            try:
                db.close()
            except Exception as e:  # noqa: BLE001
                print(f"\nINFO close failed: {type(e).__name__}: {e}", flush=True)
        shutil.rmtree(d, ignore_errors=True)


try:
    main()
except BaseException as e:  # noqa: BLE001
    import traceback

    traceback.print_exc()
    print(f"\nCHECK FAIL exception {type(e).__name__}: {e}", flush=True)
    sys.exit(1)
