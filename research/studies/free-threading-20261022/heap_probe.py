"""heap_probe.py: the measurement of test_registering_again_and_again_does_not_grow_the_python_heap for 2000, 4000, 8000 cycles (growth should stay flat if nothing leaks)."""
import gc, os, sys, tempfile, time, tracemalloc
import jpype
import arcadedb_embedded as arcadedb
tmp = tempfile.mkdtemp()
with arcadedb.create_database(os.path.join(tmp, "d")) as db:
    db.command("sql", "CREATE DOCUMENT TYPE Person")
    def settle():
        jpype.JClass("java.lang.System").gc(); time.sleep(0.3); gc.collect()
    def cycle(n):
        for _ in range(n):
            db.register_function("churn", lambda x: x, replace=True)
            h = db.on("after_create", lambda record: None, "Person"); h.remove()
        db.unregister_function("churn")
    cycle(300); settle()
    for n in (2000, 2000, 4000, 8000):
        tracemalloc.start()
        try:
            b, _ = tracemalloc.get_traced_memory(); cycle(n); settle(); a, _ = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        print(f"HEAP gil={sys._is_gil_enabled()} cycles={n} growth={a - b} bytes ({(a - b) / n:.0f} per cycle)", flush=True)
os._exit(0)
