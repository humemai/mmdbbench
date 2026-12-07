#!/usr/bin/env python3
"""REMOVE WHEN: the discovery pass D-2/D-3 (BACKLOG-bindings.md, "Discovery pass") has run twice (dev pair and release wheels) and its findings are rows in the backlog.
profile_paths.py KIND PATH PASS: D-3, UNTIMED (no speed claim) profile of ONE API path on ONE wheel, one fresh process. The method is native-save-token-ab-laptop-20261101/profile_save.py
(unwrapped loop, instrumented loop, cProfile with the instruments removed) applied to the paths the 2026-10-25 profile never ran.
KIND native|jvm (must equal arcadedb.__backend__). PATH one of PATHS below. PASS main | sample.
PASS main: build the fixture (fixture.py, sized by PP_*), warm up, then
  1. UNWRAPPED loop of PP_N operations, per-iteration wall time: RESULT <kind> <path> iter.unwrapped (nothing installed). Native also: arcadedb_n_diag exec_timers_ns delta over this loop (args, json parse,
     engine, reply: exact for exec/cmd calls only).
  2. COUNTED loop of PP_NC operations with counters.py attached: crossings per operation and the entry points behind them; native timed (time inside the ctypes entry points and string_at, so
     python.glue = iter - inside - memcpy), JVM counted by sys.monitoring (counts only: no per-call time on this door; the CPU split is the asprof pass).
  3. cProfile over PP_NPROF operations with the instruments removed (the library as shipped): .prof file plus the top rows in the .out. On native the ctypes call is invisible to cProfile, so the time of an
     entry point is booked to arcadedb/_native/lib.py (exec_query, call, cmd ...); on the JVM wheel a JPype call is booked to the calling Python function.
PASS sample: warm up, then PP_NS operations with nothing installed while the sampler runs: JVM = async-profiler agent (ARCADEDB_JVM_ARGS set by run.sh, collapsed stacks written when the JVM exits);
  native = the glue's own Java sampler (ARCADEDB_NATIVE_SAMPLE set by run.sh, dumped here to PP_OUT/<kind>.<path>.sample.sample.json; safepoint-biased, shares only). JFR is not used: the bundled JRE of the JVM wheel has no jdk.jfr
  (bindings-profile-20261025 README), async-profiler is the instrument that README names.
Env: PP_OUT (required), PP_WORK (required scratch root), PP_N (3000), PP_NC (min(PP_N, 1000)), PP_NPROF (min(PP_N, 1500)), PP_NS (4 x PP_N), PP_NWARM (PP_N // 5), PP_DOCS (5000), PP_NVEC (5000), PP_DIM (128), PP_EXPECT (arm check).
Writes PP_OUT/<kind>.<path>.<pass>.json (main) and, in the .out that run.sh keeps, RESULT lines; the last line is `CHECK ok pp <kind> <path> <pass>` (a failed check exits nonzero)."""
import cProfile
import io
import json
import os
import pstats
import random
import shutil
import statistics
import sys
import time

KIND, PATH, PASS = sys.argv[1], sys.argv[2], sys.argv[3]
import arcadedb as a  # noqa: E402

import fixture  # noqa: E402
from counters import make_counter  # noqa: E402

