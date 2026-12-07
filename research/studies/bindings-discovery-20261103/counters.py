#!/usr/bin/env python3
"""REMOVE WHEN: the discovery pass D-2/D-3 (BACKLOG-bindings.md, "Discovery pass") has run twice (dev pair and release wheels) and its findings are rows in the backlog.
counters.py: boundary-crossing counters shared by census.py (D-2) and profile_paths.py (D-3). Import after `import arcadedb` and after the first database exists.

NativeCounter  (wheel `arcadedb`, ctypes door). The door is the ctypes CDLL object arcadedb._native.lib._lib: every entry point (arcadedb_n_*, arcadedb_free, graal_*) is a
               ctypes function object fetched by attribute. The counter replaces every function object already cached on the CDLL by a plain wrapper, and swaps the CDLL's class for a
               subclass whose __getattr__ wraps the entry points that are looked up later (call(name, ...) does getattr(lib, name) per call). A crossing = one call of an entry point.
               Behaviour is unchanged (the wrapper passes *args through; argtypes/restype were set on the wrapped object before). Also counts ctypes.string_at (the reply memcpy,
               not a crossing, reported apart as memcpy). With timed=True the wrapper also sums perf_counter_ns inside each entry point (Java time + boundary).
JpypeCounter   (wheel `arcadedb-jvm`, JPype door). Python 3.12 sys.monitoring, event CALL, which fires for ANY callable (sys.setprofile c_call fires only for PyCFunction, and a JPype
               method object is not one). Counted: a call of a `_jpype._JMethod` (every Java method, static or instance), a call of a Java class (constructor, JArray, JString),
               and the conversions str/int/float/bool/len/list/tuple/bytes/bytearray/memoryview/iter/next/repr/hash/sorted whose first argument is a Java object (a JNI read each).
               Primitive wrappers (JInt(5) ...) are listed apart and not counted (no JNI call). The counter never changes what runs; the callback only increments a Counter.
LIMITS (JVM): crossings that Python does not issue as a CALL are invisible: attribute reads of Java fields, `jarray[i]`, `for x in java_iterable` (tp_iter/tp_iternext), `==`/`<`
               on Java objects, `with java_monitor`, Java-to-Python callbacks (proxies), and calls made from C (map(), sorted(key=...)). Calls through a name bound before the
               window are still counted (the event fires at the call site). The census is therefore a LOWER bound on the JVM wheel, an exact count of entry-point calls on native.
               With the instrument attached, every Python call pays one callback (a few x slower Python): wall_ms of a census row is for orientation only.
Both: counts are per measurement window (start()/stop()); calls outside a window are ignored."""
import builtins
import collections
import ctypes
import sys
import time

pn = time.perf_counter_ns


class NativeCounter:
    kind = "native"

    def __init__(self, timed=False):
        from arcadedb._native import lib

        self.lib = lib
        self.timed = timed
        self.on = False
        self.n = collections.Counter()  # entry point -> calls in the window
        self.ns = collections.Counter()  # entry point -> ns inside the call (timed only)
        self.memcpy = 0
        self.memcpy_ns = 0
        self.wrapped = []
        cdll = lib._load()
        me = self

        class _Counting(type(cdll)):
            def __getattr__(self, name):  # entry points not yet fetched when the counter attached
                fn = super().__getattr__(name)  # AttributeError for a missing symbol, as before
                w = me._wrap(name, fn)
                object.__setattr__(self, name, w)
                me.wrapped.append(name)
                return w

        for name, fn in list(vars(cdll).items()):
            if not name.startswith("_") and isinstance(fn, ctypes._CFuncPtr):
                object.__setattr__(cdll, name, self._wrap(name, fn))
                self.wrapped.append(name)
        cdll.__class__ = _Counting
        real = ctypes.string_at

        def string_at(*args, **kw):
            if not me.on:
                return real(*args, **kw)
            t = pn()
            try:
                return real(*args, **kw)
            finally:
                me.memcpy += 1
                me.memcpy_ns += pn() - t

        ctypes.string_at = string_at

    def _wrap(self, name, fn):
        n, ns, me = self.n, self.ns, self
        if self.timed:

            def w(*args):
                if not me.on:
                    return fn(*args)
                t = pn()
                try:
                    return fn(*args)
                finally:
                    ns[name] += pn() - t
                    n[name] += 1

        else:

            def w(*args):
                if me.on:
                    n[name] += 1
                return fn(*args)

        return w

    # window API shared with JpypeCounter
    def attach(self):
        pass

    def detach(self):
        pass

    def reset(self):
        self.n.clear()
        self.ns.clear()
        self.memcpy = 0
        self.memcpy_ns = 0

    def start(self):
        self.on = True

    def stop(self):
        self.on = False

    def crossings(self):
        return sum(self.n.values())

    def entries(self):
        return dict(self.n)

    def inside_ns(self):
        return sum(self.ns.values())


