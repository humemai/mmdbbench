#!/usr/bin/env python3
"""REMOVE WHEN: the json-list-untagged-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python issue 219 / PR 223. jl_ab.py ARM: ONE fresh process on the NATIVE build (ARM A|B|Z only names the work dir and the expected tree; the arm is the tree on PYTHONPATH, run_one.sh).
Workload: the paper-read shapes of ../paper-read-probes-20261104/probe_json_list.py (fixture: JL_N Person vertices (id, name, age, city) with a UNIQUE_HASH index on id, a Doc(id, score) table of 1000 rows), each read as `db.query(lang, text, *args).to_json_list()`: point (1 row), top10_3col, hist100,
scan4_r100 (100 rows x 4 columns), sparse10. Figures (median microseconds per call over the repetitions of the probe times JL_REPS_SCALE, after a warm-up of the same size, each shape in its own loop): jl_<shape>_us = statement + to_json_list (GATING), <shape>_conv_us = the to_json_list part alone (reported; the mechanism),
ctl_tolist_scan4_r100_us = statement + to_list on scan4_r100 (CONTROL: must not move). `CHECK ok jsonlist` only when the code is the arm's (arcadedb under the arm's tree, database.py and codec.py sha256 = EXPECT_*), every untagged shape returns the same rows through to_json_list and to_list, the json_native walk count is the arm's (A and Z: one call per row; B: none),
a tagged read (DATE, DATETIME, DECIMAL) still walks and converts on every arm, and the INFO rows_sha lines (canonical JSON of the rows) are what release.sh compares across arms."""
import calendar, datetime as dt, decimal, hashlib, json, os, shutil, statistics, sys, time
import numpy as np
import arcadedb as a
import arcadedb._native.database as dbmod
ARM = sys.argv[1]; pc = time.perf_counter
N = int(os.environ.get("JL_N", 10_000)); SCALE = float(os.environ.get("JL_REPS_SCALE", 1))
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True); path = os.path.join(root, f"jl_{ARM}"); shutil.rmtree(path, ignore_errors=True)
want_dir = "x/armB/" if ARM == "B" else "x/armA/"; want_db = os.environ["EXPECT_DATABASE_SHA"]; want_codec = os.environ["EXPECT_CODEC_SHA"]
ok = True
def info(msg): print(f"\nINFO {msg}", flush=True)
def fail(why):
    global ok
    ok = False; info(f"FAILED {ARM}: {why}")
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
import arcadedb._native.codec as codecmod
got_db, got_codec = sha(dbmod.__file__), sha(codecmod.__file__)
info(f"arm={ARM} tree={os.path.dirname(os.path.dirname(a.__file__))}/ database.py {dbmod.__file__} sha256 {got_db} codec.py sha256 {got_codec}")
if want_dir not in a.__file__: fail(f"arcadedb is {a.__file__}, not under {want_dir}")
if got_db != want_db or got_codec != want_codec: fail(f"database.py/codec.py sha256 {got_db}/{got_codec} are not the pinned {want_db}/{want_codec}")
CY = "opencypher"
SC4 = "MATCH (q:Person) WHERE q.id < $f RETURN q.id AS id, q.name AS name, q.age AS age, q.city AS city"
SHAPES = [("point", CY, "MATCH (p:Person) WHERE p.id = $id RETURN p.name AS name, p.age AS age", lambda r: ({"id": (r * 7919) % N},), 1, 1500),
          ("top10_3col", CY, "MATCH (p:Person) RETURN p.city AS c, avg(p.age) AS a, count(*) AS n ORDER BY n DESC, c ASC LIMIT 10", lambda r: (), 10, 200),
          ("hist100", CY, "MATCH (p:Person) RETURN p.age AS deg, count(*) AS n ORDER BY deg", lambda r: (), 100, 200),
          ("scan4_r100", CY, SC4, lambda r: ({"f": 100},), 100, 400),
          ("sparse10", "sql", "SELECT id, score FROM Doc ORDER BY id LIMIT 10", lambda r: (), 10, 500)]
