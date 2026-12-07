"""REMOVE WHEN: the bindings A/B study (README.md here) is finished.
materialize.py --arm to_polars|to_arrow|to_dataframe|to_columns|to_list --rows N --shape numeric|strings: read a whole result set (`SELECT FROM T`, N rows)
with one materialization API. The database is built once per (shape, rows, seed) in BENCH_DBS (--prepare) and copied for every run.
Timed: db.query(...) plus the to_* call. Figures: seconds, rss_delta (peak RSS during the call minus RSS before). Checked afterwards, untimed:
row count, sum(id), sum(x) (1e-6 relative) and, for strings, the summed length of `name` and `note`, computed in each library's own terms."""
import gc, time
from bcommon import *

SQL = "SELECT FROM T"


def build(shape, rows, seed):
    def b(path):
        cols, _ = gen(shape, rows, seed); db = arcadedb().create_database(path, jvm_kwargs={"heap_size": HEAP})
        db.command("sql", "CREATE DOCUMENT TYPE T"); db.insert_columns("T", cols); db.close()
    return b


def check(arm, obj, shape, cols, n):
    x_sum = float(cols["x"].sum()); strs = ("name", "note") if shape == "strings" else ()
    if arm == "to_polars":
        assert obj.height == n and int(obj["id"].sum()) == int(cols["id"].sum()) and close_to(obj["x"].sum(), x_sum)
        for s in strs: assert int(obj[s].str.len_chars().sum()) == sum(map(len, cols[s]))
    elif arm == "to_arrow":
        import pyarrow.compute as pc
        assert obj.num_rows == n and pc.sum(obj["id"]).as_py() == int(cols["id"].sum()) and close_to(pc.sum(obj["x"]).as_py(), x_sum)
        for s in strs: assert pc.sum(pc.utf8_length(obj[s])).as_py() == sum(map(len, cols[s]))
    elif arm == "to_dataframe":
        assert len(obj) == n and int(obj["id"].sum()) == int(cols["id"].sum()) and close_to(obj["x"].sum(), x_sum)
        for s in strs: assert int(obj[s].str.len().sum()) == sum(map(len, cols[s]))
    elif arm == "to_columns":
        assert len(obj["id"]) == n and int(obj["id"].sum()) == int(cols["id"].sum()) and close_to(obj["x"].sum(), x_sum)
        for s in strs: assert sum(map(len, obj[s])) == sum(map(len, cols[s]))
    elif arm == "to_list":
        assert len(obj) == n and sum(r["id"] for r in obj) == int(cols["id"].sum()) and close_to(sum(r["x"] for r in obj), x_sum)
        for s in strs: assert sum(len(r[s]) for r in obj) == sum(map(len, cols[s]))
    else: raise SystemExit(f"unknown arm {arm}")


def run(db, arm, sql):
    r = db.query("sql", sql)
    return {"to_polars": r.to_polars, "to_arrow": r.to_arrow, "to_dataframe": r.to_dataframe, "to_columns": r.to_columns, "to_list": r.to_list}[arm]()


def main():
    p = base_parser(__doc__); p.add_argument("--shape", required=True, choices=["numeric", "strings"])
    a = p.parse_args(); info(); key = f"mat-{a.shape}-{a.rows}-s{a.seed}"
    if a.arm not in ("to_polars", "to_arrow", "to_dataframe", "to_columns", "to_list"): raise SystemExit(f"unknown arm {a.arm}")
    d, db = open_cached_copy(key, build(a.shape, a.rows, a.seed))
    try:
        if a.prepare: return
        if not a.no_warm: run(db, a.arm, SQL + " LIMIT 1000")
        gc.collect(); time.sleep(0.5)
        with RssPeak() as rss:
            t0 = time.perf_counter(); obj = run(db, a.arm, SQL); dt = time.perf_counter() - t0
        cols, _ = gen(a.shape, a.rows, a.seed); check(a.arm, obj, a.shape, cols, a.rows)
        print("\nCHECK ok", flush=True)
        result("seconds", dt, "s"); result("rss_delta", rss.delta_mb, "MB")
    finally:
        cleanup(d, db)


if __name__ == "__main__":
    main()
