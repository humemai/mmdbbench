"""Probe 2 (UNTIMED, orientation): where the wall of one 100,000-point chunk of l4_tsbs `ArcadeNativeTS.ingest` goes on the native wheel (tolist, JSON
encode, crossing, engine), and the same calls on the JVM wheel for orientation.

Code under test (ArcadeData/arcadedb-python origin/main, same bytes as the CI wheels of 413f54ffe1):
  native _native/extras.py:597-622  NativeAsyncExecutor.append_samples(type, timestamps, *columns, primitive=True): `plain()` runs .tolist() on every column,
                                    `stamps = [int(t) ...]`, then ONE `_op("append_samples", type=, ts=, cols=)` = json.dumps of everything -> arcadedb_n_async
  jvm    async_executor.py:458-625  AsyncExecutor.append_samples -> _append_samples_primitive: one JNI array per numeric column, setStringColumn for the host
                                    column, TimeSeriesBatcher (primitive arrays, no boxing)

The chunk shape is the lane's (benchmarks/experiments/l4_tsbs.py at main 4cdf7815dd, :597-622 and parse_lp :186-222): `pts` is a list of
(host, epoch_s, usage_user, usage_system, usage_idle) tuples (100 hosts at ts100, 1000 at ts1000, 25,920 instants 10 s apart from T0 = 2026-01-01Z, readings
integer-valued floats 0 to 100, ordered by instant then host); per CHUNK = 100,000 points the lane builds ts_col = [p[1]*1000 ...] (epoch ms), host_col
(list of str), uu/us/ui, converts ts and the three doubles with numpy.asarray (TS_NUMPY=1 default: int64 and float64), and calls
`ex.append_samples("Point", ts_col, host_col, uu_col, us_col, ui_col, primitive=True)` (TS_PRIMITIVE=1 default); one `ex.wait_completion()` after the last chunk.
Schema: CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) COMPACTION_INTERVAL 1 HOURS (SHARDS default).

Loads per wheel: `lane` pass A (the lane's shape, one wait at the end), `lists` pass A (plain Python list columns instead of numpy: what the conversion
numpy -> list costs), `lane` pass B (lane shape, wait_completion after EVERY chunk: the engine wall of each chunk, which the async executor hides in pass A).
Native split per chunk: lane_prep (the harness's own column building, not bindings), glue = append_samples total minus encode minus crossing (tolist and
the int() loop), enc (`extras._enc`: _prep walk and json.dumps), crossing (`extras._call` into `arcadedb_n_async`: Java parses the text and queues; it blocks
when the writers are behind), wait (engine, pass B). MICRO lines time the pieces standalone on the first chunk's columns (best of 3) to split glue and enc further.

Env: PROBE_TS_POINTS (default 1000000), PROBE_TS_HOSTS (100), PROBE_TS_CHUNK (100000), PROBE_TS_PRIMITIVE (1).
Run: uv run --no-project --with <wheel> --with numpy==2.5.4 python -I probe_timeseries.py   (see run.sh for the pinned form)
Output lines: ENV, PATH, RESULT, CHUNK, MICRO, NOTE, CHECK, DONE (see README.md).
"""
import calendar
import hashlib
import importlib.util
import json
import os
import statistics
import sys
from datetime import datetime

_here = os.path.dirname(os.path.abspath(__file__))
_common = os.path.join(_here, os.pardir, "paper-ingest-probes-20261104", "_common.py")
if not os.path.isfile(_common):
    print(f"probe_timeseries: missing {_common} (shared helpers of the sibling probe folder)", file=sys.stderr)
    sys.exit(2)
_spec = importlib.util.spec_from_file_location("probe_common", _common)
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

import numpy as np  # noqa: E402

import arcadedb  # noqa: E402

