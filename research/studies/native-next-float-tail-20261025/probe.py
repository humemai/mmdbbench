#!/usr/bin/env python3
"""Warm query wall time of the native wheel split into stages. UNTIMED / indicative (not ab.py): one process, no profiler.
usage: probe.py OUT.json DBDIR      env: NAT=<extracted wheel dir holding arcadedb_native/>  [QUERIES=a,b]  [SCALE=1.0 multiplies iteration counts]
Passes per query (same process, same database, warm):
  A  plain wall: db.query(...).to_list() per iteration, no wrappers (what a user pays).
  B  the same with stage clocks around the wheel's own functions: the foreign call (ctypes -> image), string_at (strlen + copy into a bytes),
     the float-tail slice, utf-8 decode, arcadedb_free, and codec.loads (json.loads + object_hook). The image side is the foreign call; its
     exec timers come from arcadedb_n_diag (delta over the loop); a build with the out_timers_ns patch adds encode / getBytes / copy.
  C  engine only: arcadedb_n_cmd with a huge first batch (Prefetched pulls every row, encodes nothing) + close; the foreign call alone.
  F  crossing floor: arcadedb_n_rs_close(0) through lib.call (ffi + OK() reply + string_at + free).
Result of every query is checked (row count) before timing."""
import collections, ctypes, gc, hashlib, json, os, random, resource, shutil, statistics, sys, time

out_path, dbdir = sys.argv[1], sys.argv[2]
os.environ["ARCADEDB_BACKEND"] = "native"
sys.path.insert(0, os.environ["NAT"])
import arcadedb_native as a
from arcadedb_native._native import codec, database as ndb, lib

pc = time.perf_counter_ns
SCALE = float(os.environ.get("SCALE", "1"))
ND, NP, DEG, DIM = 100_000, 5_000, 10, 32

if os.path.exists(dbdir):
    shutil.rmtree(dbdir)
rng = random.Random(7)
t0 = time.time()
db = a.create_database(dbdir)
db.command("sql", "CREATE DOCUMENT TYPE D").close()
for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("vec", "ARRAY_OF_FLOATS")):
    db.command("sql", f"CREATE PROPERTY D.{p} {ty}").close()
db.command("sql", "CREATE INDEX ON D (id) UNIQUE").close()
CATS = [f"category-{i}" for i in range(20)]
rows = []
for i in range(ND):
    rows.append({"id": i, "grp": i % 10, "val": rng.random() * 1000, "cat": CATS[i % 20],
                 "txt": "t" + "x" * rng.randint(5, 29), "vec": [rng.random() for _ in range(DIM)]})
for s in range(0, ND, 10_000):
    db.insert_many("D", rows[s:s + 10_000])
db.command("sql", "CREATE VERTEX TYPE P").close()
db.command("sql", "CREATE PROPERTY P.id INTEGER").close()
db.command("sql", "CREATE EDGE TYPE E").close()
db.command("sql", "CREATE INDEX ON P (id) UNIQUE").close()
with db.transaction():
    for i in range(NP):
        db.command("sql", "CREATE VERTEX P SET id = ?, name = ?, score = ?", i, f"person-{i}", rng.random()).close()
with db.transaction():
    for i in range(NP):
        for j in rng.sample(range(NP), DEG):
            db.command("sql", "CREATE EDGE E FROM (SELECT FROM P WHERE id = ?) TO (SELECT FROM P WHERE id = ?)", i, j).close()
print(f"built {ND} docs + {NP} vertices/{NP * DEG} edges in {time.time() - t0:.1f}s", flush=True)

IDS = [rng.randrange(ND) for _ in range(5000)]
PIDS = [rng.randrange(NP) for _ in range(5000)]
# name, language, text, params(i) -> dict or None, expected rows, iterations (A, B, C), warm-up iterations
Q = [
    ("pt_sql_rec", "sql", "SELECT FROM D WHERE id = :id", lambda i: {"id": IDS[i % 5000]}, 1, 20000, 200),
    ("pt_sql_scalar", "sql", "SELECT id, cat, val FROM D WHERE id = :id", lambda i: {"id": IDS[i % 5000]}, 1, 20000, 200),
    ("pt_cypher", "opencypher", "MATCH (n:P {id: $id}) RETURN n.id AS id, n.name AS name, n.score AS score", lambda i: {"id": PIDS[i % 5000]}, 1, 10000, 200),
    ("hop2_cypher", "opencypher", "MATCH (a:P {id: $id})-[:E]->(b)-[:E]->(c) RETURN c.id AS id, c.name AS name, c.score AS score", lambda i: {"id": PIDS[i % 5000]}, DEG * DEG, 1500, 50),
    ("agg_sql", "sql", "SELECT grp, count(*) AS c, avg(val) AS m, max(val) AS mx FROM D GROUP BY grp", lambda i: None, 10, 40, 3),
    ("wide10k_proj", "sql", "SELECT id, grp, val, cat, txt, vec FROM D LIMIT 10000", lambda i: None, 10000, 20, 3),
    ("wide10k_star", "sql", "SELECT FROM D LIMIT 10000", lambda i: None, 10000, 20, 3),
    ("wide100k_proj", "sql", "SELECT id, grp, val, cat, txt, vec FROM D LIMIT 100000", lambda i: None, 100000, 6, 2),
]
if os.environ.get("QUERIES"):
    Q = [q for q in Q if q[0] in os.environ["QUERIES"].split(",")]

