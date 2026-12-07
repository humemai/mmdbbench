#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-flags-ab-laptop study (README in this folder) is finished. UNTIMED robustness smoke for a JVM flag set (ARCADEDB_JVM_ARGS from the caller), no timing claim.
  smoke.py conc DIR SECS     8 threads for SECS seconds on one database: 4 writers (disjoint id ranges; per transaction 100 inserts, 5 updates and 2 deletes of their own recent rows, retried on a concurrent-modification error) and 4 readers
                             (point lookups on the unique index, count(*), GROUP BY). Then: row count == inserts - deletes, ids unique, index range count == count, close, reopen, same count. Prints `SMOKE conc ok ...` and `CHECK ok smoke_conc`.
  smoke.py load DIR LASTFILE insert 1,000-row transactions forever (ids 0,1,2,...); after each commit the acknowledged row count goes to LASTFILE (tmp + rename). smoke.sh ends this process with kill -9.
  smoke.py verify DIR LASTFILE   after the kill: open the database (WAL replay), rows % 1000 == 0 (transactions are atomic), acked <= rows <= acked + 1000, ids exactly 0..rows-1, index count == rows, 200 point lookups hit, then insert 1,000 more,
                             close, reopen, count again. Prints `SMOKE crash ok ...` and `CHECK ok smoke_crash`."""
import os, random, shutil, sys, threading, time
import arcadedb as a
import jpype
mode = sys.argv[1]; d = sys.argv[2]
def cnt(db, q="SELECT count(*) AS c FROM D"): return int(db.query("sql", q).to_list()[0]["c"])
def schema(db):
    for s in ("CREATE DOCUMENT TYPE D", "CREATE PROPERTY D.id INTEGER", "CREATE PROPERTY D.w INTEGER", "CREATE PROPERTY D.txt STRING", "CREATE INDEX ON D (id) UNIQUE"): db.command("sql", s).close()
def retryable(e): s = (type(e).__name__ + " " + str(e)).lower(); return "concurrentmodification" in s or "concurrent modification" in s or "needretry" in s or "timeout" in s
def cfg():
    MX = jpype.JClass("java.lang.management.ManagementFactory"); hs = MX.getPlatformMXBean(jpype.JClass("com.sun.management.HotSpotDiagnosticMXBean").class_)
    f = lambda n: str(hs.getVMOption(n).getValue()) == "true"
    return ("zgc" if f("UseZGC") else "parallel" if f("UseParallelGC") else "g1" if f("UseG1GC") else "other") + ("+coh" if f("UseCompactObjectHeaders") else "")
if mode == "conc":
    secs = float(sys.argv[3]); os.makedirs(d, exist_ok=True); path = os.path.join(d, "db"); db = a.create_database(path); schema(db)
    stop = threading.Event(); errors = []; ins = [0] * 4; dels = [0] * 4; retries = [0]; reads = [0] * 4; lock = threading.Lock()
    def writer(w):
        r = random.Random(w); base = w * 10_000_000; nxt = 0; live = []
        while not stop.is_set():
            ids = list(range(base + nxt, base + nxt + 100)); upd = r.sample(live, min(5, len(live))); dele = r.sample(live, min(2, len(live)))
            for attempt in range(40):
                try:
                    with db.transaction():
                        for i in ids: db.command("sql", "INSERT INTO D SET id = ?, w = ?, txt = ?", i, w, "t%d" % (i % 97)).close()
                        for i in upd: db.command("sql", "UPDATE D SET txt = ? WHERE id = ?", "u", i).close()
                        for i in dele: db.command("sql", "DELETE FROM D WHERE id = ?", i).close()
                    break
                except Exception as e:
                    if retryable(e):
                        with lock: retries[0] += 1
                        time.sleep(0.005 * attempt); continue
                    errors.append(f"writer {w}: {type(e).__name__}: {str(e)[:200]}"); return
            else:
                errors.append(f"writer {w}: retries exhausted"); return
            nxt += 100; ins[w] += 100; dels[w] += len(dele); gone = set(dele); live = ([x for x in live if x not in gone] + ids)[-2000:]
    def reader(q):
        r = random.Random(100 + q)
        while not stop.is_set():
            try:
                w = r.randrange(4); i = w * 10_000_000 + r.randrange(60_000); rows = db.query("sql", "SELECT FROM D WHERE id = ?", i).to_list()
                if rows: assert int(rows[0]["id"]) == i and int(rows[0]["w"]) == w, (i, rows[0])
                if r.random() < 0.02: cnt(db); db.query("sql", "SELECT w, count(*) AS c FROM D GROUP BY w").to_list()
                reads[q] += 1
            except Exception as e:
                errors.append(f"reader {q}: {type(e).__name__}: {str(e)[:200]}"); return
    ths = [threading.Thread(target=writer, args=(w,)) for w in range(4)] + [threading.Thread(target=reader, args=(q,)) for q in range(4)]
    t0 = time.time()
    for t in ths: t.start()
    time.sleep(secs); stop.set()
    for t in ths: t.join(120)
    alive = sum(t.is_alive() for t in ths); want = sum(ins) - sum(dels); got = cnt(db); ids = [int(x["id"]) for x in db.query("sql", "SELECT id FROM D").to_list()]; idx = cnt(db, "SELECT count(*) AS c FROM D WHERE id >= 0")
    db.close(); db = a.open_database(path); got2 = cnt(db); db.close()
    ok = not errors and not alive and got == want and len(set(ids)) == got and idx == got and got2 == got
    print(f"\nSMOKE conc {'ok' if ok else 'FAIL'} cfg={cfg()} secs={time.time() - t0:.0f} inserts={sum(ins)} deletes={sum(dels)} want_rows={want} rows={got} distinct_ids={len(set(ids))} index_count={idx} reopen_rows={got2} reads={sum(reads)} retries={retries[0]} stuck_threads={alive} errors={len(errors)}", flush=True)
    for e in errors[:5]: print("ERROR " + e, flush=True)
    if ok: print("\nCHECK ok smoke_conc", flush=True)
    shutil.rmtree(d, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
elif mode == "load":
    last = sys.argv[3]; os.makedirs(d, exist_ok=True); db = a.create_database(os.path.join(d, "db")); schema(db); n = 0
    while True:
        with db.transaction():
            for i in range(n, n + 1000): db.command("sql", "INSERT INTO D SET id = ?, w = 0, txt = ?", i, "x%d" % (i % 50)).close()
        n += 1000
        with open(last + ".tmp", "w") as f: f.write(str(n))
        os.replace(last + ".tmp", last)
elif mode == "verify":
    last = sys.argv[3]; acked = int(open(last).read()); path = os.path.join(d, "db"); db = a.open_database(path); rows = cnt(db)
    ids = sorted(int(x["id"]) for x in db.query("sql", "SELECT id FROM D").to_list()); idx = cnt(db, "SELECT count(*) AS c FROM D WHERE id >= 0")
    miss = 0; r = random.Random(7)
    for _ in range(200):
        i = r.randrange(rows) if rows else 0; miss += 0 if db.query("sql", "SELECT FROM D WHERE id = ?", i).to_list() else 1
    ok = rows % 1000 == 0 and acked <= rows <= acked + 1000 and ids == list(range(rows)) and idx == rows and miss == 0
    with db.transaction():
        for i in range(rows, rows + 1000): db.command("sql", "INSERT INTO D SET id = ?, w = 1, txt = ?", i, "y").close()
    after = cnt(db); db.close(); db = a.open_database(path); after2 = cnt(db); db.close(); ok = ok and after == rows + 1000 and after2 == after
    print(f"\nSMOKE crash {'ok' if ok else 'FAIL'} cfg={cfg()} acked={acked} rows={rows} contiguous_ids={ids == list(range(rows))} index_count={idx} lookup_misses={miss} after_insert={after} reopen={after2}", flush=True)
    if ok: print("\nCHECK ok smoke_crash", flush=True)
    sys.stdout.flush(); os._exit(0 if ok else 1)
