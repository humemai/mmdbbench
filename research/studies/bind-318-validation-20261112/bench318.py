"""Micro-measurement for ArcadeData/arcadedb-python#318: the Python-side step before the JSON text goes to the engine.

OLD = type_conversion.py and the create_vertices classification loop of the tag 26.11.1 (2f28a328be).
NEW = type_conversion.py of origin/main (the module is loaded from the path given).
Each step is run on the same rows, interleaved (OLD, NEW, floor per repeat), warmed, CPU time of this process only.
No engine, no JVM: only the Python code that runs before the text is handed over.

usage: python bench318.py OLD_MODULE_PATH NEW_MODULE_PATH
"""

import gc
import os
import importlib.util
import json
import statistics
import sys
import time


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


old = load("tc_old", sys.argv[1])
new = load("tc_new", sys.argv[2])
print("python:", sys.version.replace("\n", " "), flush=True)
print("numpy in module:", new._np is not None, "version:", getattr(new._np, "__version__", None), flush=True)
print("cpus allowed:", sorted(os.sched_getaffinity(0)), "nice:", os.nice(0), flush=True)
_expect = os.environ.get("EXPECT_NUMPY")
if _expect is not None:
    assert (new._np is not None) == (_expect == "1"), f"numpy presence is not what the arm expects ({_expect})"
print("module files:", sys.argv[1], sys.argv[2], flush=True)


def make_rows(shape, n):
    if shape == "3col_ascii":
        return [{"id": i, "score": i * 0.5 + 0.25, "name": f"user-{i}"} for i in range(n)]
    if shape == "8col_ascii":
        return [
            {
                "a": i,
                "b": i * 7,
                "c": i % 100,
                "d": -i,
                "x": i * 0.5 + 0.25,
                "y": i / 3.0,
                "s": f"user-{i}",
                "t": "category-" + str(i % 50),
            }
            for i in range(n)
        ]
    if shape == "8col_hangul":
        return [
            {
                "a": i,
                "b": i * 7,
                "c": i % 100,
                "d": -i,
                "x": i * 0.5 + 0.25,
                "y": i / 3.0,
                "s": f"사용자-{i}",
                "t": "category-" + str(i % 50),
            }
            for i in range(n)
        ]
    raise ValueError(shape)


# ---- the step of insert_many (both wheels): one chunk of 10,000 rows -> text
def im_old(rows):
    return old.json_bulk_dumps_tagged(rows)


def im_new(rows):
    return new.json_bulk_dumps_tagged(rows)


def im_floor(rows):
    return json.dumps(rows, allow_nan=False)


# ---- the step of GraphBatch.create_vertices (JVM wheel): a whole input of N rows -> the texts of its chunks of 100,000
CHUNK = 100_000


def cv_old(rows):
    # verbatim from the tag: the classification loop over every value, then json.dumps per chunk (no declared vectors: _json_bulk_ok skipped)
    declared = set()
    tagged = False
    for row in rows:
        if row:
            for key, value in row.items():
                if type(key) is not str:
                    return None
                if key in declared and old.is_vector_candidate(value):
                    continue
                if not old.json_bulk_scalar_ok(value):
                    if not old.json_bulk_shape_ok(value):
                        return None
                    tagged = True
    out = []
    for start in range(0, len(rows), CHUNK):
        chunk = rows[start : start + CHUNK]
        rest = chunk
        if not tagged:
            out.append(json.dumps([row or {} for row in rest]))
        else:
            out.append(old.json_bulk_dumps_tagged([row or {} for row in rest]))
    return out


def cv_new(rows):
    # as GraphBatch._create_vertices_json_bulk on main: screen the whole input in C, then json_bulk_dumps(chunk, vetted=True) per chunk
    declared = set()
    verdict = new.screen_vertex_rows(rows, declared)
    if verdict is None:
        return None
    tagged, vetted = verdict
    if vetted:

        def dumps(chunk_rows):
            return new.json_bulk_dumps(chunk_rows, vetted=True)

    else:
        dumps = new.json_bulk_dumps_tagged if tagged else new.json_bulk_dumps
    out = []
    for start in range(0, len(rows), CHUNK):
        chunk = rows[start : start + CHUNK]
        rest = chunk
        if new.declared_scalars_ok(rest, declared):
            out.append(dumps([row or {} for row in rest]))
    return out


def cv_floor(rows):
    return [
        json.dumps([row or {} for row in rows[s : s + CHUNK]], allow_nan=False)
        for s in range(0, len(rows), CHUNK)
    ]


def cpu(fn, rows):
    gc.collect()
    t0 = time.process_time()
    fn(rows)
    return time.process_time() - t0


def run(label, rows, fns, repeats, warm=2):
    texts = [fn(rows) for fn in fns[:2]]
    a, b = texts
    if isinstance(a, str):
        same = a == b
    else:
        same = [x for x in a] == [x for x in b] or [json.loads(x) for x in a] == [
            json.loads(x) for x in b
        ]
    assert same, f"{label}: old and new text differ"
    for _ in range(warm):
        for fn in fns:
            fn(rows)
    times = {fn.__name__: [] for fn in fns}
    for rep in range(repeats):
        # the order alternates (old, new, floor, then floor, new, old) so that no step always runs first or last
        for fn in fns if rep % 2 == 0 else fns[::-1]:
            times[fn.__name__].append(cpu(fn, rows))
    n = len(rows)
    res = {}
    for name, ts in times.items():
        med = statistics.median(ts)
        res[name] = (med, min(ts), n / med, max(ts))
    return res


def show(title, res, n):
    print(f"\n{title} ({n} rows)")
    print(
        f"{'step':10s} {'median_us_per_row':>18s} {'min_us_per_row':>15s} {'max_us_per_row':>15s} {'rows_per_s(median)':>19s}"
    )
    for name, (med, mn, rps, mx) in res.items():
        print(
            f"{name:10s} {med / n * 1e6:18.3f} {mn / n * 1e6:15.3f} {mx / n * 1e6:15.3f} {rps:19,.0f}"
        )
    names = list(res)
    (o, o_min, _, _), (nw, _, _, nw_max) = res[names[0]], res[names[1]]
    floor = res[names[2]][0]
    separated = nw_max < o_min  # the slowest new repeat is faster than the fastest old one
    print(f"old/new median CPU ratio: {o / nw:.2f}x; ranges separated (max new < min old): {separated}")
    print(f"share of the new step beyond the plain json.dumps floor: {(nw - floor) / nw * 100:.0f}%")


SMOKE = os.environ.get('BENCH_SMOKE') == '1'  # correctness only (old text == new text); no timing is used
CHUNK_ROWS = 1_000 if SMOKE else 10_000
SIZES = (2_000,) if SMOKE else (100_000, 250_000)
if SMOKE:
    CHUNK = 1_000

for shape in ("3col_ascii", "8col_ascii", "8col_hangul"):
    rows = make_rows(shape, CHUNK_ROWS)
    r = run(shape, rows, [im_old, im_new, im_floor], repeats=1 if SMOKE else 21, warm=0 if SMOKE else 2)
    show(f"insert_many step, {shape}, one chunk", r, len(rows))

for shape in ("3col_ascii", "8col_ascii", "8col_hangul"):
    for n in SIZES:
        rows = make_rows(shape, n)
        r = run(shape, rows, [cv_old, cv_new, cv_floor], repeats=1 if SMOKE else (7 if n == 100_000 else 5), warm=0 if SMOKE else 2)
        show(f"create_vertices step, {shape}, {'1 chunk' if n <= CHUNK else '3 chunks'}", r, len(rows))
