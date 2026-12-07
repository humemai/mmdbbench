#!/usr/bin/env python3
"""REMOVE WHEN: the result-transport-ab-laptop study is finished. rt_ab.py WIDTH ARM: ONE fresh process, ONE wheel (native or JVM, from PYTHONPATH), one copied template database (RT_DB), every read path x every row count of that width.
For each (path, count) the timed work is: db.query("sql", "SELECT <all columns> FROM D LIMIT n") + the read path until the user HAS the result (the object is freed after the clock stops; the *_rec paths use `SELECT FROM D LIMIT n`, i.e. record rows).
Paths (public API of arcadedb/results.py): iter_get (for r in rs: r.get("id")), iter_dict (for r in rs: r.to_dict()), iter_dicts (rs.iter_dicts()), list_rs (list(rs), then r.get("id") of the last), to_list, first (rs.first(), one row), count (rs.count()), to_json_list,
iter_json_batches (default batch 10,000), to_columns, to_arrow, to_dataframe (pandas), to_polars, to_list_rec, iter_get_rec. (There is no .to_dicts(): to_list / iter_dicts are the dict readers.)
Counts: RT_COUNTS (default 1000,100000,1000000) labelled 1k / 100k / 1M; a path runs at a count only if the grid below allows it (value budget by the NOMINAL count: row-dict paths <= 1.5e8 values, columnar paths <= 8e8 values), so vec768 has no row-dict path at 1M. Since the 2026-10-26 dry run, vec768 also runs the record-row, JSON and columnar paths (RSS_CAPPED) at 1k only: their projected JVM peak RSS was above 12000 MiB.
A figure = median of the calls after the first (calls: 12 if the first took < 0.02 s, 6 if < 0.2 s, 3 if < 2 s, else 1 = that call). Per-path peak RSS (VmHWM after clear_refs) is printed as rss_<path>_<label>; peak_rss_mib covers the whole timed phase.
Prints `RESULT <name> <value> <unit>` and `CHECK ok <WIDTH>` only when the backend is the expected one, the table has RT_ROWS rows, a stored row (id 7) equals the generator and every call returned the right row count. INFO digest lines: sha256 of the decoded first 20 rows per path."""
import gc, hashlib, json, os, re, statistics, sys, time
import numpy as np
import pyarrow, pandas, polars
import arcadedb as a
import rt_gen as g
WIDTH, ARM = sys.argv[1], sys.argv[2]
pc = time.perf_counter
DBP = os.environ["RT_DB"]; ROWS = int(os.environ.get("RT_ROWS", 1_000_000)); EXPECT = os.environ["RT_EXPECT"]
NOMINAL = [1000, 100_000, 1_000_000]; LABELS = ["1k", "100k", "1M"]
ACTUAL = [int(x) for x in os.environ.get("RT_COUNTS", "1000,100000,1000000").split(",")]
VALS = {"narrow": 4, "wide": 50, "vec128": 132, "vec768": 772}[WIDTH]
COLS = ", ".join(c for c, _ in g.columns(WIDTH)); PQ = f"SELECT {COLS} FROM D"; RQ = "SELECT FROM D"
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
def fn_iter_get(rs):
    n = 0
    for r in rs: r.get("id"); n += 1
    return n, None
def fn_iter_dict(rs):
    n = 0
    for r in rs: r.to_dict(); n += 1
    return n, None
def fn_iter_dicts(rs):
    n = 0
    for _ in rs.iter_dicts(): n += 1
    return n, None
def fn_list_rs(rs):
    x = list(rs); x[-1].get("id"); return len(x), x
def fn_to_list(rs): x = rs.to_list(); return len(x), x
def fn_first(rs): r = rs.first(); return (1 if r is not None and r.get("id") is not None else 0), r
def fn_count(rs): return rs.count(), None
def fn_to_json_list(rs): x = rs.to_json_list(); return len(x), x
def fn_iter_json_batches(rs):
    n = 0
    for b in rs.iter_json_batches(): n += len(b)
    return n, None
def fn_to_columns(rs): x = rs.to_columns(); return len(next(iter(x.values()))), x
def fn_to_arrow(rs): x = rs.to_arrow(); return x.num_rows, x
def fn_to_dataframe(rs): x = rs.to_dataframe(); return len(x), x
def fn_to_polars(rs): x = rs.to_polars(); return x.height, x
PATHS = {p: globals()["fn_" + (p[:-4] if p.endswith("_rec") and p != "list_rs" else p)] for p in
         ("iter_get", "iter_dict", "iter_dicts", "list_rs", "to_list", "first", "count", "to_json_list", "iter_json_batches", "to_columns", "to_arrow", "to_dataframe", "to_polars", "to_list_rec", "iter_get_rec")}
