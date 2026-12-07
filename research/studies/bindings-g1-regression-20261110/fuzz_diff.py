#!/usr/bin/env python3
"""REMOVE WHEN: the g1 regression (README.md here) is fixed and the fix is released.
fuzz_diff.py TREE OUT.json: differential check of the bulk validation of ONE wheel tree (no JVM, no database: only arcadedb.type_conversion).
(1) json_bulk_dumps and json_bulk_dumps_tagged against the 26.11.1 validation loop (copied from tests/test_bulk_single_pass_validation.py): same text, or same exception type and message, on 30,000 random row lists and on scalar tables with one bad value at a random place.
(2) the whole-input verdict classify_vertex_rows(rows, set(), True) of every case goes to OUT.json, so two trees can be compared case by case.
(3) when the tree has screen_vertex_rows: a vetted verdict must mean that the reference loop accepts the rows and json_bulk_dumps(rows, vetted=True) writes the reference text (soundness), and the share of clean scalar tables that are vetted is printed (completeness).
Exit code 1 when any case differs from the reference."""
import datetime as dt, decimal, enum, json, math, random, sys
sys.dont_write_bytecode = True
tree, out = sys.argv[1], sys.argv[2]
sys.path.insert(0, tree)
import numpy as np
from arcadedb import type_conversion as tc

I_MAX, I_MIN = 2**63 - 1, -(2**63)


class Colour(enum.IntEnum):
    RED = 5


class Name(str):
    pass


def old_dumps(rows, tagged):
    for row in rows:
        for key in row:
            if type(key) is not str:
                raise ValueError("a non-str key cannot go through the JSON bulk path")
        for value in row.values():
            kind = type(value)
            if kind is str:
                if not value.isascii() and not tc._str_survives_json(value):
                    raise ValueError("a string with a lone surrogate cannot go through the JSON bulk path")
            elif kind is int:
                if not I_MIN <= value <= I_MAX:
                    raise ValueError(f"an integer beyond 64 bits cannot go through the JSON bulk path: {value}")
            elif kind is float or kind is bool or value is None:
                continue
            elif tagged and kind in tc._TAGGED_KINDS:
                continue
            elif tagged and kind is dict and tc._TAG in value:
                raise ValueError("a map keyed by the tag marker cannot go through the JSON bulk path")
            elif tagged and (isinstance(value, (dt.datetime, dt.date, decimal.Decimal, bytes, bytearray)) or isinstance(value, np.generic) or tc._is_pandas_null(kind)):
                continue
            else:
                tc._json_bulk_check(value)
    if tagged:
        return tc._dumps_checked(rows, default=tc.bulk_tag_default)
    return tc._dumps_checked(rows)


def outcome(call, rows):
    try:
        return ("text", call(rows))
    except BaseException as e:  # noqa: BLE001 - type and message are compared
        return (type(e).__name__, str(e))


ATOMS = [None, True, False, 0, -1, 7, I_MAX, I_MIN, I_MAX + 1, I_MIN - 1, 10**30, 1.5, -0.0, 0.00012345678901234568, 5e-324, -5e-324, 2.2250738585072014e-308, 1e300, math.nan, math.inf, -math.inf,
         "", "abc", "a\x00b", "é中", "\U0001f600", "a\ud800b", "\udc00", "𐀀", "9999999999999999999", "한글퟿", "\U0010ffff", "\ud7ff", "\ue000", "a\U0001f600b", "\U00010000x", "\ud83d", "\ude00", "\ud83d\ude00", "x\udbff\udfff", [1, 2], [math.nan], [1, 2**70], {"a": 1}, {1: 2}, (1, 2),
         dt.datetime(2026, 1, 2), dt.date(2026, 1, 2), decimal.Decimal("1.5"), b"ab", np.int64(7), np.float64(math.nan), np.float32(2.5), Colour.RED, Name("s"), {1, 2}, object()]
CLEAN = ["\U0010ffff", "\ud7ff", "\ue000", "a\U0001f600b", "\U00010000x", None, True, False, 0, -1, 7, I_MAX, I_MIN, 1.5, -0.0, 0.00012345678901234568, 1e300, "", "abc", "a\x00b", "é中", "\U0001f600", "9999999999999999999", "한글퟿", 1234567890123456789]
BAD = ["\ud83d", "\ude00", "\ud83d\ude00", "x\udbff\udfff", I_MAX + 1, I_MIN - 1, 10**30, "a\ud800b", "\udc00", math.nan, math.inf, 5e-324, -5e-324]


