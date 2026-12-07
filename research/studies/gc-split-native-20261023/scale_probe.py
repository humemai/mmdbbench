#!/usr/bin/env python3
"""Native image vs JVM wheel at scale: one process = one (backend, client threads) run. UNTIMED direction probe, NOT ab.py.
usage: scale_probe.py OUTJSON DBDIR   env: SP_BACKEND=jvm|native SP_T=1|4|8 SP_NDOC SP_NV SP_NE SP_NVEC SP_DIM SP_READS SP_TAG
One fresh database; phases (each timed with T client threads, work split evenly, every thread its own slice so no write conflicts):
  docs   insert_many of dict rows (int, int, str, double, str) into D, unique index on D.id created first
  graph  one GraphBatch on ONE thread (the engine refuses concurrent batches): V (indexed id), E, random edges
  reads  SELECT FROM D WHERE id=? ; SELECT expand(out('E')) FROM V WHERE id=? ; SELECT count(*) FROM D WHERE grp=?  (full scan, one per 2000 reads)
  vector insert_many of NVEC x DIM float32 rows (T slices), CREATE INDEX LSM_VECTOR (one statement), then vectorNeighbors searches on T threads
Prints one JSON line (also written to OUTJSON): per-phase seconds and rates, phase start/end in seconds since process start (to attribute GC pauses), peak RSS."""
import json, os, random, resource, shutil, sys, threading, time

backend = os.environ["SP_BACKEND"]
if backend == "native":
    os.environ["ARCADEDB_BACKEND"] = "native"
    import arcadedb_native as a
else:
    import arcadedb_embedded as a
import numpy as np

out, root = sys.argv[1], sys.argv[2]
T = int(os.environ.get("SP_T", 1))
ND = int(os.environ.get("SP_NDOC", 3_000_000)); NV = int(os.environ.get("SP_NV", 1_000_000)); NE = int(os.environ.get("SP_NE", 3_000_000))
NVEC = int(os.environ.get("SP_NVEC", 1_000_000)); DIM = int(os.environ.get("SP_DIM", 128)); NREAD = int(os.environ.get("SP_READS", 400_000))
NQ = int(os.environ.get("SP_NQ", 10_000)); K = 10
tag = os.environ.get("SP_TAG", f"{backend}-t{T}")
pc = time.perf_counter
t_proc0 = time.time() - (pc() - 0) if False else None
def proc_start_offset():
    # seconds since this process started, from /proc (matches the GC logs' uptime clocks within a fraction of a second)
    up = float(open("/proc/uptime").read().split()[0])
    st = int(open("/proc/self/stat").read().rsplit(")", 1)[1].split()[19]) / os.sysconf("SC_CLK_TCK")
    return up - st
R = {"tag": tag, "backend": backend, "threads": T, "ND": ND, "NV": NV, "NE": NE, "NVEC": NVEC, "DIM": DIM, "NREAD": NREAD, "NQ": NQ, "phases": {}, "errors": []}
def rss_mb(): return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)

def phase(name, fn):
    s = proc_start_offset(); t = pc()
    fn()
    el = pc() - t
    R["phases"][name] = {"start_s": round(s, 2), "end_s": round(s + el, 2), "wall_s": round(el, 3), "peak_rss_mb": rss_mb()}
    print(f"PHASE {tag} {name} wall={el:.2f}s rss={rss_mb()}MB", flush=True)
    return el

def run_threads(fn):
    errs = []
    def w(i):
        try: fn(i)
        except Exception as e:
            errs.append(f"t{i}: {type(e).__name__}: {e}"[:300])
    ths = [threading.Thread(target=w, args=(i,)) for i in range(T)]
    [x.start() for x in ths]; [x.join() for x in ths]
    R["errors"] += errs

def span(n, i):  # slice i of n split over T threads
    return i * n // T, (i + 1) * n // T

path = os.path.join(root, f"sp_{tag}"); shutil.rmtree(path, ignore_errors=True)
db = a.create_database(path)
db.command("sql", "CREATE DOCUMENT TYPE D").close()
for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("cat", "STRING"), ("val", "DOUBLE"), ("txt", "STRING")):
    db.command("sql", f"CREATE PROPERTY D.{p} {ty}").close()
db.command("sql", "CREATE INDEX ON D (id) UNIQUE").close()

def docs(i):
    lo, hi = span(ND, i)
    def gen():
        for k in range(lo, hi):
            yield {"id": k, "grp": k % 1000, "cat": "c%d" % (k % 20), "val": (k * 37 % 10007) / 7.0, "txt": "row-%d-%s" % (k, "x" * (k % 24))}
    db.insert_many("D", gen())
phase("docs", lambda: run_threads(docs))
R["doc_count"] = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]