BACKEND = arcadedb.__backend__
HOSTS = int(os.environ.get("PROBE_TS_HOSTS", "100"))
NPTS = int(os.environ.get("PROBE_TS_POINTS", "1000000")) // HOSTS * HOSTS
CHUNK = int(os.environ.get("PROBE_TS_CHUNK", "100000"))
PRIMITIVE = os.environ.get("PROBE_TS_PRIMITIVE", "1") == "1"
T0 = 1767225600  # 2026-01-01T00:00:00Z, as in l4_tsbs.py
WINDOW = 10  # instants per read-back window (WINDOW * HOSTS rows)
DDL = ("CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) COMPACTION_INTERVAL 1 HOURS")
LOADS = (("lane", False, "A"), ("lists", False, "A"), ("lane", True, "B"))  # (variant, wait after every chunk, pass)
RUN = None
ST = {}


def st_reset():
    ST.clear()
    ST.update(active=False, enc_s=0.0, enc_calls=0, chars=0, call_s=0.0, call_n=0, as_s=0.0, prim_calls=0)


st_reset()
RAW_ENC = None


def instrument_native():
    global RAW_ENC
    from arcadedb._native import extras

    orig_enc, orig_call = extras._enc, extras._call
    RAW_ENC = orig_enc

    def enc(value):
        t = C.now()
        s = orig_enc(value)
        if ST["active"]:
            ST["enc_s"] += C.now() - t
            ST["enc_calls"] += 1
            ST["chars"] += len(s)
        return s

    def call(prefix, name, *a):
        t = C.now()
        r = orig_call(prefix, name, *a)
        if ST["active"] and name == "arcadedb_n_async":
            ST["call_s"] += C.now() - t
            ST["call_n"] += 1
        return r

    extras._enc, extras._call = enc, call
    return extras.NativeAsyncExecutor


def instrument_jvm():
    from arcadedb import async_executor as ae

    orig_prim = ae.AsyncExecutor._append_samples_primitive

    def prim(self, *a, **k):
        ST["prim_calls"] += 1
        return orig_prim(self, *a, **k)

    ae.AsyncExecutor._append_samples_primitive = prim
    return ae.AsyncExecutor


def wrap_executor(cls):
    orig_as = cls.append_samples

    def append_samples(self, *a, **k):
        ST["active"] = True
        t = C.now()
        try:
            return orig_as(self, *a, **k)
        finally:
            ST["as_s"] += C.now() - t
            ST["active"] = False

    cls.append_samples = append_samples


# ----------------------------------------------------------------------------------------------------------------------------- data


