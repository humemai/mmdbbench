#!/usr/bin/env python3
"""ts_doc ingest probe: mirrors benchmarks/experiments/l4_tsbs.py ArcadeTS (create_database, CREATE DOCUMENT TYPE Point,
UNIQUE (host, ts) index, db.insert_many(commit_every=10_000)) over the TSBS corpus (first N lines), with
-XX:NativeMemoryTracking=summary and a sampler thread (cgroup memory.stat, NMT categories via the in-process DiagnosticCommand MBean,
direct/mapped buffer pools, heap) every SAMPLE_S seconds. Output: one JSONL file."""
import argparse, json, os, pickle, re, sys, threading, time

ap = argparse.ArgumentParser()
ap.add_argument("--lp", required=True); ap.add_argument("--limit", type=int, required=True)
ap.add_argument("--heap", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--cache", default=""); ap.add_argument("--sample-s", type=float, default=3.0)
ap.add_argument("--jvm-arg", action="append", default=[]); ap.add_argument("--idle-s", type=float, default=30.0)
ap.add_argument("--no-nmt", action="store_true"); ap.add_argument("--mode", default="insert_many")
a = ap.parse_args()

def parse_lp(path, limit):  # copy of l4_tsbs.parse_lp (shared host/stamp/number objects)
    pts, hosts, stamps, nums = [], {}, {}, {}
    def num(s):
        v = nums.get(s)
        if v is None: v = nums[s] = float(s.rstrip("i"))
        return v
    with open(path) as f:
        for i, line in enumerate(f):
            if limit and i >= limit: break
            try:
                head, fields, ts = line.rsplit(" ", 2)
                host = head.split("hostname=", 1)[1].split(",", 1)[0]
                host = hosts.setdefault(host, host)
                fd = dict(kv.split("=") for kv in fields.split(","))
                t = stamps.get(ts)
                if t is None: t = stamps[ts] = int(ts) // 1_000_000_000
                pts.append((host, t, num(fd["usage_user"]), num(fd["usage_system"]), num(fd["usage_idle"])))
            except Exception: continue
    return pts

out = open(a.out, "w", buffering=1)
def emit(**k): out.write(json.dumps(k) + "\n")
T0 = time.time()
def rss_anon():
    d = {}
    for l in open("/proc/self/status"):
        if l.startswith(("VmRSS", "RssAnon", "RssFile", "RssShmem", "VmHWM")): k, v = l.split(":"); d[k] = int(v.split()[0]) // 1024
    return d
def cg():
    d = {}
    try:
        for l in open("/sys/fs/cgroup/memory.stat"):
            k, v = l.split()
            if k in ("anon", "file", "shmem", "file_mapped", "kernel", "slab", "sock", "percpu"): d[k] = int(v) // 2**20
        d["current"] = int(open("/sys/fs/cgroup/memory.current").read()) // 2**20
        d["peak"] = int(open("/sys/fs/cgroup/memory.peak").read()) // 2**20
    except Exception as e: d["err"] = str(e)
    return d

pk = a.cache
if pk and os.path.exists(pk):
    pts = pickle.load(open(pk, "rb")); emit(ev="corpus-cache-loaded", n=len(pts), t=time.time() - T0, **rss_anon())
else:
    pts = parse_lp(a.lp, a.limit); emit(ev="corpus-parsed", n=len(pts), t=time.time() - T0, **rss_anon())
    if pk: pickle.dump(pts, open(pk, "wb"), protocol=5)
emit(ev="corpus", n=len(pts), cg=cg(), **rss_anon())

import arcadedb_embedded as arcadedb
jv = [] if a.no_nmt else ["-XX:NativeMemoryTracking=summary"]
jv += a.jvm_arg
import shutil; shutil.rmtree("/tmp/l4_arcade", ignore_errors=True)
db = arcadedb.create_database("/tmp/l4_arcade", jvm_kwargs={"heap_size": a.heap, "jvm_args": jv or None})
import jpype
from jpype import JString
from java.lang.management import ManagementFactory
from javax.management import ObjectName
emit(ev="jvm-up", version=arcadedb.__version__, args=[str(x) for x in ManagementFactory.getRuntimeMXBean().getInputArguments()],
     java=str(jpype.java.lang.System.getProperty("java.version")), maxdirect=None, cg=cg(), **rss_anon())
mbs = ManagementFactory.getPlatformMBeanServer(); DC = ObjectName("com.sun.management:type=DiagnosticCommand")
NMT_RE = re.compile(r"^-\s+(.+?) \(reserved=(\d+)KB, committed=(\d+)KB"); TOT_RE = re.compile(r"^Total: reserved=(\d+)KB, committed=(\d+)KB")
def nmt():
    try:
        txt = str(mbs.invoke(DC, "vmNativeMemory", [jpype.JArray(jpype.JString)(["summary"])], ["[Ljava.lang.String;"]))
    except Exception as e: return {"err": str(e)[:200]}
    d = {}
    for l in txt.splitlines():
        m = NMT_RE.match(l)
        if m: d[m.group(1).strip()] = int(m.group(3)) // 1024; continue
        m = TOT_RE.match(l)
        if m: d["Total"] = int(m.group(2)) // 1024
    return d
def bufs():
    d = {}
    try:
        for p in ManagementFactory.getPlatformMXBeans(jpype.JClass("java.lang.management.BufferPoolMXBean")):
            d[str(p.getName())] = [int(p.getCount()), int(p.getMemoryUsed()) // 2**20, int(p.getTotalCapacity()) // 2**20]
    except Exception as e: d["err"] = str(e)[:100]
    return d
def heap():
    m = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage(); return {"used": int(m.getUsed()) // 2**20, "committed": int(m.getCommitted()) // 2**20, "max": int(m.getMax()) // 2**20}
count = [0]; phase = ["setup"]; stop = threading.Event()
def sampler():
    while not stop.is_set():
        emit(ev="s", t=round(time.time() - T0, 1), phase=phase[0], rows=count[0], cg=cg(), proc=rss_anon(), heap=heap(), nmt=({} if a.no_nmt else nmt()), bufs=bufs())
        stop.wait(a.sample_s)
th = threading.Thread(target=sampler, daemon=True); th.start()

phase[0] = "schema"
db.command("sql", "CREATE DOCUMENT TYPE Point")
for c, t in (("host", "STRING"), ("ts", "LONG"), ("uu", "DOUBLE"), ("us", "DOUBLE"), ("ui", "DOUBLE")): db.command("sql", f"CREATE PROPERTY Point.{c} {t}")
db.command("sql", "CREATE INDEX ON Point (host, ts) UNIQUE")
phase[0] = "ingest"; t1 = time.time()
def gen():
    for h, ts, uu, us, ui in pts:
        count[0] += 1
        yield {"host": h, "ts": ts, "uu": uu, "us": us, "ui": ui}
n = db.insert_many("Point", gen(), commit_every=10_000)
emit(ev="ingest-done", n=n, ingest_s=round(time.time() - t1, 1), cg=cg())
phase[0] = "idle"; time.sleep(a.idle_s)
phase[0] = "close"; db.close(); emit(ev="closed", cg=cg(), **rss_anon())
stop.set(); th.join(5); emit(ev="end", t=round(time.time() - T0, 1)); out.close()