db.command("sql", "CREATE VERTEX TYPE V").close(); db.command("sql", "CREATE PROPERTY V.id INTEGER").close()
db.command("sql", "CREATE INDEX ON V (id) UNIQUE").close(); db.command("sql", "CREATE EDGE TYPE E").close()
def graph():
    # ONE batch, one client thread whatever T is: the engine refuses concurrent GraphBatches ("silently lose edges"); the flush fans out inside the engine
    rng = random.Random(100)
    with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
        rids = gb.create_vertices("V", [{"id": k} for k in range(NV)])
        for s in range(0, NE, 200_000):
            m = min(200_000, NE - s)
            gb.new_edges([rids[rng.randrange(NV)] for _ in range(m)], "E", [rids[rng.randrange(NV)] for _ in range(m)])
        del rids
phase("graph", graph)
R["vertex_count"] = db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"]
R["edge_count"] = db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"]

if os.environ.get("SP_STOP") == "graph":  # native-alloc: docs and graph phases only
    R["peak_rss_mb"] = rss_mb(); R["ok"] = not R["errors"]
    for ph, n in (("docs", ND), ("graph", NV + NE)): R["phases"][ph]["rate_per_s"] = round(n / R["phases"][ph]["wall_s"], 1)
    line = json.dumps(R); print("SP_RESULT " + line, flush=True); open(out, "w").write(line + "\n"); sys.stdout.flush(); shutil.rmtree(path, ignore_errors=True); os._exit(0)
hits = [0] * T
def reads(i):
    rng = random.Random(7 + i); n = NREAD // T; h = 0
    for k in range(n):
        r = k % 3
        if r == 0: h += len(db.query("sql", "SELECT FROM D WHERE id = ?", rng.randrange(ND)).to_list())
        elif r == 1: h += len(db.query("sql", "SELECT expand(out('E')) FROM V WHERE id = ?", rng.randrange(NV)).to_list())
        else:
            if k % 2000 == 2:
                h += len(db.query("sql", "SELECT count(*) AS c FROM D WHERE grp = ?", rng.randrange(1000)).to_list())
            else: h += len(db.query("sql", "SELECT FROM D WHERE id = ?", rng.randrange(ND)).to_list())
    hits[i] = h
phase("reads", lambda: run_threads(reads))
R["read_hits"] = sum(hits)

db.command("sql", "CREATE DOCUMENT TYPE VV").close(); db.command("sql", "CREATE PROPERTY VV.id INTEGER").close(); db.command("sql", "CREATE PROPERTY VV.vec ARRAY_OF_FLOATS").close()
def vload(i):
    lo, hi = span(NVEC, i)
    for s in range(lo, hi, 50_000):
        e = min(s + 50_000, hi); data = np.random.default_rng(1000 + s).random((e - s, DIM), dtype=np.float32)
        # insert_many with list rows: the release JVM wheel's insert_columns rejects a list of ndarrays, so both backends take this path
        db.insert_many("VV", ({"id": s + j, "vec": data[j].tolist()} for j in range(e - s)))
phase("vec_load", lambda: run_threads(vload))
R["vec_count"] = db.query("sql", "SELECT count(*) AS c FROM VV").to_list()[0]["c"]
phase("vec_build", lambda: db.command("sql", f'CREATE INDEX ON VV (vec) LSM_VECTOR METADATA {{"dimensions": {DIM}, "similarity": "EUCLIDEAN"}}').close())
qs = np.random.default_rng(5).random((NQ, DIM), dtype=np.float32)
db.query("sql", f"SELECT vectorNeighbors('VV[vec]', ?, {K}) AS r", qs[0]).to_list()
vh = [0] * T
def vsearch(i):
    lo, hi = span(NQ, i)
    for q in qs[lo:hi]: vh[i] += len(db.query("sql", f"SELECT vectorNeighbors('VV[vec]', ?, {K}) AS r", q).to_list())
phase("vec_search", lambda: run_threads(vsearch))
R["vec_hits"] = sum(vh)
for ph, n in (("docs", ND), ("graph", NV + NE), ("reads", NREAD), ("vec_load", NVEC), ("vec_search", NQ)):
    R["phases"][ph]["rate_per_s"] = round(n / R["phases"][ph]["wall_s"], 1)
R["phases"]["vec_build"]["rate_per_s"] = round(NVEC / R["phases"]["vec_build"]["wall_s"], 1)
R["peak_rss_mb"] = rss_mb(); R["ok"] = not R["errors"]
line = json.dumps(R); print("SP_RESULT " + line, flush=True)
open(out, "w").write(line + "\n")
sys.stdout.flush()
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True)
os._exit(0)
