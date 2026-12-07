import os, sys, tempfile, shutil, logging, threading, glob
logging.basicConfig(level=logging.DEBUG)
import arcadedb_embedded as adb, jpype
d = tempfile.mkdtemp(prefix="p1_", dir=os.environ["AUD"])
db = adb.create_database(os.path.join(d, "db"))
J = jpype.JClass
mx = J("java.lang.management.ManagementFactory")
print("ARGS", list(map(str, mx.getRuntimeMXBean().getInputArguments())))
rt = J("java.lang.Runtime")
print("CPUS", rt.getRuntime().availableProcessors(), "MAXHEAP_MB", rt.getRuntime().maxMemory()//2**20)
print("FJ", J("java.util.concurrent.ForkJoinPool").commonPool().getParallelism())
print("GC", [str(b.getName()) for b in mx.getGarbageCollectorMXBeans()])
print("VER", str(J("java.lang.System").getProperty("java.version")), str(J("java.lang.System").getProperty("java.vm.name")))
print("TMP", str(J("java.lang.System").getProperty("java.io.tmpdir")))
print("MODS", sorted(str(m.getName()) for m in J("java.lang.ModuleLayer").boot().modules() if str(m.getName()).startswith("jdk.incubator")))
G = J("com.arcadedb.GlobalConfiguration")
for k in ["PROFILE","TX_WAL_FLUSH","ASYNC_WORKER_THREADS","ASYNC_OPERATIONS_QUEUE_IMPL","ASYNC_OPERATIONS_QUEUE_SIZE","ASYNC_BACK_PRESSURE","ASYNC_TX_BATCH_SIZE","MAX_PAGE_RAM","TX_RETRIES","FREE_PAGE_RAM","SQL_STATEMENT_CACHE","COMMAND_CACHE" ,"INITIAL_PAGE_CACHE_SIZE","TYPE_DEFAULT_BUCKETS","QUERY_MAX_HEAP_ELEMENTS_ALLOWED_PER_OP","TX_WAL_FILES","TX_WAL_MAX_FILE_SIZE","HA_ENABLED","SERVER_METRICS","POSTGRES_DEBUG","DATE_FORMAT"]:
    try:
        v = G.valueOf(k); print("CFG", k, str(v.getValue()), "default=", str(v.getDefValue()))
    except Exception as e: print("CFG", k, "n/a")
print("THREADS", sorted({str(t.getName()) for t in J("java.lang.Thread").getAllStackTraces().keySet()}))
print("PYTHREADS", [t.name for t in threading.enumerate()])
print("FDS", len(os.listdir("/proc/self/fd")))
print("CWD_ENTRIES", sorted(os.listdir(".")))
db.close()
print("DONE")
