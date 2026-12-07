"""first_calls_race.py THREADS MODE: JPype and a JDK only. THREADS threads wait at a barrier and then make their first Java calls at once.

The JVM is started on the main thread before the threads exist, so this does not exercise startJVM.

MODE
  targeted  one race per entry of PAIRS, in one process: thread 0 creates the Python wrapper of the parameter class of a method (jpype.JClass(param)),
            the other threads call that method with a plain Python argument at the same moment. Every entry is a fresh class, so each is one try.
            The crash this looks for is in JPClass::getHints(): see README.
  mixed     the generic first-start shape (what the ArcadeDB bindings do on the first call): every thread loads classes, converts str/list/dict/Path
            arguments, builds collections, and registers a proxy, for classes nobody has used yet. One try per process.
Exit status: 0 clean, 1 Python exception outside the expected TypeError, a signal (-11) if the JVM or the extension crashed. Ends with os._exit
because JPype hangs at exit after a non-main thread used Java (jpype#1169).
"""
import os, pathlib, sys, threading, faulthandler
import jpype
from jpype import JClass, JImplements, JOverride

faulthandler.enable()
if os.environ.get("DUMP_TB_S"): faulthandler.dump_traceback_later(int(os.environ["DUMP_TB_S"]), exit=False)  # hang evidence: all Python thread stacks, set by run_matrix.sh
n = int(sys.argv[1]); mode = sys.argv[2]
jpype.startJVM()

# (class that declares the method, method, class of its parameter, Python argument that reaches the class-hints conversion)
PAIRS = [
    ("java.util.Collections", "unmodifiableMap", "java.util.Map", {"a": 1}),
    ("java.util.Collections", "unmodifiableList", "java.util.List", [1, 2]),
    ("java.util.Collections", "unmodifiableSet", "java.util.Set", {1, 2}),
    ("java.util.Collections", "unmodifiableCollection", "java.util.Collection", [1]),
    ("java.util.Collections", "unmodifiableSortedSet", "java.util.SortedSet", [1]),
    ("java.util.Collections", "unmodifiableSortedMap", "java.util.SortedMap", {"a": 1}),
    ("java.util.Collections", "unmodifiableNavigableMap", "java.util.NavigableMap", {"a": 1}),
    ("java.util.Collections", "unmodifiableNavigableSet", "java.util.NavigableSet", [1]),
    ("java.util.Collections", "synchronizedMap", "java.util.Map", {"a": 1}),
    ("java.nio.file.Files", "exists", "java.nio.file.Path", "/tmp"),
    ("java.nio.file.Files", "isDirectory", "java.nio.file.Path", pathlib.Path("/tmp")),
    ("java.nio.file.Files", "size", "java.nio.file.Path", "/etc/hostname"),
    ("java.lang.String", "join", "java.lang.Iterable", ["a", "b"]),
    ("java.util.Objects", "toString", "java.lang.Object", 1),
    ("java.time.Duration", "between", "java.time.temporal.Temporal", 1),
    ("java.time.Instant", "from_", "java.time.temporal.TemporalAccessor", 1),
    ("java.time.LocalDate", "from_", "java.time.temporal.TemporalAccessor", 1),
    ("java.util.Arrays", "stream", "java.lang.Object", 1),
    ("java.util.concurrent.Executors", "callable", "java.lang.Runnable", lambda: None),
    ("java.util.concurrent.CompletableFuture", "runAsync", "java.lang.Runnable", lambda: None),
    ("java.util.concurrent.CompletableFuture", "supplyAsync", "java.util.function.Supplier", lambda: 1),
    ("java.util.Optional", "ofNullable", "java.lang.Object", "x"),
    ("java.util.Comparator", "comparing", "java.util.function.Function", lambda x: x),
    ("java.util.Map", "copyOf", "java.util.Map", {"a": 1}),
    ("java.util.List", "copyOf", "java.util.Collection", [1]),
    ("java.util.Set", "copyOf", "java.util.Collection", [1]),
    ("java.io.File", "createTempFile", "java.io.File", "x"),
    ("java.nio.file.Paths", "get", "java.net.URI", "file:///tmp"),
    ("java.nio.file.Path", "of", "java.lang.String", "/tmp"),
    ("java.lang.System", "lineSeparator", "java.lang.String", "x"),
    ("java.util.regex.Pattern", "matches", "java.lang.CharSequence", "x"),
    ("java.util.stream.Collectors", "toMap", "java.util.function.Function", lambda x: x),
]

errors = []
barrier = threading.Barrier(n)

def tolerate(fn, *args):
    try:
        return fn(*args)
    except (TypeError, jpype.JException, AttributeError, ValueError):
        return None  # a wrong overload is fine here; only a crash or another exception counts

def targeted(tid):
    for i, (decl, meth, param, arg) in enumerate(PAIRS):
        barrier.wait()
        if tid == 0:
            print("PAIR", i, param, flush=True)
        try:
            if tid == 0:
                JClass(param)
            else:
                m = getattr(JClass(decl), meth)
                tolerate(m, arg) if meth not in ("between",) else tolerate(m, arg, arg)
        except BaseException as e:
            errors.append((tid, decl, meth, repr(e)))

def mixed(tid):
    barrier.wait()
    try:
        ArrayList = JClass("java.util.ArrayList"); HashMap = JClass("java.util.HashMap"); File = JClass("java.io.File")
        Paths = JClass("java.nio.file.Paths"); Files = JClass("java.nio.file.Files"); Collections = JClass("java.util.Collections")
        JString = JClass("java.lang.String"); Integer = JClass("java.lang.Integer"); Thread = JClass("java.lang.Thread")
        for i in range(20):
            lst = ArrayList(); lst.add(JString("v%d" % i)); lst.add(Integer(i))
            m = HashMap(); m.put("k", i); m.putAll({"a": 1, "b": 2})
            tolerate(Collections.unmodifiableList, [1, 2, 3]); tolerate(Collections.unmodifiableMap, {"a": 1})
            p = Paths.get("/tmp", "x%d" % tid); tolerate(Files.exists, pathlib.Path("/tmp")); tolerate(Files.exists, "/tmp")
            f = File("/tmp/x%d" % tid); f.getName(); str(f.toPath())
            tolerate(JString.join, ",", ["a", "b"]); JString.format("%s-%d", "x", i)
            t = Thread(lambda: None); t.setDaemon(True)
        @JImplements("java.lang.Runnable")
        class R:
            @JOverride
            def run(self):
                pass
        Thread(R()).setDaemon(True)
    except BaseException as e:
        errors.append((tid, repr(e)))

ts = [threading.Thread(target=targeted if mode == "targeted" else mixed, args=(t,)) for t in range(n)]
[t.start() for t in ts]; [t.join() for t in ts]
print("FIRST_CALLS", "ERRORS" if errors else "OK", len(errors), errors[:3], flush=True)
os._exit(1 if errors else 0)
