#!/usr/bin/env python3
"""REMOVE WHEN: the native-point-op-glue-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python issue 229 / PR 230.
pa_ab.py ARM: ONE fresh process on the NATIVE build (ARM A|B|Z only names the work dir and the expected tree; the arm is the tree on PYTHONPATH, run_one.sh). `pa_ab.py probe`: the untimed output differential (prep.sh), prints DIFF lines only.
Fixture (PA_N persons, default 10,000): Person(id INTEGER, name STRING) with UNIQUE_HASH indexes on id and on name, edge type Knows, three out edges per person (to j+1, j+37, j+101 mod N) so three in edges.
Figures (median microseconds per call over the repetitions times PA_REPS_SCALE, after a warm-up of the same size, each in its own loop; the objects a call needs are made before its loop, untimed):
 GATING  pg_lookup_key_us  db.lookup_by_key("Person", ["id"], [k]) with k cycling through the ids;  pg_edge_ends_us  e.get_in() + e.get_out() on an Edge record;  pg_out_edges_us  v.get_out_edges("Knows") (3 edges);  pg_in_edges_us  v.get_in_edges("Knows") (3 edges).
 CONTROL ctl_select_point_us  db.query("sql", "SELECT FROM Person WHERE id = ?", k).first(): a statement read of similar cost whose path the PR does not change (one int parameter, the short call path).
 INFO    pg_lookup_rid_us  db.lookup_by_rid(rid) over 500 rids (the PR only skips a dict copy there);  pg_both_edges_us  v.get_both_edges("Knows") (6 edges).
`CHECK ok pointglue` only when the code is the arm's (arcadedb under the arm's tree, database.py, codec.py and records.py sha256 = EXPECT_*), the results are right on a sample (ids, edge ends, 3/3/6 edges), and the mechanism counters (untimed, 20 calls each) are the arm's:
 A and Z (main): lookup_cursors=20 (one NativeResultSet per lookup_by_key), step_row_objects=60 (one NativeResult per row of 20 three-row steps), end_encoder_calls=40 (codec._dump once per edge end call);  B (PR 230): 0, 0, 0.
`INFO rows_sha` (canonical JSON of the sample's results) must be the same on every arm: release.sh compares."""
import datetime as dt, decimal, hashlib, json, os, shutil, statistics, sys, time
import numpy as np
import arcadedb as a
import arcadedb._native.codec as codecmod
import arcadedb._native.database as dbmod
import arcadedb._native.records as recmod
ARM = sys.argv[1]; PROBE = ARM == "probe"; pc = time.perf_counter
N = int(os.environ.get("PA_N", 10_000)); SCALE = float(os.environ.get("PA_REPS_SCALE", 1)); S = 500
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True); path = os.path.join(root, f"pa_{ARM}"); shutil.rmtree(path, ignore_errors=True)
ok = True
def info(msg): print(f"\nINFO {msg}", flush=True)
def fail(why):
    global ok
    ok = False; info(f"FAILED {ARM}: {why}")
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
if not PROBE:
    want_dir = "x/armB/" if ARM == "B" else "x/armA/"
    want = {"database": os.environ["EXPECT_DATABASE_SHA"], "codec": os.environ["EXPECT_CODEC_SHA"], "records": os.environ["EXPECT_RECORDS_SHA"]}
    got = {"database": sha(dbmod.__file__), "codec": sha(codecmod.__file__), "records": sha(recmod.__file__)}
    info(f"arm={ARM} tree={os.path.dirname(os.path.dirname(a.__file__))}/ database.py {dbmod.__file__} sha256 {got['database']} codec.py sha256 {got['codec']} records.py sha256 {got['records']}")
    if want_dir not in a.__file__: fail(f"arcadedb is {a.__file__}, not under {want_dir}")
    if got != want: fail(f"file sha256 {got} are not the pinned {want}")
db = a.create_database(path)
db.command("sql", "CREATE VERTEX TYPE Person").close()
db.command("sql", "CREATE PROPERTY Person.id INTEGER").close(); db.command("sql", "CREATE PROPERTY Person.name STRING").close()
db.command("sql", "CREATE INDEX ON Person (id) UNIQUE_HASH").close(); db.command("sql", "CREATE INDEX ON Person (name) UNIQUE_HASH").close()
db.command("sql", "CREATE EDGE TYPE Knows").close()
with db.graph_batch(batch_size=10_000, commit_every=10_000, use_wal=True) as gb:
    rids = gb.create_vertices("Person", [{"id": j, "name": f"person_{j}"} for j in range(N)])
    for off in (1, 37, 101): gb.new_edges(rids, "Knows", [rids[(j + off) % N] for j in range(N)])