db = a.create_database(path)
db.command("sql", "CREATE VERTEX TYPE Person").close()
for p, t in (("id", "INTEGER"), ("name", "STRING"), ("age", "INTEGER"), ("city", "STRING")): db.command("sql", f"CREATE PROPERTY Person.{p} {t}").close()
db.command("sql", "CREATE INDEX ON Person (id) UNIQUE_HASH").close()
with db.graph_batch(batch_size=10_000, commit_every=10_000, use_wal=True) as gb:
    gb.create_vertices("Person", [{"id": j, "name": f"person_{j}", "age": 20 + (j * 7) % 100, "city": f"city_{j % 50}"} for j in range(N)])
db.command("sql", "CREATE DOCUMENT TYPE Doc").close(); db.command("sql", "CREATE PROPERTY Doc.id INTEGER").close(); db.command("sql", "CREATE PROPERTY Doc.score FLOAT").close()
db.insert_many("Doc", [{"id": j, "score": float(np.float32(j * 0.37))} for j in range(1000)], commit_every=1000)
db.command("sql", "CREATE DOCUMENT TYPE Tg").close()
for p, t in (("id", "INTEGER"), ("d", "DATE"), ("dt", "DATETIME"), ("amount", "DECIMAL")): db.command("sql", f"CREATE PROPERTY Tg.{p} {t}").close()
db.insert_many("Tg", [{"id": 1, "d": dt.date(2026, 1, 2), "dt": dt.datetime(2026, 1, 2, 3, 4, 5, 678000), "amount": decimal.Decimal("1.50")}], commit_every=1000)
canon = lambda rows: hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
# checks (untimed): the rows, the walk count
real_walk = dbmod.json_native; walks = [0]
def counting(v): walks[0] += 1; return real_walk(v)
dbmod.json_native = counting
for name, lang, text, args, nrows, reps in SHAPES:
    walks[0] = 0; rows = db.query(lang, text, *args(3)).to_json_list(); w = walks[0]
    again = db.query(lang, text, *args(3)).to_list()
    want_w = nrows if ARM != "B" else 0
    info(f"walk shape={name} rows={len(rows)} json_native_calls={w}")
    if len(rows) != nrows or rows != again: fail(f"{name}: {len(rows)} rows (want {nrows}) or to_json_list != to_list")
    if w != want_w: fail(f"{name}: json_native called {w} times, the arm's {want_w}")
    info(f"rows_sha shape={name} {canon(rows)}")
walks[0] = 0; tg = db.query("sql", "SELECT id, d, dt, amount FROM Tg").to_json_list()[0]
ms = calendar.timegm((2026, 1, 2, 0, 0, 0)) * 1000
if walks[0] != 1 or tg["d"] != ms or type(tg["d"]) is not int or tg["dt"] != ms + (3 * 3600 + 4 * 60 + 5) * 1000 + 678 or tg["amount"] != 1.5 or type(tg["amount"]) is not float: fail(f"tagged read: walks {walks[0]} row {tg!r}")
info(f"rows_sha shape=tagged {canon([tg])}")
dbmod.json_native = real_walk
def med(shape, kind, scale_reps, to):
    name, lang, text, args, nrows, reps = shape; n = max(5, int(reps * SCALE)); st = []; cv = []
    for r in range(2 * n):   # first n = warm-up
        t0 = pc(); rs = db.query(lang, text, *args(r)); t1 = pc(); getattr(rs, kind)(); t2 = pc()
        if r >= n: st.append(t1 - t0); cv.append(t2 - t1)
    return statistics.median(s + c for s, c in zip(st, cv)) * 1e6, statistics.median(cv) * 1e6
for shape in SHAPES:
    tot, conv = med(shape, "to_json_list", None, None); res(f"jl_{shape[0]}_us", tot, "us")
    if shape[0] in ("point", "hist100", "scan4_r100"): res(f"{shape[0]}_conv_us", conv, "us")
tot, conv = med(SHAPES[3], "to_list", None, None); res("ctl_tolist_scan4_r100_us", tot, "us")
info(f"{ARM} persons={N} scale={SCALE}")
print("\nCHECK ok jsonlist" if ok else f"\nCHECK FAILED jsonlist {ARM}", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
