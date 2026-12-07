#!/usr/bin/env python3
"""REMOVE WHEN: the bindings-profile-20261025 study is finished and its REPORT.md is folded into BACKLOG-bindings.md.
profile_workloads.py KIND WORKLOAD: ONE fresh process, one representative workload, on ONE wheel (KIND jvm = import arcadedb_embedded, KIND native = import arcadedb_native).
UNTIMED: the numbers are for decomposition (where does the wall go), never a speed claim; every speed claim goes through tools/ab.py.

Workloads (sizes: PROF_SIZE = tiny | small | full, table SIZES below):
  ingest_docs    insert_many of mixed documents (id, grp, val, cat, txt, vec 32 x float32) with a UNIQUE index, slices of 100k rows, dict rows built outside the timed phase
  ingest_graph   GraphBatch: create_vertices + new_edges (V.id UNIQUE, E), the call pattern of native-commitsize-ab-laptop-20261025/commit_ab.py
  ingest_vectors insert_many of Doc(id, embedding ARRAY_OF_FLOATS) into an LSM_VECTOR (COSINE) index, then the first search (lazy graph build) as its own phase
  lookups        warm point reads on the docs DB: lookup_by_key, SELECT WHERE id = ? (.first()), index range scans returning 1000 rows (.to_list())
  cypher_2hop    warm openCypher 2-hop on the graph DB: count form and row-returning form
  vector_search  warm SQL vectorNeighbors (k 10, efSearch 100) on the vector DB: 'res' form and expand() form
  coldstart      one fresh process: open the graph DB (starts the JVM / loads the isolate), the first and second SQL point read, Cypher 2-hop, vertex INSERT, close; the import time is recorded too
  mixed          PROF_MIX_S seconds of 3 reader threads (2-hop count, point read) + 1 writer thread (small transactions: vertex INSERT + CREATE EDGE) on the graph DB
The read workloads open the DB that the ingest workload of the same KIND left in PROF_WORK (run_profile.sh runs the ingest workloads first).

Env: PROF_WORK (DB root, required), PROF_OUT (result dir, required), PROF_ID (file stem of this run), PROF_SIZE (default tiny), PROF_CPROFILE=1 (profile the Python side; the
data-generation steps are excluded), PROF_MIX_S (override the mixed duration). Native only: ARCADEDB_NATIVE_SAMPLE=<ms> (set by run_profile.sh BEFORE the first native call) makes this
driver dump the Java sampler at the end to PROF_OUT/PROF_ID.sample.json.
Writes PROF_OUT/PROF_ID.json (phases: wall, process cpu, ops, native diag delta; peak RSS; errors) and prints 'RESULT_JSON <that path>' as its last line."""
import cProfile
import json
import os
import random
import shutil
import sys
import threading
import time

KIND, WL = sys.argv[1], sys.argv[2]
_T0 = time.perf_counter()
if KIND == "jvm":
    import arcadedb_embedded as a
elif KIND == "native":
    import arcadedb_native as a
else:
    sys.exit("KIND must be jvm or native")
import numpy as np

IMPORT_S = time.perf_counter() - _T0  # import of the wheel package + numpy (the JVM starts later, at the first database call)

SIZES = {
    "tiny": dict(docs=20_000, slice=10_000, nv=5_000, ne=10_000, vecn=2_000, vecdim=32, vslice=1_000, lookups=4_000, cy=300, vs=300, mix_s=4),
    "small": dict(docs=200_000, slice=100_000, nv=50_000, ne=125_000, vecn=20_000, vecdim=128, vslice=5_000, lookups=40_000, cy=2_000, vs=2_000, mix_s=20),
    "full": dict(docs=1_000_000, slice=100_000, nv=200_000, ne=500_000, vecn=50_000, vecdim=128, vslice=10_000, lookups=200_000, cy=5_000, vs=5_000, mix_s=60),
}
S = dict(SIZES[os.environ.get("PROF_SIZE", "tiny")])
if os.environ.get("PROF_MIX_S"):
    S["mix_s"] = float(os.environ["PROF_MIX_S"])
WORK, OUT = os.environ["PROF_WORK"], os.environ["PROF_OUT"]
RID_ = os.environ.get("PROF_ID", f"{KIND}.{WL}.main")
os.makedirs(WORK, exist_ok=True)
os.makedirs(OUT, exist_ok=True)
pc = time.perf_counter
CPROF = os.environ.get("PROF_CPROFILE") == "1"
PR = cProfile.Profile() if CPROF else None

# ---- native glue handle for the diag timers and the sampler (None on the JVM wheel) ----
L = None
if KIND == "native":
    try:
        from arcadedb_native._native import lib as L
    except Exception as e:  # pragma: no cover
        print(f"NOTE native lib handle unavailable: {e!r}", flush=True)


