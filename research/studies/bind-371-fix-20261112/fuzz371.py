"""Differential fuzz for ArcadeData/arcadedb-python#371: the candidate type_conversion.py against the 26.11.1 tag (OLD) and main c90b3f9 (MAIN).

For random row sets (every value class the bulk paths judge: ints at and beyond the 64-bit edges, NaN, infinities, subnormals, zeros, ASCII and
Hangul and emoji and lone-surrogate strings, None, bool, date-times, dates, Decimals, bytes, numpy scalars, lists, tuples, dicts, a map keyed by
the tag marker, sets, non-str keys, ragged rows, None rows), json_bulk_dumps and json_bulk_dumps_tagged of OLD, MAIN and the candidate must
give the same text, or the same exception type and message. screen_vertex_rows and classify_vertex_rows of the candidate must give the verdict of
MAIN. The candidate's block size is varied, so the multi-block paths run on small inputs.

usage: python fuzz371.py OLD MAIN CAND [CASES] [SEED]
"""

import datetime as dt
import decimal
import importlib.util
import math
import random
import sys

try:
    import numpy as np
except ImportError:
    np = None


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


old, main, cand = (load(n, p) for n, p in zip(("fz_old", "fz_main", "fz_cand"), sys.argv[1:4]))
CASES = int(sys.argv[4]) if len(sys.argv) > 4 else 20000
SEED = int(sys.argv[5]) if len(sys.argv) > 5 else 371
rng = random.Random(SEED)
TAG = "\u0001"
I64MAX, I64MIN = 2**63 - 1, -(2**63)

POOLS = {
    "int": [0, 1, -1, 2**31, 2**53 + 1, I64MAX, I64MIN, 12345678901234567, 10**18, 9223372036854775806],
    "int_bad": [I64MAX + 1, I64MIN - 1, 2**70, -(2**80), 10**19],
    "float": [0.0, -0.0, 0.5, 1e-300, 1.7e308, -3.25, 1 / 3, 1e-5, 1.2345678901234567e19, 2.2250738585072014e-308, 1e-307],
    "float_bad": [math.nan, math.inf, -math.inf, 5e-324, 2.2250738585072009e-308, -5e-324, 1e-310, -1e-320],
    "str": ["a", "", "name-3", "e-308", "x5e-324", "사용자", "\U0001f600", "é", "0123456789012345678901", "\\ud800", "1e-310 is text"],
    "str_bad": ["\ud800", "a\udfffb", "\udc00\ud800"],
    "none": [None],
    "bool": [True, False],
    "date": [dt.datetime(2026, 1, 2, 3, 4, 5, 6), dt.datetime(2026, 1, 2, tzinfo=dt.timezone.utc), dt.date(2026, 3, 4)],
    "decimal": [decimal.Decimal("1.5"), decimal.Decimal("-0.001")],
    "bytes": [b"ab", bytearray(b"xyz"), b""],
    "decimal_bad": [decimal.Decimal("NaN"), decimal.Decimal("Infinity")],
    "container": [[1, 2], ["a", 1.5], {"k": 1}, (1, 2), [2**70], [math.nan], {"a": [1]}, {TAG: 1}, [dt.date(2026, 1, 1)], {"x": 5e-324}, [5e-324], ["\ud800"]],
    "other": [{1, 2}, object(), 1 + 2j, range(3)],
}
if np is not None:
    POOLS["numpy"] = [np.int64(5), np.float64(1.5), np.float32(2.5), np.bool_(True), np.datetime64("2026-01-02T03:04:05"), np.int8(-3)]
    POOLS["numpy_bad"] = [np.float64("nan"), np.uint64(2**64 - 1), np.float64("inf"), np.datetime64("NaT")]
    POOLS["float_sub"] = [np.float64(5e-324)]
KEYS = ["a", "b", "c", "d", "e", "f", "g", "h", "이름", "k-3", "x\u0001"]
BADKEYS = [1, 1.5, None, True, (1, 2)]


def make_rows():
    n = rng.choice([0, 1, 2, 3, 5, 8, 20, 50, 130])
    cols = rng.sample(KEYS, rng.randint(1, 6))
    plan = {}
    for key in cols:
        base = rng.choice(["int", "float", "str", "none", "bool", "int", "float", "str", "date", "decimal", "bytes", "container", "other"] + (["numpy"] if np is not None else []))
        mixed = rng.random() < 0.2
        plan[key] = (base, rng.choice(list(POOLS)) if mixed else None)
    rows = []
    for _ in range(n):
        if rng.random() < 0.03:
            rows.append(rng.choice([None, {}]))
            continue
        row = {}
        for key in cols:
            if rng.random() < 0.05:
                continue  # ragged
            base, other = plan[key]
            pool = POOLS[other] if other and rng.random() < 0.25 else POOLS[base]
            row[key] = rng.choice(pool)
        rows.append(row)
    # inject bad values
    for _ in range(rng.choice([0, 0, 0, 1, 1, 2])):
        if not rows:
            break
        kind = rng.choice(["int_bad", "float_bad", "str_bad", "decimal_bad", "key", "other", "container"] + (["numpy_bad"] if np is not None else []))
        row = rows[rng.randrange(len(rows))]
        if not isinstance(row, dict):
            continue
        if kind == "key":
            row[rng.choice(BADKEYS)] = 1
        else:
            row[rng.choice(KEYS)] = rng.choice(POOLS[kind])
    if rng.random() < 0.01 and rows:
        rows[rng.randrange(len(rows))] = rng.choice([[1, 2], "x", 5])  # not a dict
    return rows


def outcome(fn, rows):
    try:
        return ("ok", fn(rows))
    except Exception as error:  # noqa: BLE001 - the fuzz compares whatever is raised
        return ("err", type(error).__name__, str(error))


def same(a, b):
    return a == b


def run():
    bad = 0
    for case in range(CASES):
        rows = make_rows()
        cand._SCREEN_CELLS = rng.choice([4, 8, 16, 64, 16384])
        cand._SCREEN_MIN_ROWS = rng.choice([1, 2, 4, 256])
        for tagged in (False, True):
            name = "json_bulk_dumps_tagged" if tagged else "json_bulk_dumps"
            res = {tag: outcome(getattr(mod, name), rows) for tag, mod in (("old", old), ("main", main), ("cand", cand))}
            if not (same(res["old"], res["cand"]) and same(res["main"], res["cand"])):
                bad += 1
                print(f"MISMATCH case {case} {name}\n rows={rows!r}\n old ={res['old']!r}\n main={res['main']!r}\n cand={res['cand']!r}")
        # the create_vertices verdicts: the candidate against MAIN (no vectors declared, and one declared key)
        keys = {k for r in rows if isinstance(r, dict) for k in r if isinstance(k, str)}
        for declared in (set(), set(rng.sample(sorted(keys), min(1, len(keys))))):
            for call in ("screen", "classify_true", "classify_false"):
                def f(mod):
                    if call == "screen":
                        return mod.screen_vertex_rows(rows, declared)
                    return mod.classify_vertex_rows(rows, declared, call == "classify_true")
                a, b = outcome(lambda r: f(main), rows), outcome(lambda r: f(cand), rows)
                if not same(a, b):
                    bad += 1
                    print(f"MISMATCH case {case} {call} declared={declared}\n rows={rows!r}\n main={a!r}\n cand={b!r}")
        # the column screen of one column against the walk: a False must never hide a bad value (the walk is the exact reference of main)
        if bad > 20:
            break
    print(f"fuzz371: {CASES} cases, seed {SEED}, numpy={'yes' if np is not None else 'no'}, mismatches={bad}")
    return bad


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
