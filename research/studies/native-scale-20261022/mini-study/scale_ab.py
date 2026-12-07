#!/usr/bin/env python3
"""Mini ab.py study driver: native image vs JVM wheel at scale. One process = one timed run of one arm.
usage: scale_ab.py --arm ARM --threads T --scale small|medium|big [--dbdir DIR]      (ARM: jvm | native | native-*: the backend is the part before the first '-')
The heap and the GC options are NOT set here: run_study.sh sets ARCADEDB_JVM_ARGS / ARCADEDB_NATIVE_ISOLATE_ARGS before the process starts.
Phases, as the laptop probe (../scale_probe.py, same logic): docs (insert_many, T threads, unique index), graph (ONE GraphBatch, one thread: the engine refuses concurrent batches),
reads (T threads: 1/3 point lookup, 1/3 one-hop expand, 1/3 point lookup with a full-scan count every 6,000th read), vector (insert_many, CREATE INDEX LSM_VECTOR, T search threads).
Output lines:  RESULT <figure> <value> <unit>   and, if every count and check is right, a last line  CHECK ok."""
import argparse, os, random, resource, shutil, sys, threading, time
ap = argparse.ArgumentParser(); ap.add_argument("--arm", required=True); ap.add_argument("--threads", type=int, required=True)
ap.add_argument("--scale", default="medium"); ap.add_argument("--dbdir", default=os.path.expanduser("~/ab-2610/scratch/native-scale-db")); ap.add_argument("--prepare", action="store_true")
A = ap.parse_args()
# scale: docs, vertices, edges, vectors, dim, reads, queries
SCALE = {"small": (200_000, 50_000, 150_000, 20_000, 128, 60_000, 2_000),
         "medium": (2_000_000, 500_000, 1_500_000, 100_000, 128, 240_000, 6_000),
         "big": (6_000_000, 1_500_000, 4_500_000, 300_000, 128, 480_000, 12_000)}
ND, NV, NE, NVEC, DIM, NREAD, NQ = SCALE[A.scale]; T = A.threads; K = 10
if A.prepare: sys.exit(0)   # nothing to prepare: every run builds its own database; the hook exists because run_study.sh calls it once per comparison
backend = "native" if A.arm.split("-")[0] == "native" else "jvm"
if backend == "native":
    os.environ["ARCADEDB_BACKEND"] = "native"
    import arcadedb_native as a
else:
    import arcadedb_embedded as a
import numpy as np
pc = time.perf_counter; errors = []; R = []
def res(name, v, unit): R.append(f"RESULT {name} {v} {unit}")
def phase(name, fn):
    t = pc(); fn(); el = pc() - t; res(f"{name}_s", f"{el:.3f}", "s"); return el
def run_threads(fn):
    def w(i):
        try: fn(i)
        except Exception as e: errors.append(f"t{i}: {type(e).__name__}: {e}"[:300])
    ths = [threading.Thread(target=w, args=(i,)) for i in range(T)]; [x.start() for x in ths]; [x.join() for x in ths]
def span(n, i): return i * n // T, (i + 1) * n // T
os.makedirs(A.dbdir, exist_ok=True); path = os.path.join(A.dbdir, f"sab_{A.arm}_{os.getpid()}"); shutil.rmtree(path, ignore_errors=True)
t_all = pc(); db = a.create_database(path)
db.command("sql", "CREATE DOCUMENT TYPE D").close()
for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("cat", "STRING"), ("val", "DOUBLE"), ("txt", "STRING")): db.command("sql", f"CREATE PROPERTY D.{p} {ty}").close()
db.command("sql", "CREATE INDEX ON D (id) UNIQUE").close()
def docs(i):
    lo, hi = span(ND, i)
    db.insert_many("D", ({"id": k, "grp": k % 1000, "cat": "c%d" % (k % 20), "val": (k * 37 % 10007) / 7.0, "txt": "row-%d-%s" % (k, "x" * (k % 24))} for k in range(lo, hi)))
