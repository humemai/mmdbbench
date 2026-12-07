"""REMOVE WHEN: the native-maxheap50-ab-laptop study (README in this folder) is finished.
Native-image copy of ../../heap-default-robustness-20261022/probe.py, run inside a container. Modes: info | pressure | conc. Prints one line per event: T=<s> <tag> key=value ... Flushes every line so a kernel OOM-kill leaves the trail.
Differences from the JVM probe: no JPype, no heap fill with Java byte[] (there is no Java object to hold from Python); the pressure comes from the size of the big result alone (--docs 192 KB documents, then SELECT list(payload) FROM Doc,
the result is serialized across the FFI). The isolate's max heap is read from lib.diag()["max_heap"]; the heap flag arrives in ARCADEDB_NATIVE_ISOLATE_ARGS (run.sh ISO=...)."""
import argparse, os, sys, threading, time, json, tempfile, shutil

ap = argparse.ArgumentParser()
ap.add_argument("--mode", required=True)
ap.add_argument("--hold-mb", type=int, default=0, help="Python-side bytes held (the 'other half' user)")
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

import arcadedb_native as arcadedb
from arcadedb_native._native import lib as L
tmp = tempfile.mkdtemp(prefix="hp-", dir="/work")
hold = []
if a.hold_mb:
    hold.append(b"\x01" * (a.hold_mb << 20))
    log("py_hold", mb=a.hold_mb, **mem())
db = arcadedb.create_database(os.path.join(tmp, "db"))   # creates the isolate, so the max heap is known from here on
dg = L.diag()
log("start", host_cpus=os.cpu_count(), iso_args=repr(os.environ.get("ARCADEDB_NATIVE_ISOLATE_ARGS", "")), heap_max_mb=dg["max_heap"] // 2**20,
    host_mem_mb=int(next(l for l in open("/proc/meminfo") if l.startswith("MemTotal")).split()[1]) // 1024, **mem())
if a.mode == "info":
    db.close(); shutil.rmtree(tmp, ignore_errors=True); sys.exit(0)
stop = threading.Event()
def sampler():
    while not stop.wait(5):
        log("sample", **mem())
threading.Thread(target=sampler, daemon=True).start()
try:
    if a.mode == "pressure":
        db.command("sql", "CREATE DOCUMENT TYPE Doc").close()
        base = os.urandom(96 * 1024).hex()
        t = time.time()
        for i in range(0, a.docs, 50):
            with db.transaction():
                for j in range(i, min(i + 50, a.docs)):
                    db.new_document("Doc").set("id", j).set("payload", f"{j:08d}" + base).save()
            if (i // 50) % 10 == 0:
                log("ingest", docs=i + 50, **mem())
        log("ingest_done", docs=a.docs, secs=round(time.time() - t, 1), **mem())
        log("big_query_start", **mem())
        rs = db.query("sql", "SELECT list(payload) AS l FROM Doc")
        rows = rs.to_list()
        log("big_query_ok", rows=len(rows), chars=len(rows[0]["l"]) if rows and rows[0].get("l") is not None else None, **mem())
        # recovery check: the process must still answer a small query after the (possible) Java OOM above
        log("after_ok", count=db.query("sql", "SELECT count(*) AS c FROM Doc").to_list()[0]["c"], **mem())
    elif a.mode == "conc":
        db.command("sql", "CREATE DOCUMENT TYPE Doc").close()
        db.command("sql", "CREATE PROPERTY Doc.id LONG").close()
        db.command("sql", "CREATE INDEX ON Doc (id) NOTUNIQUE").close()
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
        log("conc_done", **cnt, first_errors=json.dumps(errs[:3]), **mem())
except BaseException as e:
    log("EXCEPTION", type=f"{type(e).__module__}.{type(e).__name__}", msg=str(e)[:300].replace("\n", " "),
        java_oom=("OutOfMemoryError" in repr(type(e)) or "OutOfMemoryError" in str(e) or "heap" in str(e).lower()), **mem())
    sys.exit(3)
finally:
    stop.set()
    try: db.close()
    except BaseException: pass
    shutil.rmtree(tmp, ignore_errors=True)
log("end", **mem())
