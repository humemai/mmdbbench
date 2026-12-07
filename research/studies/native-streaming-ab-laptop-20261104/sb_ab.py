#!/usr/bin/env python3
"""REMOVE WHEN: the native-streaming-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python issue 239 / PR 242 and folded into DECISIONS.
sb_ab.py gen DB N | run ARM | diff ARM: ONE fresh process on the NATIVE build (ARM A|B|Z names the expected tree; the arm is the tree on PYTHONPATH, run_one.sh).
gen: build the template database (table T(id INTEGER, grp INTEGER, val DOUBLE, cat STRING) with N rows, the `narrow` rows of result-transport). diff: a small database built in process, iter_json_batches against to_json_list for several batch sizes (INFO lines that must be identical on A and B).
run: opens a COPY of the template ($SB_DB, $SB_ROWS rows), warms one tiny query, then, in this order and each as the only heavy thing before it:
  1. pass 1 of `iter_json_batches(batch_size=10_000)` over the whole result: rss_ijb_mib = VmHWM after clear_refs (GATING headline), rssd_ijb_mib = that minus the RSS before the read (info), wall of the pass;
  2. two more passes (wall only): wall_ijb_s = median of the three passes (GATING wall guard);
  3. first_batch_ms = median of 5 times from `db.query(...)` to the first batch of 10,000 rows (GATING guard: not worse), the result closed after it;
  4. ctl_tolist_small_us = median microseconds of `db.query("SELECT id, grp, val, cat FROM T LIMIT 100").to_list()` (CONTROL: the PR does not change to_list).
Then the untimed checks: the database.py sha256 is the arm's pin; the streaming marker (after the first batch of 1000 rows B still holds an open cursor with rows to read, A and Z have drained it); the rows of a full read through batch 7777 are the rows of to_json_list cut at 7777 (INFO rows_sha, which release.sh compares across arms) and equal the generated rows. `CHECK ok streaming` only when all hold."""
import gc, hashlib, json, os, shutil, statistics, sys, time
import arcadedb as a
import arcadedb._native.database as dbmod
MODE = sys.argv[1]; pc = time.perf_counter
Q = "SELECT id, grp, val, cat FROM T"
def vm(key):
    for line in open("/proc/self/status"):
        if line.startswith(key + ":"): return int(line.split()[1]) / 1024.0
    return 0.0
def reset_hwm():
    with open("/proc/self/clear_refs", "w") as f: f.write("5")
def row(i): return {"id": i, "grp": i % 1000, "val": ((i * 37) % 10007) / 7.0, "cat": f"c{i % 20}"}
def info(msg): print(f"\nINFO {msg}", flush=True)
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
canon = lambda rows: json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()
def make(path, n):
    shutil.rmtree(path, ignore_errors=True); os.makedirs(os.path.dirname(path), exist_ok=True)
    db = a.create_database(path)
    db.command("sql", "CREATE DOCUMENT TYPE T").close()
    for p, t in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING")): db.command("sql", f"CREATE PROPERTY T.{p} {t}").close()
    for lo in range(0, n, 50_000): db.insert_many("T", [row(i) for i in range(lo, min(n, lo + 50_000))])
    return db
if MODE == "gen":
    path, n = sys.argv[2], int(sys.argv[3]); db = make(path, n)
    got = db.query("sql", "SELECT count(*) AS c FROM T").to_list()[0]["c"]; db.close()
    print(f"\nCHECK {'ok' if got == n else 'FAILED'} gen rows={got} want={n}", flush=True); os._exit(0 if got == n else 1)
ARM = sys.argv[2]; ok = True
def fail(why):
    global ok
    ok = False; info(f"FAILED {ARM}: {why}")
