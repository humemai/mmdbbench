#!/usr/bin/env python3
"""REMOVE WHEN: the native-point-call-ab-laptop study (README in this folder) is finished and its verdict is folded into DECISIONS / the backlog row N-03.
decomp_point_call.py: UNTIMED decomposition (never a speed claim) of the native wheel's point-read cost, per component, with time.perf_counter_ns (NOT cProfile), on the unzipped dev1 wheel tree
(PYTHONPATH, `import arcadedb_native`). Two paths over a 1M-doc database (D, UNIQUE index on id; the profile's `lookups` workload):
  sql_by_id_first   db.query("sql", "SELECT FROM D WHERE id = ?", i).first()           (+ r.get("cat"), r.get("val"))
  lookup_by_key     db.lookup_by_key("D", ["id"], [i])                                   (+ d.get("cat"), d.get("val"))
Part 1 (whole): the REAL API, NCALL calls, no timers inside: us per call, and the delta of the image's own arcadedb_n_diag timers (Java-side engine / reply / args / JSON parse of params).
Part 2 (stepwise): the same calls re-played step by step through the glue's own functions (the _exec path of database.py for a query: encode_params, lib.b x3, call_bin's body, loads, NativeResultSet, first()),
  each step bracketed by perf_counter_ns; the cost of the timer read itself (calibrated) is subtracted per step. The sum of the steps is compared with Part 1.
Part 3 (micro): loops of 200k repetitions of single Python-side pieces (no per-call timers), to separate what the stepwise intervals cannot (hook cost of json.loads, encode_params variants, bc vs b, ctypes floor of an empty crossing).
Env: DECOMP_DB (a COPY of the docs database), DECOMP_N (docs, default 1000000), NCALL (default 100000). Prints markdown."""
import ctypes, json, os, random, statistics, sys, time, timeit
import arcadedb_native as a
from arcadedb_native._native import codec, database as dbm, lib

pc = time.perf_counter_ns
NEW = hasattr(lib, "exec_query")  # the tree with the PR's files (arm B): the stepwise replay follows its path
DB, N, NCALL = os.environ["DECOMP_DB"], int(os.environ.get("DECOMP_N", 1_000_000)), int(os.environ.get("NCALL", 100_000))
db = a.open_database(DB)
rng = random.Random(5)
ids = [rng.randrange(N) for _ in range(NCALL)]
SQL = "SELECT FROM D WHERE id = ?"
L = lib._lib

def diag():
    try: return dict(lib.diag()["exec_timers_ns"])
    except Exception: return None

def lookup_sql_of(type_name, keys):
    return "SELECT FROM `%s` WHERE %s LIMIT 1" % (type_name, " AND ".join(f"`{k}` = ?" for k in keys))

print(f"# decomposition of the native point read (UNTIMED, one run, not a speed claim)\n\ntree {os.path.dirname(a.__file__)}, python {sys.version.split()[0]}, docs {N}, calls per path {NCALL}, db {DB}\n")
# warm-up: both paths, 20k each
for i in ids[:20000]:
    db.query("sql", SQL, i).first(); db.lookup_by_key("D", ["id"], [i])

# ---- Part 1: whole calls, real API
whole = {}
for name in ("sql_by_id_first", "lookup_by_key"):
    d0 = diag(); t = pc()
    if name == "sql_by_id_first":
        for i in ids:
            r = db.query("sql", SQL, i).first(); r.get("cat"); r.get("val")
    else:
        for i in ids:
            r = db.lookup_by_key("D", ["id"], [i]); r.get("cat"); r.get("val")
    wall = pc() - t; d1 = diag()
    whole[name] = (wall / NCALL / 1000.0, {k: (d1[k] - d0[k]) / NCALL / 1000.0 for k in d1} if d0 and d1 else {})
print("## Part 1: whole calls (real API, no timers inside), microseconds per call\n")
print("| path | us/call | " + " | ".join(sorted(whole["sql_by_id_first"][1])) + " |\n|---|---|" + "---|" * len(whole["sql_by_id_first"][1]))
for name, (us, dg) in whole.items():
    print(f"| {name} | {us:.2f} | " + " | ".join(f"{dg[k]:.2f}" for k in sorted(dg)) + " |")
