#!/usr/bin/env python3
"""Phase 8 (untimed direction, NOT ab.py): split the per-row INSERT cost of the nv.py `sql` load on the native backend.
usage: ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=... python probe8.py WORKDIR [N]   (jpype: only the full pass runs)
Each pass runs N rows of `INSERT INTO <T> SET id=?, grp=?, cat=?, val=?` in 10k-row transactions, then prints one JSON line P8 {...} (us per row)."""
import json, os, shutil, sys, time
import arcadedb_embedded as a

root = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 200_000
backend = os.environ.get("ARCADEDB_BACKEND", "jpype")
path = os.path.join(root, f"p8_{backend}"); shutil.rmtree(path, ignore_errors=True)
db = a.create_database(path)
pc = time.perf_counter
R = {"backend": backend, "N": N}
STMT = "INSERT INTO %s SET id = ?, grp = ?, cat = ?, val = ?"
for k in range(8):
    t = "T%d" % k
    db.command("sql", "CREATE DOCUMENT TYPE " + t).close()
    for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("cat", "STRING"), ("val", "DOUBLE")):
        db.command("sql", "CREATE PROPERTY %s.%s %s" % (t, p, ty)).close()

def row(i):
    return (i, i % 1000, "c%d" % (i % 20), (i * 37 % 10007) / 7.0)

def us(dt): return round(dt / N * 1e6, 2)

def tx_loop(body, begin, commit):
    """body(i) per row; begin()/commit() per 10k rows; returns (total, commit_total)."""
    tc = 0.0; t0 = pc()
    for s in range(0, N, 10_000):
        begin()
        for i in range(s, s + 10_000):
            body(i)
        c0 = pc(); commit(); tc += pc() - c0
    return pc() - t0, tc

if backend == "native":
    from arcadedb_embedded._native import lib, database as ndb, codec
    from arcadedb_embedded._native.codec import encode_params, loads
    h = db._h
    def diag():
        return lib.diag()["exec_timers_ns"]
    # 0 python-only encode
    t = pc()
    for i in range(N): encode_params(row(i))
    R["py_encode_params_us"] = us(pc() - t)
    # bare crossing x2 (the exec crossing and the rs_close crossing are both of this kind)
    t = pc()
    for i in range(N): lib.call("arcadedb_n_tx", h, 3)
    R["bare_crossing_tx_mark_us"] = us(pc() - t)
    t = pc()
    for i in range(N): lib.call("arcadedb_n_rs_close", 0)
    R["bare_crossing_rs_close_us"] = us(pc() - t)
    # full path as nv.py, begin/commit through the same transaction API, commit timed separately
    sql = STMT % "T0"
    d0 = diag()
    tot, tc = tx_loop(lambda i: db.command("sql", sql, *row(i)).close(), db.begin, db.commit)
    d1 = diag()
    R["full_total_us"] = us(tot); R["full_commit_us"] = us(tc)
    calls = d1["calls"] - d0["calls"]
    for k in ("args", "json", "engine", "reply"):
        R["java_%s_us" % k] = round((d1[k] - d0[k]) / calls / 1e3, 2)
    R["java_calls"] = calls
    # instrumented python path: per-step accumulators
    acc = dict(prep=0.0, cross=0.0, loads=0.0, rs=0.0, close=0.0)
    flags = 1 | 2 | 4
    sql = STMT % "T1"; sqlb = lib.b(sql); langb = b"sql"
    def body(i):
        t0 = pc()
        text, buf, count = encode_params(row(i), binary=True)
        t1 = pc()
        raw, floats = lib.call_bin("arcadedb_n_exec", h, flags, langb, sqlb, lib.b(text), 256)
        t2 = pc()
        reply = loads(raw, floats)
        t3 = pc()
        rs = ndb.NativeResultSet(db, reply)
        t4 = pc()
        rs.close()
        t5 = pc()
        acc["prep"] += t1 - t0; acc["cross"] += t2 - t1; acc["loads"] += t3 - t2; acc["rs"] += t4 - t3; acc["close"] += t5 - t4
    tot, tc = tx_loop(body, db.begin, db.commit)
    R["split_total_us"] = us(tot)
    for k, v in acc.items(): R["py_" + k + "_us"] = us(v)
    if lib.CMD_PATH:
        # phase 8 path (arcadedb_n_cmd, deferred closes), the same steps as above
        acc2 = dict(prep=0.0, cross=0.0, rs=0.0, close=0.0)
        sqlc = lib.bc(STMT % "T4")
        def body2(i):
            t0 = pc()
            text, buf, count = encode_params(row(i), binary=True)
            t1 = pc()
            rid = lib.cmd(h, 1, b"sql", sqlc, lib.bc(text), buf, count, 256)
            t2 = pc()
            rs = ndb.NativeResultSet._lazy(db, rid)
            t3 = pc()
            rs.close()
            t4 = pc()
            acc2["prep"] += t1 - t0; acc2["cross"] += t2 - t1; acc2["rs"] += t3 - t2; acc2["close"] += t4 - t3
        d2 = diag()
        tot, tc = tx_loop(body2, db.begin, db.commit)
        d3 = diag(); c2 = d3["calls"] - d2["calls"]
        R["cmd_split_total_us"] = us(tot)
        for k, v in acc2.items(): R["cmd_py_" + k + "_us"] = us(v)
        for k in ("args", "json", "engine", "reply"):
            R["cmd_java_%s_us" % k] = round((d3[k] - d2[k]) / c2 / 1e3, 2)
    # pre-encoded params, raw call, no decode, rs closed by raw call (what is left once Python's own work is gone)
    sqlb = lib.b(STMT % "T2")
    pre = [lib.b(encode_params(row(i))) for i in range(N)]
    def raw_body(i):
        raw = lib.call("arcadedb_n_exec", h, flags, langb, sqlb, pre[i], 256)
        lib.call("arcadedb_n_rs_close", int(raw[16:raw.index(",", 16)]))
    tot, tc = tx_loop(raw_body, db.begin, db.commit)
    R["pre_raw_total_us"] = us(tot)
    # pre-encoded, raw call, flags without lazy rows (rows encoded, rs drained or not) to see what the lazy flag saves
    sqlb = lib.b(STMT % "T3")
    def raw2(i):
        raw = lib.call("arcadedb_n_exec", h, 1 | 4, langb, sqlb, pre[i], 256)
        # drained for a one-row INSERT reply: rs is 0
    tot, tc = tx_loop(raw2, db.begin, db.commit)
    R["pre_raw_eager_total_us"] = us(tot)
    if os.environ.get("ARCADEDB_NATIVE_SAMPLE"):
        R["sample"] = json.loads(lib.call("arcadedb_n_sample_dump"))
else:
    sql = STMT % "T0"
    tot, tc = tx_loop(lambda i: db.command("sql", sql, *row(i)).close(), db.begin, db.commit)
    R["full_total_us"] = us(tot); R["full_commit_us"] = us(tc)
    # JVM engine through JPype but without our wrapper: one Java call per row
    jdb = db.get_java_database()
    sqlj = STMT % "T1"
    def jb(i):
        r = row(i); jdb.command("sql", sqlj, [r[0], r[1], r[2], r[3]]).close()
    try:
        tot, tc = tx_loop(jb, db.begin, db.commit)
        R["jpype_raw_total_us"] = us(tot)
    except Exception as e:
        R["jpype_raw_err"] = str(e)[:120]
print("P8 " + json.dumps(R), flush=True)
sys.stdout.flush()
os._exit(0)
