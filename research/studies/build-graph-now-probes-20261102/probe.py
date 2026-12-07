#!/usr/bin/env python3
"""REMOVE WHEN: the build_graph_now probe study (README.md here) is reported or dropped.
probe.py NAME [OUTDIR]: ONE probe per fresh process, on ONE package (`import arcadedb`: the JVM package arcadedb-jvm or the native package arcadedb; AM_PKG says which one must import).
UNTIMED probes of VectorIndex.build_graph_now(), same schema and settings as the `explicit` arm of ../agent-memory-20261028 (Memory(id LONG, embedding ARRAY_OF_FLOATS) with a 768-d COSINE LSM_VECTOR
index; the database is a COPY of the study's prebuilt n10000 database, so the on-disk state is the one the timed runs started from).
Probes: insert_after_build, insert_after_build_q, concurrent_query, concurrent_insert, kill9_during_build, sigint_during_build. Output: CHECK ok NAME / CHECK FAIL NAME ..., OBS key=value lines, and last
`RESULT fails=N probe=NAME package=PKG`. Exit 0 only when fails == 0.
probe.py _child DBDIR is the child process of the kill9 and sigint probes (not for direct use).
Env: AM_PKG (jvm|native, required), AM_HEAP (4g), PROBE_PREP (the agent-memory prep dir), PROBE_N0 (10000), PROBE_NINS (500 inserts per timed phase), PROBE_STALE (1000 inserts before a build that has
something to cover), PROBE_WORK (a directory under the output dir; the copies of the database go there)."""
import json, os, shutil, signal, subprocess, sys, threading, time, traceback
import numpy as np

P = time.perf_counter
MODE = sys.argv[1]
PKG_WANT = os.environ.get("AM_PKG", "")
HEAP = os.environ.get("AM_HEAP", "4g")
PREP = os.environ.get("PROBE_PREP", os.path.expanduser("~/build-scratch/agent-memory-20261029/prep"))
N0 = int(os.environ.get("PROBE_N0", "10000"))
NINS = int(os.environ.get("PROBE_NINS", "500"))
STALE = int(os.environ.get("PROBE_STALE", "1000"))
WORK = os.environ.get("PROBE_WORK", "")
INSBASE = 100000          # ids of inserted rows: INSBASE + i, as in am.py
EF = 100
KILL_AFTER_S = 2.0   # the build takes 16 to 20 s at this size on cores 14,15
FAILS = 0
KEYS = {"delta": "arcadedb.vectorIndex.maxDeltaScanRatio", "ratio": "arcadedb.vectorIndex.rebuildGraphRatio", "maxp": "arcadedb.vectorIndex.maxPendingMutations"}
STAT_KEYS = ("graphNodeCount", "graphState", "graphRebuildCount", "asyncRebuildInProgress", "effectiveMutationsThreshold", "mutationsSinceRebuild", "deltaVectorsCount", "totalVectors")


def out(line):
    sys.stdout.write("\n" + line + "\n"); sys.stdout.flush()   # leading newline: the engine's log lines sometimes end without one and glued to our markers


def obs(**kw):
    out("OBS " + " ".join(f"{k}={v}" for k, v in kw.items()))


def check(name, cond, detail=""):
    global FAILS
    if cond:
        out(f"CHECK ok {name}")
    else:
        FAILS += 1
        out(f"CHECK FAIL {name} {detail}".rstrip())
    return bool(cond)


def finish(name, pkg):
    out(f"RESULT fails={FAILS} probe={name} package={pkg}")
    os._exit(0 if FAILS == 0 else 1)


# ------------------------------------------------------------------ package init (same as am.py: one code path for both packages)
import arcadedb as adb

KIND = adb.__backend__
if PKG_WANT and PKG_WANT != KIND:
    out(f"CHECK FAIL PKG imported package kind {KIND} != {PKG_WANT}")
    out(f"RESULT fails=1 probe={MODE} package={KIND}")
    os._exit(1)
if KIND == "jvm":
    from arcadedb.jvm import start_jvm
    start_jvm(heap_size=HEAP)