def diag():
    if L is None:
        return None
    try:
        return dict(L.diag()["exec_timers_ns"])
    except Exception:
        return None


def cpu():
    t = os.times()
    return t[0] + t[1]


def vm(key):
    for line in open("/proc/self/status"):
        if line.startswith(key + ":"):
            return int(line.split()[1]) / 1024.0


PH = {}      # name -> dict(wall, cpu, ops, diag{})
ERRORS = []  # (where, repr) capped


def err(where, e):
    if len(ERRORS) < 20:
        ERRORS.append((where, repr(e)[:300]))


class phase:
    def __init__(self, name, ops=0):
        self.name, self.ops = name, ops

    def __enter__(self):
        self.t, self.c, self.d = pc(), cpu(), diag()
        return self

    def __exit__(self, *x):
        p = PH.setdefault(self.name, dict(wall=0.0, cpu=0.0, ops=0, diag={}))
        p["wall"] += pc() - self.t
        p["cpu"] += cpu() - self.c
        p["ops"] += self.ops
        d1 = diag()
        if d1 is not None and self.d is not None:
            for k in d1:
                p["diag"][k] = p["diag"].get(k, 0) + d1[k] - self.d[k]
        return False


GEN = [0.0]


class gen:  # data generation: timed separately, excluded from cProfile
    def __enter__(self):
        self.t = pc()
        if PR is not None:
            PR.disable()

    def __exit__(self, *x):
        GEN[0] += pc() - self.t
        if PR is not None:
            PR.enable()
        return False


def sql(db, text):
    r = db.command("sql", text)
    try:
        if r is not None:
            r.close()
    except Exception:
        pass


def make_vecs(n, dim):
    return np.random.default_rng(7).standard_normal((n, dim), dtype=np.float32)


# ------------------------------------------------------------------ workloads
def ingest_docs():
    N, DIM, SL = S["docs"], 32, S["slice"]
    path = os.path.join(WORK, "docs")
    shutil.rmtree(path, ignore_errors=True)
    db = a.create_database(path)
    with gen():
        ids = np.arange(N, dtype=np.int64)
        vec = make_vecs(N, DIM)
        cat = ["c%d" % (k % 20) for k in range(N)]
        txt = ["row-%d-%s" % (k, "x" * (k % 24)) for k in range(N)]
        grp, val = (ids % 1000), (ids * 37 % 10007) / 7.0
    with phase("ddl"):
        sql(db, "CREATE DOCUMENT TYPE D")
        for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("vec", "ARRAY_OF_FLOATS")):
            sql(db, f"CREATE PROPERTY D.{p} {ty}")
        sql(db, "CREATE INDEX ON D (id) UNIQUE")
    for lo in range(0, N, SL):
        hi = min(N, lo + SL)
        with gen():
            rows = [dict(id=i, grp=g, val=v, cat=c, txt=t, vec=x)
                    for i, g, v, c, t, x in zip(ids[lo:hi].tolist(), grp[lo:hi].tolist(), val[lo:hi].tolist(), cat[lo:hi], txt[lo:hi], vec[lo:hi].tolist())]
        with phase("insert_many", ops=hi - lo):
            db.insert_many("D", rows)
    with phase("verify"):
        cnt = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]
    if cnt != N:
        raise RuntimeError(f"count {cnt} != {N}")
    db.close()


def ingest_graph():
    NV, NE = S["nv"], S["ne"]
    path = os.path.join(WORK, "graph")
    shutil.rmtree(path, ignore_errors=True)
    db = a.create_database(path)
    with phase("ddl"):
        for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE PROPERTY V.grp INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"):
            sql(db, s)
    rng = random.Random(100)
    with gen():
        vrows = [{"id": k, "grp": k % 100} for k in range(NV)]
    with phase("graph_batch", ops=NV + NE):
        with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
            rids = gb.create_vertices("V", vrows)
            for s in range(0, NE, 100_000):
                m = min(100_000, NE - s)
                with gen():
                    src = [rids[rng.randrange(NV)] for _ in range(m)]
                    dst = [rids[rng.randrange(NV)] for _ in range(m)]
                gb.new_edges(src, "E", dst)
    with phase("verify"):
        nv = db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"]
        ne = db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"]
    if (nv, ne) != (NV, NE):
        raise RuntimeError(f"counts {(nv, ne)} != {(NV, NE)}")
    db.close()


