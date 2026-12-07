#!/usr/bin/env python3
"""REMOVE WHEN: the native-save-echo-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python issue 245 / PR 246 and folded into DECISIONS.
save_echo_ab.py ARM: ONE fresh process on the NATIVE build (ARM A|B|Z only names the work dir and the expected tree: A and Z run tree x/armA = the main CI native wheel with the _native/records.py and _native/database.py of PR 194
head ea2b429 overlaid, B runs tree x/armB = A with only _native/records.py replaced by the file of PR 246 head 324e41d: the UPDATE of save() merges the changed values, not every value).
It builds its own small databases in $BENCH_WORK (the same code on every arm), checks the arm is the arm, times the figures (us per call, gc disabled in the timed loops as in ../native-rid-param-ab-laptop-20261103/bench.py) and prints RESULT / CHECK / INFO lines.
Figures (README, DECISIONS #240 point 2):
  GATING   save_us         the #202 figure: vertex P (id INTEGER UNIQUE, n), K records, lookup_by_rid -> modify -> set("n") -> save, begin() before and commit() after every 100 saves
           save_medium_us  the #194 workload: document M (id, name, i0..i4, d0..d4, s0..s4, b0..b2, vec ARRAY_OF_FLOATS 768 x float32), lookup_by_rid -> modify -> set("name") -> save, the same transaction batching
  CONTROL  insert_save_us / insert_save_medium_us  save() of a NEW small / medium record (the insert reply is adopted, unchanged by PR 246), ctl_first_us (a point read)
  INFO     save_vec_us     as save_medium_us but the one changed property is the 768-float vector (B sends only it, A sends all 21 values: the bytes are the same, the other 24 values are what B saves)
`CHECK ok nativesave` only when: arcadedb is the arm's tree, backend native, records.py and database.py have the pinned sha256, the PR 246 marker `changed or self._props` is in records.py iff ARM == B, an untimed probe saw the UPDATE of a medium record carry
every value (21 or more) on A and Z and exactly ['name'] on B (and ['n'] for P), a stale save is still refused and writes nothing, and every record read back after the loops holds the written value with its other values intact.
Env: BENCH_WORK (required), EXPECT_RECORDS_SHA, EXPECT_DATABASE_SHA (required), K (records per type, default 1000), SAVE_N (default 20000), MED_N (default 4000), INS_N (default 4000), FIRST_N (default 20000); a dry run shrinks them."""
import gc, hashlib, os, shutil, sys, time
ARM = sys.argv[1]
assert ARM in ("A", "B", "Z"), ARM
os.environ["ARCADEDB_BACKEND"] = "native"
import arcadedb as a
import arcadedb._native.database as dbmod
import arcadedb._native.records as recmod
assert a.__backend__ == "native", a.__backend__
pc = time.perf_counter
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True)
path = os.path.join(root, f"sve_{ARM}"); shutil.rmtree(path, ignore_errors=True)
K = int(os.environ.get("K", 1000)); SAVE_N = int(os.environ.get("SAVE_N", 20000)); MED_N = int(os.environ.get("MED_N", 4000)); INS_N = int(os.environ.get("INS_N", 4000)); FIRST_N = int(os.environ.get("FIRST_N", 20000)); DIM = 768
want_dir = "x/armB/" if ARM == "B" else "x/armA/"; want_rec = os.environ["EXPECT_RECORDS_SHA"]; want_db = os.environ["EXPECT_DATABASE_SHA"]
ok = True
def info(msg): print(f"\nINFO {msg}", flush=True)
def fail(why):
    global ok
    ok = False; info(f"FAILED {ARM}: {why}")
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
got_rec, got_db = sha(recmod.__file__), sha(dbmod.__file__)
src = open(recmod.__file__).read()
info(f"arm={ARM} tree={os.path.dirname(os.path.dirname(a.__file__))}/ records.py {recmod.__file__} sha256 {got_rec} database.py sha256 {got_db} wheel arcadedb {a.__version__} backend={a.__backend__} commit={getattr(a, 'SOURCE_COMMIT', '')} engine={getattr(a, 'ENGINE_VERSION', '')}")
if want_dir not in a.__file__: fail(f"arcadedb is {a.__file__}, not under {want_dir}")
if got_rec != want_rec: fail(f"records.py: sha256 {got_rec} is not the pinned {want_rec}")
if got_db != want_db: fail(f"database.py: sha256 {got_db} is not the pinned {want_db}")
marker = "changed or self._props" in src
info(f"arm={ARM} pr246_marker_in_records={marker} update_sent_in_records={'_UPDATE_SENT' in src}")
if marker != (ARM == "B"): fail(f"PR 246 marker 'changed or self._props' is {marker} on arm {ARM}")
if "_UPDATE_SENT" not in src: fail("records.py has no _UPDATE_SENT (not PR 194's save path)")
def sql(db, t, *args):
    r = db.command("sql", t, *args)
    if r is not None: r.close()
