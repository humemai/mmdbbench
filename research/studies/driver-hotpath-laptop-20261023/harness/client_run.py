#!/usr/bin/env python3
"""One client process for one route: every operation of the plan, per-call wall latency, client CPU per call (time.process_time over
the block), server container CPU per call (cgroup cpu.stat over the block), answer digests, write read-back checks. Prints one
`RESULT {json}` line. usage: client_run.py ROUTE REP CGROUP_CPU_STAT [--ops a,b,c] [--calls N] [--warm N]. ASCII only."""
import argparse
import gzip
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import routes as R  # noqa: E402
from routes import *  # noqa: E402,F401,F403

ap = argparse.ArgumentParser()
ap.add_argument("route")
ap.add_argument("rep", type=int)
ap.add_argument("cgstat")
ap.add_argument("--ops", default="")
ap.add_argument("--calls", type=int, default=2000)
ap.add_argument("--warm", type=int, default=500)
ap.add_argument("--bulk-calls", type=int, default=10)
ap.add_argument("--rawdir", default="")
ap.add_argument("--no-digest", action="store_true")
args = ap.parse_args()

PLAN = ["ping", "sql.noop", "cy.noop", "sql.read1", "cy.read1", "sql.update1", "cy.update1", "sql.tx1", "sql.insert1", "cy.insert1",
        "sql.read100", "cy.read100", "vec.sql", "vec.native", "ts.last", "ts.native_last", "ts.range", "ts.native_range",
        "sql.bulk", "sql.bulk_many", "sql.bulk_unary", "sql.bulk_content", "cy.bulk", "cy.bulk_unwind", "cy.bulk_graphbatch", "ts.ingest", "ts.ingest_unary"]
BULK = [p for p in PLAN if ".bulk" in p or ".ingest" in p]

route = make_route(args.route)
ops = route.ops()
aops = route.aops() if hasattr(route, "aops") else {}
want = [o for o in (args.ops.split(",") if args.ops else PLAN) if o in ops]
SALT["v"] = (args.rep * 131 + sum(map(ord, args.route)) * 7) % 997


def server_cpu_us():
    with open(args.cgstat) as f:
        for ln in f:
            if ln.startswith("usage_usec"):
                return int(ln.split()[1])
    return 0


# an untimed lean HTTP session for cleanup and read-back verification (never part of a route's timed section)
import lean_http  # noqa: E402
_chk = lean_http.Session()
_chk.auth = (USER, PASSWORD)
_base = "http://%s:%d/api/v1" % (HOST, HTTP_PORT)


def chk(cmd, endpoint="command", language="sql", params=None):
    body = {"language": language, "command": cmd}
    if params is not None:
        body["params"] = params
    r = _chk.post("%s/%s/%s" % (_base, endpoint, DB), json=body, timeout=3600)
    r.raise_for_status()
    return r.json()["result"]


def cleanup_inserts():
    chk("DELETE FROM Crud WHERE ckey >= %d" % INSERT_BASE)
    chk("MATCH (q:Person) WHERE q.id >= %d DETACH DELETE q" % INSERT_BASE, language="cypher")


def cleanup_bulk():
    chk("DELETE FROM BulkDoc")
    chk("DELETE FROM BulkPerson")


def cleanup_ts():
    """Time-series data cannot be deleted (TRUNCATE and DELETE leave it), so the ingest target is dropped and created again."""
    chk("DROP TYPE PointIn")
    chk(TS_DDL % "PointIn")


ORIG_AGES = None


def restore_updates():
    """Untimed: put every value the update operations wrote back to its loaded value, so the next route's read answers start from the same data."""
    global ORIG_AGES
    chk("UPDATE Crud SET qty = 1 WHERE qty <> 1")
    if ORIG_AGES is None:
        ORIG_AGES = [{"id": i, "age": age} for i, _, age, _, _ in persons()]
    chk("UNWIND $rows AS r MATCH (q:Person) WHERE q.id = r.id SET q.age = r.age", language="cypher", params={"rows": ORIG_AGES})


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


def norm(x):
    return round(x, 6) if isinstance(x, float) else x


def canon(rows, cols, sort=True):
    out = []
    for r in rows:
        if isinstance(r, dict):
            out.append(tuple(norm(r[c]) for c in cols))
        else:
            out.append(tuple(norm(x) for x in r))
    return sorted(out) if sort else out


