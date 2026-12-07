#!/usr/bin/env python3
"""REMOVE WHEN: the TA-5 verdict (native save() echo, PR 246) is recorded in BACKLOG-bindings.md and the study native-save-echo-ab-laptop-20261104 is finished or dropped.
probe.py FORM ARM: ONE fresh process, UNTIMED (no ab.py, no timed lock; a MEASURE job on cores 8-15). FORM = insert_small | insert_medium | update_small | update_medium; ARM = A (main + PR 194) or B (A + PR 246), the tree comes from PYTHONPATH.
What it measures, per call in us (median of REPS interleaved chunks of N calls, gc disabled in the chunks, statements in transactions of 100, as the study):
  save_us         the library's own save(): insert = new_document + set + save; update = lookup_by_rid + modify + set(one property) + save
  insert forms:   cmd_first_us   INSERT INTO T CONTENT :row, then .first() (what save() runs: the reply row is read and decoded)
                  cmd_noread_us  the same statement, the cursor closed unread (the reply row is pulled in the engine but never encoded: the lazy command row, flag 2 / arcadedb_n_cmd)
  update forms:   full_first_us  UPDATE :rid MERGE :row with EVERY value of the record, then .first() (A's statement)
                  full_noread_us the same, closed unread
                  chg_first_us   the same with the one changed value only, then .first() (B's statement)
No engine instrumentation is added: arcadedb_n_diag's exec timers only time the call (args/json/engine/pull), the encode and decode of a reply happen later in arcadedb_n_next and in Python, so the echo is read as the difference of the two forms above.
Derived by score.py: echo_us = cmd_first_us - cmd_noread_us (insert) or full_first_us - full_noread_us (update); merge_us = full_first_us - chg_first_us; echo_pct = echo_us / save_us; merge_pct = merge_us / save_us.
Prints RESULT <name> <value> us, INFO and `CHECK ok probe`. Env: N (default 1500), REPS (default 5), K (records, default 400), BENCH_WORK (required)."""
import gc, os, shutil, statistics, sys, time
FORM, ARM = sys.argv[1], sys.argv[2]
assert FORM in ("insert_small", "insert_medium", "update_small", "update_medium") and ARM in ("A", "B"), (FORM, ARM)
os.environ["ARCADEDB_BACKEND"] = "native"
import arcadedb as a
import arcadedb._native.records as recmod
from arcadedb._native.codec import RID
assert a.__backend__ == "native"
pc = time.perf_counter
N = int(os.environ.get("N", 1500)); REPS = int(os.environ.get("REPS", 5)); K = int(os.environ.get("K", 400)); DIM = 768
kind, medium = FORM.split("_")[0], FORM.endswith("medium")
path = os.path.join(os.environ["BENCH_WORK"], f"probe_{FORM}_{ARM}"); shutil.rmtree(path, ignore_errors=True)
src = open(recmod.__file__).read()
print(f"\nINFO form={FORM} arm={ARM} tree={os.path.dirname(os.path.dirname(a.__file__))}/ records.py {recmod.__file__} pr246_marker={'changed or self._props' in src} version={a.__version__} commit={getattr(a, 'SOURCE_COMMIT', '')}", flush=True)
ok = True
db = a.create_database(path)
def sql(t):
    r = db.command("sql", t)
    if r is not None: r.close()