else:
    os.environ["ARCADEDB_NATIVE_ISOLATE_ARGS"] = f"-Xmx{HEAP}"   # read when the isolate is created, at the first database call
f32 = adb.to_java_float_array
INS = "INSERT INTO Memory SET id = ?, embedding = ?"
QSQL = f"SELECT id FROM (SELECT expand(vectorNeighbors('Memory[embedding]', ?, 10, {{ efSearch: {EF} }})))"


def ask(db, jv):
    return [int(r["id"]) for r in db.query("sql", QSQL, jv).to_list()]


def pct(a, q):
    a = np.asarray(a, dtype=float)
    a = a[~np.isnan(a)]
    return float(np.percentile(a, q)) if len(a) else float("nan")


def lat_obs(label, a):
    a = list(a)
    obs(phase=label, n=len(a), p50_ms=f"{pct(a, 50):.3f}", p99_ms=f"{pct(a, 99):.3f}", max_ms=f"{max(a) if a else float('nan'):.3f}", mean_ms=f"{(sum(a) / len(a)) if a else float('nan'):.3f}",
        first5_ms=json.dumps([round(x, 3) for x in a[:5]]))


# ------------------------------------------------------------------ data and databases
def load_data():
    d = os.path.join(PREP, "data")
    ins = np.load(os.path.join(d, "ins768.npy"), mmap_mode="r")
    qset = np.load(os.path.join(d, "qset.npy"), mmap_mode="r")
    return ins, qset


def copy_db(variant, name):
    """A copy of the study's prebuilt database (PREP/db/n<N0>-<variant>) under WORK (never the original: it is read only)."""
    src = os.path.join(PREP, "db", f"n{N0}-{variant}")
    if not os.path.isdir(src):
        raise RuntimeError(f"prebuilt database missing: {src} (agent-memory-20261028/prep.sh)")
    if not WORK:
        raise RuntimeError("PROBE_WORK is not set")
    dst = os.path.join(WORK, name)
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst, symlinks=True)
    return dst


def settings_by_key(db):
    row = db.query("sql", "SELECT settings FROM schema:database").to_list()[0]
    return {s["key"]: s["value"] for s in row["settings"]}


def open_explicit(path):
    """Open a database of variant `inf` and give it the explicit arm's setting: maxDeltaScanRatio 0 (am.py does the same, on the open database)."""
    db = adb.open_database(path)
    rs = db.command("sql", f"ALTER DATABASE `{KEYS['delta']}` 0.0")
    r = rs.to_list() if rs is not None else []
    got = float(settings_by_key(db)[KEYS["delta"]])
    check("setting_delta_scan_ratio_is_0", abs(got) < 1e-9, f"read back {got}; ALTER returned {r}")
    return db


def vindex(db):
    return db.schema.get_vector_index("Memory", "embedding")


def stats(idx, label):
    st = idx.get_stats()
    s = {k: st[k] for k in STAT_KEYS if k in st}
    obs(stats=label, **{k: v for k, v in s.items()})
    return s


def ins_one(db, gid, vec):
    jv = f32(vec)
    a = P()
    with db.transaction():
        db.command("sql", INS, gid, jv)
    return (P() - a) * 1e3


class Feed:
    """The insert stream (ins768.npy rows in order), one id per row, and the query set."""

    def __init__(self):
        self.ins, self.qset = load_data()
        self.t = 0

    def next(self):
        i = self.t
        self.t += 1
        return INSBASE + i, np.asarray(self.ins[i], dtype=np.float32)

    def vec(self, gid):
        return np.asarray(self.ins[gid - INSBASE], dtype=np.float32)


def turns(db, feed, n, qpt, rec=True):
    """n turns of 1 INSERT (own transaction, timed) and qpt queries (the first asks for the vector just inserted; the others from the query set). Returns (insert latencies in ms, read-your-writes misses, short reads)."""
    lat, miss, short = [], 0, 0
    for _ in range(n):
        gid, v = feed.next()
        lat.append(ins_one(db, gid, v))
        for j in range(qpt):
            q = v if j == 0 else feed.qset[(gid + j) % len(feed.qset)]
            ids = ask(db, f32(np.asarray(q, dtype=np.float32)))
            if j == 0 and gid not in ids:
                miss += 1
            if len(ids) < 10:
                short += 1
    return (lat if rec else None), miss, short


