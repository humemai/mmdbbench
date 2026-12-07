#!/usr/bin/env python3
"""REMOVE WHEN: the concurrency-oltp-ab-laptop study is finished. conc_ab.py WL ARM: ONE fresh process, one workload, on ONE wheel (ARM A|Z = native `arcadedb`, B = JVM `arcadedb-jvm`; both import as `arcadedb`).
Same script on both wheels; SQL/Cypher statements only (the bindings are DSL-first), the transaction wrapper is run_in_transaction.
Setup (untimed): a seeded graph of CO_NV vertices V(id INTEGER UNIQUE, grp INTEGER, val DOUBLE) and CO_NE random edges E (GraphBatch, seed 100), then close and reopen the database.
WL oltp1      : single thread, CO_OLTP_N iterations (default 20000) of the mixed pattern, each op timed with perf_counter:
                create = run_in_transaction(INSERT INTO V + CREATE EDGE E from a random base vertex to it), update = run_in_transaction(UPDATE V SET val WHERE id = random base),
                lookup = db.lookup_by_key("V", ["id"], [random id < NV+i]), select = db.query("sql", "SELECT FROM V WHERE id = ?", id).first().  The first iterations are NOT warm-up: JIT and cold caches are part of the figure
                (a process that does 20k transactions pays them); the last 10000 iterations are reported separately (_2h) as the warm figure.
WL mixed_rN   : 1 writer thread (the create transaction in a loop, ids NV + i) + N reader threads (rotating lookup_by_key, SELECT by id .first(), and the 2-hop Cypher count of the T-02 profile on a random base vertex),
                one shared Database, CO_WARM s of warm-up (not counted) then a fixed CO_WINDOW s window.
WL writers_wN : N writer threads, each owns a disjoint slice of the base ids (edge source) and a disjoint range of new ids; the create transaction in a loop; CO_WARM s warm-up then a fixed CO_WWINDOW s window.
                Retried conflicts = executions of the transaction body minus transactions (run_in_transaction re-runs the body on a conflict, default 12 retries).
Prints `RESULT <figure> <value> <unit>` lines and `CHECK ok <WL>` only when the backend is the arm's, the counts are right (V = NV + committed creates, E = NE + committed creates, the last update and a created record are stored),
and for mixed runs errors == 0 and failed_tx == 0 (writers runs: errors == 0)."""
import os, random, shutil, sys, threading, time
from array import array
import numpy as np
import arcadedb as a
WL, ARM = sys.argv[1], sys.argv[2]
WANT = {"A": "native", "Z": "native", "B": "jvm"}[ARM]
pc = time.perf_counter
NV = int(os.environ.get("CO_NV", 200_000)); NE = int(os.environ.get("CO_NE", 400_000)); OLTP_N = int(os.environ.get("CO_OLTP_N", 20_000))
WARM = float(os.environ.get("CO_WARM", 5)); WINDOW = float(os.environ.get("CO_WINDOW", 30)); WWINDOW = float(os.environ.get("CO_WWINDOW", 20))
STRIDE = 10_000_000  # new ids of thread w: NV + w*STRIDE + i (INTEGER, stays < 2**31)
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True)
path = os.path.join(root, f"co_{WL}_{ARM}"); shutil.rmtree(path, ignore_errors=True)
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():  # Linux >= 4.0: writing 5 to clear_refs resets VmHWM to the current RSS; if it fails the peak covers the whole process (still the same for all arms)
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
def jvm_heap():  # max heap MiB of the JVM the bindings started (0 on the native wheel)
    if a.__backend__ != "jvm": return 0.0
    import jpype
    return int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
def cmd(sql):
    r = db.command("sql", sql)
    try: r.close()
    except Exception: pass
def scalar(sql): return db.query("sql", sql).to_list()[0]["c"]
Q_INS = "INSERT INTO V SET id = ?, grp = ?, val = ?"
Q_EDGE = "CREATE EDGE E FROM (SELECT FROM V WHERE id = ?) TO (SELECT FROM V WHERE id = ?)"
Q_UPD = "UPDATE V SET val = ? WHERE id = ?"
Q_SEL = "SELECT FROM V WHERE id = ?"
Q_2HOP = "MATCH (a:V {id: $id})-[:E]->(b)-[:E]->(c) RETURN count(DISTINCT c) AS n"
# ---- setup (untimed) ----
db = a.create_database(path)
for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE PROPERTY V.grp INTEGER", "CREATE PROPERTY V.val DOUBLE", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"): cmd(s)
rng = random.Random(100)
with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
    rids = gb.create_vertices("V", [{"id": k, "grp": k % 100, "val": float(k % 1000)} for k in range(NV)])
    for s in range(0, NE, 100_000):
        m = min(100_000, NE - s)
        gb.new_edges([rids[rng.randrange(NV)] for _ in range(m)], "E", [rids[rng.randrange(NV)] for _ in range(m)])
    del rids
