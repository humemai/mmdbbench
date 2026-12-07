#!/usr/bin/env python3
"""cell.py WIDTH ARM: ONE fresh process of one arm of one width (study.py starts it, never by hand on a lane): every read path of the
study at every row count the grid allows, on a fresh copy (CELL_DB) of the width's template, with the wheel unzipped in CELL_TREE.

For each (path, count) the timed work is db.query("sql", "SELECT <all columns> FROM D LIMIT n") plus the read path until the caller HAS
the result (the object is freed after the clock stops; the *_rec paths use "SELECT FROM D LIMIT n", record rows). A figure is the median
of the calls after the first (12 calls if the first took under 0.02 s, 6 under 0.2 s, 3 under 2 s, else that one call). The paths are the
public result API: iter_get (for r in rs: r.get("id")), iter_dict (r.to_dict()), iter_dicts, list_rs (list(rs)), to_list, first, count,
to_json_list, iter_json_batches, to_columns, to_arrow, to_dataframe, to_polars, and to_list_rec / iter_get_rec on record rows.
Prints "RESULT name value unit", "INFO identity {...}", "INFO digest path hash" (the decoded first 20 rows) and "CHECK ok WIDTH" only
when the backend is the arm's, the table has RT_ROWS rows, a stored row equals the generator and every call returned the right row count.
A path that raises is "INFO error name Type" and its figure is missing for that wheel.
"""
import gc
import hashlib
import json
import os
import re
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.abspath(os.environ["CELL_TREE"])
sys.path.insert(0, HERE)
sys.path.insert(0, TREE)
import numpy as np  # noqa: E402
import pandas  # noqa: E402
import polars  # noqa: E402
import pyarrow  # noqa: E402

import arcadedb as a  # noqa: E402
import plan  # noqa: E402
import gen as g  # noqa: E402

WIDTH, ARM = sys.argv[1], sys.argv[2]
IMPORTED_BEFORE_THE_CLOCK = (pandas, polars, pyarrow)
PC = time.perf_counter
ROWS = int(os.environ["RT_ROWS"])
ACTUAL = [int(x) for x in os.environ["RT_COUNTS"].split(",")]
WANT = [p for p in plan.ALL_PATHS if p in os.environ["RT_PATHS"].split(",")]
COLS = ", ".join(c for c, _ in g.columns(WIDTH))
PQ, RQ = f"SELECT {COLS} FROM D", "SELECT FROM D"


def res(name, value, unit):
    print(f"\nRESULT {name} {value:.9g} {unit}", flush=True)


def vm(key):
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith(key + ":"):
                return int(line.split()[1]) / 1024.0
    return 0.0


def reset_hwm():
    try:
        with open("/proc/self/clear_refs", "w") as f:
            f.write("5")
        return True
    except OSError:
        return False


def fn_iter_get(rs):
    n = 0
    for r in rs:
        r.get("id")
        n += 1
    return n, None


def fn_iter_dict(rs):
    n = 0
    for r in rs:
        r.to_dict()
        n += 1
    return n, None


def fn_iter_dicts(rs):
    n = 0
    for _ in rs.iter_dicts():
        n += 1
    return n, None


def fn_list_rs(rs):
    x = list(rs)
    x[-1].get("id")
    return len(x), x


def fn_to_list(rs):
    x = rs.to_list()
    return len(x), x


def fn_first(rs):
    r = rs.first()
    return (1 if r is not None and r.get("id") is not None else 0), r


def fn_count(rs):
    return rs.count(), None


def fn_to_json_list(rs):
    x = rs.to_json_list()
    return len(x), x


def fn_iter_json_batches(rs):
    n = 0
    for batch in rs.iter_json_batches():
        n += len(batch)
    return n, None


def fn_to_columns(rs):
    x = rs.to_columns()
    return len(next(iter(x.values()))), x


def fn_to_arrow(rs):
    x = rs.to_arrow()
    return x.num_rows, x


def fn_to_dataframe(rs):
    x = rs.to_dataframe()
    return len(x), x


def fn_to_polars(rs):
    x = rs.to_polars()
    return x.height, x


PATHS = {p: globals()["fn_" + (p[:-4] if p.endswith("_rec") and p != "list_rs" else p)] for p in plan.ALL_PATHS}


