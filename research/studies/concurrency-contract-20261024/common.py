"""Shared helpers for the concurrency-contract probes. BUILD=jvm|native selects the wheel; the probes never filter stderr."""
import json, os, random, shutil, sys, threading, time, zlib

BUILD = os.environ["BUILD"]  # jvm | native
HOME = os.path.expanduser("~")
WORK = os.environ.get("PROBE_WORK", f"{HOME}/build-scratch/concurrency-20261024/work")
# keep the heaps small and identical in intent so two jobs plus child processes fit the quiet_build memory cap
os.environ.setdefault("ARCADEDB_NATIVE_ISOLATE_ARGS", "-Xmx2g")
JVM_KW = {"heap_size": "2g"}


def get_ab():
    return __import__("arcadedb_embedded" if BUILD == "jvm" else "arcadedb_native")


ab = get_ab()


def create(path):
    return ab.create_database(path, jvm_kwargs=JVM_KW) if BUILD == "jvm" else ab.create_database(path)


def open_db(path, read_only=False):
    import inspect
    kw = {"read_only": True} if read_only else {}
    if read_only and "read_only" not in inspect.signature(ab.open_database).parameters:
        raise NotImplementedError("open_database(read_only=) is not in this wheel")
    if BUILD == "jvm":
        return ab.open_database(path, jvm_kwargs=JVM_KW, **kw)
    return ab.open_database(path, **kw)


def runtime_started():
    if BUILD == "jvm":
        import jpype
        return bool(jpype.isJVMStarted())
    import arcadedb_native._native.lib as L
    return L._lib is not None


def runtime_name():
    """The build of the running runtime; call after the first create/open."""
    if BUILD == "jvm":
        import jpype
        s = jpype.java.lang.System
        return f"{s.getProperty('java.vm.name')} {s.getProperty('java.version')} ({s.getProperty('java.vm.vendor')})"
    return f"native isolate: {ab.NATIVE_IMAGE}"


def workdir(name):
    p = os.path.join(WORK, f"{BUILD}-{name}-{os.getpid()}")
    shutil.rmtree(p, ignore_errors=True)
    os.makedirs(p)
    return p


def gil_enabled():
    f = getattr(sys, "_is_gil_enabled", None)
    return bool(f()) if f else True


def L(*a, **k):
    """One protocol line on its own line: the engine log writes without a trailing newline and would glue itself to ours."""
    sys.stdout.write("\n" + " ".join(str(x) for x in a) + "\n"); sys.stdout.flush()


def emit(probe, ok, **detail):
    row = {"probe": probe, "build": BUILD, "runtime": runtime_name() if runtime_started() else "not started",
           "wheel": getattr(ab, "__version__", "?"), "python": sys.version.split()[0], "gil": gil_enabled(),
           "ok": bool(ok), **detail}
    L("RESULT " + json.dumps(row, default=str))


def watchdog(seconds, probe):
    """A hang is a result: emit it and leave nonzero (the runner counts it)."""
    def fire():
        L("RESULT " + json.dumps({"probe": probe, "build": BUILD, "ok": False, "hang": True,
                                  "detail": f"no completion after {seconds}s"}))
        import faulthandler
        faulthandler.dump_traceback(all_threads=True)
        sys.stdout.flush(); sys.stderr.flush()
        os._exit(3)
    t = threading.Timer(seconds, fire); t.daemon = True; t.start()
    return t


MARKS = ("ConcurrentModificationException", "NeedRetryException", "LockTimeoutException")


def conflict_kind(e):
    """Java type name of a documented retryable conflict found anywhere in the cause chain, else None."""
    seen = 0
    while e is not None and seen < 10:
        s = f"{type(e).__name__}: {e}"
        for m in MARKS:
            if m in s:
                return m
        e = e.__cause__ or e.__context__
        seen += 1
    return None


def exc_summary(e):
    return f"{type(e).__name__}: {str(e)[:300]}"


def crc(k, p):
    return zlib.crc32(f"{k}:{p}".encode())


class Stats:
    def __init__(self):
        self.lock = threading.Lock(); self.c = {}
    def add(self, key, n=1):
        with self.lock:
            self.c[key] = self.c.get(key, 0) + n


def retry_tx(db, fn, stats=None, attempts=60, isolation=None):
    """Our own helper (docs/concurrency.md): run fn() in a transaction; retry ONLY documented retryable conflicts."""
    for i in range(attempts):
        try:
            if isolation:   # BEGIN ISOLATION <level> is SQL; end it with commit/rollback, not with db.transaction()
                db.command("sql", f"BEGIN ISOLATION {isolation}")
                try:
                    r = fn(); db.commit(); return r
                except BaseException:
                    if db.is_transaction_active(): db.rollback()
                    raise
            with db.transaction():
                return fn()
        except Exception as e:
            kind = conflict_kind(e)
            if kind is None:
                raise
            if stats is not None:
                stats.add("conflict:" + kind)
            time.sleep(random.random() * min(0.1, 0.002 * 2 ** min(i, 6)))
    raise RuntimeError("retry budget exhausted")


def schema_item(db):
    db.command("sql", "CREATE DOCUMENT TYPE Item")
    db.command("sql", "CREATE PROPERTY Item.k LONG")
    db.command("sql", "CREATE INDEX ON Item (k) UNIQUE")


def insert_item(db, k, p, b=0, n=0):
    db.command("sql", "INSERT INTO Item SET k = ?, p = ?, crc = ?, b = ?, n = ?", k, p, crc(k, p), b, n)


def scalar(db, sql, *a):
    return list(db.query("sql", sql, *a).to_list()[0].values())[0]


def check_database(db):
    return db.command("sql", "CHECK DATABASE").to_list()   # a command, not a query: CHECK DATABASE is not idempotent