SMALL = (("id", "INTEGER"), ("name", "STRING"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"))
MEDIUM = (("id", "INTEGER"), ("name", "STRING")) + tuple(("i%d" % j, "INTEGER") for j in range(5)) + tuple(("d%d" % j, "DOUBLE") for j in range(5)) \
    + tuple(("s%d" % j, "STRING") for j in range(5)) + tuple(("b%d" % j, "BOOLEAN") for j in range(3)) + (("vec", "ARRAY_OF_FLOATS"),)
sql("CREATE DOCUMENT TYPE T")
for p, ty in (MEDIUM if medium else SMALL): sql(f"CREATE PROPERTY T.{p} {ty}")
sql("CREATE INDEX ON T (id) UNIQUE")
def row(i, name=None):
    r = dict(id=i, name=name or "n%d-%s" % (i, "x" * (i % 17)))
    if not medium:
        r.update(grp=i % 1000, val=(i * 37 % 10007) / 7.0, cat="c%d" % (i % 20)); return r
    for j in range(5):
        r["i%d" % j] = (i * (j + 3)) % 100003; r["d%d" % j] = ((i * (j + 7)) % 10007) / 7.0; r["s%d" % j] = "s%d-%d-%s" % (j, i % 997, "y" * ((i + j) % 12))
    for j in range(3): r["b%d" % j] = bool((i >> j) & 1)
    r["vec"] = [((i * 7 + j) % 64) * 0.25 for j in range(DIM)]
    return r
class Loop:  # begin() before and commit() after every 100 calls
    def __init__(self, body): self.body, self.c = body, 0
    def __call__(self):
        c = self.c = self.c + 1
        if c % 100 == 1: db.begin()
        self.body(c)
        if c % 100 == 0: db.commit()
    def finish(self):
        if self.c % 100: db.commit()
        self.c = 0
plan = {}
if kind == "insert":
    ctr = [10_000_000]
    def new_id(): ctr[0] += 1; return ctr[0]
    def b_save(c):
        d = db.new_document("T")
        for k, v in row(new_id()).items(): d.set(k, v)
        d.save()
    stmt = recmod._Mixin._CREATE.format(t="T")
    def b_first(c): db.command("sql", stmt, {"row": row(new_id())}).first()
    def b_noread(c): db.command("sql", stmt, {"row": row(new_id())}).close()
    plan = {"save_us": b_save, "cmd_first_us": b_first, "cmd_noread_us": b_noread}
else:
    db.insert_many("T", [row(i) for i in range(K)])
    rids = [r.get_rid() for r in db.query("sql", "SELECT FROM T ORDER BY id")]
    assert len(rids) == K
    def b_save(c): r = db.lookup_by_rid(rids[c % K]).modify(); r.set("name", "sv%d" % c); r.save()
    full = [row(i) for i in range(K)]
    upd = recmod._Mixin._UPDATE_SENT
    def b_full_first(c): p = full[c % K]; p["name"] = "fu%d" % c; db.command("sql", upd, {"rid": RID(rids[c % K]), "row": p}).first()
    def b_full_noread(c): p = full[c % K]; p["name"] = "fn%d" % c; db.command("sql", upd, {"rid": RID(rids[c % K]), "row": p}).close()
    def b_chg_first(c): db.command("sql", upd, {"rid": RID(rids[c % K]), "row": {"name": "ch%d" % c}}).first()
    plan = {"save_us": b_save, "full_first_us": b_full_first, "full_noread_us": b_full_noread, "chg_first_us": b_chg_first}
loops = {k: Loop(b) for k, b in plan.items()}
for lp in loops.values():
    for _ in range(max(50, N // 10)): lp()
    lp.finish()
samples = {k: [] for k in loops}
gc.collect(); gc.disable()
for rep in range(REPS):
    order = list(loops) if rep % 2 == 0 else list(reversed(list(loops)))
    for k in order:
        lp = loops[k]; t = pc()
        for _ in range(N): lp()
        samples[k].append((pc() - t) / N * 1e6); lp.finish()
gc.enable()
for k, v in samples.items():
    print(f"\nRESULT {k} {statistics.median(v):.9g} us", flush=True)
    print(f"\nINFO spread {k} min {min(v):.4g} max {max(v):.4g} reps {REPS} n {N}", flush=True)
# read-back: the library's saves and the statements wrote what they should
if kind == "update":
    good = all(isinstance(db.lookup_by_rid(rids[i]).get("name"), str) and db.lookup_by_rid(rids[i]).get("id") == i for i in (0, 1, K // 2, K - 1))
    if medium: good = good and len(db.lookup_by_rid(rids[K // 2]).get("vec")) == DIM
else:
    cnt = db.query("sql", "SELECT count(*) AS c FROM T").first().get("c"); want = 3 * (max(50, N // 10) + REPS * N); good = cnt == want
    print(f"\nINFO insert count {cnt} want {want}", flush=True)
if not good: ok = False
print("\nCHECK ok probe" if ok else "\nCHECK FAILED probe", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
