#!/usr/bin/env python3
"""REMOVE WHEN: the durability-wal-ab-laptop study is finished. durability_ab.py UNIT ARM: ONE fresh process, one workload, on ONE wheel (UNIT = <oltp|bulk>-<native|jvm>; both wheels import as `arcadedb`), one durability / cache ARM.
Same script on both wheels; SQL statements only (the bindings are DSL-first); the WAL flush level is set with the public db.set_wal_flush(mode); process-level settings (WAL off, maxPageRAM) arrive as -D flags from run_one.sh (env.sh: the arm table).
Arms: A default, B WAL off (-Darcadedb.txWAL=false), C db.set_wal_flush('yes_full'), D maxPageRAM big (bulk), E db.set_wal_flush('yes_nometadata'), F maxPageRAM small (bulk), Z = A again (A/A control).
UNIT oltp-*: setup (untimed, under the arm's process flags): DOCUMENT TYPE Account(id INTEGER UNIQUE, bal DOUBLE, n INTEGER) with DUR_ACCTS (default 10,000) accounts, DOCUMENT TYPE Event(eid INTEGER UNIQUE, acct INTEGER, amt DOUBLE, note STRING); close, reopen,
      then db.set_wal_flush(mode) for C and E. Timed: DUR_TX (default 5,000) transactions, each db.begin(); 10 x INSERT INTO Event; 1 x UPDATE Account (a seeded random account: bal and n written from Python-side tracked values); db.commit(), the commit call timed on its own
      (perf_counter). Figures: transactions per second, commit p50 / p99 ms, whole-transaction p50 / p99 ms. The first transactions are NOT warm-up (a process that does 5,000 transactions pays JIT and cold caches).
UNIT bulk-*: 1,000,000 mixed documents (DUR_DOCS_N) of type D, exactly the `docs` workload of ../jvm-commitsize-ab-laptop-20261026/commit_ab.py (seed 7; dict rows built in 100,000-row slices and handed to insert_many with its DEFAULT commit size: 10,000 on the JVM wheel,
      1000 on the native wheel; row building is inside the timed load), UNIQUE index on id; for C and E set_wal_flush is called right after the DDL. Figures: load wall, insert_many seconds, peak RSS (VmHWM reset just before the load), the time of a clean close
      (waits for every dirty page to reach the data files: the relaxed modes owe this time), the database size on disk.
Both: after the figures, CHECK ok only when the backend is the unit's, the work directory is on a real file system (not tmpfs/ramfs/overlay: fsync on tmpfs is a no-op, see ../wal_ablation_python.py), the counts are right (oltp: Event = 10 x tx, sum(Account.n) = tx, the last event and the last
updated account are stored; bulk: count = N and the record id 7 is stored), a clean close and REOPEN shows the same counts and records, and on the JVM wheel the process-level settings read back from GlobalConfiguration are the arm's (txWAL, txWalFlush, maxPageRAM; the engine's own
reduction of a value above 80% of the heap is applied to the expectation). The native wheel has no read-back: the count of txlog_*.wal files at the end of the timed phase (RESULT wal_files) is the arm proof for B, read by score.py.
Prints `RESULT <figure> <value> <unit>` lines, one `INFO` line and `CHECK ok <WL>` (WL = oltp or bulk)."""
import os, random, shutil, sys, time
import numpy as np
import arcadedb as a

UNIT, ARM = sys.argv[1], sys.argv[2]
WL, WHEEL = UNIT.split("-")
WANT = {"native": "native", "jvm": "jvm"}[WHEEL]
FLUSH = {"C": "yes_full", "E": "yes_nometadata"}
REQ_PAGE = {"D": int(os.environ.get("DUR_PAGE_BIG_MB", 8192)), "F": int(os.environ.get("DUR_PAGE_SMALL_MB", 128))}
pc = time.perf_counter
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True)
path = os.path.join(root, f"du_{UNIT}_{ARM}"); shutil.rmtree(path, ignore_errors=True)
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():  # Linux >= 4.0: writing 5 to clear_refs resets the peak RSS (VmHWM) to the current RSS; if it fails the peak covers the whole process (still equal for all arms)
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
def cmd(sql):
    r = db.command("sql", sql)
    try: r.close()
    except Exception: pass
def scalar(sql, col): return db.query("sql", sql).to_list()[0][col]
def fstype(p):  # file system type of the longest mount point that contains p
    best, ft = "", "?"
    for l in open("/proc/mounts"):
        f = l.split()
        if len(f) > 2 and (p == f[1] or p.startswith(f[1].rstrip("/") + "/")) and len(f[1]) > len(best): best, ft = f[1], f[2]
    return ft