pn = time.perf_counter_ns
OUT, WORK = os.environ["PP_OUT"], os.environ["PP_WORK"]
N = int(os.environ.get("PP_N", 3000))
NC = int(os.environ.get("PP_NC", min(N, 1000)))
NPROF = int(os.environ.get("PP_NPROF", min(N, 1500)))
NS = int(os.environ.get("PP_NS", 4 * N))
NW = int(os.environ.get("PP_NWARM", N // 5))
DOCS, NVEC, DIM = int(os.environ.get("PP_DOCS", 5000)), int(os.environ.get("PP_NVEC", 5000)), int(os.environ.get("PP_DIM", 128))
VEC_PATHS = ("find_nearest", "find_nearest_hits_get", "find_nearest_by_key")
TOTAL = NW + 4 * N + NPROF + NS + 50  # operations one process can run, for the paths that need distinct records
PROBLEMS = []


def info(msg):
    print(f"INFO {msg}", flush=True)


def fail(why):
    PROBLEMS.append(why)
    info(f"FAILED {KIND} {PATH}: {why}")


def result(phase, vals_ns, unit="us"):
    s = sorted(vals_ns)
    n = len(s)
    med = s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
    print(f"RESULT {KIND} {PATH} {phase} median {med / 1e3:.4g} {unit} p90 {s[int(0.9 * (n - 1))] / 1e3:.4g} {unit} n {n}", flush=True)
    return med


if KIND not in ("native", "jvm") or a.__backend__ != KIND or os.environ.get("PP_EXPECT", KIND) != KIND:
    print(f"CHECK FAILED pp: process is {a.__backend__} ({a.__file__}), asked for {KIND}/{os.environ.get('PP_EXPECT')}", flush=True)
    os._exit(2)

wd = os.path.join(WORK, f"{KIND}-{PATH}-{PASS}")
fx = fixture.build(a, os.path.join(wd, "db"), n_docs=DOCS, n_vert=200, deg=3, n_vec=NVEC if PATH in VEC_PATHS else 0, dim=DIM)
db = fx.db
rng = random.Random(41)
K = [0]  # global operation counter: a mutating path never reuses a record
ID0 = 10_000_000


def nextk():
    K[0] += 1
    return K[0]


# ---- the paths: each builds its state outside the timed loops and returns op() (one operation; may return a value) and check() (list of problems)
def path_lookup_by_rid():
    rids = fx.drids[:]
    rng.shuffle(rids)
    return (lambda: db.lookup_by_rid(rids[nextk() % len(rids)])), lambda: []


def path_lookup_by_key():
    ids = list(range(DOCS))
    rng.shuffle(ids)

    def op():
        r = db.lookup_by_key("D", ["id"], [ids[nextk() % DOCS]])
        r.get("name")
        return r.get("val")

    return op, lambda: []


def _vec_queries():
    import numpy as np

    return [fx.vecs[rng.randrange(NVEC)] + np.float32(0.01) * np.float32(k % 7) for k in range(256)]


def path_find_nearest():
    qs = [q.tolist() for q in _vec_queries()]
    last = []

    def op():
        h = fx.index.find_nearest(qs[nextk() % 256], k=10)
        last[:] = [len(h)]
        return h

    return op, lambda: [] if last == [10] else [f"find_nearest returned {last} hits, expected 10"]


def path_find_nearest_hits_get():
    qs = [q.tolist() for q in _vec_queries()]
    last = []

    def op():
        h = fx.index.find_nearest(qs[nextk() % 256], k=10)
        last[:] = [len(h)]
        for rec, _score in h:
            rec.get("id")
        return h

    return op, lambda: [] if last == [10] else [f"find_nearest returned {last} hits, expected 10"]


def path_find_nearest_by_key():
    keys = [rng.randrange(NVEC) for _ in range(256)]
    last = []

    def op():
        h = fx.index.find_nearest_by_key(keys[nextk() % 256], k=10)
        last[:] = [len(h)]
        return h

    return op, lambda: [] if last == [10] else [f"find_nearest_by_key returned {last} hits, expected 10"]


def path_save():  # the op of native-save-token-ab-laptop-20261101/read_cost2.py saves(), on D
    rids = fx.drids[:]
    rng.shuffle(rids)
    seen = {}

    def op():
        k = nextk()
        rid = rids[k % len(rids)]
        r = db.lookup_by_rid(rid).modify()
        r.set("name", f"sv{k}")
        seen[rid] = f"sv{k}"
        with db.transaction():
            r.save()

    def check():
        bad = [rid for rid, nm in list(seen.items())[-50:] if db.lookup_by_rid(rid).get("name") != nm]
        return [f"{len(bad)} of the last 50 saved records do not read back"] if bad else []

    return op, check


def path_modify_set():
    rids = fx.drids[:]
    rng.shuffle(rids)

    def op():
        k = nextk()
        r = db.lookup_by_rid(rids[k % len(rids)]).modify()
        r.set("name", f"ms{k}")
        return r

    return op, lambda: []


def path_delete():
    n0 = db.count_type("D")
    base = ID0
    db.insert_many("D", [{"id": base + i, "name": "del", "val": 0.0} for i in range(TOTAL)])
    rids = fixture.rids(db, f"SELECT @rid AS rid FROM D WHERE id >= {base} ORDER BY id")

    def op():
        r = db.lookup_by_rid(rids[nextk() - 1])
        with db.transaction():
            r.delete()

    def check():
        want = n0 + TOTAL - K[0]
        got = db.count_type("D")
        return [] if got == want else [f"count D {got}, expected {want} after {K[0]} deletes"]

    return op, check


def path_new_vertex():
    n0 = db.count_type("V")

    def op():
        with db.transaction():
            v = db.new_vertex("V")
            v.set("id", ID0 + nextk())
            v.save()

    return op, lambda: [] if db.count_type("V") == n0 + K[0] else [f"count V {db.count_type('V')}, expected {n0 + K[0]}"]


def path_new_edge():
    # The vertices are looked up inside each transaction: a vertex object read in an earlier transaction is stale after
    # its first edge commits, and on the JVM wheel its next new_edge raises ConcurrentModificationException (native goes
    # by record id and does not); found by this pass on 2026-11-03, recorded as a parity item in BACKLOG-bindings.md.
    rids = fx.vrids
    n0 = db.count_type("E")

    def op():
        k = nextk()
        with db.transaction():
            db.lookup_by_rid(rids[k % 200]).new_edge("E", db.lookup_by_rid(rids[(k * 7 + 1) % 200]))

    return op, lambda: [] if db.count_type("E") == n0 + K[0] else [f"count E {db.count_type('E')}, expected {n0 + K[0]}"]


def _vertex_path(fn):
    vs = [db.lookup_by_rid(r) for r in fx.vrids]
    seen = []

    def op():
        out = getattr(vs[nextk() % 200], fn)("E")
        seen.append(len(out))
        return out

    return op, lambda: [] if seen and max(seen) > 0 else [f"{fn} always returned nothing"]


def path_out_edges():
    return _vertex_path("get_out_edges")


def path_in_edges():
    return _vertex_path("get_in_edges")


def path_edge_ends():
    es = [db.lookup_by_rid(fx.vrids[i % 200]).get_out_edges("E")[0] for i in range(200)]
    seen = []

    def op():
        e = es[nextk() % 200]
        v = e.get_in()
        w = e.get_out()
        seen.append((v is not None) and (w is not None))
        return v

    return op, lambda: [] if seen and all(seen) else ["an edge end came back None"]


def path_txn_empty():
    def op():
        with db.transaction():
            pass

    return op, lambda: []


def path_txn_begin_commit():
    def op():
        db.begin()
        db.commit()

    return op, lambda: []


def _insert():
    db.command("sql", "INSERT INTO D SET id = ?, name = 't', val = 0", ID0 + nextk())


def path_txn_insert():
    n0 = db.count_type("D")

    def op():
        with db.transaction():
            _insert()

    return op, lambda: [] if db.count_type("D") == n0 + K[0] else [f"count D {db.count_type('D')}, expected {n0 + K[0]}"]


def path_run_in_txn():
    n0 = db.count_type("D")
    return (lambda: db.run_in_transaction(_insert)), lambda: [] if db.count_type("D") == n0 + K[0] else [f"count D {db.count_type('D')}, expected {n0 + K[0]}"]


PATHS = {n[5:]: f for n, f in sorted(globals().items()) if n.startswith("path_")}
if PATH not in PATHS:
    print(f"CHECK FAILED pp: unknown PATH {PATH}; known: {sorted(PATHS)}", flush=True)
    os._exit(2)
op, check = PATHS[PATH]()
info(f"{KIND} {PATH} {PASS}: wheel {a.__version__} {a.__file__}; N={N} NC={NC} NPROF={NPROF} NS={NS} NW={NW} docs={DOCS} nvec={NVEC if PATH in VEC_PATHS else 0} dim={DIM}")
for _ in range(NW):
    op()
info(f"warm-up {NW} operations done")
L = None
if KIND == "native":
    from arcadedb._native import lib as L  # noqa: E402


def timed_loop(n):
    out = []
    for _ in range(n):
        t = pn()
        op()
        out.append(pn() - t)
    return out


summary = dict(kind=KIND, path=PATH, pass_=PASS, version=a.__version__, file=a.__file__, n=N)
if PASS == "sample":
    timed_loop(NS)
    if L is not None and os.environ.get("ARCADEDB_NATIVE_SAMPLE"):
        try:
            sj = json.loads(L.call("arcadedb_n_sample_dump"))
            with open(os.path.join(OUT, f"{KIND}.{PATH}.sample.sample.json"), "w") as f:
                json.dump(sj, f)
            info(f"native sampler: {sj.get('samples')} samples")
            if not sj.get("samples"):
                fail("the native sampler returned no samples")
        except Exception as e:
            fail(f"sample_dump: {e!r}")
    elif KIND == "native":
        fail("ARCADEDB_NATIVE_SAMPLE is not set: the sampler pass would measure nothing")
    PROBLEMS.extend(check())
else:
    # 1. unwrapped
    d0 = None
    if L is not None:
        try:
            d0 = dict(L.diag()["exec_timers_ns"])
        except Exception as e:
            info(f"diag unavailable: {e!r}")
    unwr = timed_loop(N)
    summary["unwrapped_median_us"] = result("iter.unwrapped", unwr) / 1e3
    summary["unwrapped_p90_us"] = sorted(unwr)[int(0.9 * (len(unwr) - 1))] / 1e3
    if d0 is not None:
        d1 = dict(L.diag()["exec_timers_ns"])
        summary["diag_us_per_op"] = {k: (d1[k] - d0.get(k, 0)) / N / 1e3 for k in d1}
        info("native diag exec_timers_ns per operation (us): " + json.dumps({k: round(v, 3) for k, v in summary["diag_us_per_op"].items()}) + " (exec/cmd calls only: next, tx, insert_rows, exec_many are invisible)")
    # 2. counted
    counter = make_counter(KIND, timed=(KIND == "native"))
    counter.attach()
    it, cr, inside, memcpy, tot_entries = [], [], [], [], {}
    for _ in range(NC):
        counter.reset()
        t = pn()
        counter.start()
        op()
        counter.stop()
        it.append(pn() - t)
        cr.append(counter.crossings())
        inside.append(counter.inside_ns())
        memcpy.append(counter.memcpy_ns)
        for k, v in counter.entries().items():
            tot_entries[k] = tot_entries.get(k, 0) + v
    counter.detach()
    if not any(cr):
        fail(f"the {counter.kind} counter saw no crossing in {NC} operations: blind or the path never crosses")
    result("iter.counted", it)
    summary["crossings_median"] = statistics.median(cr)
    print(f"RESULT {KIND} {PATH} crossings median {statistics.median(cr)} per operation n {NC}", flush=True)
    summary["entries_per_op"] = {k: round(v / NC, 3) for k, v in sorted(tot_entries.items(), key=lambda kv: -kv[1])}
    info("entries per operation: " + json.dumps(dict(list(summary["entries_per_op"].items())[:12])))
    if KIND == "native":
        glue = [i - a_ - b for i, a_, b in zip(it, inside, memcpy)]
        summary["inside_entry_points_median_us"] = result("inside.entry_points", inside) / 1e3
        summary["memcpy_median_us"] = result("inside.string_at", memcpy) / 1e3
        summary["python_glue_median_us"] = result("python.glue", glue) / 1e3
        summary["counted_median_us"] = statistics.median(it) / 1e3
    else:
        summary["counted_median_us"] = statistics.median(it) / 1e3
    # 3. cProfile, instruments removed
    prof = cProfile.Profile()
    prof.enable()
    for _ in range(NPROF):
        op()
    prof.disable()
    prof.dump_stats(os.path.join(OUT, f"{KIND}.{PATH}.main.prof"))
    for sort, k in (("cumulative", 25), ("tottime", 20)):
        buf = io.StringIO()
        pstats.Stats(prof, stream=buf).strip_dirs().sort_stats(sort).print_stats(k)
        print(f"INFO cProfile {KIND} {PATH} over {NPROF} operations (library unwrapped), top {k} by {sort}:\n{buf.getvalue()}", flush=True)
    PROBLEMS.extend(check())
    with open(os.path.join(OUT, f"{KIND}.{PATH}.main.json"), "w") as f:
        json.dump(summary, f, indent=1)
try:
    db.close()
except Exception as e:  # a close failure after the numbers were taken is a finding, not a reason to lose them
    info(f"close: {e!r}")
shutil.rmtree(wd, ignore_errors=True)
print(("\nCHECK ok pp " if not PROBLEMS else "\nCHECK FAILED pp ") + f"{KIND} {PATH} {PASS}" + ("" if not PROBLEMS else " " + "; ".join(PROBLEMS)), flush=True)
sys.stdout.flush()
if KIND == "native":
    os._exit(1 if PROBLEMS else 0)  # the isolate has no tear-down (BACKLOG N-18)
sys.exit(1 if PROBLEMS else 0)  # the JVM must exit normally so the profiler agent writes its file
