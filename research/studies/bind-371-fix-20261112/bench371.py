"""Measurement for ArcadeData/arcadedb-python#371: the Python-side step before the JSON text goes to the engine, a candidate fix against the
26.11.1 tag (OLD) and main c90b3f9 (MAIN). Same cells as the study of #318 (repros/bind-318-validation-20261112), same procedure.

OLD  = type_conversion.py and the create_vertices classification loop of the tag 26.11.1 (2f28a328be).
MAIN = type_conversion.py of origin/main c90b3f9. CTL = the same file as MAIN loaded a second time (the A/A control of CONTRIBUTING.md: the noise).
CAND = the candidate (new/type_conversion.py). CAND_CELLS=4096,131072 adds exploration arms: the same candidate file with another
       _SCREEN_CELLS (the block size of its column screens); only the default arm "cand" is a candidate for the acceptance.
Each step is run on the same rows, interleaved (the order alternates each repeat), warmed, CPU time of this process only. No engine, no JVM.

usage: python bench371.py OLD MAIN CAND        BENCH_SMOKE=1: correctness only (all texts equal), no timing is used
"""

import gc
import importlib.util
import json
import os
import statistics
import sys
import time


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


mods = {"old": load("tc_old", sys.argv[1]), "main": load("tc_main", sys.argv[2]), "cand": load("tc_cand", sys.argv[3])}
# the control of CONTRIBUTING.md: main against itself (the same file loaded a second time), to show the noise of the cells
mods["ctl"] = load("tc_ctl", sys.argv[2])
for cells in filter(None, os.environ.get("CAND_CELLS", "").split(",")):
    mods[f"cand{cells}"] = load(f"tc_cand_{cells}", sys.argv[3])
    mods[f"cand{cells}"]._SCREEN_CELLS = int(cells)
old = mods["old"]
print("python:", sys.version.replace("\n", " "), flush=True)
print("numpy in module:", mods["cand"]._np is not None, "version:", getattr(mods["cand"]._np, "__version__", None), flush=True)
print("cpus allowed:", sorted(os.sched_getaffinity(0)), "nice:", os.nice(0), flush=True)
_expect = os.environ.get("EXPECT_NUMPY")
if _expect is not None:
    assert (mods["cand"]._np is not None) == (_expect == "1"), f"numpy presence is not what the arm expects ({_expect})"
for name, mod in mods.items():
    assert (mod._np is not None) == (mods["cand"]._np is not None), name
print("arms:", {k: getattr(m, "_SCREEN_CELLS", None) for k, m in mods.items()}, flush=True)
print("module files:", sys.argv[1:4], flush=True)
ARM = "numpy" if mods["cand"]._np is not None else "nonumpy"


def make_rows(shape, n):
    if shape == "3col_ascii":
        return [{"id": i, "score": i * 0.5 + 0.25, "name": f"user-{i}"} for i in range(n)]
    if shape == "8col_ascii":
        return [
            {"a": i, "b": i * 7, "c": i % 100, "d": -i, "x": i * 0.5 + 0.25, "y": i / 3.0, "s": f"user-{i}", "t": "category-" + str(i % 50)}
            for i in range(n)
        ]
    if shape == "8col_hangul":
        return [
            {"a": i, "b": i * 7, "c": i % 100, "d": -i, "x": i * 0.5 + 0.25, "y": i / 3.0, "s": f"사용자-{i}", "t": "category-" + str(i % 50)}
            for i in range(n)
        ]
    raise ValueError(shape)


# ---- the step of insert_many (both wheels): one chunk of 10,000 rows -> text
def im_step(mod):
    def step(rows):
        return mod.json_bulk_dumps_tagged(rows)

    return step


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


def cv_step(mod):
    # as GraphBatch._create_vertices_json_bulk on main and in the candidate: screen the whole input, then json_bulk_dumps(chunk, vetted=True) per chunk
    def step(rows):
        declared = set()
        verdict = mod.screen_vertex_rows(rows, declared)
        if verdict is None:
            return None
        tagged, vetted = verdict
        if vetted:

            def dumps(chunk_rows):
                return mod.json_bulk_dumps(chunk_rows, vetted=True)

        else:
            dumps = mod.json_bulk_dumps_tagged if tagged else mod.json_bulk_dumps
        out = []
        for start in range(0, len(rows), CHUNK):
            chunk = rows[start : start + CHUNK]
            rest = chunk
            if mod.declared_scalars_ok(rest, declared):
                out.append(dumps([row or {} for row in rest]))
        return out

    return step


def cv_floor(rows):
    return [json.dumps([row or {} for row in rows[s : s + CHUNK]], allow_nan=False) for s in range(0, len(rows), CHUNK)]


def named(fn, name):
    fn.__name__ = name
    return fn


def fns_for(kind):
    if kind == "im":
        out = [named(im_step(m), k) for k, m in mods.items()]
        return out + [named(im_floor, "floor")]
    out = [named(cv_old, "old")] + [named(cv_step(m), k) for k, m in mods.items() if k != "old"]
    return out + [named(cv_floor, "floor")]


def cpu(fn, rows):
    gc.collect()
    t0 = time.process_time()
    fn(rows)
    return time.process_time() - t0


def run(label, rows, fns, repeats, warm=2):
    texts = [fn(rows) for fn in fns]
    first = texts[0]
    for fn, text in zip(fns, texts):
        if isinstance(first, str):
            assert text == first or fn.__name__ == "floor", f"{label}: {fn.__name__} text differs from old"
        else:
            assert [json.loads(x) for x in text] == [json.loads(x) for x in first], f"{label}: {fn.__name__} differs from old"
    for _ in range(warm):
        for fn in fns:
            fn(rows)
    times = {fn.__name__: [] for fn in fns}
    for rep in range(repeats):
        # the order alternates (forward, then backward) so that no step always runs first or last
        for fn in fns if rep % 2 == 0 else fns[::-1]:
            times[fn.__name__].append(cpu(fn, rows))
    n = len(rows)
    return {name: {"med": statistics.median(ts), "min": min(ts), "max": max(ts), "n": n} for name, ts in times.items()}


def show(step, shape, n, res):
    print(f"\n{step}, {shape}, {n} rows")
    print(f"{'step':12s} {'median_us_per_row':>18s} {'min_us_per_row':>15s} {'max_us_per_row':>15s}")
    for name, r in res.items():
        print(f"{name:12s} {r['med'] / n * 1e6:18.3f} {r['min'] / n * 1e6:15.3f} {r['max'] / n * 1e6:15.3f}")
    print("CELL " + json.dumps({"arm": ARM, "step": step, "shape": shape, "n": n, "us": {k: [r["med"] / n * 1e6, r["min"] / n * 1e6, r["max"] / n * 1e6] for k, r in res.items()}}))


SMOKE = os.environ.get("BENCH_SMOKE") == "1"
CHUNK_ROWS = 1_000 if SMOKE else 10_000
SIZES = (2_000,) if SMOKE else (100_000, 250_000)
if SMOKE:
    CHUNK = 1_000

SHAPES = ("3col_ascii", "8col_ascii", "8col_hangul")
for shape in SHAPES:
    rows = make_rows(shape, CHUNK_ROWS)
    show("insert_many", shape, len(rows), run(shape, rows, fns_for("im"), repeats=1 if SMOKE else 21, warm=0 if SMOKE else 2))
for shape in SHAPES:
    for n in SIZES:
        rows = make_rows(shape, n)
        show("create_vertices", shape, len(rows), run(shape, rows, fns_for("cv"), repeats=1 if SMOKE else (7 if n == 100_000 else 5), warm=0 if SMOKE else 2))
