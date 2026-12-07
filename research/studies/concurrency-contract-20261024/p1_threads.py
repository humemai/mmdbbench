"""Probe 1: one writer + N readers (threads, one shared Database), small transactions, DURATION seconds."""
import os, random, threading, time
from common import *

N = int(os.environ.get("N_READERS", "1")); DUR = float(os.environ.get("DURATION", "600")); BATCH = 5
PROBE = f"p1_threads_r{N}"
watchdog(DUR + 300, PROBE)
d = workdir(PROBE); path = d + "/db"
db = create(path); schema_item(db)
stop = threading.Event(); committed = [0]; errors = []; st = Stats(); elock = threading.Lock()
def err(role, e):
    with elock:
        errors.append((role, exc_summary(e)))

def writer():
    k = 0; nb = 0; ab_ = 0
    while not stop.is_set():
        try:
            if nb % 7 == 6:  # a batch that is rolled back: its rows must never be visible
                db.begin()
                for j in range(BATCH): insert_item(db, 10**9 + k + j, "aborted")
                db.rollback(); st.add("aborted_batches"); nb += 1; continue
            def fn(base=k):
                for j in range(BATCH): insert_item(db, base + j, f"payload-{base + j}-{'x' * (base % 40)}", base // BATCH, BATCH)
            retry_tx(db, fn, st)
            k += BATCH; nb += 1; committed[0] = k; st.add("batches")
        except Exception as e:
            err("writer", e); return

def reader(i):
    rnd = random.Random(i)
    while not stop.is_set():
        try:
            C = committed[0]
            cnt = scalar(db, "SELECT count(*) AS c FROM Item")
            if cnt < C: raise AssertionError(f"count {cnt} < committed {C}")
            if cnt % BATCH: raise AssertionError(f"partial batch visible: count {cnt}")
            if scalar(db, "SELECT count(*) AS c FROM Item WHERE k >= 1000000000"): raise AssertionError("rolled-back rows visible")
            if C >= BATCH:
                b = rnd.randrange(C // BATCH); lo = b * BATCH
                rows = db.query("sql", "SELECT k, p, crc FROM Item WHERE k >= ? AND k < ? ORDER BY k", lo, lo + BATCH).to_list()
                if [r["k"] for r in rows] != list(range(lo, lo + BATCH)): raise AssertionError(f"batch {b} rows {[r['k'] for r in rows]}")
                for r in rows:
                    if r["crc"] != crc(r["k"], r["p"]): raise AssertionError(f"crc mismatch k={r['k']}")
            st.add("reads")
        except Exception as e:
            err(f"reader{i}", e); return

ths = [threading.Thread(target=writer, name="writer")] + [threading.Thread(target=reader, args=(i,), name=f"r{i}") for i in range(N)]
t0 = time.time()
for t in ths: t.start()
while time.time() - t0 < DUR and all(t.is_alive() for t in ths): time.sleep(0.5)
stop.set()
for t in ths: t.join(120)
alive = [t.name for t in ths if t.is_alive()]
C = committed[0]
def verify(dbx):
    total = scalar(dbx, "SELECT count(*) AS c FROM Item"); bad = 0; sc = 0; ks = 0
    for lo in range(0, max(C, 1), 20000):
        for r in dbx.query("sql", "SELECT k, p, crc FROM Item WHERE k >= ? AND k < ? ORDER BY k", lo, lo + 20000).to_list():
            ks += 1; sc += r["crc"]
            if r["crc"] != crc(r["k"], r["p"]): bad += 1
    return total, ks, bad, sc
total, ks, bad, sc = verify(db)
exp_sc = sum(crc(k, f"payload-{k}-{'x' * ((k // BATCH * BATCH) % 40)}") for k in range(C))
db.close()
db2 = open_db(path); total2, ks2, bad2, sc2 = verify(db2); chk = check_database(db2); db2.close()
ok = (not errors and not alive and total == C and ks == C and bad == 0 and sc == exp_sc and total2 == C and bad2 == 0 and sc2 == exp_sc)
emit(PROBE, ok, readers=N, seconds=round(time.time() - t0, 1), committed_rows=C, final_count=total, reopened_count=total2,
     crc_bad=bad + bad2, checksum_ok=(sc == exp_sc and sc2 == exp_sc), stats=st.c, errors=errors[:5], n_errors=len(errors),
     stuck_threads=alive, check_database=str(chk)[:200])
import shutil; shutil.rmtree(d, ignore_errors=True)
