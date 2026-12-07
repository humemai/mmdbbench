"""insert_columns vs the per-value path (new_document + set) for the same values: stored value and type."""
import sys, datetime as dt, math
from decimal import Decimal
import numpy as np, pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *

db, path = fresh_db("p06")
cases = {
 "py_int": [0, 5, -7, 2**31, 2**63 - 1, -2**63],
 "py_float": [0.0, -0.0, 1.5, 1e300, float("nan"), float("inf"), 5e-324],
 "py_bool": [True, False, True, False, True, False],
 "py_str": ["", "a", "é日本\U0001f600", "a\u0000b", "x" * 1000, "a"],
 "py_none": [None] * 6,
 "py_mixed_num": [1, 2.5, True, None, "s", 7],
 "py_decimal": [Decimal("1.5"), Decimal("0"), Decimal("1E+3"), Decimal("-0.10"), None, Decimal("12345678901234567890.123")],
 "py_date": [dt.date(2020, 1, 1), dt.date(1, 1, 1), dt.date(9999, 12, 31), None, dt.date(1970, 1, 1), dt.date(2000, 2, 29)],
 "py_datetime": [dt.datetime(2020, 1, 1, 1, 2, 3, 456789), dt.datetime(1969, 12, 31, 23, 59, 59, 1), dt.datetime(2020, 1, 1, tzinfo=dt.timezone(dt.timedelta(hours=9))), None, dt.datetime(1, 1, 1), dt.datetime(9999, 12, 31, 23, 59, 59, 999999)],
 "py_bytes": [b"", b"\x00\xff", b"abc", None, bytearray(b"xy"), b"\x7f"],
 "py_list": [[1, 2], [], [1.5, "a", None], [[1], [2]], None, [{"k": 1}]],
 "py_dict": [{"a": 1}, {}, {"a": {"b": [1, 2]}}, None, {"é": "ü"}, {"x": None}],
 "py_set": [{1, 2}, set(), {"a"}, None, {1.5}, {3}],
 "np_scalars": [np.int64(5), np.float64(1.5), np.int32(-3), np.float32(0.5), np.bool_(True), np.uint8(200)],
 "np_int64_arr": np.array([0, 5, -7, 2**62, -2**63, 2**63 - 1], dtype=np.int64),
 "np_int8_arr": np.array([0, 5, -7, 127, -128, 1], dtype=np.int8),
 "np_uint8_arr": np.array([0, 5, 7, 255, 128, 1], dtype=np.uint8),
 "np_uint64_arr": np.array([0, 5, 7, 2**63 - 1, 128, 1], dtype=np.uint64),
 "np_f64_arr": np.array([0.0, -0.0, 1.5, np.nan, np.inf, 5e-324]),
 "np_f32_arr": np.array([0.0, -0.0, 0.1, np.nan, np.inf, 1.5], dtype=np.float32),
 "np_f16_arr": np.array([0.0, -0.0, 0.1, np.nan, np.inf, 1.5], dtype=np.float16),
 "np_bool_arr": np.array([True, False, True, True, False, False]),
 "np_str_arr": np.array(["a", "bb", "é", "日本", "", "x"]),
 "np_obj_arr": np.array(["a", None, 1, 2.5, True, "z"], dtype=object),
 "pd_int64": pd.Series([1, 2, 3, 4, 5, 6]),
 "pd_Int64_na": pd.Series([1, None, 3, None, 5, 6], dtype="Int64"),
 "pd_Float64_na": pd.Series([1.5, None, 3.0, None, 5.5, 6.0], dtype="Float64"),
 "pd_boolean_na": pd.Series([True, None, False, None, True, False], dtype="boolean"),
 "pd_string_na": pd.Series(["a", None, "c", None, "e", "f"], dtype="string"),
 "pd_float_nan": pd.Series([1.5, np.nan, 3.0, np.nan, 5.5, 6.0]),
 "pd_category": pd.Series(["a", "b", "a", "b", "a", "b"], dtype="category"),
 "pd_obj_nan": pd.Series(["a", np.nan, "c", None, "e", "f"], dtype=object),
 "pd_dt": pd.Series(pd.to_datetime(["2020-01-01", "2020-01-02", None, "2020-01-04", "2020-01-05", "2020-01-06"])),
 "pd_nullable_float_inf": pd.Series([np.inf, -np.inf, np.nan, 0.0, 1.0, 2.0], dtype="Float64"),
 "tuple_col": (1, 2, 3, 4, 5, 6),
 "range_col": range(6),
 "gen_col": (i for i in range(6)),
}
bad = 0
for name, col in cases.items():
    for T in ("A", "B"):
        db.command("sql", f"DROP TYPE {T} IF EXISTS"); db.command("sql", f"CREATE DOCUMENT TYPE {T}")
    # A: insert_columns
    try:
        c1 = col if not hasattr(col, "__next__") else list(col)
        db.insert_columns("A", {"v": c1, "i": list(range(6))})
        ra = "ok"
    except Exception as e:
        ra = f"{type(e).__name__}: {str(e)[:100]}"
    # B: the per-value path
    try:
        seq = list(c1.to_numpy(dtype=object, na_value=None)) if hasattr(c1, "to_numpy") and not isinstance(c1, np.ndarray) and not isinstance(getattr(c1, "dtype", None), np.dtype) else (list(c1.to_numpy()) if hasattr(c1, "to_numpy") else list(c1))
        db.begin()
        for i, v in enumerate(seq):
            d = db.new_document("B"); d.set("v", v); d.set("i", i); d.save()
        db.commit()
        rb = "ok"
    except Exception as e:
        if db.is_transaction_active(): db.rollback()
        rb = f"{type(e).__name__}: {str(e)[:100]}"
    if ra != "ok" or rb != "ok":
        print(f"{name:22s} insert_columns={ra}  per-value={rb}")
        continue
    A = db.query("sql", "SELECT i, v, v.type() AS t FROM A ORDER BY i").to_list()
    B = db.query("sql", "SELECT i, v, v.type() AS t FROM B ORDER BY i").to_list()
    d = [(a, b) for a, b in zip(A, B) if exact(a) != exact(b)]
    if d or len(A) != len(B):
        bad += 1
        for a, b in d[:3]:
            print(f"{name:22s} DIFF cols={a['v']!r:.40} {a['t']} | per-value={b['v']!r:.40} {b['t']}")
print("cases", len(cases), "differing", bad)
db.close()
