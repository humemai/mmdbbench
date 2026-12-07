"""What the Python boundary adds to the sparse lane's timed search (l3s tiny: BigANN base_small, 100k documents).

Builds the index with the lane's own adapter (l3_sparse.ArcadeEmbedded: connect, build in 500-document commits,
post_build = compact), then times, interleaved round by round over the first 1,000 dev queries (round 0 dropped):

  projid    SELECT id, score FROM (SELECT expand(...)) + to_json_list(): each hit's own document id, which is what
            every comparator's search returns (and what the lane's untimed resolve() looks up afterwards)
  projrid   SELECT @rid AS rid, score FROM (SELECT expand(...)) + to_json_list(): RIDs only
  lane      ArcadeEmbedded.search(): JArray arguments, SELECT expand(vector.sparseNeighbors(?, ?, ?, ?)),
            to_json_list() (the bindings' RowBatcher JSON of every property of every row), list of @rid
  iter      the same SQL through the bindings' ResultSet iteration, reading only each row's RID
  javars    the same SQL on the Java ResultSet through JPype, reading only "@rid" of each row
  topk      LSMSparseVectorIndex.topK(int[], float[], 10, null) through JPype, RIDs as strings
  args      only the two JArray conversions every path above pays

Every path returns the same ten RIDs (checked untimed against the lane). Run inside the refresh arm images:
    docker run ... -e BENCH_SPARSE_SOURCE=bigann -e BENCH_SPARSE_DATA=/data/bigann -e ARCADEDB_HEAP=2g \
        -v <exp>:/work -v <this dir>:/probe -v ~/bench-data:/data:ro refresh-arcadedb:pin python -u /probe/py_boundary.py 5
"""
import json
import os
import statistics
import sys
import time

sys.path.insert(0, "/work")
import jpype  # noqa: E402
import l3_sparse as L  # noqa: E402

ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 5
NQ = 1000


def mem_some_total():
    try:
        for line in open("/sys/fs/cgroup/memory.pressure"):
            if line.startswith("some"):
                return int(line.split("total=")[1])
    except OSError:
        return -1


b = L.ArcadeEmbedded()
b.connect()
t0 = time.perf_counter()
b.build(L.SCALE_DOCS["tiny"])
t1 = time.perf_counter()
b.post_build()
t2 = time.perf_counter()
jdb = b.db.get_java_database()
Constants = jpype.JClass("com.arcadedb.Constants")
print(f"engine {Constants.getRawVersion()} {Constants.getBuildNumber()} wheel {b.version} "
      f"python {sys.version.split()[0]}; build {t1 - t0:.1f} s, compact {t2 - t1:.1f} s", flush=True)
idx = [i for i in jdb.getSchema().getIndexes() if "SparseVector" in str(i.getClass().getSimpleName())][0]
queries = L.gen_queries(NQ)
JInt, JFloat = jpype.JArray(jpype.JInt), jpype.JArray(jpype.JFloat)
SQL = "SELECT expand(`vector.sparseNeighbors`(?, ?, ?, ?))"
name = b.idx_name


def op_lane(i, v):
    return b.search(i, v, L.K)


SQL_ID = "SELECT id, score FROM (SELECT expand(`vector.sparseNeighbors`(?, ?, ?, ?)))"
SQL_RID = "SELECT @rid AS rid, score FROM (SELECT expand(`vector.sparseNeighbors`(?, ?, ?, ?)))"


def op_projid(i, v):
    return [r["id"] for r in b.db.query("sql", SQL_ID, name, JInt(i), JFloat(v), L.K).to_json_list()]


def op_projrid(i, v):
    return [r["rid"] for r in b.db.query("sql", SQL_RID, name, JInt(i), JFloat(v), L.K).to_json_list()]


def op_iter(i, v):
    return [r.get_rid() for r in b.db.query("sql", SQL, name, JInt(i), JFloat(v), L.K)]


def op_javars(i, v):
    rs = jdb.query("sql", SQL, name, JInt(i), JFloat(v), L.K)
    out = []
    try:
        while rs.hasNext():
            out.append(str(rs.next().getProperty("@rid")))
    finally:
        rs.close()
    return out


def op_topk(i, v):
    return [str(r.rid()) for r in idx.topK(JInt(i), JFloat(v), L.K, None)]


def op_args(i, v):
    return (JInt(i), JFloat(v))


OPS = {"lane": op_lane, "projid": op_projid, "projrid": op_projrid, "iter": op_iter, "javars": op_javars, "topk": op_topk, "args": op_args}

# untimed: same answers, and the size of what the lane carries across per query
same = 0
for q in range(50):
    i, v = queries[q]
    a = op_lane(i, v)
    if a == op_iter(i, v) == op_javars(i, v) == op_topk(i, v) == op_projrid(i, v) and \
            b.resolve(a) == op_projid(i, v):
        same += 1
rows = b.db.query("sql", SQL, name, JInt(queries[0][0]), JFloat(queries[0][1]), L.K).to_json_list()
print(f"RESULT identical answers on {same}/50 queries across lane, projid (ids = lane RIDs resolved), projrid, iter, javars, topk; lane JSON for query 0 "
      f"{len(json.dumps(rows)):,} chars, keys {sorted(rows[0].keys())}", flush=True)

per = {k: [] for k in OPS}
for r in range(ROUNDS):
    for name_op, fn in OPS.items():
        m0 = mem_some_total()
        lat = []
        for i, v in queries:
            s = time.perf_counter()
            fn(i, v)
            lat.append((time.perf_counter() - s) * 1e3)
        m1 = mem_some_total()
        s_ = sorted(lat)
        p50, p99, mean = s_[len(s_) // 2], s_[int(len(s_) * 0.99)], statistics.mean(lat)
        print(f"ROUND {r} {name_op:6s} p50 {p50:8.3f} p99 {p99:8.3f} mean {mean:8.3f} ms memstall_us {m1 - m0}", flush=True)
        if r > 0:
            per[name_op].append((p50, p99, mean))
for name_op, xs in per.items():
    p50 = statistics.median(x[0] for x in xs)
    p99 = statistics.median(x[1] for x in xs)
    mean = statistics.median(x[2] for x in xs)
    print(f"RESULT {name_op:6s} p50 {p50:8.3f} ms  p99 {p99:8.3f} ms  mean {mean:8.3f} ms  (median of {len(xs)} rounds after a warm-up round)",
          flush=True)
b.close()
os._exit(0)