want_dir = "x/armB/" if ARM == "B" else "x/armA/"; want_db = os.environ["EXPECT_DATABASE_SHA"]
got_db = hashlib.sha256(open(dbmod.__file__, "rb").read()).hexdigest()
info(f"arm={ARM} tree={os.path.dirname(os.path.dirname(a.__file__))}/ database.py {dbmod.__file__} sha256 {got_db} streaming_method={int(hasattr(dbmod.NativeResultSet, '_iter_dict_batches'))}")
if want_dir not in a.__file__: fail(f"arcadedb is {a.__file__}, not under {want_dir}")
if got_db != want_db: fail(f"database.py sha256 {got_db} is not the pinned {want_db}")
if hasattr(dbmod.NativeResultSet, "_iter_dict_batches") != (ARM == "B"): fail("the streaming method is on the wrong arm")
if MODE == "diff":
    n = 20_000; db = make(os.path.join(os.environ["BENCH_WORK"], f"diff_{ARM}", "db"), n)
    ref = db.query("sql", Q + " ORDER BY id").to_json_list()
    if ref != [row(i) for i in range(n)]: fail("to_json_list differs from the generated rows")
    for bs in (1, 7, 255, 256, 257, 2048, 2049, 9999, 20000, 30000):
        batches = list(db.query("sql", Q + " ORDER BY id").iter_json_batches(batch_size=bs))
        flat = [r for b in batches for r in b]; sizes = [len(b) for b in batches]
        want = [bs] * (n // bs) + ([n % bs] if n % bs else [])
        if flat != ref or sizes != want or any(type(r[k]) is not type(row(0)[k]) for r in flat[:50] for k in r): fail(f"batch_size {bs}: rows or boundaries differ")
        info(f"diff bs={bs} batches={len(batches)} rows_sha {hashlib.sha256(canon(flat)).hexdigest()} sizes_sha {hashlib.sha256(json.dumps(sizes).encode()).hexdigest()}")
    info(f"diff ref_sha {hashlib.sha256(canon(ref)).hexdigest()}"); db.close()
    shutil.rmtree(os.path.join(os.environ["BENCH_WORK"], f"diff_{ARM}"), ignore_errors=True)
    print("\nCHECK ok streaming" if ok else f"\nCHECK FAILED streaming {ARM}", flush=True); os._exit(0 if ok else 1)
N = int(os.environ["SB_ROWS"]); db = a.open_database(os.environ["SB_DB"])
db.query("sql", Q + " LIMIT 1").to_list(); gc.collect(); reset_hwm(); base = vm("VmRSS")
def full_pass():
    rows = 0; t0 = pc()
    for batch in db.query("sql", Q).iter_json_batches(batch_size=10_000): rows += len(batch)
    return pc() - t0, rows
w1, rows1 = full_pass(); peak = vm("VmHWM")
res("rss_ijb_mib", peak, "MiB"); res("rssd_ijb_mib", peak - base, "MiB"); info(f"rss_base_mib {base:.1f} anon_mib {vm('RssAnon'):.1f}")
if rows1 != N: fail(f"pass 1 read {rows1} rows, want {N}")
w2, _ = full_pass(); w3, _ = full_pass()
res("wall_ijb_s", statistics.median((w1, w2, w3)), "s")
fb = []
for _ in range(5):
    t0 = pc(); rs = db.query("sql", Q); batch = next(rs.iter_json_batches(batch_size=10_000)); fb.append(pc() - t0); rs.close()
    if len(batch) != 10_000: fail(f"first batch has {len(batch)} rows")
res("first_batch_ms", statistics.median(fb) * 1e3, "ms")
lq = Q + " LIMIT 100"
for _ in range(300): db.query("sql", lq).to_list()
ts = []
for _ in range(2000): t0 = pc(); db.query("sql", lq).to_list(); ts.append(pc() - t0)
res("ctl_tolist_small_us", statistics.median(ts) * 1e6, "us")
# untimed checks
rs = db.query("sql", Q); it = rs.iter_json_batches(batch_size=1000); first = next(it); more = int(bool(rs._more)); rs.close()
info(f"stream arm={ARM} first_batch_rows={len(first)} cursor_open_after_first_batch={more}")
if len(first) != 1000 or more != (1 if ARM == "B" else 0): fail(f"cursor_open_after_first_batch={more} on arm {ARM}")
h = hashlib.sha256(); sizes = []; tot = 0
for batch in db.query("sql", Q + " ORDER BY id").iter_json_batches(batch_size=7777):
    h.update(canon(batch)); sizes.append(len(batch))
    if batch[0] != row(tot) or batch[-1] != row(tot + len(batch) - 1): fail(f"rows at {tot} are not the generated rows")
    tot += len(batch)
ref = db.query("sql", Q + " ORDER BY id").to_json_list(); h2 = hashlib.sha256()
for i in range(0, len(ref), 7777): h2.update(canon(ref[i:i + 7777]))
if tot != N or len(ref) != N or h.hexdigest() != h2.hexdigest(): fail(f"streamed rows ({tot}) differ from to_json_list ({len(ref)}) cut at 7777")
info(f"rows_sha ijb7777 {h.hexdigest()} batches {len(sizes)} rows {tot}"); info(f"{ARM} rows={N}")
print("\nCHECK ok streaming" if ok else f"\nCHECK FAILED streaming {ARM}", flush=True)
try: db.close()
except Exception: pass
sys.stdout.flush(); os._exit(0 if ok else 1)
