"""REMOVE WHEN: the bindings A/B study (README.md here) is finished.
ingest.py --arm ARM --rows N --shape numeric|mixed|temporal [--batch-size B]: load N generated rows into a fresh document type T with one API and time it.
ARM = base[+declared][@bsN], base in insert_dataframe_pandas, insert_dataframe_polars, insert_arrow, insert_columns, insert_many, row_loop.
`+declared` declares every property first (CREATE PROPERTY, types in bcommon.gen) instead of leaving the type schemaless; `@bsN` sets the batch size
(insert_dataframe/insert_arrow batch_size, insert_columns/insert_many commit_every; default 10000 for all).
Timed: the API call only (it commits itself), plus `prep` = a conversion this arm needs that the others do not (insert_columns on a datetime64 column
needs Python datetimes: the bridge refuses datetime64). The containers (DataFrame, Arrow table, column dict, row dicts) are built before the clock.
Figures: total (prep + call), call, prep, rows_per_s (of total), rss_delta (peak RSS during prep+call minus RSS before). Checked afterwards, untimed:
count and column sums (floats to 1e-6 relative), min/max for timestamps at millisecond precision."""
import gc, time
import numpy as np
from bcommon import *


def build_type(db, declared, dec, cols):
    db.command("sql", "CREATE DOCUMENT TYPE T")
    if declared:
        for k in cols: db.command("sql", f"CREATE PROPERTY T.{k} {dec[k]}")


def load(db, t, base, cols, bs, cont):
    """-> call() that loads `cont` into type t with the arm's API and returns (rows written, prep seconds)."""
    if base == "insert_dataframe_pandas": return lambda: (db.insert_dataframe(t, cont["pandas"], batch_size=bs), 0.0)
    if base == "insert_dataframe_polars": return lambda: (db.insert_dataframe(t, cont["polars"], batch_size=bs), 0.0)
    if base == "insert_arrow": return lambda: (db.insert_arrow(t, cont["arrow"], batch_size=bs), 0.0)
    if base == "insert_many": return lambda: (db.insert_many(t, cont["rows"], commit_every=bs), 0.0)
    if base == "insert_columns":
        def call():  # datetime64 does not cross the bridge: the caller converts to Python datetimes, which is part of this arm's cost
            t0 = time.perf_counter(); c = {k: (v.tolist() if getattr(v, "dtype", None) is not None and v.dtype.kind == "M" else v) for k, v in cols.items()}
            prep = time.perf_counter() - t0
            return db.insert_columns(t, c, commit_every=bs), prep
        return call
    if base == "row_loop":
        rows = cont["rows"]; keys = list(rows[0]); sql = f"INSERT INTO {t} ({', '.join(keys)}) VALUES ({', '.join('?' * len(keys))})"
        def call():
            for n in range(0, len(rows), bs):
                db.begin()
                for r in rows[n:n + bs]: db.command("sql", sql, *r.values())
                db.commit()
            return len(rows), 0.0
        return call
    raise SystemExit(f"unknown arm {base}")


def containers_for(base, cols):
    c = {}
    if base == "insert_dataframe_pandas":
        import pandas as pd; c["pandas"] = pd.DataFrame(cols)
    elif base == "insert_dataframe_polars":
        import polars as pl; c["polars"] = pl.DataFrame(cols)
    elif base == "insert_arrow":
        import pyarrow as pa; c["arrow"] = pa.table(cols)
    elif base in ("insert_many", "row_loop"):
        t = time.perf_counter(); c["rows"] = rows_of(cols); print(f"INFO build_rows_s {time.perf_counter() - t:.3f}", flush=True)
    return c


def verify(db, shape, cols, n):
    def agg(sql):
        r = db.query("sql", sql).to_columns(); return {k: v[0] for k, v in r.items()}
    if shape == "numeric":
        g = agg("SELECT count(*) AS n, sum(id) AS s_id, sum(a) AS s_a, sum(b) AS s_b, sum(x) AS s_x, sum(z) AS s_z FROM T")
        assert g["n"] == n and g["s_id"] == int(cols["id"].sum()) and g["s_a"] == int(cols["a"].sum()) and g["s_b"] == int(cols["b"].sum()), g
        assert close_to(g["s_x"], cols["x"].sum()) and close_to(g["s_z"], cols["z"].sum()), g
    elif shape == "mixed":
        g = agg("SELECT count(*) AS n, sum(id) AS s_id, sum(x) AS s_x, sum(qty) AS s_q, sum(name.length()) AS s_len FROM T")
        assert g["n"] == n and g["s_id"] == int(cols["id"].sum()) and g["s_q"] == int(cols["qty"].sum()), g
        assert close_to(g["s_x"], cols["x"].sum()) and g["s_len"] == sum(map(len, cols["name"])), g
        f = agg("SELECT count(*) AS n FROM T WHERE flag = true")
        assert f["n"] == int(cols["flag"].sum()), f
        c = agg("SELECT count(*) AS n FROM T WHERE category = 'cat-07'")
        assert c["n"] == sum(1 for v in cols["category"] if v == "cat-07"), c
    elif shape == "temporal":
        g = agg("SELECT count(*) AS n, sum(id) AS s_id, sum(x) AS s_x, min(ts) AS lo, max(ts) AS hi, min(ts2) AS lo2 FROM T")
        ms = lambda a: a.astype("datetime64[ms]")
        assert g["n"] == n and g["s_id"] == int(cols["id"].sum()) and close_to(g["s_x"], cols["x"].sum()), g
        assert ms(g["lo"]) == ms(cols["ts"].min()) and ms(g["hi"]) == ms(cols["ts"].max()) and ms(g["lo2"]) == ms(cols["ts2"].min()), g


def main():
    p = base_parser(__doc__); p.add_argument("--shape", required=True, choices=["numeric", "mixed", "temporal"]); p.add_argument("--batch-size", type=int, default=10_000)
    a = p.parse_args(); base, declared, bs = parse_arm(a.arm); bs = bs or a.batch_size; info()
    if base == "row_loop" and a.rows > 20_000: raise SystemExit("row_loop only at the smallest size")
    cols, dec = gen(a.shape, a.rows, a.seed)
    if a.prepare: return
    d, db = fresh_db("ingest")
    try:
        if not a.no_warm:  # untimed: the same API on 1000 rows into another type, so the JIT and the bridge are warm for every arm alike
            wc, _ = gen(a.shape, 1000, a.seed + 1000); db.command("sql", "CREATE DOCUMENT TYPE W")
            load(db, "W", base, wc, bs, containers_for(base, wc))()
        build_type(db, declared, dec, cols)
        call = load(db, "T", base, cols, bs, containers_for(base, cols))
        gc.collect(); time.sleep(0.5)
        with RssPeak() as rss:
            t0 = time.perf_counter(); n, prep_s = call(); total = time.perf_counter() - t0
        assert n == a.rows, f"API returned {n}, expected {a.rows}"
        verify(db, a.shape, cols, a.rows)
        print("\nCHECK ok", flush=True)
        result("total", total, "s"); result("call", total - prep_s, "s"); result("prep", prep_s, "s")
        result("rows_per_s", a.rows / total, "rows/s"); result("rss_delta", rss.delta_mb, "MB")
    finally:
        cleanup(d, db)


if __name__ == "__main__":
    main()