def ingest_vectors():
    N, DIM, SL = S["vecn"], S["vecdim"], S["vslice"]
    path = os.path.join(WORK, "vec")
    shutil.rmtree(path, ignore_errors=True)
    db = a.create_database(path)
    with gen():
        vec = make_vecs(N, DIM)
    with phase("ddl"):
        sql(db, "CREATE DOCUMENT TYPE Doc")
        sql(db, "CREATE PROPERTY Doc.id INTEGER")
        sql(db, "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
        sql(db, "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA " + json.dumps({"dimensions": DIM, "similarity": "COSINE"}))
    for lo in range(0, N, SL):
        hi = min(N, lo + SL)
        with gen():
            rows = [{"id": i, "embedding": x} for i, x in zip(range(lo, hi), vec[lo:hi].tolist())]
        with phase("insert_many", ops=hi - lo):
            db.insert_many("Doc", rows)
    with phase("first_search_graph_build", ops=1):
        res = db.query("sql", "SELECT vectorNeighbors('Doc[embedding]', ?, 10, 100) as res", vec[0]).to_list()
    if not res:
        raise RuntimeError("first vector search returned nothing")
    db.close()


def _open(name):
    return a.open_database(os.path.join(WORK, name))


def lookups():
    N, NL = S["docs"], S["lookups"]
    db = _open("docs")
    rng = random.Random(5)
    ids = [rng.randrange(N) for _ in range(NL)]
    half = NL // 2
    with phase("warmup", ops=NL // 5):
        for i in ids[: NL // 10]:
            db.lookup_by_key("D", ["id"], [i])
            db.query("sql", "SELECT FROM D WHERE id = ?", i).first()
    with phase("lookup_by_key", ops=half):
        for i in ids[:half]:
            d = db.lookup_by_key("D", ["id"], [i])
            if d is None:
                raise RuntimeError(f"lookup_by_key missed {i}")
            d.get("cat"), d.get("val")
    with phase("sql_by_id_first", ops=half):
        for i in ids[half:]:
            r = db.query("sql", "SELECT FROM D WHERE id = ?", i).first()
            if r is None:
                raise RuntimeError(f"SELECT missed {i}")
            r.get("cat"), r.get("val")
    nr = max(20, NL // 100)
    with phase("index_range_1000_rows", ops=nr):
        for j in range(nr):
            lo = rng.randrange(max(1, N - 1000))
            rows = db.query("sql", "SELECT id, grp, val, cat, txt FROM D WHERE id >= ? AND id < ?", lo, lo + 1000).to_list()
            if len(rows) != 1000:
                raise RuntimeError(f"range returned {len(rows)}")
    db.close()


def cypher_2hop():
    NV, NC = S["nv"], S["cy"]
    db = _open("graph")
    rng = random.Random(6)
    ids = [rng.randrange(NV) for _ in range(NC)]
    q_cnt = "MATCH (a:V {id: $id})-[:E]->(b)-[:E]->(c) RETURN count(DISTINCT c) AS n"
    q_rows = "MATCH (a:V {id: $id})-[:E]->(b)-[:E]->(c) RETURN c.id AS cid, c.grp AS g LIMIT 100"
    with phase("warmup", ops=NC // 10):
        for i in ids[: NC // 10]:
            db.query("opencypher", q_cnt, {"id": i}).to_list()
    with phase("cypher_2hop_count", ops=NC // 2):
        for i in ids[: NC // 2]:
            db.query("opencypher", q_cnt, {"id": i}).to_list()
    with phase("cypher_2hop_rows", ops=NC - NC // 2):
        for i in ids[NC // 2:]:
            db.query("opencypher", q_rows, {"id": i}).to_list()
    db.close()


def vector_search():
    N, DIM, NQ = S["vecn"], S["vecdim"], S["vs"]
    db = _open("vec")
    with gen():
        vec = make_vecs(N, DIM)
    rng = random.Random(8)
    qs = [vec[rng.randrange(N)] for _ in range(NQ)]
    q_res = "SELECT vectorNeighbors('Doc[embedding]', ?, 10, 100) as res"
    q_exp = "SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10, 100))"
    with phase("warmup", ops=NQ // 10):
        for q in qs[: NQ // 10]:
            db.query("sql", q_res, q).to_list()
    with phase("vector_neighbors_res", ops=NQ // 2):
        for q in qs[: NQ // 2]:
            db.query("sql", q_res, q).to_list()
    with phase("vector_neighbors_expand", ops=NQ - NQ // 2):
        for q in qs[NQ // 2:]:
            db.query("sql", q_exp, q).to_list()
    db.close()


def coldstart():
    NV = S["nv"]
    PH["import_wheel"] = dict(wall=IMPORT_S, cpu=0.0, ops=1, diag={})
    with phase("open_db_starts_runtime", ops=1):
        db = _open("graph")
    q_cnt = "MATCH (a:V {id: $id})-[:E]->(b)-[:E]->(c) RETURN count(DISTINCT c) AS n"
    for tag in ("first", "second"):
        with phase(f"{tag}_sql_by_id", ops=1):
            db.query("sql", "SELECT FROM V WHERE id = ?", 7).first()
    for tag in ("first", "second"):
        with phase(f"{tag}_cypher_2hop", ops=1):
            db.query("opencypher", q_cnt, {"id": 7}).to_list()
    with phase("first_insert_vertex_tx", ops=1):
        with db.transaction():
            db.command("sql", "INSERT INTO V SET id = ?, grp = 1", 10**9 + os.getpid())  # unique: the mixed workload already used ids from NV up
    with phase("close", ops=1):
        db.close()


def mixed():
    NV = S["nv"]
    db = _open("graph")
    stop = time.time() + S["mix_s"]
    counts = {"reader_cypher": 0, "reader_point": 0, "writer_tx": 0, "writer_rows": 0}
    lock = threading.Lock()
    q_cnt = "MATCH (a:V {id: $id})-[:E]->(b)-[:E]->(c) RETURN count(DISTINCT c) AS n"
    profs = []

    def run(fn, *args):
        if PR is None:
            return fn(*args)
        p = cProfile.Profile()
        profs.append(p)
        p.enable()
        try:
            return fn(*args)
        finally:
            p.disable()

    def reader(seed):
        rng = random.Random(seed)
        c1 = c2 = 0
        while time.time() < stop:
            try:
                i = rng.randrange(NV)
                if (c1 + c2) % 2 == 0:
                    db.query("opencypher", q_cnt, {"id": i}).to_list()
                    c1 += 1
                else:
                    db.query("sql", "SELECT FROM V WHERE id = ?", i).first()
                    c2 += 1
            except Exception as e:
                err("reader", e)
                time.sleep(0.01)
        with lock:
            counts["reader_cypher"] += c1
            counts["reader_point"] += c2

    def writer():
        rng = random.Random(99)
        nid, tx, rows = NV, 0, 0
        while time.time() < stop:
            try:
                with db.transaction():
                    for _ in range(10):
                        db.command("sql", "INSERT INTO V SET id = ?, grp = ?", nid, nid % 100)
                        sql_a, sql_b = rng.randrange(NV), nid
                        db.command("sql", "CREATE EDGE E FROM (SELECT FROM V WHERE id = ?) TO (SELECT FROM V WHERE id = ?)", sql_a, sql_b)
                        nid += 1
                        rows += 2
                tx += 1
            except Exception as e:
                err("writer", e)
                time.sleep(0.01)
        with lock:
            counts["writer_tx"] += tx
            counts["writer_rows"] += rows

    with phase("mixed_window", ops=0):
        ts = [threading.Thread(target=run, args=(reader, 10 + k)) for k in range(3)] + [threading.Thread(target=run, args=(writer,))]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
    PH["mixed_window"]["ops"] = sum(counts.values())
    PH["mixed_window"]["counts"] = counts
    if CPROF:
        for k, p in enumerate(profs):
            p.dump_stats(os.path.join(OUT, f"{RID_}.t{k}.prof"))
    db.close()


FN = dict(ingest_docs=ingest_docs, ingest_graph=ingest_graph, ingest_vectors=ingest_vectors, lookups=lookups,
          cypher_2hop=cypher_2hop, vector_search=vector_search, mixed=mixed, coldstart=coldstart)[WL]
status, t_all = "ok", pc()
try:
    if PR is not None and WL != "mixed":
        PR.enable()
    FN()
except Exception as e:
    status = "FAILED"
    err("workload", e)
finally:
    if PR is not None and WL != "mixed":
        PR.disable()
        PR.dump_stats(os.path.join(OUT, f"{RID_}.prof"))
sample = None
if L is not None and os.environ.get("ARCADEDB_NATIVE_SAMPLE"):
    try:
        sample = json.loads(L.call("arcadedb_n_sample_dump"))
        json.dump(sample, open(os.path.join(OUT, f"{RID_}.sample.json"), "w"))
    except Exception as e:
        err("sample_dump", e)
res = dict(kind=KIND, workload=WL, id=RID_, size=os.environ.get("PROF_SIZE", "tiny"), status=status, cprofile=CPROF, total_wall_s=pc() - t_all, gen_s=GEN[0],
           phases=PH, vmhwm_mib=vm("VmHWM"), threads=threading.active_count(), errors=ERRORS, sampler=bool(sample))
p = os.path.join(OUT, f"{RID_}.json")
json.dump(res, open(p, "w"), indent=1)
print(f"\nRESULT_JSON {p}", flush=True)
sys.stdout.flush()
if KIND == "native":
    os._exit(0 if status == "ok" else 1)  # the isolate has no tear-down (see BACKLOG N-18); the JVM wheel must exit normally so that the profiler agent writes its file
sys.exit(0 if status == "ok" else 1)