print("\n(the diag columns are the image's own timers, Java side, us per call; the rest of the wall is Python + ctypes + the crossing)\n")

# ---- Part 2: stepwise
cal = []
for _ in range(1_000_000):
    t0 = pc(); t1 = pc(); cal.append(t1 - t0)
TIMER = statistics.mean(cal)
STEPS = ["build_sql", "encode_params", "lib_b_x3", "thread_getattr", "ffi_call", "string_at", "free", "tail_scan", "utf8_decode", "json_loads", "rs_init", "first", "rs_dealloc", "get_element"]
def run_steps(lookup):
    T = dict.fromkeys(STEPS, 0); n = 0
    for i in ids:
        t0 = pc()
        if lookup:
            if NEW:  # the PR's lookup_by_key: the statement text is remembered per (type, keys)
                command = dbm._LOOKUP_SQL.get(("D", tuple(["id"]))) or dbm._LOOKUP_SQL.setdefault(("D", ("id",)), lookup_sql_of("D", ["id"]))
            else:
                command = lookup_sql_of("D", ["id"])
            args = (list([i]),)
        else:
            command = SQL; args = (i,)
        t1 = pc()
        text, buf, count = codec.encode_params(args, binary=True)
        t2 = pc()
        if NEW: bl, bcmd, btx = lib.bc("sql"), lib.bc(command), lib.b(text)
        else: bl, bcmd, btx = lib.b("sql"), lib.b(command), lib.b(text)
        t3 = pc()
        if NEW:  # one function: thread handle, ctypes call, string_at, free, tail scan, decode (steps 4-9 are zero; the whole crossing is in ffi_call)
            t4 = t3
            txt, _fl = lib.exec_query(db._h, 4, bl, bcmd, btx, 256)
            t5 = pc(); t6 = t7 = t8 = t9 = t5
        else:
            th = lib._thread_handle(); fn = getattr(L, "arcadedb_n_exec")
            t4 = pc()
            ptr = fn(th, db._h, 4, bl, bcmd, btx, 256)
            t5 = pc()
            raw = ctypes.string_at(ptr)
            t6 = pc()
            L.arcadedb_free(th, ptr)
            t7 = pc()
            if raw.endswith(b"}"): raw.rfind(b',"bin":', max(0, len(raw) - 40))
            t8 = pc()
            txt = raw.decode("utf-8")
            t9 = pc()
        reply = codec.loads(txt, None)
        t10 = pc()
        reply.get("ok"); rs = dbm.NativeResultSet(db, reply)
        t11 = pc()
        row = rs.first()
        t12 = pc()
        del rs
        t13 = pc()
        if lookup: row.get_element()
        t14 = pc()
        if NEW and False: pass
        ts = (t0, t1, t2, t3, t4, t5, t6, t7, t8, t9, t10, t11, t12, t13, t14)
        for k, s in enumerate(STEPS):
            if lookup or s != "get_element":
                if s == "build_sql" and not lookup: continue
                if NEW and s in ("thread_getattr", "string_at", "free", "tail_scan", "utf8_decode"): continue   # merged into ffi_call
                T[s] += ts[k + 1] - ts[k] - TIMER
        n += 1
    return {s: T[s] / n / 1000.0 for s in STEPS}
step = {"sql_by_id_first": run_steps(False), "lookup_by_key": run_steps(True)}
print(f"## Part 2: stepwise (perf_counter_ns around each step, timer read {TIMER:.0f} ns subtracted per step), microseconds per call\n")
print("| step | sql_by_id_first | lookup_by_key |\n|---|---|---|")
for s in STEPS:
    print(f"| {s} | {step['sql_by_id_first'][s]:.2f} | {step['lookup_by_key'][s]:.2f} |")
