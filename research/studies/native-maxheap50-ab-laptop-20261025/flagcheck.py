#!/usr/bin/env python3
"""REMOVE WHEN: the native-maxheap50-ab-laptop study (README in this folder) is finished.
flagcheck.py: UNTIMED. One fresh process: create_database, then print the isolate's max heap (lib.diag()) and RSS. Isolate args come from ARCADEDB_NATIVE_ISOLATE_ARGS (set by flagcheck.sh).
An unknown flag makes graal_create_isolate fail (ignore_unrecognized_args = 0 in lib.py): the process prints FAIL and exits 1."""
import json, os, sys, tempfile, shutil
d = tempfile.mkdtemp(prefix="flagcheck-", dir=os.environ.get("BENCH_WORK", "/tmp"))
try:
    import arcadedb_embedded as adb
    db = adb.create_database(os.path.join(d, "db"))
    from arcadedb_embedded._native import lib as L
    dg = L.diag()
    rss = next(int(l.split()[1]) / 1024 for l in open("/proc/self/status") if l.startswith("VmRSS:"))
    print("RESULT", json.dumps({"args": os.environ.get("ARCADEDB_NATIVE_ISOLATE_ARGS", ""), "max_heap": dg.get("max_heap") or dg.get("maxHeap"), "diag_keys": sorted(dg), "rss_mib": round(rss, 1)}))
    db.close()
except Exception as e:
    print("FAIL", type(e).__name__, str(e)[:300]); sys.exit(1)
finally:
    shutil.rmtree(d, ignore_errors=True)