ids = [(i * 7919) % N for i in range(S)]
verts = [db.lookup_by_key("Person", ["id"], [i]) for i in ids]
edges = [v.get_out_edges("Knows")[0] for v in verts]
rid_list = [v.get_rid() for v in verts]
canon = lambda x: json.dumps(x, sort_keys=True, separators=(",", ":"), default=str)
def desc(rec): return None if rec is None else [type(rec).__name__, rec.get_rid(), rec.get_type_name(), canon(rec.to_dict())]
def err(e): return f"{type(e).__name__}: {str(e)[:300]}".replace(path, "<db>")
def attempt(fn):
    try: return fn()
    except Exception as e: return "RAISED " + err(e)
class Name(str): pass
if PROBE:
    n = [0]
    def diff(label, value): n[0] += 1; print(f"DIFF {label} {canon(value)}", flush=True)
    for k in (0, 1, 17, N - 1): diff(f"key id={k}", desc(db.lookup_by_key("Person", ["id"], [k])))
    for k in (999_999, -1): diff(f"key miss id={k}", desc(db.lookup_by_key("Person", ["id"], [k])))
    for nm in ("person_5", "person_1999", "nobody", "café \U0001f600"): diff(f"key name={nm!r}", attempt(lambda: desc(db.lookup_by_key("Person", ["name"], [nm]))))
    for label, val in (("float", 3.0), ("true", True), ("none", None), ("decimal", decimal.Decimal("3")), ("date", dt.date(2026, 11, 4)), ("datetime", dt.datetime(2026, 11, 4, 1, 2, 3)), ("np", np.int64(3)), ("str3", "3"), ("list", [3]), ("bytes", b"\x03"), ("Name", Name("person_3")), ("big", 2**70)):
        diff(f"key odd value {label}", attempt(lambda: desc(db.lookup_by_key("Person", ["id"], [val]))))
    diff("key two values", attempt(lambda: desc(db.lookup_by_key("Person", ["id"], [3, 4]))))
    for label, keys, vals in (("empty", [], []), ("nosuch", ["nosuch"], [1]), ("both", ["id", "name"], [3, "person_3"]), ("tuple", ("id",), (3,)), ("Name key", [Name("id")], [3]), ("mismatch", ["id"], [])):
        diff(f"key keys {label}", attempt(lambda: desc(db.lookup_by_key("Person", keys, vals))))
    for tn in ("Nope", "Knows", "Person"): diff(f"key type {tn}", attempt(lambda: desc(db.lookup_by_key(tn, ["id"], [3]))))
    for r in rid_list[:20]: diff(f"rid {r}", desc(db.lookup_by_rid(r)))
    for label, val in (("RID object", codecmod.RID(rid_list[0])), ("bad text", "nope"), ("empty", ""), ("neg", "#-1:-1"), ("no hash", rid_list[0][1:]), ("missing position", rid_list[0].split(":")[0] + ":999999"), ("int", 5)):
        diff(f"rid {label}", attempt(lambda: desc(db.lookup_by_rid(val))))
    for i, e in enumerate(edges[:40]): diff(f"ends {i}", [desc(e.get_in()), desc(e.get_out()), desc(e)])
    for i, v in enumerate(verts[:20]):
        diff(f"out {i}", [desc(x) for x in v.get_out_edges("Knows")]); diff(f"in {i}", [desc(x) for x in v.get_in_edges("Knows")]); diff(f"both {i}", [desc(x) for x in v.get_both_edges()])
    for label, args in (("none", ()), ("two", ("Knows", "Knows")), ("nope", ("Nope",)), ("quote", ("it's",)), ("backslash", ("a\\b",)), ("unicode", ("café",)), ("int", (1,)), ("none value", (None,)), ("list", (["a"],)), ("Name", (Name("Knows"),))):
        for fn in ("get_out_edges", "get_in_edges", "get_both_edges"): diff(f"labels {label} {fn}", attempt(lambda: [desc(x) for x in getattr(verts[0], fn)(*args)]))
    one, two = db.lookup_by_key("Person", ["id"], [5]), db.lookup_by_key("Person", ["id"], [5])
    diff("own props", [one._props is two._props, one._props == two._props, one.modify().set("name", "x").get("name"), two.get("name")])
    e1, e2 = verts[0].get_out_edges("Knows")[0], verts[0].get_out_edges("Knows")[0]
    diff("own edge props", [e1._props is e2._props, e1.get_in()._props is e2.get_in()._props])
    db.close()
    diff("closed key", attempt(lambda: db.lookup_by_key("Person", ["id"], [3])))
    diff("closed rid", attempt(lambda: db.lookup_by_rid(rid_list[0])))
    diff("closed steps", attempt(lambda: verts[0].get_out_edges("Knows")))
    diff("closed ends", attempt(lambda: edges[0].get_in()))
    info(f"probe DIFF lines {n[0]}")
    shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0)
