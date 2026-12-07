#!/usr/bin/env python3
"""REMOVE WHEN: the g1 regression (README.md here) is fixed. check_new_tests.py TREE: the assertions of the new pure tests of tests/test_bulk_single_pass_validation.py, transcribed, run against one wheel tree with no pytest and no JVM (the DB tests of the PR run in CI only)."""
import datetime as dt, json, math, random, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import numpy as np
from arcadedb import type_conversion as tc

I_MAX, I_MIN = 2**63 - 1, -(2**63)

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
    return "ok"

def old_loop_full(rows):
    old_dumps(rows, False)
    return tc._dumps_checked(rows)

def outcome(call, rows):
    try:
        return ("text", call(rows))
    except BaseException as e:
        return (type(e).__name__, str(e))

def batch(n):
    return [{"p_partkey": i, "p_name": f"part {i}", "p_size": i % 50, "p_retailprice": 900.0 + (i % 1000) / 100, "p_comment": None if i % 7 == 0 else "carefully final deposits"} for i in range(n)]

# the parametrized rows of test_a_value_that_may_be_bad_runs_the_walk as they were at 4cc08cf (row4 = the emoji), and what each one does
import enum
class Colour(enum.IntEnum):
    RED = 5
ORIGINAL = [{"a": 2**63}, {"a": 10**20}, {"a": I_MIN - 1}, {"a": "a\ud800"}, {"a": "\U0001f600"}, {7: "x"}, {"a": [1]}, {"a": 5e-324}, {"a": Colour.RED}]
walked_rows = []
for i, row in enumerate(ORIGINAL):
    seen = []
    real_walk = tc._check_rows
    tc._check_rows = lambda rows, tagged, _r=real_walk: seen.append(tagged) or _r(rows, tagged)
    try:
        got = outcome(tc.json_bulk_dumps, [{"id": 1}, row])
    finally:
        tc._check_rows = real_walk
    ref = outcome(lambda r: old_loop_full(r), [{"id": 1}, row])
    print(f"row{i} {repr(row)[:40]:42s} walked={bool(seen)} new={got[0]} 26.11.1-loop={ref[0]}")
    if not seen:
        walked_rows.append(i)
        assert ref[0] == "text" and got == ref, f"row{i}: the walk is skipped but the old loop refuses it: UNSOUND"
print("rows that run no walk:", walked_rows, "(each accepted by the 26.11.1 loop with the same text: a false alarm of the old text scan, not an unsound screen)")

# test_a_non_bmp_character_is_no_bad_value_and_is_not_walked
for tagged in (False, True):
    new = tc.json_bulk_dumps_tagged if tagged else tc.json_bulk_dumps
    for text in ("\U0001f600", "\U00010000", "\U0010ffff", "a\U0001f600b", "\ue000\U0001f600"):
        seen = []
        real_walk = tc._check_rows
        tc._check_rows = lambda rows, tagged, _r=real_walk: seen.append(tagged) or _r(rows, tagged)
        rows = [{"id": 1}, {"a": text}]
        assert outcome(new, rows) == ("text", json.dumps(rows)), text
        assert seen == [], (text, "walk ran")
        bad = [{"id": 1}, {"a": "\ud83d\ude00"}]
        got = outcome(new, bad)
        assert got[0] == "ValueError" and seen == [tagged], (got, seen)
        tc._check_rows = real_walk

# test_the_column_screen_flags_exactly_the_ints_beyond_64_bits
rnd = random.Random(63)
values = [0, 1, 10**18, 2**63 - 2, 2**63 - 1, 2**63, 2**63 + 1, 10**19 - 1, 10**19, 10**20, 9 * 10**18, 9_999_999_999_999_999_999]
values += [rnd.randint(10**18, 2**65) for _ in range(5000)]
for value in values:
    for number in (value, -value):
        outside = not I_MIN <= number <= I_MAX
        assert tc._rows_need_walk([{"a": number}], False) is outside, number
        assert tc._rows_need_walk([{"a": None}, {"a": number}], False) is outside
        assert tc._scalar_column_suspect([number, None]) is outside, number