db = a.create_database(path)
sql(db, "CREATE VERTEX TYPE P"); sql(db, "CREATE PROPERTY P.id INTEGER"); sql(db, "CREATE PROPERTY P.n INTEGER"); sql(db, "CREATE INDEX ON P (id) UNIQUE")
SMALL = (("id", "INTEGER"), ("name", "STRING"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"))
MEDIUM = (("id", "INTEGER"), ("name", "STRING")) + tuple(("i%d" % j, "INTEGER") for j in range(5)) + tuple(("d%d" % j, "DOUBLE") for j in range(5)) \
    + tuple(("s%d" % j, "STRING") for j in range(5)) + tuple(("b%d" % j, "BOOLEAN") for j in range(3)) + (("vec", "ARRAY_OF_FLOATS"),)
for t, props in (("I", SMALL), ("M", MEDIUM), ("IM", MEDIUM)):
    sql(db, f"CREATE DOCUMENT TYPE {t}")
    for p, ty in props: sql(db, f"CREATE PROPERTY {t}.{p} {ty}")
    sql(db, f"CREATE INDEX ON {t} (id) UNIQUE")
def vec_of(i): return [((i * 7 + j) % 64) * 0.25 for j in range(DIM)]   # exact in float32: a saved vector is stored as sent
def small_row(i): return dict(id=i, name="n%d-%s" % (i, "x" * (i % 17)), grp=i % 1000, val=(i * 37 % 10007) / 7.0, cat="c%d" % (i % 20))
def medium_row(i):
    r = dict(id=i, name="n%d-%s" % (i, "x" * (i % 17)))
    for j in range(5):
        r["i%d" % j] = (i * (j + 3)) % 100003; r["d%d" % j] = ((i * (j + 7)) % 10007) / 7.0; r["s%d" % j] = "s%d-%d-%s" % (j, i % 997, "y" * ((i + j) % 12))
    for j in range(3): r["b%d" % j] = bool((i >> j) & 1)
    r["vec"] = vec_of(i)
    return r
with db.transaction():
    p_rids = [str(db.command("sql", "CREATE VERTEX P SET id = ?, n = 0", [i]).first().get_rid()) for i in range(K + 1)]
db.insert_many("M", [medium_row(i) for i in range(K + 1)])
m_rids = [str(r.get_rid()) for r in db.query("sql", "SELECT FROM M ORDER BY id")]
assert len(m_rids) == K + 1, len(m_rids)
# ---- untimed probe: what the UPDATE of save() carries on this arm, and that a stale save is still refused
seen = []; real_exec = dbmod.NativeDatabase._exec
def rec_exec(self, flags, prefix, language, command, args):
    if command.startswith("UPDATE") and args: seen.append(sorted(args[0]["row"]))
    return real_exec(self, flags, prefix, language, command, args)
dbmod.NativeDatabase._exec = rec_exec
try:
    with db.transaction():
        r = db.lookup_by_rid(m_rids[K]).modify(); r.set("name", "probe"); r.save()
        q = db.lookup_by_rid(p_rids[K]).modify(); q.set("n", 5); q.save()
finally:
    dbmod.NativeDatabase._exec = real_exec
info(f"probe update_keys medium={seen[0] if len(seen) == 2 and ARM == 'B' else (len(seen[0]) if seen else None)} small={seen[1] if len(seen) > 1 else None} arm={ARM}")
if len(seen) != 2: fail(f"probe: {len(seen)} UPDATE statements, wanted 2")
elif ARM == "B":
    if seen != [["name"], ["n"]]: fail(f"probe: the UPDATE of B carried {seen}, wanted [['name'], ['n']]")
elif not ("vec" in seen[0] and len(seen[0]) >= 21 and {"id", "n"} <= set(seen[1])): fail(f"probe: the UPDATE of arm {ARM} carried {len(seen[0])} values for the medium record and {seen[1]} for P, wanted every value")
mine = db.lookup_by_rid(m_rids[K - 1]).modify(); other = db.lookup_by_rid(m_rids[K - 1]).modify()
other.set("name", "other")
with db.transaction(): other.save()
mine.set("i0", 12345); refused = False
try:
    with db.transaction(): mine.save()
except a.ArcadeDBError as e:
    refused = "ConcurrentModificationException" in str(e)
stored = db.lookup_by_rid(m_rids[K - 1])
info(f"probe stale_refused={refused} stored_name={stored.get('name')} stored_i0_is_original={stored.get('i0') == medium_row(K - 1)['i0']}")
if not (refused and stored.get("name") == "other" and stored.get("i0") == medium_row(K - 1)["i0"]): fail("probe: a stale save was not refused or wrote something")
# ---- timed figures
def timeit(fn, n):
    for _ in range(max(50, n // 20)): fn()
    gc.collect(); gc.disable()
    t0 = pc()
    for _ in range(n): fn()
    dt = pc() - t0
    gc.enable()
    return dt / n * 1e6
class Loop:  # a saving loop: begin() before and commit() after every 100 calls, positions walk the K records
    def __init__(self, body): self.body, self.c = body, 0
    def __call__(self):
        c = self.c = self.c + 1
        if c % 100 == 1: db.begin()
        self.body(c)
        if c % 100 == 0: db.commit()
    def finish(self):
        if self.c % 100: db.commit()
def f_first_body():
    pos = [0]
    def f():
        pos[0] = (pos[0] + 1) % K; db.query("sql", "SELECT FROM P WHERE id = ?", pos[0]).first()
    return f
def f_ins_small(c): d = db.new_document("I"); [d.set(k, v) for k, v in small_row(c).items()]; d.save()
def f_ins_med(c): d = db.new_document("IM"); [d.set(k, v) for k, v in medium_row(c).items()]; d.save()
def f_save(c): r = db.lookup_by_rid(p_rids[c % K]).modify(); r.set("n", c); r.save()
def f_save_med(c): r = db.lookup_by_rid(m_rids[c % K]).modify(); r.set("name", "sv%d" % c); r.save()
VECS = [vec_of(k) for k in range(8)]
def f_save_vec(c): r = db.lookup_by_rid(m_rids[c % K]).modify(); r.set("vec", VECS[c % 8]); r.save()
out = {}
plan = [("ctl_first_us", f_first_body(), FIRST_N, None), ("insert_save_us", Loop(f_ins_small), INS_N, None), ("insert_save_medium_us", Loop(f_ins_med), INS_N // 2, None),
        ("save_us", Loop(f_save), SAVE_N, None), ("save_medium_us", Loop(f_save_med), MED_N, None), ("save_vec_us", Loop(f_save_vec), MED_N // 2, None)]
for name, fn, n, _ in plan:
    out[name] = timeit(fn, n)
    if isinstance(fn, Loop): fn.finish()
    res(name, out[name], "us")
# ---- read-back: the written values are there and the other values are intact
good = True
for i in (0, 1, K // 2, K - 2):
    m = db.lookup_by_rid(m_rids[i]); want = medium_row(i)
    for k in ("id", "i0", "d3", "s2", "b1"):
        if m.get(k) != want[k]: good = False
    if not str(m.get("name")).startswith("sv") or len(m.get("vec")) != DIM: good = False
    if not isinstance(db.lookup_by_rid(p_rids[i]).get("n"), int) or db.lookup_by_rid(p_rids[i]).get("id") != i: good = False
cnt_i = db.query("sql", "SELECT count(*) AS c FROM I").first().get("c"); cnt_im = db.query("sql", "SELECT count(*) AS c FROM IM").first().get("c")
want_i, want_im = INS_N + max(50, INS_N // 20), INS_N // 2 + max(50, (INS_N // 2) // 20)
info(f"readback ok={good} count_I={cnt_i} (want {want_i}) count_IM={cnt_im} (want {want_im}) K={K} SAVE_N={SAVE_N} MED_N={MED_N} INS_N={INS_N}")
if not good or cnt_i != want_i or cnt_im != want_im: fail("read-back or insert counts wrong")
print("\nCHECK ok nativesave" if ok else f"\nCHECK FAILED nativesave {ARM}", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