ROWDICT = {"iter_dict", "iter_dicts", "list_rs", "to_list", "to_list_rec", "to_json_list", "iter_json_batches"}; COLUMNAR = {"to_columns", "to_arrow", "to_dataframe", "to_polars"}
RSS_CAPPED = {"iter_get_rec", "to_list_rec", "to_json_list", "iter_json_batches", "to_columns", "to_arrow", "to_dataframe", "to_polars"}   # 2026-10-26 contingency: vec768 JVM dry-run RSS projected above 12000 MiB (README, "Grid change after the dry run")
def allowed(path, nominal):
    v = nominal * VALS
    if WIDTH == "vec768" and path in RSS_CAPPED and nominal > 1000: return False
    return v <= 1.5e8 if path in ROWDICT else v <= 8e8 if path in COLUMNAR else True
sel = os.environ.get("RT_PATHS"); WANT = [p for p in PATHS if not sel or p in sel.split(",")]
db = a.open_database(DBP)
def heap_mib():
    if a.__backend__ == "jvm":
        import jpype
        return int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
    m = re.search(r"-Xmx(\d+)([mMgG])", os.environ.get("ARCADEDB_NATIVE_ISOLATE_ARGS", "")); return float(m.group(1)) * (1024 if m.group(2) in "gG" else 1) if m else 0.0
bad, errors, digests = [], [], {}
cnt = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]
r7 = db.query("sql", f"SELECT {COLS} FROM D WHERE id = 7").to_list()[0]; e7 = g.expected_row(WIDTH, 7, ROWS)
ok_row = all((np.array_equal(np.asarray(r7[k], dtype=np.float32), v) if k == "vec" else r7[k] == v) for k, v in e7.items())
def canon(rows): return hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()[:16]
def cols_to_rows(c):
    names = list(c); ls = [c[k].tolist() if hasattr(c[k], "tolist") else list(c[k]) for k in names]; return [dict(zip(names, r)) for r in zip(*ls)]
DQ = f"SELECT {COLS} FROM D WHERE id < 20 ORDER BY id"
for p, conv in (("to_list", lambda rs: rs.to_list()), ("to_json_list", lambda rs: rs.to_json_list()), ("iter_dicts", lambda rs: list(rs.iter_dicts())),
                ("to_columns", lambda rs: cols_to_rows(rs.to_columns())), ("to_arrow", lambda rs: rs.to_arrow().to_pylist())):
    try: digests[p] = canon(conv(db.query("sql", DQ))); print(f"INFO digest {p} {digests[p]}", flush=True)
    except Exception as e: errors.append(f"digest {p}: {type(e).__name__}: {e}")
gc.collect(); ok_hwm = reset_hwm(); rss_pre = vm("VmRSS"); T0 = pc()
for label, nom, n in zip(LABELS, NOMINAL, ACTUAL):
    for path in WANT:
        if not allowed(path, nom): continue
        q = f"{RQ if path.endswith('_rec') else PQ} LIMIT {n}"; fn = PATHS[path]; want = 1 if path == "first" else n
        calls, reps, i = [], 1, 0; reset_hwm()
        try:
            while True:
                gc.collect(); t = pc(); rs = db.query("sql", q); got, keep = fn(rs); dt = pc() - t; rs = keep = None
                if got != want: bad.append(f"{path}_{label}: {got} rows, wanted {want}")
                calls.append(dt); i += 1
                if i == 1: reps = 12 if dt < 0.02 else 6 if dt < 0.2 else 3 if dt < 2.0 else 1
                if i >= reps: break
            res(f"{path}_{label}", statistics.median(calls[1:]) if len(calls) > 1 else calls[0], "s"); res(f"rss_{path}_{label}", vm("VmHWM"), "MiB")
        except Exception as e:
            errors.append(f"{path}_{label}: {type(e).__name__}: {str(e)[:120]}"); print(f"INFO error {path}_{label} {type(e).__name__}", flush=True); rs = keep = None
peak = vm("VmHWM"); total = pc() - T0
res("peak_rss_mib", peak, "MiB"); res("rss_pre_mib", rss_pre, "MiB"); res("timed_phase_s", total, "s"); res("heap_max_mib", heap_mib(), "MiB")
ok = a.__backend__ == EXPECT and cnt == ROWS and ok_row and not bad
print(f"INFO {WIDTH} arm={ARM} backend={a.__backend__} version={a.__version__} rows={cnt} row7_ok={ok_row} hwm_reset={ok_hwm} counts={ACTUAL} paths={len(WANT)} errors={len(errors)} bad={len(bad)}", flush=True)
for x in errors[:20] + bad[:20]: print(f"INFO problem {x}", flush=True)
if ok: print(f"CHECK ok {WIDTH}", flush=True)
sys.stdout.flush(); db.close(); os._exit(0)