def make_points():
    """The lane's `pts`: a list of (host, epoch_s, uu, us, ui) with shared host strings, instants and floats (parse_lp shares them the same way)."""
    rng = np.random.default_rng(5)
    ninst = NPTS // HOSTS
    hosts = [f"host_{h}" for h in range(HOSTS)]
    inst = [T0 + 10 * i for i in range(ninst)]
    fl = [float(i) for i in range(101)]
    vals = rng.integers(0, 101, size=(NPTS, 3)).tolist()
    return [(hosts[k % HOSTS], inst[k // HOSTS], fl[a], fl[b], fl[c]) for k, (a, b, c) in enumerate(vals)]


def lane_columns(pts, lo, variant):
    chunk = pts[lo:lo + CHUNK]
    ts_col = [p[1] * 1000 for p in chunk]
    host_col = [p[0] for p in chunk]
    uu_col = [p[2] for p in chunk]
    us_col = [p[3] for p in chunk]
    ui_col = [p[4] for p in chunk]
    if variant == "lane":
        ts_col = np.asarray(ts_col, dtype=np.int64)
        uu_col = np.asarray(uu_col, dtype=np.float64)
        us_col = np.asarray(us_col, dtype=np.float64)
        ui_col = np.asarray(ui_col, dtype=np.float64)
    return ts_col, host_col, uu_col, us_col, ui_col


def ingest(db, pts, variant, serialize):
    db.command("sql", DDL)
    ex = db.async_executor()
    kw = {"primitive": True} if PRIMITIVE else {}
    st_reset()
    chunks = []
    t_all = C.now()
    for lo in range(0, len(pts), CHUNK):
        for k in ("enc_s", "enc_calls", "chars", "call_s", "call_n", "as_s"):
            ST[k] = 0 if k.endswith(("calls", "chars", "_n")) else 0.0
        t = C.now()
        cols = lane_columns(pts, lo, variant)
        prep = C.now() - t
        t = C.now()
        ex.append_samples("Point", *cols, **kw)
        total = C.now() - t
        wait = 0.0
        if serialize:
            t = C.now()
            ex.wait_completion()
            wait = C.now() - t
        n = len(cols[0])
        chunks.append(dict(n=n, prep=prep, total=total, wait=wait, enc=ST["enc_s"], enc_calls=ST["enc_calls"], chars=ST["chars"], call=ST["call_s"],
                           call_n=ST["call_n"], glue=total - ST["enc_s"] - ST["call_s"]))
    t = C.now()
    ex.wait_completion()
    final_wait = C.now() - t
    return chunks, final_wait, C.now() - t_all


# ----------------------------------------------------------------------------------------------------------------------------- read-back


def to_ms(v):
    if isinstance(v, bool):
        raise ValueError("bool ts")
    if isinstance(v, (int, float)):
        return int(v)
    if isinstance(v, datetime):  # naive = UTC wall clock (the native 'T' tag); aware converts to UTC
        return calendar.timegm(v.utctimetuple()) * 1000 + v.microsecond // 1000
    get_time = getattr(v, "getTime", None)
    if get_time is not None:
        return int(get_time())
    raise ValueError(f"cannot read ts of type {type(v).__name__}")


def expected_windows(pts):
    ninst = len(pts) // HOSTS
    out = []
    for i0 in (0, ninst // 2, ninst - WINDOW):
        rows = [(p[1] * 1000, p[0], p[2], p[3], p[4]) for p in pts[i0 * HOSTS:(i0 + WINDOW) * HOSTS]]
        out.append((i0, (T0 + 10 * i0) * 1000, (T0 + 10 * (i0 + WINDOW - 1)) * 1000, rows))
    return out


def readback(db, pts, windows):
    """count and exact sums over the whole type, plus three windows of WINDOW * HOSTS rows compared as multisets of (ts_ms, host, uu, us, ui)."""
    agg = db.query("sql", "SELECT count(*) AS c, sum(uu) AS su, sum(us) AS ss, sum(ui) AS si FROM Point").to_list()[0]
    want = (len(pts), float(sum(p[2] for p in pts)), float(sum(p[3] for p in pts)), float(sum(p[4] for p in pts)))
    got = (int(agg["c"]), float(agg["su"]), float(agg["ss"]), float(agg["si"]))
    agg_ok = got == want
    bad, ts_kind, src = [], "?", hashlib.sha256()
    for i0, a, b, rows in windows:
        res = db.query("sql", f"SELECT ts, host, uu, us, ui FROM Point WHERE ts BETWEEN {a} AND {b}").to_list()  # nosec B608 - integers built here
        ts_kind = type(res[0]["ts"]).__name__ if res else "none"
        have = sorted((to_ms(r["ts"]), r["host"], float(r["uu"]), float(r["us"]), float(r["ui"])) for r in res)
        exp = sorted(rows)
        src.update(repr(exp).encode())
        if have != exp:
            bad.append(i0)
    return agg_ok and not bad, f"count_sums_equal={1 if agg_ok else 0} got={got} want={want} windows_bad={bad} ts_type={ts_kind} src_sha={src.hexdigest()[:12]}"


# ----------------------------------------------------------------------------------------------------------------------------- report


def med(chunks, key, per="n"):
    return statistics.median(c[key] / c[per] for c in chunks) * 1e6


def report(variant, ps, chunks, final_wait, wall):
    n = sum(c["n"] for c in chunks)
    if BACKEND == "native":
        chars = sum(c["chars"] for c in chunks)
        host_len = sum(len(h) for h in {f"host_{h}" for h in range(HOSTS)}) / HOSTS
        bin_pp = 8 + 3 * 8 + host_len
        print(f"PATH ts wheel=native variant={variant} pass={ps} appends={len(chunks)} enc_calls={sum(c['enc_calls'] for c in chunks)} crossings={sum(c['call_n'] for c in chunks)} "
              f"encoder=one JSON text per chunk, every column .tolist()ed first text_bytes_per_point={chars / n:.1f} binary_equiv_bytes_per_point={bin_pp:.1f} "
              f"text_over_binary={chars / n / bin_pp:.2f}x chunk_points={chunks[0]['n']}", flush=True)
    else:
        print(f"PATH ts wheel=jvm variant={variant} pass={ps} appends={len(chunks)} primitive_calls={ST['prim_calls']} (TimeSeriesBatcher: one JNI array per numeric column, "
              f"setStringColumn for host) chunk_points={chunks[0]['n']}", flush=True)
    for i, c in enumerate(chunks):
        print(f"CHUNK wheel={BACKEND} variant={variant} pass={ps} i={i} points={c['n']} lane_prep_ms={c['prep'] * 1e3:.1f} append_total_ms={c['total'] * 1e3:.1f} "
              f"glue_ms={c['glue'] * 1e3:.1f} enc_ms={c['enc'] * 1e3:.1f} crossing_ms={c['call'] * 1e3:.1f} wait_ms={c['wait'] * 1e3:.1f}", flush=True)
    tot = sum(c["total"] for c in chunks)
    prep = sum(c["prep"] for c in chunks)
    line = (f"RESULT ts wheel={BACKEND} variant={variant} pass={ps} points={n} chunks={len(chunks)} wall_s={wall:.3f} lane_prep_s={prep:.3f} append_s={tot:.3f} "
            f"final_wait_s={final_wait:.3f} pts_per_s_orientation_only={n / wall:.0f} us_per_point_prep={med(chunks, 'prep'):.3f} us_per_point_append={med(chunks, 'total'):.3f}")
    if BACKEND == "native":
        line += (f" us_per_point_glue={med(chunks, 'glue'):.3f} us_per_point_enc={med(chunks, 'enc'):.3f} us_per_point_crossing={med(chunks, 'call'):.3f} "
                 f"glue_plus_enc_share_of_wall_pct={100 * sum(c['glue'] + c['enc'] for c in chunks) / wall:.1f} crossing_share_of_wall_pct={100 * sum(c['call'] for c in chunks) / wall:.1f} "
                 f"prep_share_of_wall_pct={100 * prep / wall:.1f} final_wait_share_of_wall_pct={100 * final_wait / wall:.1f}")
    else:
        line += (f" append_share_of_wall_pct={100 * tot / wall:.1f} prep_share_of_wall_pct={100 * prep / wall:.1f} final_wait_share_of_wall_pct={100 * final_wait / wall:.1f}")
    if ps == "B":
        line += f" us_per_point_engine_wait={med(chunks, 'wait'):.3f} wait_share_of_wall_pct={100 * sum(c['wait'] for c in chunks) / wall:.1f}"
    print(line + f" gc_collections={RUN.gc_n} gc_ms={RUN.gc_s * 1e3:.1f}", flush=True)


def best(fn, k=3):
    out, r = [], None
    for _ in range(k):
        t = C.now()
        r = fn()
        out.append(C.now() - t)
    return min(out), r


def micro_native(pts):
    """The pieces of one native append_samples call, standalone, best of 3, on the first chunk's lane columns."""
    ts, host, uu, us, ui = lane_columns(pts, 0, "lane")
    n = len(ts)
    t_tl, lists = best(lambda: [ts.tolist(), uu.tolist(), us.tolist(), ui.tolist()])
    t_int, stamps = best(lambda: [int(t) for t in lists[0]])
    t_host, _ = best(lambda: list(host))
    msg = dict(type="Point", ts=stamps, cols=[host, lists[1], lists[2], lists[3]])
    t_enc, text = best(lambda: RAW_ENC(msg))
    t_dump, _ = best(lambda: json.dumps(msg))
    print(f"MICRO ts wheel=native points={n} tolist_4_numpy_cols_us_per_point={t_tl / n * 1e6:.3f} stamps_int_loop_us_per_point={t_int / n * 1e6:.3f} "
          f"host_list_copy_us_per_point={t_host / n * 1e6:.3f} enc_us_per_point={t_enc / n * 1e6:.3f} json_dumps_only_us_per_point={t_dump / n * 1e6:.3f} "
          f"prep_walk_us_per_point={(t_enc - t_dump) / n * 1e6:.3f} text_bytes_per_point={len(text) / n:.1f}", flush=True)


def micro_jvm(pts):
    import jpype

    ts, host, uu, us, ui = lane_columns(pts, 0, "lane")
    n = len(ts)
    t_l, _ = best(lambda: jpype.JArray(jpype.JLong)(np.ascontiguousarray(ts, dtype=np.int64)))
    t_d, _ = best(lambda: [jpype.JArray(jpype.JDouble)(np.ascontiguousarray(c, dtype=np.float64)) for c in (uu, us, ui)])
    t_s, _ = best(lambda: jpype.JArray(jpype.JString)(list(host)))
    print(f"MICRO ts wheel=jvm points={n} ts_jlong_array_us_per_point={t_l / n * 1e6:.3f} three_jdouble_arrays_us_per_point={t_d / n * 1e6:.3f} "
          f"host_jstring_array_us_per_point={t_s / n * 1e6:.3f} (the JNI marshalling of one chunk, without the engine)", flush=True)


def main():
    global RUN
    RUN = C.Run("timeseries")
    RUN.env_line(arcadedb)
    cls = instrument_native() if BACKEND == "native" else instrument_jvm()
    wrap_executor(cls)
    RUN.expect(*[f"ts.{BACKEND}.{v}.{ps}" for v, _, ps in LOADS])
    print(f"PATH ts_shape points={NPTS} hosts={HOSTS} instants={NPTS // HOSTS} chunk={CHUNK} primitive={PRIMITIVE} numpy_cols_in_lane_variant=True "
          f"source=l4_tsbs.py:597-622 (ArcadeNativeTS.ingest), parse_lp :186-222", flush=True)
    pts = make_points()
    windows = expected_windows(pts)
    wdb, wd = RUN.new_db(arcadedb, "ts-warm")  # warm-up: class loading, JIT, first isolate use (not reported)
    try:
        ingest(wdb, pts[:2 * CHUNK], "lane", False)
    finally:
        RUN.drop(wdb, wd)
    for variant, serialize, ps in LOADS:
        name = f"ts.{BACKEND}.{variant}.{ps}"
        db = d = None
        st_reset()
        RUN.gc_reset()
        try:
            db, d = RUN.new_db(arcadedb, f"ts-{variant}-{ps}")
            chunks, final_wait, wall = ingest(db, pts, variant, serialize)
            report(variant, ps, chunks, final_wait, wall)
            ok, detail = readback(db, pts, windows)
            RUN.check(name, ok, detail)
        except Exception as e:  # noqa: BLE001
            RUN.check(name, False, f"error {type(e).__name__}: {e}")
        finally:
            if db is not None:
                RUN.drop(db, d)
    try:
        micro_native(pts) if BACKEND == "native" else micro_jvm(pts)
    except Exception as e:  # noqa: BLE001
        print(f"NOTE micro failed: {type(e).__name__}: {e}", flush=True)
    return RUN.finish()


if __name__ == "__main__":
    sys.exit(main())
