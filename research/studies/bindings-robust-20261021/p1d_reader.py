# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 1d: a reader thread counts during ingest; no error, monotonic, whole batches only.
import threading, time, arcadedb_embedded as adb
from common import *
from ingest_child import make_frame, setup
B, TOTAL = 5000, 400_000
for api in ("arrow", "vertex", "pandas", "many"):
    if api == "many": continue
    db = adb.create_database(fresh("1d")); setup(db, api)
    frame = make_frame(api, TOTAL); seen = []; errs = []; stop = threading.Event()
    def reader():
        while not stop.is_set():
            try: seen.append(count(db, "T"))
            except Exception as e: errs.append(f"{type(e).__name__}: {str(e)[:120]}")
            time.sleep(0.005)
    t = threading.Thread(target=reader); t.start()
    n = db.insert_dataframe("T", frame, batch_size=B) if api == "pandas" else db.insert_arrow("T", frame, batch_size=B)
    time.sleep(0.1); stop.set(); t.join()
    mono = all(a <= b for a, b in zip(seen, seen[1:])); aligned = all(c % B == 0 for c in seen)
    final = count(db, "T"); distinct = len(set(seen))
    st = "PASS" if (not errs and mono and aligned and final == TOTAL) else "FAIL"
    res(f"1d.reader.{api}", st, f"reads={len(seen)} distinct-counts={distinct} errors={errs[:2]} monotonic={mono} whole-batches-only={aligned} final={final}")
    db.close()