def run(q, i):
    par = q[3](i)
    return db.query(q[1], q[2], par).to_list() if par is not None else db.query(q[1], q[2]).to_list()

# ---- stage clocks around the wheel's functions (pass B only)
S = collections.defaultdict(int); N = collections.Counter()

def call_bin(name, *args):
    L = lib._lib or lib._load(); th = lib._thread_handle()
    t0 = pc(); ptr = getattr(L, name)(th, *args); t1 = pc()
    try:
        raw = ctypes.string_at(ptr); t2 = pc()
        floats = None; fb = 0
        if raw.endswith(b"}"):
            i = raw.rfind(b',"bin":', max(0, len(raw) - 40))
            if i >= 0:
                n = int(raw[i + 7:-1])
                import numpy as np
                off = (len(raw) + 1 + 3) & ~3
                floats = np.frombuffer(ctypes.string_at(ptr + off, 4 * n), dtype=np.float32); fb = 4 * n
                raw = raw[:i] + b"}"
        t3 = pc()
    finally:
        L.arcadedb_free(th, ptr)
    t4 = pc()
    text = raw.decode("utf-8"); t5 = pc()
    k = "exec" if name.startswith("arcadedb_n_exec") else "next"
    S["ffi_" + k] += t1 - t0; S["string_at"] += t2 - t1; S["tail"] += t3 - t2; S["free"] += t4 - t3; S["decode"] += t5 - t4
    S["bytes"] += len(raw) + fb; S["float_tail_bytes"] += fb; N["calls_" + k] += 1
    return text, floats

def call(name, *args):
    L = lib._lib or lib._load(); th = lib._thread_handle()
    t0 = pc(); ptr = getattr(L, name)(th, *args); t1 = pc()
    try:
        raw = ctypes.string_at(ptr); t2 = pc()
    finally:
        L.arcadedb_free(th, ptr)
    t3 = pc()
    text = raw.decode("utf-8"); t4 = pc()
    k = "exec" if name.startswith("arcadedb_n_exec") else "next" if name == "arcadedb_n_next" else "other"
    S["ffi_" + k] += t1 - t0; S["string_at"] += t2 - t1; S["free"] += t3 - t2; S["decode"] += t4 - t3
    S["bytes"] += len(raw); N["calls_" + k] += 1
    return text

orig_call_bin, orig_call, orig_loads = lib.call_bin, lib.call, ndb.loads
def loads(text, floats=None):
    t = pc(); r = codec.loads(text, floats); S["loads"] += pc() - t; return r

def timers():
    d = lib.diag()
    return dict(d.get("exec_timers_ns", {})), dict(d.get("out_timers_ns", {}))

res = {"nat": os.environ["NAT"], "dim": DIM, "nd": ND, "np": NP, "queries": {}}
floor_n = 50_000
lib.call("arcadedb_n_rs_close", 0)
t = pc()
for _ in range(floor_n):
    lib.call("arcadedb_n_rs_close", 0)
res["floor_us"] = (pc() - t) / floor_n / 1000