db.close(); db = a.open_database(path)
setup_ok = scalar("SELECT count(*) AS c FROM V") == NV and scalar("SELECT count(*) AS c FROM E") == NE
heap_mib = jvm_heap(); errs = []; elock = threading.Lock()
def err(role, e):
    with elock: errs.append(f"{role}: {type(e).__name__}: {str(e)[:200]}")
def is_conflict(e):  # a retry budget used up by run_in_transaction: the Java type name is somewhere in the cause chain
    n = 0
    while e is not None and n < 10:
        s = f"{type(e).__name__}: {e}"
        if any(m in s for m in ("ConcurrentModificationException", "NeedRetryException", "LockTimeoutException")): return True
        e = e.__cause__ or e.__context__; n += 1
    return False
def pctl(x, q):
    return float(np.percentile(np.asarray(x, dtype=np.float64), q)) if len(x) else 0.0
def tx_create(att, nid, src):  # one create transaction: vertex + edge, retried by run_in_transaction; att[0] counts executions of the body
    def fn():
        att[0] += 1
        db.command("sql", Q_INS, nid, nid % 100, float(nid % 1000))
        db.command("sql", Q_EDGE, src, nid)
    db.run_in_transaction(fn)
ok = setup_ok; extra = ""
if WL == "oltp1":
    r = random.Random(11); cls = ("create", "update", "lookup", "select"); tm = {c: array("d") for c in cls}; att = [0]; upd = None; errors = 0
    ok_hwm = reset_hwm(); cpu0 = time.process_time(); t_all = pc()
    for i in range(OLTP_N):
        nid = NV + i
        src = r.randrange(NV); t = pc(); tx_create(att, nid, src); tm["create"].append(pc() - t)
        uid, nval = r.randrange(NV), float(i) + 0.5; upd = (uid, nval)
        t = pc(); db.run_in_transaction(lambda: db.command("sql", Q_UPD, nval, uid)); tm["update"].append(pc() - t)
        rid = r.randrange(nid + 1); t = pc(); d = db.lookup_by_key("V", ["id"], [rid]); v = d.get("val") if d is not None else None; tm["lookup"].append(pc() - t)
        if v is None: errors += 1
        rid = r.randrange(nid + 1); t = pc(); row = db.query("sql", Q_SEL, rid).first(); v = row.get("val") if row is not None else None; tm["select"].append(pc() - t)
        if v is None: errors += 1
    wall = pc() - t_all; cpu = time.process_time() - cpu0; peak = vm("VmHWM")
    h = OLTP_N // 2
    for c in cls:
        x = np.asarray(tm[c], dtype=np.float64)
        res(f"oltp_{c}_s", float(x.sum()), "s"); res(f"oltp_{c}_2h_s", float(x[h:].sum()), "s")
        res(f"oltp_{c}_p50_us", float(np.percentile(x, 50)) * 1e6, "us"); res(f"oltp_{c}_p99_us", float(np.percentile(x, 99)) * 1e6, "us")
    res("oltp_wall_s", wall, "s"); res("oltp_cpu_s", cpu, "s"); res("oltp_peak_rss_mib", peak, "MiB"); res("oltp_retried", att[0] - OLTP_N, "count"); res("oltp_errors", errors, "count")
    created = OLTP_N; nv, ne = scalar("SELECT count(*) AS c FROM V"), scalar("SELECT count(*) AS c FROM E")
    last = db.lookup_by_key("V", ["id"], [upd[0]]); c7 = db.lookup_by_key("V", ["id"], [NV + 7])
    ok = ok and errors == 0 and nv == NV + created and ne == NE + created and last is not None and abs(float(last.get("val")) - upd[1]) < 1e-9 and c7 is not None and c7.get("grp") == (NV + 7) % 100
    extra = f"n={OLTP_N} V={nv} E={ne} retried={att[0] - OLTP_N} hwm_reset={ok_hwm}"