el = phase("docs", lambda: run_threads(docs)); res("docs_rows_per_s", f"{ND / el:.1f}", "rows/s")
dc = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]
db.command("sql", "CREATE VERTEX TYPE V").close(); db.command("sql", "CREATE PROPERTY V.id INTEGER").close()
db.command("sql", "CREATE INDEX ON V (id) UNIQUE").close(); db.command("sql", "CREATE EDGE TYPE E").close()
def graph():
    rng = random.Random(100)
    with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
        rids = gb.create_vertices("V", [{"id": k} for k in range(NV)])
        for s in range(0, NE, 200_000):
            m = min(200_000, NE - s)
            gb.new_edges([rids[rng.randrange(NV)] for _ in range(m)], "E", [rids[rng.randrange(NV)] for _ in range(m)])
        del rids
el = phase("graph", graph); res("graph_rows_per_s", f"{(NV + NE) / el:.1f}", "rows/s")
vc = db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"]; ec = db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"]
hits = [0] * T
def reads(i):
    rng = random.Random(7 + i); n = NREAD // T; h = 0
    for k in range(n):
        r = k % 3
        if r == 1: h += len(db.query("sql", "SELECT expand(out('E')) FROM V WHERE id = ?", rng.randrange(NV)).to_list())
        elif r == 2 and k % 2000 == 2: h += len(db.query("sql", "SELECT count(*) AS c FROM D WHERE grp = ?", rng.randrange(1000)).to_list())
        else: h += len(db.query("sql", "SELECT FROM D WHERE id = ?", rng.randrange(ND)).to_list())
    hits[i] = h
el = phase("reads", lambda: run_threads(reads)); res("reads_per_s", f"{NREAD / el:.1f}", "ops/s")
db.command("sql", "CREATE DOCUMENT TYPE VV").close(); db.command("sql", "CREATE PROPERTY VV.id INTEGER").close(); db.command("sql", "CREATE PROPERTY VV.vec ARRAY_OF_FLOATS").close()
def vload(i):
    lo, hi = span(NVEC, i)
    for s in range(lo, hi, 50_000):
        e = min(s + 50_000, hi); data = np.random.default_rng(1000 + s).random((e - s, DIM), dtype=np.float32)
        db.insert_many("VV", ({"id": s + j, "vec": data[j].tolist()} for j in range(e - s)))
phase("vec_load", lambda: run_threads(vload))
vcnt = db.query("sql", "SELECT count(*) AS c FROM VV").to_list()[0]["c"]
el = phase("vec_build", lambda: db.command("sql", f'CREATE INDEX ON VV (vec) LSM_VECTOR METADATA {{"dimensions": {DIM}, "similarity": "EUCLIDEAN"}}').close())
qs = np.random.default_rng(5).random((NQ, DIM), dtype=np.float32)
db.query("sql", f"SELECT vectorNeighbors('VV[vec]', ?, {K}) AS r", qs[0]).to_list(); vh = [0] * T
def vsearch(i):
    lo, hi = span(NQ, i)
    for q in qs[lo:hi]: vh[i] += len(db.query("sql", f"SELECT vectorNeighbors('VV[vec]', ?, {K}) AS r", q).to_list())
el = phase("vec_search", lambda: run_threads(vsearch)); res("vec_search_per_s", f"{NQ / el:.1f}", "ops/s")
res("total_s", f"{pc() - t_all:.3f}", "s"); res("peak_rss_mb", f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.1f}", "MB")
print("\n" + "\n".join(R), flush=True)  # the leading newline: engine log lines are written without a final newline and would glue to RESULT
ok = not errors and dc == ND and vc == NV and ec == NE and vcnt == NVEC and sum(vh) == NQ * 1 and sum(hits) > NREAD // 2
print(f"\nINFO counts docs={dc}/{ND} v={vc}/{NV} e={ec}/{NE} vec={vcnt}/{NVEC} vec_hits={sum(vh)}/{NQ} read_hits={sum(hits)} errors={errors[:3]}", flush=True)
if ok: print("\nCHECK ok", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0)
