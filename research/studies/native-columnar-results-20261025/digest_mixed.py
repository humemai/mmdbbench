#!/usr/bin/env python3
"""sha256 of the decoded rows of mixed-type queries (floats as the 8 bytes of the double, ints/bools/strings/dates/RIDs with their type) so the JVM wheel and the
native library in each reply mode (JSON, columns for every batch, default) can be compared. Data: tests/test_native_columnar_results.py (5000 rows, nulls, unicode,
ints at 2**31/2**53, -0.0/inf/nan, vectors of every length, dates) plus sparse records. BACKEND=native (SRC = bindings/python/src, ARCADEDB_NATIVE_LIB) or
BACKEND=jvm (SRC = extracted JVM wheel dir). usage: digest_mixed.py OUT.json DBDIR   env: SRC, TESTS (path of the test file)"""
import hashlib, importlib.util, json, os, re, shutil, sys
RIDS_EXACT = False  # "rids": a record id is compared by shape (independently built databases place records in other buckets); "rids_exact" (native only): by text
out, dbdir = sys.argv[1], sys.argv[2]
if os.environ["BACKEND"] == "native":
    os.environ["ARCADEDB_BACKEND"] = "native"
sys.path.insert(0, os.environ["SRC"])
import arcadedb_embedded as a
spec = importlib.util.spec_from_file_location("colt", os.environ["TESTS"]); t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
if os.path.exists(dbdir): shutil.rmtree(dbdir)
db = a.create_database(dbdir)
db, rows = t._db(db, 5000)
db.command("sql", "CREATE DOCUMENT TYPE Q")
for i in range(60):
    row = {"a": i}
    if i % 3: row["b"] = f"b{i}"
    if i % 4: row["c"] = i * 0.5
    db.insert_many("Q", [row])
QS = {"proj": ("SELECT id, big, d, flag, s, dt, dd, v FROM T ORDER BY id", ()),
      "rids": ("SELECT @rid AS r, @type AS t, id FROM T ORDER BY id", ()),
      "rids_exact": ("SELECT @rid AS r, @type AS t, id FROM T ORDER BY id", ()),
      "point": ("SELECT id, s, d FROM T WHERE id = :id", ({"id": 3},)),
      "sparse": ("SELECT a, b, c FROM Q ORDER BY a", ()),
      "nested": ("SELECT id, [id, id + 1] AS pair, {'k': id} AS m FROM T ORDER BY id", ()),
      "agg": ("SELECT count(*) AS c, avg(id) AS a FROM T", ())}
def nrm(v):
    if v is None: return "N"
    if hasattr(v, "tolist") and not isinstance(v, (str, bytes)): v = v.tolist()
    if isinstance(v, bool): return f"b{v}"
    if isinstance(v, int): return f"i{v}"
    if isinstance(v, float): return "f" + t.bits(v)
    if isinstance(v, (list, tuple)): return "[" + ",".join(nrm(x) for x in v) + "]"
    if isinstance(v, dict): return "{" + ",".join(f"{k}:{nrm(x)}" for k, x in sorted(v.items())) + "}"
    if type(v).__name__.endswith("RID"): return "rid:" + (str(v) if RIDS_EXACT else "ok" if re.fullmatch(r"#\d+:\d+", str(v)) else str(v))  # native gives a RID, the JVM wheel a DatabaseRID (backlog P-02, not this change): compare the text
    return type(v).__name__ + ":" + str(v)
def digest(sql, args):
    got = db.query("sql", sql, *args).to_list(); h = hashlib.sha256()
    for r in got:
        h.update("|".join(f"{k}={nrm(r.get(k))}" for k in sorted(r.keys())).encode()); h.update(b"\n")
    return {"rows": len(got), "sha256": h.hexdigest()[:20]}
res = {"_sample_rids": [{k: [type(v).__name__, str(v)] for k, v in r.items()} for r in db.query("sql", QS["rids"][0]).to_list()[:2]]}
modes = {"json": (False, None), "cols": (True, 1), "default": (True, 16)} if os.environ["BACKEND"] == "native" else {"jvm": (None, None)}
for q, (sql, args) in QS.items():
    if q == "rids_exact" and os.environ["BACKEND"] != "native": continue
    RIDS_EXACT = q == "rids_exact"
    res[q] = {}
    for label, (c, m) in modes.items():
        with t.mode(c, m): res[q][label] = digest(sql, args)
if os.environ["BACKEND"] == "native":
    res["_counts"] = {"frames": t.lib.col_frames, "json": t.lib.col_json}
json.dump(res, open(out, "w"), indent=1); db.close()