_CONV_NAMES = ("str", "int", "float", "bool", "len", "list", "tuple", "bytes", "bytearray", "memoryview", "iter", "next", "repr", "hash", "sorted")
_PRIM = frozenset(("JBoolean", "JByte", "JChar", "JShort", "JInt", "JLong", "JFloat", "JDouble"))


class JpypeCounter:
    kind = "jvm"
    TOOL = 3  # sys.monitoring tool ids: 0 debugger, 1 coverage, 2 profiler (cProfile), 5 optimizer; 3 is free

    def __init__(self, timed=False):
        import _jpype

        if not hasattr(sys, "monitoring"):
            raise RuntimeError("JpypeCounter needs Python 3.12+ (sys.monitoring)")
        self.timed = timed
        self.on = False
        self.n = collections.Counter()
        self.prim = collections.Counter()
        self.attached = False
        self.t_method = getattr(_jpype, "_JMethod")
        self.t_class = getattr(_jpype, "_JClass")
        self.t_obj = getattr(_jpype, "_JObject")
        bf = type(len)
        self.bf = bf
        self.conv = frozenset(getattr(builtins, nm) for nm in _CONV_NAMES)

    def _cb(self, code, offset, callee, arg0):
        if not self.on:
            return None
        try:
            t = type(callee)
            if t is self.t_method:
                owner = getattr(callee, "__self__", None)
                self.n["m:%s.%s" % (type(owner).__name__ if owner is not None else "static", getattr(callee, "__name__", "?"))] += 1
            elif isinstance(callee, self.t_class):
                nm = getattr(callee, "__name__", "?")
                if nm in _PRIM:
                    self.prim["p:" + nm] += 1
                else:
                    self.n["c:" + nm] += 1
            elif (t is type or t is self.bf) and callee in self.conv and isinstance(arg0, self.t_obj):
                self.n["v:" + callee.__name__] += 1
        except Exception:  # an exception escaping a monitoring callback would break the measured code
            pass
        return None

    def attach(self):
        mon = sys.monitoring
        if not self.attached:
            mon.use_tool_id(self.TOOL, "bindings-census")
            mon.register_callback(self.TOOL, mon.events.CALL, self._cb)
            self.attached = True
        mon.set_events(self.TOOL, mon.events.CALL)

    def detach(self):
        if self.attached:
            sys.monitoring.set_events(self.TOOL, 0)

    def reset(self):
        self.n.clear()
        self.prim.clear()

    def start(self):
        self.on = True

    def stop(self):
        self.on = False

    def crossings(self):
        return sum(self.n.values())

    def entries(self):
        return dict(self.n)

    def inside_ns(self):
        return 0  # not measurable on this door (see LIMITS and the async-profiler pass of D-3)

    memcpy = 0
    memcpy_ns = 0


def make_counter(kind, timed=False):
    return NativeCounter(timed) if kind == "native" else JpypeCounter(timed)


def selfcheck(a, kind, counter):
    """The counter must see a known crossing, or the census is blind: returns a list of problems (empty = ok). Call with the counter attached and a database open."""
    problems = []
    counter.reset()
    counter.start()
    if kind == "native":
        a._native.lib.diag()
    else:
        import jpype

        jpype.JClass("java.lang.System").currentTimeMillis()
        s = jpype.JClass("java.lang.String")("x")
        str(s)
    counter.stop()
    got = counter.crossings()
    need = 2 if kind == "native" else 3  # native: arcadedb_n_diag + arcadedb_free; JVM: static method + constructor + str() of a Java string
    if got < need:
        problems.append(f"selfcheck: {kind} counter saw {got} crossings of a known call, expected >= {need}: {counter.entries()}")
    return problems