def answers(op, fn):
    """The digest of the route's answers to a fixed probe set (untimed)."""
    if op == "ping":
        return None
    if op in ("sql.noop", "cy.noop"):
        return digest(canon(fn(0), COLS[op]))
    if op in ("sql.read1", "cy.read1"):
        return digest([canon(fn(i), COLS[op]) for i in range(50)])
    if op in ("sql.read100", "cy.read100"):
        return digest([canon(fn(i), COLS[op]) for i in range(10)])
    if op == "vec.sql":
        return digest([[t[0] for t in canon(fn(i), COLS[op], sort=False)] for i in range(20)])
    if op == "vec.native":
        return digest([[row["vid"] for row in fn(i)] for i in range(20)])
    if op == "ts.last":   # the value column only: the timestamp is a string, a datetime or an epoch depending on the route
        return digest([[row["uu"] if isinstance(row, dict) else row[1] for row in fn(0)]])
    if op == "ts.native_last":
        return digest([[fn(0)[2]]])
    if op == "ts.range":
        return digest([[row["v"] if isinstance(row, dict) else row[1] for row in fn(0)]])
    if op == "ts.native_range":
        return digest([[v for _, v in fn(0)]])
    return None


def verify_write(op, fn):
    """Write through the route, read back through lean HTTP. Returns True when the post-state is exactly what the route wrote."""
    SALT["v"] = 424242
    if op in ("sql.update1", "cy.update1", "sql.tx1"):
        restore_updates()   # the read-back must see this route's writes only
    if op in ("sql.update1", "sql.tx1"):
        exp = {}
        for i in range(20):
            fn(i)
            exp[CK[i % N_SEQ]] = upd_val(i)
        got = {r["ckey"]: r["qty"] for r in chk("SELECT ckey, qty FROM Crud WHERE ckey IN :k", "query", params={"k": list(exp)})}
        return got == exp
    if op == "cy.update1":
        exp = {}
        for i in range(20):
            fn(i)
            exp[PID[i % N_SEQ]] = upd_val(i)
        got = {r["id"]: r["age"] for r in chk("MATCH (p:Person) WHERE p.id IN $k RETURN p.id AS id, p.age AS age", "query", "cypher", {"k": list(exp)})}
        return got == exp
    if op == "sql.insert1":
        for i in range(5):
            fn(i)
        got = chk("SELECT ckey, pkey, qty FROM Crud WHERE ckey >= %d ORDER BY ckey" % INSERT_BASE, "query")
        ok = [(r["ckey"], r["pkey"], r["qty"]) for r in got] == [(INSERT_BASE + i, i % 1000, 1) for i in range(5)]
        cleanup_inserts()
        return ok
    if op == "cy.insert1":
        for i in range(5):
            fn(i)
        got = chk("MATCH (q:Person) WHERE q.id >= %d RETURN q.id AS id, q.name AS name ORDER BY id" % INSERT_BASE, "query", "cypher")
        edges = chk("MATCH (p:Person)-[k:KNOWS]->(q:Person) WHERE q.id >= %d RETURN count(k) AS n" % INSERT_BASE, "query", "cypher")
        ok = [(r["id"], r["name"]) for r in got] == [(INSERT_BASE + i, "w%d" % (INSERT_BASE + i)) for i in range(5)] and edges[0]["n"] == 5
        cleanup_inserts()
        return ok
    return None


def bulk_check(op):
    if op.startswith("ts."):
        r = chk("SELECT count(*) AS n, sum(uu) AS s FROM PointIn", "query")[0]
        return r["n"] == TS_INGEST and abs(r["s"] - sum(p[2] for p in ts_ingest_points())) < 1e-6
    if op.startswith("sql."):
        r = chk("SELECT count(*) AS n, sum(val) AS s FROM BulkDoc", "query")[0]
        exp = sum((BULK_BASE + i) * 0.5 for i in range(BULK_ROWS))
        return r["n"] == BULK_ROWS and abs(r["s"] - exp) < 1e-3
    r = chk("MATCH (q:BulkPerson) RETURN count(q) AS n, sum(q.age) AS s", "query", "cypher")[0]
    exp = sum(20 + i % 50 for i in range(BULK_ROWS))
    return r["n"] == BULK_ROWS and r["s"] == exp


result = {"route": route.name, "rep": args.rep, "ops": {}, "digests": {}, "checks": {}, "salt": SALT["v"], "pid": os.getpid()}
cleanup_inserts()
cleanup_bulk()
restore_updates()   # a killed earlier process may have left written values behind
if any(o.startswith("ts.ingest") for o in want):
    cleanup_ts()
