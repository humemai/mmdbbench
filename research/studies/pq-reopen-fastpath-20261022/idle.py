import os, resource, sys, time, json
import arcadedb_embedded as adb
path = sys.argv[1]
def files(): return {f: (os.path.getsize(os.path.join(r, f)), round(os.path.getmtime(os.path.join(r, f)))) for r, _, fs in os.walk(path) for f in fs if "vector" in f.lower() or "graph" in f.lower() or "pq" in f.lower()}
def cpu(): u = resource.getrusage(resource.RUSAGE_SELF); return u.ru_utime + u.ru_stime
f0 = files(); db = adb.open_database(path, jvm_kwargs={"heap_size": "4g"})
from arcadedb_embedded import to_java_float_array
import numpy as np
q = np.asarray(np.load(os.path.expanduser("~/bench-data/dense1m/sift_test.npy"), mmap_mode="r")[0], dtype=np.float32)
tq = time.perf_counter(); db.query("sql", "SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10, { efSearch: 100 })))", to_java_float_array(q)).to_list(); tq = time.perf_counter() - tq
c0 = cpu(); t0 = time.time()
time.sleep(25); c1 = cpu(); f1 = files()
changed = {k: (f0.get(k), v) for k, v in f1.items() if f0.get(k) != v}
print("\nIDLE " + json.dumps({"db": os.path.basename(path), "first_query_s": round(tq, 2), "cpu_s_in_25s_idle_after_first_query": round(c1 - c0, 2), "changed_files": changed}), flush=True)
db.close()