sm = {k: sum(v.values()) for k, v in step.items()}
cross = {k: sum(v[x] for x in ("thread_getattr", "ffi_call", "string_at", "free", "tail_scan", "utf8_decode")) for k, v in step.items()}
print(f"| crossing total (thread_getattr .. utf8_decode) | {cross['sql_by_id_first']:.2f} | {cross['lookup_by_key']:.2f} |")
print(f"| **sum of steps** | **{sm['sql_by_id_first']:.2f}** | **{sm['lookup_by_key']:.2f}** |")
print(f"| Part 1 whole call (+ two get() calls, loop) | {whole['sql_by_id_first'][0]:.2f} | {whole['lookup_by_key'][0]:.2f} |")
print("\n(ffi_call = the ctypes crossing including the Java work; subtract the Part 1 diag columns for the ctypes + isolate-transition + malloc/copy part)\n")

# ---- Part 3: micro (loops, no per-call timers)
def us(stmt, number=200_000, g=None):
    return min(timeit.repeat(stmt, number=number, repeat=3, globals=g)) / number * 1e6
th = lib._thread_handle()
arr = (ctypes.c_long * 1)()
rawp = L.arcadedb_n_exec(th, db._h, 4, b"sql", SQL.encode(), codec.encode_params((12345,), binary=True)[0].encode(), 256)
rawb = ctypes.string_at(rawp); L.arcadedb_free(th, rawp)
txt = rawb.decode("utf-8"); reply = json.loads(txt)
rs_ = dbm.NativeResultSet(db, codec.loads(txt)); row = rs_.first()
keep = ctypes.string_at(L.arcadedb_n_exec(th, db._h, 4, b"sql", SQL.encode(), b'{"pos": [12345]}', 256))  # leaks one reply: fine
# a reply kept alive in the image for string_at timing (not freed here)
kp = L.arcadedb_n_exec(th, db._h, 4, b"sql", SQL.encode(), b'{"pos": [12345]}', 256)
g = dict(codec=codec, lib=lib, dbm=dbm, db=db, json=json, ctypes=ctypes, L=L, th=th, arr=arr, txt=txt, raw=rawb, reply=reply, row=row, kp=kp, SQL=SQL, N=N, i=12345, lookup_sql_of=lookup_sql_of)
micro = [
    ("encode_params((i,), binary=True)  [int]", "codec.encode_params((i,), binary=True)"),
    ("encode_params(([i],), binary=True)  [list]", "codec.encode_params(([i],), binary=True)"),
    ("manual '{\"pos\": [%d]}' % i", "'{\"pos\": [%d]}' % i"),
    ("lib.b x3 (language, command, params text)", "lib.b('sql'); lib.b(SQL); lib.b('{\"pos\": [5]}')"),
    ("lib.bc x3", "lib.bc('sql'); lib.bc(SQL); lib.bc('{\"pos\": [5]}')"),
    ("_thread_handle() + getattr(L, name)", "lib._thread_handle(); getattr(L, 'arcadedb_n_exec')"),
    ("ctypes crossing floor: arcadedb_n_rs_close_many(th, arr, 0)", "L.arcadedb_n_rs_close_many(th, arr, 0)"),
    ("string_at(reply ptr) (reply of this point read)", "ctypes.string_at(kp)"),
    ("raw.endswith + rfind (tail scan)", "raw.endswith(b'}'); raw.rfind(b',\"bin\":', max(0, len(raw) - 40))"),
    ("raw.decode('utf-8')", "raw.decode('utf-8')"),
    ("json.loads(text)  [no hook]", "json.loads(txt)"),
    ("codec.loads(text)  [object_hook]", "codec.loads(txt)"),
    ("NativeResultSet(db, reply)", "dbm.NativeResultSet(db, reply)"),
    ("NativeResultSet(db, reply).first()", "dbm.NativeResultSet(db, reply).first()"),
    ("row.get_element()", "row.get_element()"),
    ("row.get('cat'); row.get('val')", "row.get('cat'); row.get('val')"),
    ("lookup_by_key SQL text (join + f-string)", "lookup_sql_of('D', ['id'])"),
    ("db._check_not_closed()", "db._check_not_closed()"),
]
print("## Part 3: single Python-side pieces, microseconds per repetition (best of 3 x 200k)\n\n| piece | us |\n|---|---|")
for label, stmt in micro:
    print(f"| {label} | {us(stmt, g=g):.3f} |")
print("\nDONE decomp")
sys.stdout.flush(); os._exit(0)
