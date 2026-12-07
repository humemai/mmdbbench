"""Heap-default robustness probe, run inside a container. Modes: info | pressure | conc.
Prints one line per event: T=<s> <tag> key=value ... Flushes every line so a kernel OOM-kill leaves the trail."""
import argparse, os, sys, threading, time, json, tempfile, shutil

ap = argparse.ArgumentParser()
ap.add_argument("--mode", required=True)
ap.add_argument("--heap", default=None, help="heap_size for start_jvm; omit for the #420 default")
ap.add_argument("--hold-mb", type=int, default=0, help="Python-side bytes held (the 'other half' user)")
ap.add_argument("--fill", type=float, default=0.0, help="pressure: fill the Java heap to this share of max with held byte[]")
ap.add_argument("--docs", type=int, default=3000, help="pressure: 192 KB docs to ingest")
ap.add_argument("--dur", type=int, default=120, help="conc: seconds")
ap.add_argument("--threads", type=int, default=8)
ap.add_argument("--tag", default="p")
a = ap.parse_args()
T0 = time.time()

def log(tag, **kw):
    print(f"T={time.time()-T0:7.1f} {a.tag}:{tag} " + " ".join(f"{k}={v}" for k, v in kw.items()), flush=True)

def rd(path):
    try:
        return open(path).read().strip()
    except Exception:
        return None

def mem():
    st = {l.split(":")[0]: l.split(":")[1].strip() for l in open("/proc/self/status") if l.startswith(("VmRSS", "VmHWM"))}
    mb = lambda s: int(s.split()[0]) // 1024
    cur, peak, lim = rd("/sys/fs/cgroup/memory.current"), rd("/sys/fs/cgroup/memory.peak"), rd("/sys/fs/cgroup/memory.max")
    ev = rd("/sys/fs/cgroup/memory.events") or ""
    return dict(rss=mb(st["VmRSS"]), rss_peak=mb(st["VmHWM"]),
                cg_cur=int(cur) // 2**20 if cur else None, cg_peak=int(peak) // 2**20 if peak else None,
                cg_limit=(int(lim) // 2**20 if lim and lim != "max" else lim),
                oom=" ".join(x.replace(" ", "=") for x in ev.splitlines() if x.startswith(("oom", "high", "max"))))

from arcadedb_embedded.jvm import start_jvm
start_jvm(heap_size=a.heap) if a.heap else start_jvm()
import jpype
from jpype import JClass
RT = JClass("java.lang.Runtime").getRuntime()
def heap():
    mx, tot, fr = RT.maxMemory(), RT.totalMemory(), RT.freeMemory()
    return dict(heap_max_mb=mx // 2**20, heap_committed_mb=tot // 2**20, heap_used_mb=(tot - fr) // 2**20)
GC = JClass("com.arcadedb.GlobalConfiguration")
log("start", host_cpus=os.cpu_count(), **heap(), maxPageRAM_mb=GC.MAX_PAGE_RAM.getValueAsLong(),
    host_mem_mb=int(next(l for l in open("/proc/meminfo") if l.startswith("MemTotal")).split()[1]) // 1024, **mem())

if a.mode == "info":
    sys.exit(0)

import arcadedb_embedded as arcadedb
tmp = tempfile.mkdtemp(prefix="hp-", dir="/work")
stop = threading.Event()
def sampler():
    while not stop.wait(5):
        log("sample", **heap(), **mem())
threading.Thread(target=sampler, daemon=True).start()
hold = []
if a.hold_mb:
    hold.append(b"\x01" * (a.hold_mb << 20))
    log("py_hold", mb=a.hold_mb, **mem())
db = arcadedb.create_database(os.path.join(tmp, "db"))
try:
    if a.mode == "pressure":
        db.schema.create_document_type("Doc")
        base = os.urandom(96 * 1024).hex()
        t = time.time()
        for i in range(0, a.docs, 50):
            with db.transaction():
                for j in range(i, min(i + 50, a.docs)):
                    db.new_document("Doc").set("id", j).set("payload", f"{j:08d}" + base).save()
            if (i // 50) % 10 == 0:
                log("ingest", docs=i + 50, **heap(), **mem())
        log("ingest_done", docs=a.docs, secs=round(time.time() - t, 1), **heap(), **mem())
        if a.fill:
            chunks = []
            B = jpype.JArray(jpype.JByte)
            while True:
                h = heap()
                if h["heap_used_mb"] >= a.fill * h["heap_max_mb"]:
                    break
                chunks.append(B(64 << 20))
            log("filled", chunks=len(chunks), **heap(), **mem())
        log("big_query_start", **heap(), **mem())
        rs = db.query("sql", "SELECT list(payload) AS l FROM Doc")
        rows = rs.to_list()
        log("big_query_ok", rows=len(rows), **heap(), **mem())
    elif a.mode == "conc":
        db.schema.create_document_type("Doc")
        db.command("sql", "CREATE PROPERTY Doc.id LONG")
        db.command("sql", "CREATE INDEX ON Doc (id) NOTUNIQUE")
        cnt = dict(ins=0, qry=0, retry=0, err=0)
        errs = []
        lock = threading.Lock()
        end = time.time() + a.dur
        pay = "x" * 4096
        def work(tid):
            n = 0
            while time.time() < end:
                try:
                    for _ in range(3):
                        try:
                            with db.transaction():
                                for _ in range(20):
                                    db.new_document("Doc").set("id", tid * 10**9 + n).set("payload", pay + str(n)).save()
                                    n += 1
                            break
                        except Exception as e:
                            if "Concurrent" in type(e).__name__ or "Concurrent" in str(e):
                                with lock: cnt["retry"] += 1
                            else:
                                raise
                    with lock: cnt["ins"] += 20
                    for _ in range(5):
                        k = tid * 10**9 + (n // 2)
                        r = db.query("sql", "SELECT count(*) AS c FROM Doc WHERE id >= ? AND id < ?", k, k + 50).to_list()
                    r = db.query("sql", "SELECT count(*) AS c FROM Doc").to_list()
                    with lock: cnt["qry"] += 6
                except BaseException as e:
                    with lock:
                        cnt["err"] += 1
                        errs.append(f"{type(e).__name__}: {str(e)[:200]}")
                    time.sleep(0.2)
        ths = [threading.Thread(target=work, args=(i,)) for i in range(a.threads)]
        [t.start() for t in ths]; [t.join() for t in ths]
        log("conc_done", **cnt, first_errors=json.dumps(errs[:3]), **heap(), **mem())
except BaseException as e:
    log("EXCEPTION", type=f"{type(e).__module__}.{type(e).__name__}", msg=str(e)[:300].replace("\n", " "),
        java_oom=("OutOfMemoryError" in repr(type(e)) or "OutOfMemoryError" in str(e)), **heap(), **mem())
    sys.exit(3)
finally:
    stop.set()
    try: db.close()
    except BaseException: pass
    shutil.rmtree(tmp, ignore_errors=True)
log("end", **mem())