def wal_files(p): return sum(1 for n in os.listdir(p) if n.startswith("txlog_") and n.endswith(".wal")) if os.path.isdir(p) else -1
def du_mib(p): return sum(os.path.getsize(os.path.join(d, n)) for d, _, ns in os.walk(p) for n in ns) / 1048576.0
def jvm_conf():  # (maxPageRAM MB, txWAL, txWalFlush, max heap MiB) as the engine of the JVM wheel reports them; None on the native wheel
    if a.__backend__ != "jvm": return None
    import jpype
    GC = jpype.JClass("com.arcadedb.GlobalConfiguration")
    heap = int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
    return int(GC.MAX_PAGE_RAM.getValueAsLong()), bool(GC.TX_WAL.getValueAsBoolean()), int(GC.TX_WAL_FLUSH.getValueAsInteger()), heap
def conf_ok(c):
    if c is None: return True
    page, wal, flush, heap = c
    if wal != (ARM != "B") or flush != 0: return False
    if ARM in REQ_PAGE:  # the engine reduces a value above 80% of the heap to half of the heap (a dry run under a small memory scope hits that); the timed heap is 15.2 GiB, so there the value stays as asked
        want = REQ_PAGE[ARM] if REQ_PAGE[ARM] <= 0.8 * heap else int(heap / 2)
        return abs(page - want) <= 1 or page == REQ_PAGE[ARM]
    return True  # the arms without a page flag: the unset value (a quarter of the maximum heap) is reported in INFO (readback), not checked
fs = fstype(os.path.realpath(root)); fs_ok = fs not in ("tmpfs", "ramfs", "overlay", "?")
db = a.create_database(path)
conf = jvm_conf(); heap_mib = conf[3] if conf else 0.0
if WL == "oltp":
    NT = int(os.environ.get("DUR_TX", 5000)); NA = int(os.environ.get("DUR_ACCTS", 10000)); PER = 10
    for s in ("CREATE DOCUMENT TYPE Account", "CREATE PROPERTY Account.id INTEGER", "CREATE PROPERTY Account.bal DOUBLE", "CREATE PROPERTY Account.n INTEGER", "CREATE INDEX ON Account (id) UNIQUE",
              "CREATE DOCUMENT TYPE Event", "CREATE PROPERTY Event.eid INTEGER", "CREATE PROPERTY Event.acct INTEGER", "CREATE PROPERTY Event.amt DOUBLE", "CREATE PROPERTY Event.note STRING", "CREATE INDEX ON Event (eid) UNIQUE"):
        cmd(s)
    db.insert_many("Account", [{"id": i, "bal": 0.0, "n": 0} for i in range(NA)])
    db.close(); db = a.open_database(path)
    if ARM in FLUSH: db.set_wal_flush(FLUSH[ARM])
    Q_INS = "INSERT INTO Event SET eid = ?, acct = ?, amt = ?, note = ?"; Q_UPD = "UPDATE Account SET bal = ?, n = ? WHERE id = ?"
    rng = random.Random(11); accts = [rng.randrange(NA) for _ in range(NT)]; bal = {}; cnt_n = {}
    txs, cms = [], []
    ok_hwm = reset_hwm(); rss_pre = vm("VmRSS"); cpu0 = time.process_time(); t_loop = pc()
    for i in range(NT):
        t0 = pc(); db.begin(); base = i * PER; acct = accts[i]
        for j in range(PER): db.command("sql", Q_INS, base + j, acct, float(j), "ev-%d" % (base + j))
        bal[acct] = bal.get(acct, 0.0) + 1.5; cnt_n[acct] = cnt_n.get(acct, 0) + 1
        db.command("sql", Q_UPD, bal[acct], cnt_n[acct], acct)
        t1 = pc(); db.commit(); t2 = pc()
        txs.append(t2 - t0); cms.append(t2 - t1)
    wall = pc() - t_loop; cpu = time.process_time() - cpu0; peak = vm("VmHWM"); wf = wal_files(path)
    ne = scalar("SELECT count(*) AS c FROM Event", "c"); sn = scalar("SELECT sum(n) AS s FROM Account", "s")
    last_ev = db.query("sql", "SELECT FROM Event WHERE eid = ?", NT * PER - 1).to_list(); la = accts[-1]; r_acc = db.query("sql", "SELECT FROM Account WHERE id = ?", la).to_list()
    ok1 = ne == NT * PER and int(round(sn)) == NT and len(last_ev) == 1 and last_ev[0]["note"] == "ev-%d" % (NT * PER - 1) and len(r_acc) == 1 and r_acc[0]["n"] == cnt_n[la] and abs(r_acc[0]["bal"] - bal[la]) < 1e-6
    t = pc(); db.close(); close_s = pc() - t
    db = a.open_database(path)
    ne2 = scalar("SELECT count(*) AS c FROM Event", "c"); sn2 = scalar("SELECT sum(n) AS s FROM Account", "s"); last2 = db.query("sql", "SELECT FROM Event WHERE eid = ?", NT * PER - 1).to_list()
    ok2 = ne2 == NT * PER and int(round(sn2)) == NT and len(last2) == 1
    ms = lambda x, q: float(np.percentile(np.asarray(x, dtype=np.float64), q)) * 1000.0
    res("oltp_tx_s", NT / wall, "tx/s"); res("oltp_wall_s", wall, "s"); res("oltp_commit_p50_ms", ms(cms, 50), "ms"); res("oltp_commit_p99_ms", ms(cms, 99), "ms"); res("oltp_commit_mean_ms", float(np.mean(cms)) * 1000.0, "ms")
    res("oltp_tx_p50_ms", ms(txs, 50), "ms"); res("oltp_tx_p99_ms", ms(txs, 99), "ms"); res("oltp_cpu_s", cpu, "s"); res("oltp_peak_rss_mib", peak, "MiB"); res("oltp_close_s", close_s, "s"); res("wal_files", wf, "files"); res("jvm_heap_max_mib", heap_mib, "MiB")
    ok = ok1 and ok2; info = f"oltp tx={NT} per_tx={PER} ne={ne} sum_n={sn} reopen_ne={ne2}"