else:
    kind, nthr = WL.split("_"); nthr = int(nthr[1:]); mixed = kind == "mixed"; window = WINDOW if mixed else WWINDOW
    stop, meas = threading.Event(), threading.Event(); lock = threading.Lock()
    R = {"rlat": [], "wlat": [], "rops": 0, "wtx": 0, "committed": 0, "failed": 0, "attempts": 0}
    def reader(k):
        r = random.Random(1000 + k); lat = array("d"); i = 0
        while not stop.is_set():
            rid = r.randrange(NV); kd = i % 3; i += 1
            try:
                t = pc()
                if kd == 0: d = db.lookup_by_key("V", ["id"], [rid]); good = d is not None and d.get("val") is not None
                elif kd == 1: row = db.query("sql", Q_SEL, rid).first(); good = row is not None and row.get("val") is not None
                else: rows = db.query("opencypher", Q_2HOP, {"id": rid}).to_list(); good = len(rows) == 1 and rows[0].get("n") is not None
                dt = pc() - t
                if not good: raise AssertionError(f"read kind {kd} id {rid} returned nothing")
            except Exception as e:
                err(f"reader{k}", e); time.sleep(0.01); continue
            if meas.is_set(): lat.append(dt)
        with lock: R["rlat"].append(lat)
    def writer(w, lo, hi):
        r = random.Random(2000 + w); lat = array("d"); att = [0]; i = 0; committed = failed = 0
        while not stop.is_set():
            nid = NV + w * STRIDE + i; i += 1; src = r.randrange(lo, hi)
            try:
                t = pc(); tx_create(att, nid, src); dt = pc() - t; committed += 1
            except Exception as e:
                if is_conflict(e): failed += 1
                else: err(f"writer{w}", e)
                time.sleep(0.01); continue
            if meas.is_set(): lat.append(dt)
        with lock: R["wlat"].append(lat); R["committed"] += committed; R["failed"] += failed; R["attempts"] += att[0]
    if mixed: ths = [threading.Thread(target=writer, args=(0, 0, NV))] + [threading.Thread(target=reader, args=(k,)) for k in range(nthr)]
    else: ths = [threading.Thread(target=writer, args=(w, w * NV // nthr, (w + 1) * NV // nthr)) for w in range(nthr)]
    ok_hwm = reset_hwm(); cpu_a = None
    for t in ths: t.start()
    time.sleep(WARM); cpu_a = time.process_time(); t_a = pc(); meas.set(); time.sleep(window); stop.set(); t_b = pc(); cpu_b = time.process_time()
    for t in ths: t.join(120)
    alive = [t.name for t in ths if t.is_alive()]; peak = vm("VmHWM"); span = t_b - t_a
    wl_ = np.concatenate([np.asarray(x, dtype=np.float64) for x in R["wlat"]]) if R["wlat"] else np.zeros(0)
    rl_ = np.concatenate([np.asarray(x, dtype=np.float64) for x in R["rlat"]]) if R["rlat"] else np.zeros(0)
    ops = len(wl_) + len(rl_); failed, committed = R["failed"], R["committed"]; retried = R["attempts"] - committed - failed
    pf = "mix" if mixed else "wr"
    res(f"{pf}_total_ops_s", ops / span, "ops/s"); res(f"{pf}_writer_tx_s", len(wl_) / span, "tx/s")
    res(f"{pf}_writer_p50_ms" if mixed else f"{pf}_p50_ms", float(np.percentile(wl_, 50)) * 1e3 if len(wl_) else 0.0, "ms"); res(f"{pf}_writer_p99_ms" if mixed else f"{pf}_p99_ms", float(np.percentile(wl_, 99)) * 1e3 if len(wl_) else 0.0, "ms")
    if mixed:
        res("mix_reader_ops_s", len(rl_) / span, "ops/s"); res("mix_reader_p50_ms", float(np.percentile(rl_, 50)) * 1e3 if len(rl_) else 0.0, "ms"); res("mix_reader_p99_ms", float(np.percentile(rl_, 99)) * 1e3 if len(rl_) else 0.0, "ms")
    res(f"{pf}_cpu_us_per_op", (cpu_b - cpu_a) / max(ops, 1) * 1e6, "us"); res(f"{pf}_peak_rss_mib", peak, "MiB")
    res(f"{pf}_retried", retried, "count"); res(f"{pf}_failed_tx", failed, "count"); res(f"{pf}_errors", len(errs), "count"); res(f"{pf}_window_s", span, "s")
    nv, ne = scalar("SELECT count(*) AS c FROM V"), scalar("SELECT count(*) AS c FROM E")
    ok = ok and not alive and len(errs) == 0 and (failed == 0 or not mixed) and committed > 0 and (not mixed or len(rl_) > 0) and nv == NV + committed and ne == NE + committed and len(wl_) > 0
    if ok:  # a created record is stored
        c7 = db.lookup_by_key("V", ["id"], [NV]); ok = c7 is not None and c7.get("grp") == NV % 100
    extra = f"threads={nthr} window={span:.2f} V={nv} E={ne} committed={committed} failed={failed} retried={retried} alive={alive} errs={errs[:3]} hwm_reset={ok_hwm}"
res("jvm_heap_max_mib", heap_mib, "MiB")
info = f"{WL} arm={ARM} backend={a.__backend__} version={a.__version__} nv={NV} ne={NE} heap_max_mib={heap_mib} {extra}"
ok = ok and a.__backend__ == WANT
print(f"\nINFO {info}", flush=True)
print(f"\nCHECK ok {WL}" if ok else f"\nCHECK FAILED {WL} {info}", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
