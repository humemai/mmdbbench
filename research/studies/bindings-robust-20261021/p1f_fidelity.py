# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 1f + 2d: type round trip through insert_dataframe(pandas, polars), insert_arrow, then read back with to_arrow/to_polars/to_dataframe/to_columns/get().
import math, datetime as dt, decimal, arcadedb_embedded as adb, pandas as pd, polars as pl, pyarrow as pa, numpy as np
from common import *
D = decimal.Decimal
ts = [dt.datetime(2026, 10, 21, 12, 0, 0, 123456), None, dt.datetime(1969, 12, 31, 23, 59, 59, 999999), dt.datetime(2262, 4, 11, 0, 0, 0)]
ns_vals = np.array(["2026-10-21T12:00:00.123456789", "NaT", "1969-12-31T23:59:59.999999999", "2262-04-10T00:00:00.000000001"], dtype="datetime64[ns]")
ROWS = dict(
    id=[1, 2, 3, 4], ni=[5, None, 7, 2**40], f=[1.5, float("nan"), None, -0.0],
    s=["", "plain", "\U0001D518nicode\U0001F600", None], b=[True, None, False, True],
    dec=[D("12345678901234567890.123456789"), None, D("-0.5"), D("0")], lst=[[1, 2, 3], [], None, [4]],
    d=[dt.date(2026, 10, 21), None, dt.date(1900, 1, 1), dt.date(1970, 1, 1)], bin=[b"\x00\x01", b"", None, b"abc"])
def arrow_table(naive_ns=True):
    t = pa.table({"id": pa.array(ROWS["id"], pa.int64()), "ni": pa.array(ROWS["ni"], pa.int64()), "f": pa.array(ROWS["f"], pa.float64()),
        "s": pa.array(ROWS["s"]), "b": pa.array(ROWS["b"]), "dec": pa.array(ROWS["dec"], pa.decimal128(38, 9)),
        "lst": pa.array(ROWS["lst"], pa.list_(pa.int64())), "d": pa.array(ROWS["d"], pa.date32()), "bin": pa.array(ROWS["bin"], pa.binary()),
        "tn": pa.array(ns_vals, pa.timestamp("ns")),
        "tz": pa.array(ns_vals, pa.timestamp("ns")).cast(pa.timestamp("ns", tz="Asia/Seoul"))})
    return t
def frames():
    t = arrow_table()
    pdf = pd.DataFrame({"id": ROWS["id"], "ni": pd.array(ROWS["ni"], dtype="Int64"), "f": [1.5, float("nan"), None, -0.0], "s": ROWS["s"],
        "b": pd.array(ROWS["b"], dtype="boolean"), "dec": ROWS["dec"], "lst": ROWS["lst"], "d": ROWS["d"], "bin": ROWS["bin"],
        "tn": pd.Series(ns_vals), "tz": pd.Series(ns_vals).dt.tz_localize("UTC").dt.tz_convert("Asia/Seoul")})
    pdf["dec"] = pd.Series(ROWS["dec"], dtype=pd.ArrowDtype(pa.decimal128(38, 9)))
    return {"pandas": ("df", pdf), "polars": ("df", pl.from_arrow(t)), "arrow": ("arrow", t)}
db = adb.create_database(fresh("1f"))
for lab, (kind, fr) in frames().items():
    for decl in (False, True):
        T = f"T_{lab}_{'decl' if decl else 'undecl'}"
        db.command("sql", f"CREATE DOCUMENT TYPE {T}")
        if decl: db.command("sql", f"CREATE PROPERTY {T}.tn DATETIME_NANOS"); db.command("sql", f"CREATE PROPERTY {T}.tz DATETIME_NANOS"); db.command("sql", f"CREATE PROPERTY {T}.lst ARRAY_OF_LONGS")
        try:
            (db.insert_dataframe if kind == "df" else db.insert_arrow)(T, fr)
        except Exception as e:
            res(f"1f.{lab}.{'decl' if decl else 'undecl'}.write", "FAIL", f"{type(e).__name__}: {str(e)[:200]}"); continue
        rs = lambda: db.query("sql", f"SELECT FROM {T} ORDER BY id")
        got = {}
        for r in rs():
            got[r.get("id")] = {k: r.get(k) for k in ROWS if k != "id"} | {"tn": r.get("tn"), "tz": r.get("tz")}
        out = {}
        out["ni null kept (get)"] = got[2]["ni"] is None and got[4]["ni"] == 2**40
        out["f NaN->" + ("null" if got[2]["f"] is None else "NaN" if isinstance(got[2]["f"], float) and math.isnan(got[2]["f"]) else repr(got[2]["f"]))] = True
        out["f null (row3)->" + repr(got[3]["f"])] = True
        out["empty string->" + repr(got[1]["s"])] = True
        out["non-BMP ok"] = got[3]["s"] == "\U0001D518nicode\U0001F600"
        out["dec exact"] = got[1]["dec"] == ROWS["dec"][0] if got[1]["dec"] is not None else False
        out["list empty->" + repr(got[2]["lst"])] = True
        out["binary " + repr(got[1]["bin"]) + "/" + repr(got[2]["bin"])] = True
        out["tn(ns)->" + repr(got[1]["tn"])] = True
        out["tz->" + repr(got[1]["tz"])] = True
        out["tn 1969 neg->" + repr(got[3]["tn"])] = True
        out["tn 2262->" + repr(got[4]["tn"])] = True
        out["bool null->" + repr(got[2]["b"])] = True
        res(f"1f.{lab}.{'decl' if decl else 'undecl'}", "OBSERVED", "; ".join(f"{k}={'ok' if v is True else v}" for k, v in out.items()))
        # materializers (2d)
        mat = {}
        for name, fn in (("to_arrow", lambda: rs().to_arrow()), ("to_polars", lambda: rs().to_polars()), ("to_dataframe", lambda: rs().to_dataframe()), ("to_columns", lambda: rs().to_columns())):
            try:
                x = fn()
                if name == "to_arrow": dt_ = {f.name: str(f.type) for f in x.schema}; rowv = x.to_pylist()[1]
                elif name == "to_polars": dt_ = {k: str(v) for k, v in x.schema.items()}; rowv = x.row(1, named=True)
                elif name == "to_dataframe": dt_ = {k: str(v) for k, v in x.dtypes.items()}; rowv = x.iloc[1].to_dict()
                else: dt_ = {k: str(getattr(v, "dtype", type(v).__name__)) for k, v in x.items()}; rowv = {k: v[1] for k, v in x.items()}
                mat[name] = (dt_, rowv)
            except Exception as e:
                mat[name] = ({"ERROR": f"{type(e).__name__}: {str(e)[:100]}"}, {})
        for name, (dt_, rowv) in mat.items():
            keep = ("ni", "f", "s", "b", "dec", "lst", "d", "tn", "tz", "bin")
            res(f"2d.{lab}.{'decl' if decl else 'undecl'}.{name}", "OBSERVED", "dtypes " + str({k: dt_.get(k) for k in keep} if "ERROR" not in dt_ else dt_) + " | row2(null row) " + str({k: rowv.get(k) for k in keep if k in rowv})[:420])
db.close()