# checks (untimed): results on a sample, the mechanism counters, the canonical results
sample = []
for k in range(50):
    v, e = verts[k], edges[k]
    if v.get("id") != ids[k]: fail(f"lookup_by_key returned id {v.get('id')} for {ids[k]}")
    o, i_, b = v.get_out_edges("Knows"), v.get_in_edges("Knows"), v.get_both_edges("Knows")
    if (len(o), len(i_), len(b)) != (3, 3, 6): fail(f"vertex {ids[k]}: {len(o)} out, {len(i_)} in, {len(b)} both edges")
    if e.get_out().get_rid() != v.get_rid() or e.get_in().get("id") not in {(ids[k] + off) % N for off in (1, 37, 101)}: fail(f"edge ends of vertex {ids[k]}")
    sample.append([desc(v), desc(db.lookup_by_rid(rid_list[k])), [desc(x) for x in o], [desc(x) for x in i_], [desc(x) for x in b], desc(e.get_in()), desc(e.get_out())])
info(f"rows_sha {hashlib.sha256(canon(sample).encode()).hexdigest()}")
def count(owner, name, work):
    c = [0]; real = getattr(owner, name)
    def wrapper(*x, **k): c[0] += 1; return real(*x, **k)
    setattr(owner, name, wrapper)
    try: work()
    finally: setattr(owner, name, real)
    return c[0]
m_look = count(dbmod.NativeResultSet, "__init__", lambda: [db.lookup_by_key("Person", ["id"], [ids[j]]) for j in range(20)])
m_step = count(dbmod.NativeResult, "__init__", lambda: [verts[j].get_out_edges("Knows") for j in range(20)])
m_end = count(codecmod, "_dump", lambda: [(edges[j].get_in(), edges[j].get_out()) for j in range(20)])
want_m = (0, 0, 0) if ARM == "B" else (20, 60, 40)
info(f"mech lookup_cursors={m_look} step_row_objects={m_step} end_encoder_calls={m_end}")
if (m_look, m_step, m_end) != want_m: fail(f"mechanism counters {(m_look, m_step, m_end)} are not the arm's {want_m}")
def med(fn, reps):
    n = max(200, int(reps * SCALE))
    for r in range(n): fn(r)   # warm-up
    ts = []
    for r in range(n):
        t0 = pc(); fn(r); ts.append(pc() - t0)
    return statistics.median(ts) * 1e6
def ends(r): e = edges[r % S]; e.get_in(); e.get_out()
res("pg_lookup_key_us", med(lambda r: db.lookup_by_key("Person", ["id"], [(r * 7919) % N]), 20000), "us")
res("pg_edge_ends_us", med(ends, 10000), "us")
res("pg_out_edges_us", med(lambda r: verts[r % S].get_out_edges("Knows"), 10000), "us")
res("pg_in_edges_us", med(lambda r: verts[r % S].get_in_edges("Knows"), 10000), "us")
res("ctl_select_point_us", med(lambda r: db.query("sql", "SELECT FROM Person WHERE id = ?", (r * 7919) % N).first(), 20000), "us")
res("pg_lookup_rid_us", med(lambda r: db.lookup_by_rid(rid_list[r % S]), 10000), "us")
res("pg_both_edges_us", med(lambda r: verts[r % S].get_both_edges("Knows"), 8000), "us")
info(f"{ARM} persons={N} scale={SCALE}")
print("\nCHECK ok pointglue" if ok else f"\nCHECK FAILED pointglue {ARM}", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