else:
    N = int(os.environ.get("DUR_DOCS_N", 1_000_000)); DIM = 32; SLICE = 100_000
    rng = np.random.default_rng(7); ids = np.arange(N, dtype=np.int64)
    data = {"id": ids, "grp": ids % 1000, "val": (ids * 37 % 10007) / 7.0, "cat": ["c%d" % (k % 20) for k in range(N)],
            "txt": ["row-%d-%s" % (k, "x" * (k % 24)) for k in range(N)], "vec": rng.standard_normal((N, DIM), dtype=np.float32)}
    names = list(data)
    cmd("CREATE DOCUMENT TYPE D")
    for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("vec", "ARRAY_OF_FLOATS")): cmd(f"CREATE PROPERTY D.{p} {ty}")
    cmd("CREATE INDEX ON D (id) UNIQUE")
    if ARM in FLUSH: db.set_wal_flush(FLUSH[ARM])
    ok_hwm = reset_hwm(); rss_pre = vm("VmRSS"); ins = 0.0; t = pc()
    for lo in range(0, N, SLICE):
        hi = min(N, lo + SLICE)
        lists = [data[k][lo:hi].tolist() if hasattr(data[k], "tolist") else data[k][lo:hi] for k in names]
        rows = [dict(zip(names, r)) for r in zip(*lists)]
        t1 = pc(); db.insert_many("D", rows); ins += pc() - t1   # the wheel's default commit size
    load = pc() - t; peak = vm("VmHWM"); wf = wal_files(path)
    cnt = scalar("SELECT count(*) AS c FROM D", "c"); r = db.query("sql", "SELECT FROM D WHERE id = 7").to_list()[0]
    ok1 = cnt == N and r["cat"] == data["cat"][7] and r["txt"] == data["txt"][7] and np.array_equal(np.asarray(r["vec"], dtype=np.float32), data["vec"][7])
    t = pc(); db.close(); close_s = pc() - t; size = du_mib(path)
    db = a.open_database(path)
    cnt2 = scalar("SELECT count(*) AS c FROM D", "c"); r2 = db.query("sql", "SELECT FROM D WHERE id = 7").to_list()
    ok2 = cnt2 == N and len(r2) == 1 and r2[0]["txt"] == data["txt"][7]
    res("docs_load_s", load, "s"); res("docs_insert_s", ins, "s"); res("docs_peak_rss_mib", peak, "MiB"); res("docs_rss_pre_mib", rss_pre, "MiB"); res("docs_close_s", close_s, "s"); res("docs_total_s", load + close_s, "s")
    res("docs_db_mib", size, "MiB"); res("wal_files", wf, "files"); res("jvm_heap_max_mib", heap_mib, "MiB")
    ok = ok1 and ok2; info = f"bulk n={N} count={cnt} reopen_count={cnt2}"
cok = conf_ok(conf)
info += f" unit={UNIT} arm={ARM} flush={FLUSH.get(ARM, 'default')} hwm_reset={ok_hwm} fs={fs} backend={a.__backend__} version={a.__version__} heap_max_mib={heap_mib} readback={conf}"
ok = ok and fs_ok and cok and a.__backend__ == WANT
print(f"\nINFO {info}", flush=True)
print(f"\nCHECK ok {WL}" if ok else f"\nCHECK FAILED {WL} {info}", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
