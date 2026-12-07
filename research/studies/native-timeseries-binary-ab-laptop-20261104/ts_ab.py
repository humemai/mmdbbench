#!/usr/bin/env python3
"""REMOVE WHEN: the native-timeseries-binary-ab-laptop-20261104 study is finished. ts_ab.py ARM: ONE fresh process on the NATIVE wheel (import arcadedb, ARCADEDB_BACKEND=native): the l4 time-series lane's ingest (benchmarks/experiments/l4_tsbs.py ArcadeNativeTS.ingest, :597-622), then a plain document insert as the control. ARM A|B|Z only names the work dir and the expected wheel tree (the arm is the unzipped wheel on PYTHONPATH, run_one.sh).
Lane load (gating figure ts_ingest_wall_s): DOCS_N points (default 2,000,000, a multiple of 100) of 100 hosts, 10 s apart from T0 = 2026-01-01Z, integer readings 0 to 100 (the shape of ../paper-read-probes-20261104/probe_timeseries.py make_points); the points are a list of (host, epoch_s, uu, us, ui) tuples built OUTSIDE the timer. Inside the timer, as the lane does per chunk of 100,000 points: ts_col = [p[1]*1000 ...], host_col (list of str), uu/us/ui lists, ts and the three doubles through numpy.asarray (int64, float64),
ex.append_samples("Point", ts_col, host_col, uu_col, us_col, ui_col, primitive=True); then ONE ex.wait_completion(). The timer covers the column building, every append_samples call and the wait (so the whole ingest wall). Reported, not gating: append_calls_s (the append_samples calls alone), prep_s (the harness's own column building), wait_s (the final wait). Schema: CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) COMPACTION_INTERVAL 1 HOURS, SHARDS default.
Control (figure doc_insert_s): DOCS_N // 2 documents of the same five values (host, ts, uu, us, ui) into a DOCUMENT type with db.insert_many in chunks of 100,000, rows built inside the timer; it crosses neither async entry on any arm (the arm's wheel differs from the other in libarcadedb.so only by the new entry, so a ratio away from 1.00 says the library alone moved).
RESULT peak_rss_mib (VmHWM reset before the lane load) and rss_pre_mib are reported. `CHECK ok tsbinary` only when: arcadedb is under the arm's tree, _build_info SOURCE_COMMIT and the sha256 of libarcadedb.so are the arm's pinned ones (EXPECT_COMMIT, EXPECT_SO_SHA), the library has arcadedb_n_async_bin and lib.TS_BIN is true on arm B and neither on arms A and Z, the lane load crossed the arm's entry for append_samples (B: arcadedb_n_async_bin once per chunk and arcadedb_n_async never for append_samples; A and Z: arcadedb_n_async only), the control crossed no async entry, the stored samples read back right (count, the three sums exactly, ten instants of one host) and the control count is right."""
import hashlib, os, shutil, sys, time
import numpy as np
import arcadedb as a
from arcadedb._native import lib
ARM = sys.argv[1]; pc = time.perf_counter
N = int(os.environ.get("DOCS_N", 2_000_000)); HOSTS = 100; CHUNK = 100_000; T0 = 1767225600
N = N // HOSTS * HOSTS; M = N // 2
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True)
want_dir = "x/armB/" if ARM == "B" else "x/armA/"; want_commit = os.environ["EXPECT_COMMIT"]; want_so = os.environ["EXPECT_SO_SHA"]
ok = True
def info(msg): print(f"\nINFO {msg}", flush=True)
def fail(why):
    global ok
    ok = False; info(f"FAILED {ARM}: {why}")
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
counts = {}; _o = lib.call
def _c(name, *args):
    if name in ("arcadedb_n_async", "arcadedb_n_async_bin") and len(args) > 1 and args[1] == b"append_samples": counts[name] = counts.get(name, 0) + 1
    return _o(name, *args)
