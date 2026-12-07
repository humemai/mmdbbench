"""proxy_heap.py KIND [CYCLES...]: JPype and a JDK only. Python heap growth per cycle of: make a Python object that Java holds through a proxy, hand it to Java, let Java drop it.

KIND
  impl    an instance of a @JImplements("java.lang.Runnable") class is added to a java.util.ArrayList and the list is cleared (register/remove).
  lambda  a Python lambda becomes a functional-interface proxy through java.lang.Thread(Runnable) and is dropped (the repro of jpype#1502).
After each batch of cycles: System.gc(), sleep 0.3 s, gc.collect(), then tracemalloc's traced memory (Python allocations only) is compared with before the batch.
alive = proxy-owning Python objects still alive after the settle (counted with weakref.finalize), the direct sign of a leak. Prints one HEAP line per batch.
"""
import faulthandler, gc, os, sys, threading, time, tracemalloc
if os.environ.get("DUMP_TB_S"): faulthandler.dump_traceback_later(int(os.environ["DUMP_TB_S"]), exit=False)  # hang evidence: all Python thread stacks, set by pipeline_master.sh
import jpype
from jpype import JClass, JImplements, JOverride
jpype.startJVM()
kind = sys.argv[1]; batches = [int(x) for x in sys.argv[2:]] or [2000, 2000, 4000, 8000]
System = JClass("java.lang.System"); ArrayList = JClass("java.util.ArrayList"); Thread = JClass("java.lang.Thread")
import weakref
# alive counter: two deques (append is atomic and re-entrant). A threading.Lock here self-deadlocked on master, 3.14t, PYTHON_GIL=0 (2026-10-23, logs/raw/heap-master-3.14t-nogil-impl-*.out):
# a weakref.finalize callback ran on the thread that already held the lock inside track().
import collections
_created = collections.deque(); _died = collections.deque()
class _Alive:
    def __getitem__(self, _): return len(_created) - len(_died)
alive = _Alive()
def track(obj):
    _created.append(1)
    weakref.finalize(obj, _dead)
def _dead():
    _died.append(1)

@JImplements("java.lang.Runnable")
class R:
    def __init__(self):
        track(self)
    @JOverride
    def run(self):
        pass

class Fn:  # the callable behind a lambda proxy; counted the same way
    def __init__(self):
        track(self)
    def __call__(self):
        pass

lst = ArrayList()
def cycle(n):
    for _ in range(n):
        if kind == "impl":
            lst.add(R()); lst.clear()
        else:
            Thread(Fn())   # dropped at once; the Thread object is garbage for the JVM
def settle():
    System.gc(); time.sleep(float(os.environ.get('SETTLE_S', '0.3'))); gc.collect(); System.gc(); time.sleep(float(os.environ.get('SETTLE_S', '0.3'))); gc.collect()
cycle(300); settle()
for n in batches:
    tracemalloc.start()
    try:
        b, _ = tracemalloc.get_traced_memory(); a0 = alive[0]; cycle(n); settle(); a, _ = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    print(f"HEAP kind={kind} py={sys.version.split()[0]} gil={sys._is_gil_enabled()} jpype={jpype.__version__} cycles={n} growth={a - b} bytes ({(a - b) / n:.0f} per cycle) alive_before={a0} alive_after={alive[0]}", flush=True)
import os; os._exit(0)