def corpus():
    rnd = random.Random(20261110)  # nosec B311 - a seeded corpus, not security
    cases = []
    for _ in range(30000):
        rows = []
        for _ in range(rnd.choice([1, 2, 3, 8, 40])):
            keys = rnd.sample(["a", "b", "c", "d"], rnd.randint(0, 4))
            if rnd.random() < 0.02:
                keys.append(1)
            rows.append({k: rnd.choice(ATOMS) for k in keys})
        cases.append(("random", rows))
    for n in (1, 5, 50, 500):  # scalar tables: one column of each kind, a mixed column, one bad value at a random place or none
        for _ in range(1500):
            rows = [{"i": k, "s": f"n{k}", "f": k / 7.0, "b": k % 2 == 0, "m": rnd.choice([None, 1, 2.5, "x"]) if rnd.random() < 0.3 else k, "z": None if k % 3 == 0 else k * 2} for k in range(n)]
            if rnd.random() < 0.5:
                rows[rnd.randrange(n)][rnd.choice(["i", "s", "f", "z", "q"])] = rnd.choice(BAD if rnd.random() < 0.7 else CLEAN)
            if rnd.random() < 0.1:
                rows[rnd.randrange(n)].pop("s", None)
            cases.append(("table", rows))
    return cases


calls = []
_real_walk = tc._check_rows
tc._check_rows = lambda rows, tagged: calls.append(1) or _real_walk(rows, tagged)


def main():
    cases = corpus()
    bad, verdicts, vetted_n, clean_n, unsound = [], [], 0, 0, []
    need = {}  # (case, tagged) -> did _rows_need_walk ask for the walk, and did the 26.11.1 loop refuse the rows
    skipped_bad = []
    has_screen = hasattr(tc, "screen_vertex_rows")
    for idx, (kind, rows) in enumerate(cases):
        for tagged in (False, True):
            new = tc.json_bulk_dumps_tagged if tagged else tc.json_bulk_dumps
            calls.clear()
            got, want = outcome(new, rows), outcome(lambda r: old_dumps(r, tagged), rows)
            walked = bool(calls)  # did the per-row walk run during this call (asked for by the census, the screen, the text or a refusal of json.dumps)
            if got != want:
                bad.append((idx, kind, tagged, got[0], want[0], repr(rows)[:160]))
            need[f"{idx}:{int(tagged)}"] = [walked, want[0] == "text"]
            if not walked and want[0] != "text":
                skipped_bad.append((idx, kind, tagged, want[0], repr(rows)[:160]))
        try:
            v = tc.classify_vertex_rows(rows, set(), True)
        except BaseException as e:  # noqa: BLE001
            v = f"{type(e).__name__}"
        verdicts.append(repr(v))
        if has_screen:
            try:
                sv = tc.screen_vertex_rows(rows, set())
            except BaseException as e:  # noqa: BLE001
                sv = None
            ref = outcome(lambda r: old_dumps(r, False), rows)
            if kind == "table":
                if ref[0] == "text":
                    clean_n += 1
                    vetted_n += bool(sv and sv[1])
            if sv is not None and sv[1]:
                text = outcome(lambda r: tc.json_bulk_dumps(r, vetted=True), rows)
                if ref[0] != "text" or text != ref:
                    unsound.append((idx, kind, ref[0], text[0], repr(rows)[:160]))
    json.dump({"classify": verdicts, "need": need}, open(out, "w"))
    print(f"cases={len(cases)} differ_from_reference={len(bad)} unsound_vetted={len(unsound)} walk_skipped_for_a_row_the_old_loop_refuses={len(skipped_bad)} vetted_share_of_clean_tables={vetted_n}/{clean_n}")
    for b in bad[:8]:
        print("DIFF", b)
    for b in unsound[:8]:
        print("UNSOUND", b)
    for b in skipped_bad[:8]:
        print("SKIPPED-BAD", b)
    sys.exit(1 if bad or unsound or skipped_bad else 0)


main()