raw = {}
t_start = time.time()
for op in want:
    fn = ops[op]
    if op in BULK:
        fam = op.split(".")[0]
        rows = bulk_doc_rows(BULK_BASE) if fam == "sql" else (ts_ingest_points() if fam == "ts" else R.bulk_rows_person(BULK_BASE))
        clean = cleanup_ts if fam == "ts" else cleanup_bulk
        lat = []
        c0 = time.process_time(); s0 = server_cpu_us(); w0 = time.perf_counter()
        fn(rows)          # warm-up call (untimed: not counted below), checked, cleaned
        ok = bulk_check(op)
        clean()
        c0 = time.process_time(); s0 = server_cpu_us(); w0 = time.perf_counter()
        spent_c = spent_s = spent_w = 0.0
        for j in range(args.bulk_calls):
            c0 = time.process_time(); s0 = server_cpu_us(); a = time.perf_counter()
            fn(rows)
            b = time.perf_counter(); c1 = time.process_time(); s1 = server_cpu_us()
            lat.append(b - a); spent_c += c1 - c0; spent_s += s1 - s0; spent_w += b - a
            clean()
        n = args.bulk_calls
        lat_s = sorted(lat)
        result["ops"][op] = {"n": n, "p50_us": lat_s[n // 2] * 1e6, "p99_us": lat_s[-1] * 1e6, "mean_us": spent_w / n * 1e6, "min_us": lat_s[0] * 1e6,
                             "client_cpu_us": spent_c / n * 1e6, "server_cpu_us": spent_s / n, "rows": BULK_ROWS}
        result["checks"][op] = bool(ok)
        raw[op] = [x * 1e6 for x in lat]
        continue
    # 1. the answers (untimed), and for writes the read-back check
    if not args.no_digest:
        if op in ("sql.update1", "cy.update1", "sql.tx1", "sql.insert1", "cy.insert1"):
            result["checks"][op] = verify_write(op, fn)
            SALT["v"] = result["salt"]
        else:
            result["digests"][op] = answers(op, fn)
    # 2. warm-up, then the timed block
    base = 0
    if op.endswith("insert1"):
        base = 100   # the check above used 0..4 and removed them
    pc = time.perf_counter
    if op in aops:
        # round 3, async facade: warm-up and the timed block run inside ONE running event loop, awaiting each call in turn
        afn = aops[op]
        async def _timed():
            for i in range(base, base + args.warm):
                await afn(i)
            lat_ = [0.0] * args.calls
            c0_ = time.process_time(); s0_ = server_cpu_us(); w0_ = pc()
            for j in range(args.calls):
                a_ = pc()
                await afn(base + args.warm + j)
                lat_[j] = pc() - a_
            return lat_, w0_, pc(), c0_, time.process_time(), s0_, server_cpu_us()
        lat, w0, w1, c0, c1, s0, s1 = route.loop.run_until_complete(_timed())
    else:
        for i in range(base, base + args.warm):
            fn(i)
        lat = [0.0] * args.calls
        c0 = time.process_time(); s0 = server_cpu_us(); w0 = pc()
        for j in range(args.calls):
            a = pc()
            fn(base + args.warm + j)
            lat[j] = pc() - a
        w1 = pc(); c1 = time.process_time(); s1 = server_cpu_us()
    n = args.calls
    ls = sorted(lat)
    result["ops"][op] = {"n": n, "p50_us": ls[n // 2] * 1e6, "p99_us": ls[int(n * 0.99)] * 1e6, "mean_us": (w1 - w0) / n * 1e6, "min_us": ls[0] * 1e6,
                         "client_cpu_us": (c1 - c0) / n * 1e6, "server_cpu_us": (s1 - s0) / n}
    raw[op] = [x * 1e6 for x in lat]
    if op.endswith("insert1"):
        cleanup_inserts()
    if op.endswith("update1") or op.endswith("tx1"):
        restore_updates()
cleanup_inserts()
cleanup_bulk()
result["wall_s"] = time.time() - t_start
try:
    import resource
    result["maxrss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
except Exception:
    pass
if args.rawdir:
    os.makedirs(args.rawdir, exist_ok=True)
    with gzip.open(os.path.join(args.rawdir, "%s-r%d.json.gz" % (route.name, args.rep)), "wt") as f:
        json.dump({k: [round(x, 1) for x in v] for k, v in raw.items()}, f)
import platform
prov = {"python": platform.python_version(), "cpuset": os.sched_getaffinity(0) and sorted(os.sched_getaffinity(0))}
for mod in ("httpx", "httpcore", "h11", "anyio", "attrs", "requests", "orjson", "msgspec", "arcadedb_driver"):
    if mod in sys.modules:
        prov[mod] = getattr(sys.modules[mod], "__version__", "?")
if "arcadedb_driver" in sys.modules:
    prov["arcadedb_driver_file"] = sys.modules["arcadedb_driver"].__file__
result["provenance"] = prov
route.close()
print("RESULT " + json.dumps(result))