def selfhit(db, feed, gids):
    """Fraction of the rows in gids whose own vector finds them, and the queries that did not return 10 rows."""
    hit, short = 0, 0
    for g in gids:
        ids = ask(db, f32(feed.vec(g)))
        hit += g in ids
        short += len(ids) < 10
    return hit / max(1, len(gids)), short


def add_stale(db, feed, n):
    """Untimed inserts that the existing graph does not cover (with maxDeltaScanRatio 0 and no rebuild they stay in the delta): gives build_graph_now something to do."""
    gids = []
    for _ in range(n):
        gid, v = feed.next()
        ins_one(db, gid, v)
        gids.append(gid)
    return gids


# ------------------------------------------------------------------ probe 1: insert latency before / after an explicit build / after the automatic rebuild
def insert_after_build(withq):
    qpt = 4 if withq else 0
    obs(note=f"queries_per_insert={qpt}", n0=N0, n_inserts_per_phase=NINS)
    feed = Feed()
    # ---- explicit-arm database (variant inf: mutationsBeforeRebuild 1e9, maxDeltaScanRatio 0)
    db = open_explicit(copy_db("inf", "explicit.db"))
    idx = vindex(db); idx.warm_up()
    s0 = stats(idx, "explicit_open")
    base_cnt = db.count_type("Memory")
    for i in range(200):   # untimed warm-up of the query path and the insert path, as am.py warms the query path
        ask(db, f32(np.asarray(feed.qset[i % len(feed.qset)], dtype=np.float32)))
    lat_a, miss_a, short_a = turns(db, feed, NINS, qpt)
    lat_obs("a_before_any_build", lat_a)
    stats(idx, "after_phase_a")
    b0 = P(); idx.build_graph_now(); build_s = P() - b0
    sb = stats(idx, "after_build_graph_now")
    obs(build_graph_now_s=f"{build_s:.3f}")
    check("explicit_build_rebuilt", sb.get("graphRebuildCount", 0) == s0.get("graphRebuildCount", 0) + 1,
          f"graphRebuildCount {s0.get('graphRebuildCount')} -> {sb.get('graphRebuildCount')}")
    check("explicit_build_covers_all", sb.get("graphNodeCount") == sb.get("totalVectors") and sb.get("deltaVectorsCount", 0) == 0 and sb.get("mutationsSinceRebuild", 0) == 0,
          f"stats {sb}")
    lat_b, miss_b, short_b = turns(db, feed, NINS, qpt)
    lat_obs("b_right_after_build_graph_now", lat_b)
    stats(idx, "after_phase_b")
    check("explicit_no_automatic_rebuild", stats(idx, "end_explicit")["graphRebuildCount"] == sb.get("graphRebuildCount"), "an automatic rebuild ran in the explicit database")
    check("explicit_count", db.count_type("Memory") == base_cnt + 2 * NINS, f"count {db.count_type('Memory')} != {base_cnt + 2 * NINS}")
    if withq:
        obs(ryw_miss_a=miss_a, ryw_miss_b=miss_b, short_a=short_a, short_b=short_b)
    db.close()
    # ---- default-settings database (variant def: engine defaults; the threshold is read, not assumed)
    db = adb.open_database(copy_db("def", "default.db"))
    idx = vindex(db); idx.warm_up()
    d0 = stats(idx, "default_open")
    thr = int(d0.get("effectiveMutationsThreshold", 0))
    obs(default_effective_threshold=thr)
    check("default_threshold_above_phase", thr > NINS, f"effective threshold {thr} is not above the {NINS} timed inserts: the 'before' phase would include the rebuild")
    lat_c0, miss_c0, short_c0 = turns(db, feed, NINS, qpt)
    lat_obs("c0_default_db_before_automatic_rebuild", lat_c0)
    fill = 0; deadline_fill = (thr + 200) if qpt == 0 else thr * 3 + 1000   # without queries nothing may start the rebuild: stop just above the threshold and let the wait below say
    while int(vindex(db).get_stats().get("graphRebuildCount", 0)) <= int(d0.get("graphRebuildCount", 0)) and fill < deadline_fill:
        turns(db, feed, 50, qpt, rec=False); fill += 50
    obs(untimed_inserts_until_automatic_rebuild_started=fill + NINS)
    t_wait = P()
    # the counter may only move when something searches (the study's turns query after every insert): poll every 0.5 s for up to 90 s, and after 5 s without a move add one query per poll and say so
    target = int(d0.get("graphRebuildCount", 0)) + 1; seen_s = None; used_query = False
    while P() - t_wait < 90:
        if int(idx.get_stats().get("graphRebuildCount", 0)) >= target:
            seen_s = P() - t_wait; break
        if P() - t_wait > 5:
            used_query = True; ask(db, f32(np.asarray(feed.qset[0], dtype=np.float32)))
        time.sleep(0.5)
    obs(automatic_rebuild_counter_increased_after_s=("never" if seen_s is None else f"{seen_s:.1f}"), query_was_needed_to_trigger_it=used_query)
    idle = 0
    while P() - t_wait < 990 and idle < 5:   # then idle (asyncRebuildInProgress 0) 5 polls in a row
        idle = idle + 1 if not int(idx.get_stats().get("asyncRebuildInProgress", 0)) else 0
        time.sleep(0.2)
    obs(waited_for_automatic_rebuild_s=f"{P() - t_wait:.1f}")
    sc = stats(idx, "default_after_automatic_rebuild")
    check("default_automatic_rebuild_ran", int(sc.get("graphRebuildCount", 0)) > int(d0.get("graphRebuildCount", 0)) and not int(sc.get("asyncRebuildInProgress", 0)), f"stats {sc}")
    lat_c, miss_c, short_c = turns(db, feed, NINS, qpt)
    lat_obs("c_default_db_after_automatic_rebuild", lat_c)
    stats(idx, "default_end")
    if withq:
        obs(ryw_miss_c0=miss_c0, ryw_miss_c=miss_c, short_c0=short_c0, short_c=short_c)
    # ---- the ratios the study cares about
    obs(p99_ratio_b_over_a=f"{pct(lat_b, 99) / pct(lat_a, 99):.3f}", p99_ratio_c_over_c0=f"{pct(lat_c, 99) / pct(lat_c0, 99):.3f}",
        p50_ratio_b_over_a=f"{pct(lat_b, 50) / pct(lat_a, 50):.3f}", p50_ratio_c_over_c0=f"{pct(lat_c, 50) / pct(lat_c0, 50):.3f}")
    check("all_phases_timed", all(len(x) == NINS for x in (lat_a, lat_b, lat_c0, lat_c)))
    db.close()