assert tc._rows_need_walk([{"f": 0.00012345678901234568}], False) is False
assert tc._rows_need_walk([{"f": 1.2345678901234567e19}], False) is False
assert tc._rows_need_walk([{"s": "id-123456789012345678901"}], False) is False

# test_a_bad_value_in_a_ragged_or_nullable_column_runs_the_walk_and_gives_the_old_error
for tagged in (False, True):
    new = tc.json_bulk_dumps_tagged if tagged else tc.json_bulk_dumps
    for rows in ([{"a": 1}, {"b": "x"}, {"a": 2**70}], [{"a": None}, {"a": I_MIN - 1}], [{"s": "ok"}, {"s": None}, {"s": "x\ud800"}], [{"a": 1}, {"a": "text"}, {"a": 2**63}]):
        assert tc._rows_need_walk(rows, tagged) is True, rows
        expected = outcome(lambda r: old_dumps(r, tagged), rows)
        assert expected[0] == "ValueError", expected
        assert outcome(new, rows) == expected, (rows, outcome(new, rows), expected)

# test_a_nullable_column_of_a_tagged_kind_and_the_scalar_columns_are_not_walked
walks = []
real = tc._check_rows
tc._check_rows = lambda rows, tagged: walks.append(tagged) or real(rows, tagged)
rows = [{"id": i, "born": None if i % 3 == 0 else dt.datetime(2026, 1, 2, 3, 4, i % 60), "name": None if i % 5 == 0 else f"n{i}", "w": i / 7} for i in range(300)]
assert tc._rows_need_walk(rows, True) is False
assert tc.json_bulk_dumps_tagged(rows)
assert walks == []
assert tc._rows_need_walk([{"a": dt.date(2026, 1, 2)}, {"a": 5}], True) is True
tc._check_rows = real

# test_screen_vertex_rows_vets_a_table_of_exact_scalars
rows = batch(2_000)
rows += [{"ts": 1_700_000_000_123_456_789, "hi": I_MAX, "lo": I_MIN, "f": 0.00012345678901234568}, {"han": "한글퟿中文", "nul": "a\x00b", "e": "", "n": None, "b": True}, {"mixed": 1}, {"mixed": 2.5}, {}]
assert tc.screen_vertex_rows(rows, set()) == (False, True)
calls = []
for name in ("_rows_need_walk", "_check_rows"):
    r0 = getattr(tc, name)
    setattr(tc, name, lambda *a, _n=name, _r=r0: calls.append(_n) or _r(*a))
assert tc.json_bulk_dumps(rows, vetted=True) == json.dumps(rows)
assert calls == []
plain = rows[:2_000]
assert tc.json_bulk_dumps(plain) == json.dumps(plain)
assert calls == ["_rows_need_walk"], calls

# test_screen_vertex_rows_does_not_vet_a_column_of_another_type
x = np.arange(12, dtype=np.float32).reshape(4, 3)
born = dt.datetime(2026, 1, 2)
assert tc.screen_vertex_rows([{"a": 1, "d": born}] * 3, set()) == (True, False)
assert tc.screen_vertex_rows([{"a": 1, "l": ["x", 2]}] * 3, set()) == (True, False)
assert tc.screen_vertex_rows([{"v": row} for row in x], set()) == (False, False)
assert tc.screen_vertex_rows([{"v": row.tolist()} for row in x], {"v"}) == (False, False)
assert tc.screen_vertex_rows([{"a": 1}, None, {}], set()) == (False, True)

# test_screen_vertex_rows_gives_none_for_what_the_text_would_change
for bad in (2**63, I_MIN - 1, math.nan, math.inf, 5e-324, "a\ud800", {1, 2}):
    rows = [{"id": i, "x": 1.5} for i in range(300)]
    assert tc.screen_vertex_rows(rows, set()) == (False, True)
    rows[150]["x"] = bad
    assert tc.screen_vertex_rows(rows, set()) is None, bad
    assert tc.classify_vertex_rows(rows, set(), True) is None
    assert tc.screen_vertex_rows([{"id": 1}, {1: "a"}], set()) is None

print("all new pure assertions hold")
