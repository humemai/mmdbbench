# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 2c: peak RSS (VmHWM delta) of the four materializers on a 1M-row result (id long, s str, x double, ni nullable long). Parent: plain python.
import sys, os, subprocess
from common import *
if len(sys.argv) > 1 and sys.argv[1] == "child":
    import arcadedb_embedded as adb, pyarrow as pa
    mode = sys.argv[2]; path = os.path.join(SCRATCH, "2c")
    if mode == "build":
        db = adb.create_database(fresh("2c")); db.command("sql", "CREATE DOCUMENT TYPE T")
        N = 1_000_000
        db.insert_arrow("T", pa.table({"id": pa.array(range(N), pa.int64()), "s": pa.array([f"s{i:08d}" for i in range(N)]),
            "x": pa.array([i * 0.5 for i in range(N)]), "ni": pa.array([None if i % 10 == 0 else i for i in range(N)], pa.int64())}), batch_size=50_000)
        db.close(); print("BUILT", flush=True); os._exit(0)
    db = adb.open_database(path); rs = db.query("sql", "SELECT FROM T")
    import gc; gc.collect(); open("/proc/self/clear_refs", "w").write("5"); base = rss_mb()
    bs = int(sys.argv[3]) if len(sys.argv) > 3 else 25_000
    x = {"to_arrow": lambda: rs.to_arrow(batch_size=bs), "to_polars": lambda: rs.to_polars(batch_size=bs), "to_dataframe": lambda: rs.to_dataframe(),
         "to_columns": lambda: rs.to_columns(batch_size=bs), "to_list": lambda: rs.to_list()}[mode]()
    held = rss_mb()
    print("RSS " + str(dict(method=mode, batch=bs, base_mb=round(base), peak_delta_mb=round(rss_hwm_mb() - base), held_delta_mb=round(held - base))), flush=True); os._exit(0)
r = subprocess.run([os.path.join(HERE, "run.sh"), "p2c_rss.py", "child", "build"], capture_output=True, text=True, timeout=600)
assert "BUILT" in r.stdout, r.stdout[-500:] + r.stderr[-500:]
for mode, bs in (("to_arrow", 25000), ("to_arrow", 100000), ("to_polars", 25000), ("to_dataframe", 25000), ("to_columns", 25000), ("to_list", 25000)):
    r = subprocess.run([os.path.join(HERE, "run.sh"), "p2c_rss.py", "child", mode, str(bs)], capture_output=True, text=True, timeout=600)
    l = [x for x in r.stdout.splitlines() if x.startswith("RSS")]
    res(f"2c.rss1M.{mode}.batch{bs}", "OBSERVED", l[0][4:] if l else "failed: " + (r.stdout + r.stderr)[-300:].replace("\n", " "))
import shutil; shutil.rmtree(os.path.join(SCRATCH, "2c"), ignore_errors=True)