lib.call = _c
def as_entries(): return {"arcadedb_n_async": counts.get("arcadedb_n_async", 0), "arcadedb_n_async_bin": counts.get("arcadedb_n_async_bin", 0)}
tree = os.path.dirname(os.path.dirname(a.__file__)); so = os.path.join(os.path.dirname(a.__file__), "_native", "libarcadedb.so")
blob = open(so, "rb").read(); got_so = hashlib.sha256(blob).hexdigest(); has_entry = b"arcadedb_n_async_bin" in blob; del blob
import arcadedb._build_info as bi
info(f"arm={ARM} tree={tree}/ commit {bi.SOURCE_COMMIT} libarcadedb.so {so} sha256 {got_so} TS_BIN {lib.TS_BIN if hasattr(lib, 'TS_BIN') else 'absent'}")
if want_dir not in a.__file__: fail(f"arcadedb is {a.__file__}, not under {want_dir}")
if bi.SOURCE_COMMIT != want_commit: fail(f"SOURCE_COMMIT {bi.SOURCE_COMMIT} is not the pinned {want_commit}")
if got_so != want_so: fail(f"libarcadedb.so sha256 {got_so} is not the pinned {want_so}")
if has_entry != (ARM == "B"): fail("the library's arcadedb_n_async_bin entry is not the arm's (B has it, A and Z have not)")
if ARM == "B" and getattr(lib, "TS_BIN", None) is not True: fail("arm B: lib.TS_BIN is not true (ARCADEDB_NATIVE_TS_BIN set, or the loader found no entry)")
if ARM != "B" and hasattr(lib, "TS_BIN"): fail("arm A or Z: lib.TS_BIN exists (not main's python files)")
def make_points():  # as ../paper-read-probes-20261104/probe_timeseries.py make_points: shared host strings, instants and floats
    rng = np.random.default_rng(5)
    hosts = [f"host_{h}" for h in range(HOSTS)]; inst = [T0 + 10 * i for i in range(N // HOSTS)]; fl = [float(i) for i in range(101)]
    vals = rng.integers(0, 101, size=(N, 3)).tolist()
    return [(hosts[k % HOSTS], inst[k // HOSTS], fl[x], fl[y], fl[z]) for k, (x, y, z) in enumerate(vals)]
pts = make_points()   # outside every timer
want_sums = [sum(p[2 + j] for p in pts) for j in range(3)]
WIN_LO, WIN_N = 100, 10   # instants 100..109 of host_7
win_want = {j: [p[2 + j] for p in pts if p[0] == "host_7" and WIN_LO <= (p[1] - T0) // 10 < WIN_LO + WIN_N] for j in range(3)}
ok_hwm = reset_hwm(); rss_pre = vm("VmRSS")
DDL = "CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) COMPACTION_INTERVAL 1 HOURS"
path = os.path.join(root, f"ts_{ARM}"); shutil.rmtree(path, ignore_errors=True)
db = a.create_database(path); db.command("sql", DDL).close()
ex = db.async_executor(); counts.clear(); app = prep = 0.0; t = pc()
for lo in range(0, N, CHUNK):
    t0 = pc(); chunk = pts[lo:lo + CHUNK]
    ts_col = [p[1] * 1000 for p in chunk]; host_col = [p[0] for p in chunk]; uu_col = [p[2] for p in chunk]; us_col = [p[3] for p in chunk]; ui_col = [p[4] for p in chunk]
    ts_col = np.asarray(ts_col, dtype=np.int64); uu_col = np.asarray(uu_col, dtype=np.float64); us_col = np.asarray(us_col, dtype=np.float64); ui_col = np.asarray(ui_col, dtype=np.float64)
    t1 = pc(); ex.append_samples("Point", ts_col, host_col, uu_col, us_col, ui_col, primitive=True); app += pc() - t1; prep += t1 - t0
t2 = pc(); ex.wait_completion(); wait = pc() - t2; wall = pc() - t
used = as_entries(); nchunks = -(-N // CHUNK)
want = {"arcadedb_n_async": nchunks, "arcadedb_n_async_bin": 0} if ARM != "B" else {"arcadedb_n_async": 0, "arcadedb_n_async_bin": nchunks}
info(f"ts entries append_samples {used} ({nchunks} chunks of up to {CHUNK}, {N} points)")
if used != want: fail(f"ts: entries {used} are not the arm's {want}")
row = db.query("sql", "SELECT count(*) AS n, sum(uu) AS a, sum(us) AS b, sum(ui) AS c FROM Point").to_list()[0]
got_sums = [float(row["a"]), float(row["b"]), float(row["c"])]
lo_ms = (T0 + 10 * WIN_LO) * 1000; hi_ms = (T0 + 10 * (WIN_LO + WIN_N - 1)) * 1000
win = db.query("sql", f"SELECT ts, uu, us, ui FROM Point WHERE host = 'host_7' AND ts BETWEEN {lo_ms} AND {hi_ms} ORDER BY ts").to_list()
win_got = {j: [float(r[k]) for r in win] for j, k in enumerate(("uu", "us", "ui"))}
good = int(row["n"]) == N and got_sums == [float(s) for s in want_sums] and win_got == {j: [float(v) for v in win_want[j]] for j in range(3)} and len(win) == WIN_N
info(f"ts readback count={row['n']} (want {N}) sums={got_sums} (want {[float(s) for s in want_sums]}) window rows={len(win)} (want {WIN_N}) ok={good}")
if not good: fail("ts: count, sums or the window do not match the source")
res("ts_ingest_wall_s", wall, "s"); res("append_calls_s", app, "s"); res("prep_s", prep, "s"); res("wait_s", wait, "s")
try: db.drop()
except Exception:
    try: db.close()
    except Exception: pass
shutil.rmtree(path, ignore_errors=True)
path = os.path.join(root, f"doc_{ARM}"); shutil.rmtree(path, ignore_errors=True)
db = a.create_database(path); db.command("sql", "CREATE DOCUMENT TYPE Doc").close()
counts.clear(); t = pc()
for lo in range(0, M, CHUNK):
    db.insert_many("Doc", [{"host": p[0], "ts": p[1] * 1000, "uu": p[2], "us": p[3], "ui": p[4]} for p in pts[lo:min(M, lo + CHUNK)]])
doc = pc() - t; used = as_entries()
info(f"doc entries append_samples {used} ({M} documents)")
if used != {"arcadedb_n_async": 0, "arcadedb_n_async_bin": 0}: fail(f"doc: the control crossed an async entry {used}")
cnt = int(db.query("sql", "SELECT count(*) AS c FROM Doc").to_list()[0]["c"])
info(f"doc readback count={cnt} (want {M})")
if cnt != M: fail(f"doc: count {cnt} (want {M})")
res("doc_insert_s", doc, "s")
try: db.drop()
except Exception:
    try: db.close()
    except Exception: pass
shutil.rmtree(path, ignore_errors=True)
res("peak_rss_mib", vm("VmHWM"), "MiB"); res("rss_pre_mib", rss_pre, "MiB")
info(f"{ARM} n={N} docs={M} hwm_reset={ok_hwm}")
print("\nCHECK ok tsbinary" if ok else f"\nCHECK FAILED tsbinary {ARM}", flush=True)
sys.stdout.flush(); os._exit(0 if ok else 1)
