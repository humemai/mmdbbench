#!/usr/bin/env python3
"""One bulk-insert load, one process, wall-clock stage splits. UNTIMED / indicative (not ab.py).
usage: probe.py OUTJSON DBROOT
env: BACKEND=native|jvm-main|jvm-branch   MODE=json|cols|sql   COLS=mixed|numvec|num   N=1000000  DIM=32  IDX=0|1  SLICE=100000
Columns: mixed = id,grp (int), val (double), cat,txt (str), vec (DIM float32); numvec = id,grp,val,vec; num = id,grp,val.
json = insert_many of dict rows built from the columns the way dataframe.py does (tolist + dict(zip)), slices of SLICE rows;
cols = one insert_columns call; sql = one INSERT ... SET :params per row (JSON params), N capped by SQL_N.
Stage clocks wrap the wheel's own functions (no engine change): native: json_bulk_dumps / json.dumps / lib.b / lib.call / commit;
JVM: json_bulk_dumps / split_float_vectors / the whole chunk call / commit."""
import collections, json, os, resource, shutil, sys, time

BACKEND = os.environ["BACKEND"]; MODE = os.environ["MODE"]; COLS = os.environ.get("COLS", "mixed")
N = int(os.environ.get("N", 1_000_000)); DIM = int(os.environ.get("DIM", 32)); IDX = os.environ.get("IDX", "0") == "1"
SLICE = int(os.environ.get("SLICE", 100_000)); HOME = os.path.expanduser("~/build-scratch")
if MODE == "sql":
    N = min(N, int(os.environ.get("SQL_N", 100_000)))
out, root = sys.argv[1], sys.argv[2]
if BACKEND == "native":
    os.environ["ARCADEDB_BACKEND"] = "native"
    sys.path.insert(0, os.environ.get("NAT") or f"{HOME}/gc-split/nat")  # NAT: another extracted wheel (the columnar prototype)
    import arcadedb_native as a
else:
    sys.path.insert(0, f"{HOME}/native-json-transport/{BACKEND}")
    import arcadedb_embedded as a
import numpy as np

pc = time.perf_counter
T = collections.defaultdict(float); C = collections.Counter()
R = {"backend": BACKEND, "mode": MODE, "cols": COLS, "N": N, "dim": DIM, "idx": IDX, "slice": SLICE}

def timed(fn, key, count=None):
    def w(*args, **kw):
        t = pc()
        try:
            return fn(*args, **kw)
        finally:
            T[key] += pc() - t; C[key] += 1
            if count is not None:
                try: C[key + "_bytes"] += count(*args, **kw)
                except Exception: pass
    return w

# ---- data, before the clock
t = pc()
rng = np.random.default_rng(7)
ids = np.arange(N, dtype=np.int64); grp = ids % 1000; val = (ids * 37 % 10007) / 7.0
cat = ["c%d" % (k % 20) for k in range(N)] if COLS == "mixed" else None
txt = ["row-%d-%s" % (k, "x" * (k % 24)) for k in range(N)] if COLS == "mixed" else None
vec = rng.standard_normal((N, DIM), dtype=np.float32) if COLS != "num" else None
R["data_gen_s"] = round(pc() - t, 2)
data = {"id": ids, "grp": grp, "val": val}
if COLS == "mixed": data.update({"cat": cat, "txt": txt})
if vec is not None: data["vec"] = vec
names = list(data)

# ---- stage patches
if BACKEND == "native":
    from arcadedb_native import type_conversion as tc
    from arcadedb_native._native import database as ndb, lib as nlib, bulk as nbulk
    class JsonProxy:
        def __getattr__(self, k): return getattr(json, k)
        dumps = staticmethod(timed(json.dumps, "py_json_dumps", lambda rows, **k: 0))
    tc.json = JsonProxy()
    ndb.json_bulk_dumps = timed(tc.json_bulk_dumps, "py_serialize_total")      # validation loop + json.dumps
    nlib.b = timed(nlib.b, "py_encode_utf8", lambda v: len(v) if isinstance(v, (bytes, str)) else 0)
    _call = nlib.call
    def call(name, *args):
        t = pc()
        try: return _call(name, *args)
        finally:
            T["cross_" + name] += pc() - t; C["cross_" + name] += 1
            for x in args:
                if isinstance(x, bytes): C["cross_" + name + "_bytes"] += len(x)
    nlib.call = call
    try:  # the columnar prototype wheel only: Python-side packing (transpose of dict rows, column layout)
        from arcadedb_native._native import columnar as ncol
        ncol.pack = timed(ncol.pack, "py_pack")
        ncol.rows_to_columns = timed(ncol.rows_to_columns, "py_transpose")
    except ImportError:
        pass
    ndb.NativeDatabase.commit = timed(ndb.NativeDatabase.commit, "commit")