def heap_mib():
    if a.__backend__ == "jvm":
        import jpype
        return int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
    m = re.search(r"-Xmx(\d+)([mMgG])", os.environ.get("ARCADEDB_NATIVE_ISOLATE_ARGS", ""))
    return float(m.group(1)) * (1024 if m.group(2) in "gG" else 1) if m else 0.0


db = a.open_database(os.environ["CELL_DB"])
try:
    from arcadedb._build_info import SOURCE_COMMIT
except ImportError:
    SOURCE_COMMIT = ""
identity = {"backend": a.__backend__, "version": a.__version__, "engine": str(db.query("sql", "SELECT version() AS v").to_list()[0]["v"]),
            "source_commit": SOURCE_COMMIT, "from_tree": os.path.abspath(a.__file__).startswith(TREE + os.sep)}
print("INFO identity " + json.dumps(identity, sort_keys=True), flush=True)
bad, errors = [], []
cnt = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]
r7 = db.query("sql", f"SELECT {COLS} FROM D WHERE id = 7").to_list()[0]
e7 = g.expected_row(WIDTH, 7, ROWS)
ok_row = all((np.array_equal(np.asarray(r7[k], dtype=np.float32), v) if k == "vec" else r7[k] == v) for k, v in e7.items())


def canon(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()[:16]


def cols_to_rows(c):
    names = list(c)
    lists = [c[k].tolist() if hasattr(c[k], "tolist") else list(c[k]) for k in names]
    return [dict(zip(names, r)) for r in zip(*lists)]


DQ = f"SELECT {COLS} FROM D WHERE id < 20 ORDER BY id"
for path, convert in (("to_list", lambda rs: rs.to_list()), ("to_json_list", lambda rs: rs.to_json_list()), ("iter_dicts", lambda rs: list(rs.iter_dicts())),
                      ("to_columns", lambda rs: cols_to_rows(rs.to_columns())), ("to_arrow", lambda rs: rs.to_arrow().to_pylist())):
    try:
        print(f"INFO digest {path} {canon(convert(db.query('sql', DQ)))}", flush=True)
    except Exception as e:
        errors.append(f"digest {path}: {type(e).__name__}: {e}")
gc.collect()
ok_hwm = reset_hwm()
rss_pre = vm("VmRSS")
T0 = PC()
for label, nominal, n in zip(plan.LABELS, plan.NOMINAL, ACTUAL):
    for path in WANT:
        if not plan.allowed(WIDTH, path, nominal):
            continue
        query = f"{RQ if path.endswith('_rec') else PQ} LIMIT {n}"
        fn, want = PATHS[path], 1 if path == "first" else n
        calls, reps = [], 1
        reset_hwm()
        rs = keep = None
        try:
            while True:
                gc.collect()
                t = PC()
                rs = db.query("sql", query)
                got, keep = fn(rs)
                dt = PC() - t
                rs = keep = None
                if got != want:
                    bad.append(f"{path}_{label}: {got} rows, wanted {want}")
                calls.append(dt)
                if len(calls) == 1:
                    reps = 12 if dt < 0.02 else 6 if dt < 0.2 else 3 if dt < 2.0 else 1
                if len(calls) >= reps:
                    break
            res(f"{path}_{label}", statistics.median(calls[1:]) if len(calls) > 1 else calls[0], "s")
            res(f"rss_{path}_{label}", vm("VmHWM"), "MiB")
        except Exception as e:
            errors.append(f"{path}_{label}: {type(e).__name__}: {str(e)[:160]}")
            print(f"INFO error {path}_{label} {type(e).__name__}", flush=True)
            rs = keep = None
peak = vm("VmHWM")
total = PC() - T0
res("peak_rss_mib", peak, "MiB")
res("rss_pre_mib", rss_pre, "MiB")
res("timed_phase_s", total, "s")
res("heap_max_mib", heap_mib(), "MiB")
ok = a.__backend__ == os.environ["CELL_BACKEND"] and cnt == ROWS and ok_row and not bad
print(f"INFO {WIDTH} arm={ARM} rows={cnt} row7_ok={ok_row} hwm_reset={ok_hwm} counts={ACTUAL} paths={len(WANT)} errors={len(errors)} bad={len(bad)}", flush=True)
for x in errors[:20] + bad[:20]:
    print(f"INFO problem {x}", flush=True)
if ok:
    print(f"CHECK ok {WIDTH}", flush=True)
sys.stdout.flush()
db.close()
os._exit(0)