# ------------------------------------------------------------------ probes 2 and 3: a build in one thread, queries or inserts in the other
class Spinner(threading.Thread):
    """Pure Python work only, no database call: counts in a tight loop and logs (time, count) every 0.05 s. Its rate during a build says whether the build call holds the GIL."""

    def __init__(self):
        super().__init__(name="spinner", daemon=True)
        self.halt = threading.Event(); self.samples = []

    def run(self):
        n = 0; nxt = P()
        while not self.halt.is_set():
            n += 1
            if not n & 1023:
                t = P()
                if t >= nxt:
                    self.samples.append((t, n)); nxt = t + 0.05

    def rate(self, a, b):
        s = [x for x in list(self.samples) if a <= x[0] <= b]
        if len(s) < 2:
            return 0.0 if b - a > 1.0 else float("nan")   # no sample for over a second: stalled
        return (s[-1][1] - s[0][1]) / (s[-1][0] - s[0][0])


def gil_obs(sp, pre, bt):
    """pre = (a, b) perf_counter window with the spinner alone; the build window is bt.t0..bt.t1."""
    sp.halt.set()
    r0 = sp.rate(*pre); r1 = sp.rate(bt.t0, bt.t1) if bt.t0 and bt.t1 else float("nan")
    obs(spinner_per_s_before_build=f"{r0:.0f}", spinner_per_s_during_build=f"{r1:.0f}", spinner_ratio_during_over_before=f"{(r1 / r0) if r0 else float('nan'):.3f}",
        spinner_samples_during_build=len([x for x in sp.samples if bt.t0 and bt.t1 and bt.t0 <= x[0] <= bt.t1]))
    obs(gil_during_build="released" if (r0 and r1 >= 0.25 * r0) else "held")


