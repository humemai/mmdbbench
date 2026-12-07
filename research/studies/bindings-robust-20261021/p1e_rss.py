# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 1e: peak RSS (VmHWM after resetting it) of insert_arrow/insert_dataframe by batch_size and row size. parent mode runs one child per config.
import sys, subprocess, os
from common import *
if len(sys.argv) > 1 and sys.argv[1] == "child":
    import pyarrow as pa, arcadedb_embedded as adb
    _, _, api, strlen, total, batch = sys.argv; strlen, total, batch = int(strlen), int(total), int(batch)
    db = adb.create_database(fresh("1e")); db.command("sql", "CREATE DOCUMENT TYPE T")
    pad = "x" * (strlen - 10)
    tbl = pa.table({"id": pa.array(range(total), pa.int64()), "s": pa.array([f"{i:010d}{pad}" for i in range(total)])})
    frame = tbl.to_pandas() if api == "pandas" else tbl
    mb_frame = tbl.nbytes / 2**20; del tbl
    import gc; gc.collect()
    open("/proc/self/clear_refs", "w").write("5"); base = rss_mb()
    try:
        if api == "pandas": db.insert_dataframe("T", frame, batch_size=batch)
        else: db.insert_arrow("T", frame, batch_size=batch)
        out = "ok"
    except BaseException as e:
        out = f"{type(e).__name__}: {str(e)[:160]}"
    print("RSS " + str(dict(api=api, strlen=strlen, total=total, batch=batch, frame_mb=round(mb_frame), base_mb=round(base), peak_mb=round(rss_hwm_mb()), delta_mb=round(rss_hwm_mb() - base), per_batch_mb=round(batch * strlen / 2**20, 1), outcome=out, count=count(db, "T") if out == "ok" else "n/a")), flush=True)
    os._exit(0)
cfgs = [("arrow", 1000, 100_000, b) for b in (1000, 10_000, 50_000)] + [("pandas", 1000, 100_000, 10_000)] + \
       [("arrow", 100_000, 2000, b) for b in (10, 100, 1000, 2000)] + [("arrow", 100_000, 6000, 6000)]
for api, strlen, total, batch in cfgs:
    r = subprocess.run([os.path.join(HERE, "run.sh"), "p1e_rss.py", "child", api, str(strlen), str(total), str(batch)], capture_output=True, text=True, timeout=300)
    l = [x for x in r.stdout.splitlines() if x.startswith("RSS")]
    res(f"1e.rss.{api}.{strlen}B.batch{batch}", "OBSERVED", l[0][4:] if l else "no output: " + (r.stdout + r.stderr)[-300:].replace("\n", " "))