else:
    from arcadedb_embedded import core, type_conversion as tc
    core.json_bulk_dumps = timed(core.json_bulk_dumps, "py_serialize_total")
    if hasattr(core, "split_float_vectors"):
        core.split_float_vectors = timed(core.split_float_vectors, "py_split_vectors")
    core.Database._insert_many_chunk = timed(core.Database._insert_many_chunk, "chunk_total")
    core.Database.commit = timed(core.Database.commit, "commit")

# ---- database
path = os.path.join(root, f"pj_{BACKEND}_{MODE}_{COLS}_{int(IDX)}"); shutil.rmtree(path, ignore_errors=True)
os.makedirs(root, exist_ok=True)
db = a.create_database(path)
db.command("sql", "CREATE DOCUMENT TYPE D").close()
for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING")):
    if p in data: db.command("sql", f"CREATE PROPERTY D.{p} {ty}").close()
if vec is not None: db.command("sql", "CREATE PROPERTY D.vec ARRAY_OF_FLOATS").close()
if IDX: db.command("sql", "CREATE INDEX ON D (id) UNIQUE").close()
T.clear(); C.clear()

# ---- the load
t_load = pc()
if MODE == "json":
    for lo in range(0, N, SLICE):
        hi = min(N, lo + SLICE)
        t = pc()
        lists = [data[k][lo:hi].tolist() if hasattr(data[k], "tolist") else data[k][lo:hi] for k in names]
        T["py_tolist"] += pc() - t
        t = pc()
        rows = [dict(zip(names, r)) for r in zip(*lists)]
        T["py_dict_build"] += pc() - t
        t = pc()
        db.insert_many("D", rows)
        T["insert_many_call"] += pc() - t
        del lists, rows
elif MODE == "cols":
    t = pc()
    db.insert_columns("D", data, commit_every=10_000)
    T["insert_columns_call"] += pc() - t
elif MODE == "sql":
    lists = [data[k].tolist() if hasattr(data[k], "tolist") else data[k] for k in names]
    sets = ", ".join(f"{k} = :{k}" for k in names)
    db.begin(); t = pc()
    for i, r in enumerate(zip(*lists)):
        db.command("sql", f"INSERT INTO D SET {sets}", dict(zip(names, r))).close()
        if (i + 1) % 10_000 == 0:
            db.commit(); db.begin()
    db.commit(); T["sql_loop"] += pc() - t
load_s = pc() - t_load
R["load_s"] = round(load_s, 3); R["rows_per_s"] = round(N / load_s)

# ---- crossing-only probe: an empty row list padded with whitespace to the average chunk size (strlen + copy into the image + whitespace scan)
if os.environ.get("PROBE") == "1" and BACKEND == "native" and MODE == "json" and C.get("cross_arcadedb_n_insert_rows"):
    avg = int(C["cross_arcadedb_n_insert_rows_bytes"] / C["cross_arcadedb_n_insert_rows"])
    pad = b"[]" + b" " * avg
    t = pc()
    for _ in range(50): _call("arcadedb_n_insert_rows", db._h, b"D", pad)
    R["crossing_only_ms_per_chunk"] = round((pc() - t) / 50 * 1000, 2); R["crossing_probe_bytes"] = avg

# ---- checks
cnt = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]
chk = db.query("sql", "SELECT FROM D WHERE id = 7").to_list() if IDX or N < 200_000 else db.query("sql", "SELECT FROM D LIMIT 1").to_list()
R["count"] = cnt; R["ok_count"] = (cnt == N)
if chk and COLS == "mixed":
    r0 = chk[0]; i = int(r0["id"]) if "id" in r0 else None
    R["ok_str"] = bool(i is not None and r0.get("cat") == data["cat"][i] and r0.get("txt") == data["txt"][i])
if chk and vec is not None:
    r0 = chk[0]; i = int(r0["id"]) if "id" in r0 else None
    v = np.asarray(r0["vec"], dtype=np.float32) if "vec" in r0 else None
    R["ok_vec"] = bool(i is not None and v is not None and np.array_equal(v, vec[i]))
R["T"] = {k: round(v, 3) for k, v in T.items()}; R["C"] = dict(C)
R["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
db.close()
json.dump(R, open(out, "w"), indent=1)
print("RESULT", json.dumps(R), flush=True)
