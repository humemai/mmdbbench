"""Short-path parameters (DbCalls) vs the plain path (_java_parameters), same statement, same values."""
import sys, itertools, datetime as dt
from decimal import Decimal
import jpype, numpy as np
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *
from arcadedb_embedded import core

db, path = fresh_db("p02")
db.command("sql", "CREATE DOCUMENT TYPE P")
jdb = db._java_db

def run_new(lang, q, *args):
    try:
        rs = db.query(lang, q, *args)
        return ("ok", [exact(r) for r in rs.to_list()])
    except Exception as e:
        return ("err", type(e).__name__, str(e)[:160])

def run_plain(lang, q, *args):
    try:
        rs = core.ResultSet(jdb.query(lang, q, core.Database._java_parameters(args)), db)
        return ("ok", [exact(r) for r in rs.to_list()])
    except Exception as e:
        return ("err", type(e).__name__, str(e)[:160])

def cls(lang, q, *args):
    """Java class names of what the engine saw (round-trip through select ?)."""
    return None

INT_BIG = [0, 1, -1, 2**31 - 1, 2**31, -2**31, -2**31 - 1, 2**53 + 1, 2**63 - 1, -2**63]
scal = INT_BIG + [True, False, None, 0.0, -0.0, 1.5, 1e300, float("nan"), float("inf"), "", "abc", "é日本\U0001f600", "a\u0000b", "\u0001"]
bad = 0; n = 0
# 1 positional, 1 value
for v in scal:
    n += 1
    a, b = run_new("sql", "SELECT ? AS v, ?.type() AS t", v, v), run_plain("sql", "SELECT ? AS v, ?.type() AS t", v, v)
    if a != b: bad += 1; print("MISMATCH 2 pos", repr(v), a, b)
    a, b = run_new("sql", "SELECT ? AS v", v), run_plain("sql", "SELECT ? AS v", v)
    n += 1
    if a != b: bad += 1; print("MISMATCH 1 pos", repr(v), a, b)
    a, b = run_new("sql", "SELECT :x AS v, :x.type() AS t", {"x": v}), run_plain("sql", "SELECT :x AS v, :x.type() AS t", {"x": v})
    n += 1
    if a != b: bad += 1; print("MISMATCH named", repr(v), a, b)
    for form in ([v], (v,), [[v]]):
        pass
    a, b = run_new("sql", "SELECT ? AS v", [v]), run_plain("sql", "SELECT ? AS v", [v])
    n += 1
    if a != b: bad += 1; print("MISMATCH lone list", repr(v), a, b)
    a, b = run_new("sql", "SELECT ? AS v", (v,)), run_plain("sql", "SELECT ? AS v", (v,))
    n += 1
    if a != b: bad += 1; print("MISMATCH lone tuple", repr(v), a, b)
    a, b = run_new("opencypher", "RETURN $x AS v", {"x": v}), run_plain("opencypher", "RETURN $x AS v", {"x": v})
    n += 1
    if a != b: bad += 1; print("MISMATCH cypher named", repr(v), a, b)

# shapes: missing / extra / empty / None
shapes = [
    ("SELECT ? AS a, ? AS b", (1,)),
    ("SELECT ? AS a", (1, 2)),
    ("SELECT ? AS a", ()),
    ("SELECT ? AS a", (None,)),
    ("SELECT ? AS a, ? AS b", (None, None)),
    ("SELECT ? AS a, ? AS b", (None, 1)),
    ("SELECT ? AS a, ? AS b", ([None, 1],)),
    ("SELECT :a AS a, :b AS b", ({"a": 1},)),
    ("SELECT :a AS a", ({"a": 1, "zzz": 2},)),
    ("SELECT :a AS a", ({},)),
    ("SELECT 1 AS a", ({},)),
    ("SELECT 1 AS a", ([],)),
    ("SELECT 1 AS a", (1, 2, 3)),
    ("SELECT :a AS a", ({"a": None},)),
    ("SELECT :a AS a", ({1: 2},)),
    ("SELECT :a AS a", ({"a": 1, 2: 3},)),
    ("SELECT :a AS a", ({"a": [1, 2]},)),
    ("SELECT :a AS a", ({"a": Decimal("1.5")},)),
    ("SELECT :a AS a", ({"a": dt.date(2020, 1, 2)},)),
    ("SELECT :a AS a", ({"a": np.int64(3)},)),
    ("SELECT :a AS a", ({"a": np.float32(3.5)},)),
    ("SELECT :a AS a", ({"a": True},)),
    ("SELECT :a AS a", ({"a": np.bool_(True)},)),
    ("SELECT :a AS a", ({"a": b"xy"},)),
    ("SELECT :a AS a", ({"a": jpype.JArray(jpype.JFloat)([1.5, 2.5])},)),
    ("SELECT :a AS a, :b AS b", ({"a": jpype.JArray(jpype.JInt)([1, 2]), "b": 3},)),
    ("SELECT ? AS a, ? AS b", (jpype.JArray(jpype.JInt)([1, 2]), 3)),
    ("SELECT ? AS a", (jpype.JArray(jpype.JInt)([1, 2]),)),
    ("SELECT ? AS a", ([jpype.JArray(jpype.JInt)([1, 2])],)),
    ("SELECT ? AS a, ? AS b", ([1, 2], 3)),
    ("SELECT ? AS a, ? AS b", ([[1, 2], 3],)),
    ("SELECT ? AS a, ? AS b", ([{"a": 1}, 3],)),
    ("SELECT ? AS a", ([{"a": 1}],)),
    ("SELECT ? AS a", ({"a": 1},)),
    ("SELECT ? AS a", ([{"a": 1}, {"b": 2}],)),
    ("SELECT ? AS a", (2**64,)),
    ("SELECT :a AS a", ({"a": 2**64},)),
    ("SELECT :a AS a, :a2 AS b", ({"a": "x", "a2": "y"},)),
    ("SELECT ? AS a", ("x" * 100000,)),
    ("SELECT :`a b` AS a", ({"a b": 1},)),
    ("SELECT :a AS a", ({":a": 1},)),
    ("SELECT :a AS a", ({"$a": 1},)),
    ("SELECT $a AS a", ({"a": 1},)),
]
for q, args in shapes:
    n += 1
    a, b = run_new("sql", q, *args), run_plain("sql", q, *args)
    if a != b:
        bad += 1; print("MISMATCH shape", q, [repr(x)[:60] for x in args]); print("   new  ", a); print("   plain", b)
print("checked", n, "mismatch", bad)
db.close()