class Builder(threading.Thread):
    def __init__(self, idx):
        super().__init__(name="builder")
        self.idx = idx; self.started = threading.Event(); self.done = threading.Event(); self.exc = None; self.t0 = self.t1 = None

    def run(self):
        try:
            self.started.set()
            self.t0 = P()
            self.idx.build_graph_now()
        except BaseException as e:   # recorded, never swallowed: the probe checks it
            self.exc = e
        finally:
            self.t1 = P()
            self.done.set()


def concurrent_query():
    feed = Feed()
    db = open_explicit(copy_db("inf", "explicit.db"))
    idx = vindex(db); idx.warm_up()
    stale = add_stale(db, feed, STALE)
    stats(idx, "stale_before_build")
    probe_gids = stale[::max(1, len(stale) // 300)][:300]
    def timed_queries(label, n):
        lat, hits, short = [], 0, 0
        for i in range(n):
            g = probe_gids[i % len(probe_gids)]
            a = P(); ids = ask(db, f32(feed.vec(g))); lat.append((P() - a) * 1e3)
            hits += g in ids; short += len(ids) < 10
        lat_obs(label, lat); obs(phase=label, selfhit=f"{hits / n:.3f}", short=short)
        return lat, hits / n
    timed_queries("query_before_build", 300)
    bt = Builder(idx)
    recs, errs = [], []     # (t since build start, ms, rows, hit)
    sp = Spinner(); sp.start(); time.sleep(2.0); pre = (P() - 1.8, P())
    bt.start(); bt.started.wait(30)
    ts = P(); i = 0
    while not bt.done.is_set():
        g = probe_gids[i % len(probe_gids)]; i += 1
        t = P();
        try:
            ids = ask(db, f32(feed.vec(g)))
            recs.append((t - ts, (P() - t) * 1e3, len(ids), g in ids))
        except Exception as e:
            errs.append(f"{type(e).__name__}: {str(e)[:200]}")
        if i > 200000:
            break
    bt.join(600)
    gil_obs(sp, pre, bt)
    build_s = (bt.t1 - bt.t0) if bt.t0 and bt.t1 else float("nan")
    obs(query_blocked_for_s=f"{max((r[1] for r in recs), default=float('nan')) / 1e3:.3f}")
    obs(build_graph_now_s=f"{build_s:.3f}", queries_during_build=len(recs), query_exceptions=len(errs), first_exceptions=json.dumps(errs[:3]))
    lat = [r[1] for r in recs]
    if lat:
        lat_obs("query_during_build", lat)
        obs(phase="query_during_build", selfhit=f"{sum(r[3] for r in recs) / len(recs):.3f}", short=sum(r[2] < 10 for r in recs),
            first_selfhit_after_build_start_s=(f"{min((r[0] for r in recs if r[3]), default=float('nan')):.3f}"))
    check("build_thread_finished", bt.done.is_set() and bt.exc is None, f"exception {bt.exc!r}")
    check("no_query_exception_during_build", len(errs) == 0, f"{len(errs)} exceptions, first {errs[:2]}")
    obs(enough_queries_during_build=(len(recs) >= 20), queries_during_build_count=len(recs))
    check("every_query_returned_k_rows", all(r[2] == 10 for r in recs), f"{sum(r[2] != 10 for r in recs)} of {len(recs)} queries returned fewer than 10 rows")
    sa = stats(idx, "after_build")
    _, hit_after = timed_queries("query_after_build", 300)
    check("graph_covers_all_after_build", sa.get("graphNodeCount") == sa.get("totalVectors"), f"stats {sa}")
    check("selfhit_after_build", hit_after >= 0.95, f"{hit_after:.3f}")
    db.close()


def concurrent_insert():
    feed = Feed()
    db = open_explicit(copy_db("inf", "explicit.db"))
    idx = vindex(db); idx.warm_up()
    base_cnt = db.count_type("Memory")
    stale = add_stale(db, feed, STALE)
    stats(idx, "stale_before_build")
    before = []
    for _ in range(200):
        gid, v = feed.next(); before.append(ins_one(db, gid, v)); stale.append(gid)
    lat_obs("insert_before_build", before)
    bt = Builder(idx)
    during, done_ids, errs = [], [], []
    sp = Spinner(); sp.start(); time.sleep(2.0); pre = (P() - 1.8, P())
    bt.start(); bt.started.wait(30)
    while not bt.done.is_set():
        gid, v = feed.next()
        try:
            during.append(ins_one(db, gid, v)); done_ids.append(gid)
        except Exception as e:
            errs.append(f"{gid}: {type(e).__name__}: {str(e)[:200]}")
        if len(done_ids) + len(errs) > 30000:
            break
    bt.join(600)
    gil_obs(sp, pre, bt)
    build_s = (bt.t1 - bt.t0) if bt.t0 and bt.t1 else float("nan")
    obs(insert_blocked_for_s=f"{max(during, default=float('nan')) / 1e3:.3f}")
    obs(build_graph_now_s=f"{build_s:.3f}", inserts_during_build=len(done_ids), insert_exceptions=len(errs), first_exceptions=json.dumps(errs[:3]))
    if during:
        lat_obs("insert_during_build", during)
        obs(phase="insert_during_build", longest_insert_over_build_s=f"{max(during) / 1e3 / build_s:.3f}" if build_s == build_s and build_s > 0 else "nan")
    check("build_thread_finished", bt.done.is_set() and bt.exc is None, f"exception {bt.exc!r}")
    check("no_insert_exception_during_build", len(errs) == 0, f"{len(errs)} exceptions, first {errs[:2]}")
    obs(enough_inserts_during_build=(len(done_ids) >= 20))
    s1 = stats(idx, "after_concurrent_build")
    expect = base_cnt + len(stale) + len(done_ids)
    cnt = db.count_type("Memory")
    check("count_matches", cnt == expect, f"count {cnt} != {expect}")
    mine = set(stale) | set(done_ids)
    # exact lookup of every inserted id (one scan of the id column, compared as sets) plus point lookups by id for a sample
    found = {int(r["id"]) for r in db.query("sql", f"SELECT id FROM Memory WHERE id >= {INSBASE}").to_list()}
    check("every_inserted_id_found", mine <= found and len(found) == len(mine), f"missing {len(mine - found)}, extra {len(found - mine)}")
    sample = sorted(mine)[::max(1, len(mine) // 200)][:200] + sorted(done_ids)[:50] + sorted(done_ids)[-50:]
    bad = [g for g in sample if len(db.query("sql", "SELECT id FROM Memory WHERE id = ?", g).to_list()) != 1]
    check("point_lookup_sample_found_once", not bad, f"{len(bad)} of {len(sample)} not found exactly once, first {bad[:3]}")
    obs(totalVectors_vs_count=f"{s1.get('totalVectors')} vs {cnt}")
    idx.build_graph_now()
    s2 = stats(idx, "after_second_build")
    check("index_holds_every_row", s2.get("totalVectors") == cnt, f"totalVectors {s2.get('totalVectors')} != count {cnt}")
    check("graph_covers_all_after_second_build", s2.get("graphNodeCount") == s2.get("totalVectors"), f"stats {s2}")
    sg = done_ids[::max(1, len(done_ids) // 200)][:200]
    h, sh = selfhit(db, feed, sg)
    obs(selfhit_of_rows_inserted_during_build=f"{h:.3f}", short=sh)
    check("selfhit_of_rows_inserted_during_build", h >= 0.95 and sh == 0, f"selfhit {h:.3f}, short {sh}")
    db.close()


# ------------------------------------------------------------------ probes 4 and 5: the child builds, the parent signals it
def child_main(dbdir):
    db = adb.open_database(dbdir)
    db.command("sql", f"ALTER DATABASE `{KEYS['delta']}` 0.0")
    idx = vindex(db); idx.warm_up()
    seen = {}
    def on_int(signum, frame):   # same effect as the default handler, plus the time the PYTHON level ran it
        seen["t"] = P()
        out(f"CHILD python_level_handler_ran signal={signum}")
        raise KeyboardInterrupt
    signal.signal(signal.SIGINT, on_int)
    t0 = P()
    out("CHILD BUILD_START")
    try:
        idx.build_graph_now()
        t1 = P()
        out(f"CHILD BUILD_DONE s={t1 - t0:.3f}" + (f" signal_seen_at_s={seen['t'] - t0:.3f}" if "t" in seen else ""))
    except KeyboardInterrupt:
        out(f"CHILD SAW KeyboardInterrupt after {P() - t0:.3f} s of build_graph_now, python handler at {seen.get('t', 0) - t0:.3f} s")
        sys.exit(130)
    except BaseException as e:
        out(f"CHILD SAW {type(e).__name__}: {str(e)[:300]} after {P() - t0:.3f} s")
        sys.exit(2)
    if "t" in seen:
        out("CHILD SAW the signal at the Python level after the build returned (no exception reached the caller)")
    db.close()
    out("CHILD CLOSED")
    sys.exit(0)


def kill_probe(name, sig, signame):
    feed = Feed()
    db = open_explicit(copy_db("inf", "orig.db"))
    idx = vindex(db); idx.warm_up()
    stale = add_stale(db, feed, STALE)
    s_before = stats(idx, "stale_before_build")
    expect = db.count_type("Memory")
    db.close()
    victim = os.path.join(WORK, "victim.db")
    shutil.rmtree(victim, ignore_errors=True)
    shutil.copytree(os.path.join(WORK, "orig.db"), victim, symlinks=True)
    env = dict(os.environ); env["AM_PKG"] = KIND
    p = subprocess.Popen([sys.executable, "-I", os.path.abspath(__file__), "_child", victim], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, bufsize=1)
    lines, started = [], threading.Event()
    def reader():
        for ln in p.stdout:
            lines.append((P(), ln.rstrip("\n")))
            if "CHILD BUILD_START" in ln:
                started.set()
    rt = threading.Thread(target=reader, daemon=True); rt.start()
    ok = started.wait(240)
    check("child_reached_build", ok and p.poll() is None, f"child output tail {[l for _, l in lines[-6:]]}")
    if not ok or p.poll() is not None:
        p.kill(); finish(name, KIND)
    time.sleep(KILL_AFTER_S)    # the marker was printed right before build_graph_now(); the build takes 16 to 20 s
    alive = p.poll() is None
    t_sig = P()
    if alive:
        os.kill(p.pid, sig)
    before = [l for t, l in list(lines) if t < t_sig]
    finished_early = any("built successfully" in l or "CHILD BUILD_DONE" in l for l in before)
    check("signal_landed_mid_build", alive and not finished_early,
          f"child alive at signal: {alive}; 'built successfully' or BUILD_DONE seen before the signal: {finished_early}; the probe does not test a build in progress")
    deadline = 300
    try:
        rc = p.wait(30 if sig == signal.SIGKILL else deadline)
    except subprocess.TimeoutExpired:
        p.kill(); rc = p.wait(30)
        check("child_ended_after_signal", False, f"still alive {deadline} s after {signame}; killed with SIGKILL")
    rt.join(10)
    obs(signal=signame, child_exit_code=rc, child_seconds_from_signal_to_exit=f"{P() - t_sig:.2f}", child_lines=json.dumps([l[l.index("CHILD "):][:160] for _, l in lines if "CHILD " in l]))
    obs(child_tail=json.dumps([l[:200] for _, l in lines[-6:]]))
    tags = [l[l.index("CHILD "):] for _, l in lines if "CHILD " in l]
    if sig == signal.SIGKILL:
        check("child_killed", rc == -signal.SIGKILL, f"exit code {rc}")
    else:
        saw_ki = any("SAW KeyboardInterrupt" in l for l in tags)
        done = any("BUILD_DONE" in l for l in tags)
        obs(child_saw_keyboardinterrupt=saw_ki, child_build_returned=done)
        check("child_ended_after_signal", p.poll() is not None, f"exit code {rc}")
    # ---- the parent reopens what the child left
    db = adb.open_database(victim)
    db.command("sql", f"ALTER DATABASE `{KEYS['delta']}` 0.0")
    rs = db.command("sql", "CHECK DATABASE")
    rows = rs.to_list() if rs is not None else []
    row = rows[0] if rows else {}
    obs(check_database=json.dumps({k: (v if not isinstance(v, (list, set, dict)) else f"{type(v).__name__}[{len(v)}]") for k, v in row.items()}, default=str)[:700])
    corrupted = row.get("corruptedRecords") or []
    check("check_database_no_errors", bool(rows) and int(row.get("totalErrors", 0) or 0) == 0 and len(corrupted) == 0, f"row {str(row)[:300]}")
    cnt = db.count_type("Memory")
    check("count_after_reopen", cnt == expect, f"count {cnt} != {expect}")
    idx = vindex(db)
    try:
        idx.warm_up()
    except Exception as e:
        check("warm_up_after_reopen", False, f"{type(e).__name__}: {str(e)[:200]}")
    s_open = stats(idx, "after_reopen")
    obs(graph_covers_all_after_reopen=(s_open.get("graphNodeCount") == s_open.get("totalVectors")), stale_graph_nodes_before=s_before.get("graphNodeCount"), totalVectors_after_reopen=s_open.get("totalVectors"), count=cnt)
    ids = ask(db, f32(feed.qset[0]))
    check("query_after_reopen_returns_k_rows", len(ids) == 10, f"{len(ids)} rows")
    idx.build_graph_now()
    s_rb = stats(idx, "after_rebuild_on_reopened_db")
    check("rebuild_after_reopen_covers_all", s_rb.get("graphNodeCount") == s_rb.get("totalVectors") == cnt, f"stats {s_rb}, count {cnt}")
    h, sh = selfhit(db, feed, stale[::max(1, len(stale) // 100)][:100])
    check("selfhit_after_rebuild", h >= 0.95 and sh == 0, f"selfhit {h:.3f}, short {sh}")
    db.close()


# ------------------------------------------------------------------ main
if MODE == "_child":
    child_main(sys.argv[2])
    os._exit(0)
NAMES = ("insert_after_build", "insert_after_build_q", "concurrent_query", "concurrent_insert", "kill9_during_build", "sigint_during_build")
if MODE not in NAMES:
    out(f"unknown probe {MODE}: {NAMES}")
    os._exit(2)
obs(probe=MODE, package=KIND, wheel_version=__import__("importlib.metadata", fromlist=["version"]).version("arcadedb-jvm" if KIND == "jvm" else "arcadedb"), file=adb.__file__, heap=HEAP, cpus_seen=len(os.sched_getaffinity(0)), n0=N0, stale=STALE)
try:
    if MODE == "insert_after_build":
        insert_after_build(False)
    elif MODE == "insert_after_build_q":
        insert_after_build(True)
    elif MODE == "concurrent_query":
        concurrent_query()
    elif MODE == "concurrent_insert":
        concurrent_insert()
    elif MODE == "kill9_during_build":
        kill_probe(MODE, signal.SIGKILL, "SIGKILL")
    elif MODE == "sigint_during_build":
        kill_probe(MODE, signal.SIGINT, "SIGINT")
except SystemExit:
    raise
except BaseException:
    check("no_unexpected_exception", False, "see the traceback below")
    traceback.print_exc(file=sys.stdout)
finish(MODE, KIND)