for q in Q:
    name, lang, text, pf, expect, iters, warm = q
    iters = max(3, int(iters * SCALE)); warm = max(2, int(warm * SCALE))
    for i in range(warm):
        r = run(q, i)
    assert len(r) == expect, (name, len(r), expect)
    R = {"rows": len(r), "iters": iters}
    gc.collect()
    # pass A: plain
    ts = []
    for i in range(iters):
        t = pc(); run(q, i); ts.append(pc() - t)
    R["A_us_median"] = statistics.median(ts) / 1000; R["A_us_mean"] = statistics.fmean(ts) / 1000
    # pass B: stage clocks
    S.clear(); N.clear()
    e0, o0 = timers()
    lib.call_bin, lib.call, ndb.loads = call_bin, call, loads
    gc.collect(); tb = pc()
    for i in range(iters):
        run(q, i)
    wall = pc() - tb
    lib.call_bin, lib.call, ndb.loads = orig_call_bin, orig_call, orig_loads
    e1, o1 = timers()
    R["B_us_mean"] = wall / iters / 1000
    R["B"] = {k: v / iters / 1000 for k, v in S.items() if k not in ("bytes", "float_tail_bytes")}
    R["B"]["reply_bytes"] = S["bytes"] / iters; R["B"]["float_tail_bytes"] = S["float_tail_bytes"] / iters
    R["B"]["calls_exec"] = N["calls_exec"] / iters; R["B"]["calls_next"] = N["calls_next"] / iters
    R["B"]["diag_exec_us"] = {k: (e1[k] - e0[k]) / iters / 1000 for k in ("args", "json", "engine", "reply")}
    if o1:
        R["B"]["diag_out_us"] = {k: (o1[k] - o0.get(k, 0)) / iters / 1000 for k in o1 if k != "calls"}
        R["B"]["diag_out_calls"] = (o1.get("calls", 0) - o0.get("calls", 0)) / iters
    # pass C: engine only (rows pulled into the Prefetched cursor, nothing encoded)
    tc = []; L = lib._lib
    for i in range(iters):
        par = pf(i); ptxt, buf, cnt = codec.encode_params((par,) if par is not None else (), binary=True)
        th = lib._thread_handle()
        t = pc(); rid = lib.cmd(db._h, 0, lib.bc(lang), lib.bc(text), lib.bc(ptxt), buf, cnt, 10_000_000); tc.append(pc() - t)
        assert rid > 0, lib.last_error()
        lib.close_rs(rid)
    lib.flush_closes()
    R["C_us_mean"] = statistics.fmean(tc) / 1000; R["C_us_median"] = statistics.median(tc) / 1000
    # pass D: digest of the reply content (text + float tail) of the first three runs: equal across builds/modes = same bytes to Python
    H = hashlib.sha256(); CAP = []
    def d_call_bin(n, *a):
        t, f = orig_call_bin(n, *a); H.update(t.encode()); CAP.append((t, f))
        if f is not None: H.update(f.tobytes())
        return t, f
    def d_call(n, *a):
        t = orig_call(n, *a); H.update(t.encode()); CAP.append((t, None)); return t
    lib.call_bin, lib.call = d_call_bin, d_call
    for i in range(1 if "100k" in name else 3):
        CAP.clear()
        r = run(q, i)
    lib.call_bin, lib.call = orig_call_bin, orig_call
    R["digest"] = H.hexdigest()[:16]
    # pass E: Python-side decode, in isolation, on the captured replies of the last run (the replies of one query): json.loads with the wheel's
    # object_hook (codec.loads), plain json.loads, and the floor of a columnar transport: rebuilding the same rows from column buffers
    # (numpy int64 / float64 / float32 matrix .tolist(), strings sliced from one decoded blob) without any JSON text
    last = list(CAP)
    reps = 2000 if len(r) <= 10 else 200 if len(r) <= 1000 else 3
    def tm(fn):
        best = None
        for _ in range(5):
            t = pc()
            for _ in range(reps): fn()
            d = (pc() - t) / reps
            best = d if best is None else min(best, d)
        return best / 1000
    R["E_hook_us"] = tm(lambda: [codec.loads(t, f) for t, f in last])
    R["E_plain_us"] = tm(lambda: [json.loads(t) for t, f in last])
    import numpy as np
    names = list(r[0].keys()); colsd = []
    for nm in names:
        v = [row[nm] for row in r]
        if isinstance(v[0], list): colsd.append((nm, "m", np.asarray(v, dtype=np.float32)))
        elif isinstance(v[0], bool): colsd.append((nm, "o", v))
        elif isinstance(v[0], int): colsd.append((nm, "n", np.asarray(v, dtype=np.int64)))
        elif isinstance(v[0], float): colsd.append((nm, "n", np.asarray(v, dtype=np.float64)))
        elif isinstance(v[0], str) and v[0].isascii() and all(x.isascii() for x in v):
            blob = "".join(v).encode(); offs = np.cumsum([0] + [len(x) for x in v]); colsd.append((nm, "s", (blob, offs)))
        else: colsd.append((nm, "o", v))
    def rebuild():
        cols = []
        for nm, k, d in colsd:
            if k == "s":
                txt = d[0].decode(); o = d[1].tolist(); cols.append([txt[o[j]:o[j + 1]] for j in range(len(o) - 1)])
            elif k == "o": cols.append(d)
            else: cols.append(d.tolist())
        return [dict(zip(names, t)) for t in zip(*cols)]
    R["E_floor_us"] = tm(rebuild)
    res["queries"][name] = R
    print(f"{name}: A {R['A_us_mean']:.1f} us, B {R['B_us_mean']:.1f} us, C {R['C_us_mean']:.1f} us, {R['B']['reply_bytes']:.0f} B", flush=True)

res["maxrss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
res["diag"] = {k: v for k, v in lib.diag().items() if k in ("exec_timers_ns", "out_timers_ns", "max_heap")}
json.dump(res, open(out_path, "w"), indent=1)
db.close()
