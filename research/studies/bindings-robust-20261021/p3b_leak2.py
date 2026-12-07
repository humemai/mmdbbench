# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 3b: is the Python-side growth per UDF call (a leak) or per query? Same total calls with 100k-row and 10k-row queries, a no-UDF control, a constant-return UDF, and the tracemalloc top lines.
import gc, tracemalloc, numpy as np, arcadedb_embedded as adb
from common import *
db = adb.create_database(fresh("p3b")); db.command("sql", "CREATE DOCUMENT TYPE T"); db.command("sql", "CREATE DOCUMENT TYPE S")
db.insert_columns("T", {"n": np.arange(100_000, dtype=np.int64)}); db.insert_columns("S", {"n": np.arange(10_000, dtype=np.int64)})
db.register_function("f", lambda x: x + 1); db.register_function("k", lambda x: 1); db.register_function("z", lambda: 1)
def grow(label, q, reps):
    db.query("sql", q).first(); db.query("sql", q).first(); gc.collect(); tracemalloc.start(); s0 = tracemalloc.take_snapshot(); c0, _ = tracemalloc.get_traced_memory()
    for _ in range(reps): db.query("sql", q).first()
    gc.collect(); c1, _ = tracemalloc.get_traced_memory(); s1 = tracemalloc.take_snapshot(); tracemalloc.stop()
    top = [f"{st.traceback[0].filename.split('/')[-1]}:{st.traceback[0].lineno} +{st.size_diff//1024}KB" for st in s1.compare_to(s0, "lineno")[:3]]
    res(f"3b.growth.{label}", "OBSERVED", f"python heap +{(c1-c0)//1024} KB over {reps} queries; top: {top}")
grow("udf_arg_100k_x10", "SELECT sum(f(n)) AS s FROM T", 10)
grow("udf_arg_10k_x100", "SELECT sum(f(n)) AS s FROM S", 100)
grow("udf_constant_return_100k_x10", "SELECT sum(k(n)) AS s FROM T", 10)
grow("udf_noargs_100k_x10", "SELECT sum(z()) AS s FROM T", 10)
grow("control_no_udf_100k_x10", "SELECT sum(n + 1) AS s FROM T", 10)
db.close()
