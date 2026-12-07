# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 4b: the per-registration growth of callbacks.py comes from defining a new @JImplements class on every register. Compare: PR code (class per call) vs one module-level class (proposed fix).
import gc, tracemalloc, weakref, jpype, arcadedb_embedded as adb
from common import *
from arcadedb_embedded import callbacks
db = adb.create_database(fresh("p4b")); db.command("sql", "CREATE DOCUMENT TYPE A")
def growth(label, make, n=2000):
    for _ in range(300): make()
    gc.collect(); tracemalloc.start(); c0, _ = tracemalloc.get_traced_memory(); r0 = rss_mb()
    for _ in range(n): make()
    gc.collect(); c1, _ = tracemalloc.get_traced_memory(); tracemalloc.stop()
    res(f"4b.{label}", "OBSERVED", f"python heap +{(c1-c0)/1024:.0f} KB and RSS +{rss_mb()-r0:.0f} MB over {n} creations ({(c1-c0)/n:.0f} B each)")
growth("pr_event_proxy_per_registration", lambda: callbacks._event_callback("after_create", lambda r: None, db))
growth("pr_function_proxy_per_registration", lambda: callbacks._function_callback(lambda x: x, db))
@jpype.JImplements(callbacks._bridge_class("com.arcadedb.python.PythonRecordEvents$Callback"))
class _SharedListener:
    def __init__(self, fn, is_before, database_ref): self._fn, self._before, self._db = fn, is_before, database_ref
    @jpype.JOverride
    def call(self, record): return True
growth("fixed_module_level_class_with_state", lambda: _SharedListener(lambda r: None, False, weakref.ref(db)))
def reg_remove():
    h = db.on("after_create", lambda r: None, "A"); h.remove()
growth("pr_db_on_then_remove", reg_remove, 1000)
db.close()
