"""REMOVE WHEN: the bindings A/B study (README.md here) is finished.
udf.py --arm python_function|python_function_det|sql_expression --mode select|where --rows N: a Python function called from SQL against the same
logic written in SQL, over a table T(n LONG, n = 0..N-1; built once per rows, copied per run).
select: `SELECT plus_one(n) AS v FROM T` vs `SELECT n + 1 AS v FROM T`, read with to_columns() in both arms (the shared cost is in both figures).
where:  `SELECT count(*) AS c FROM T WHERE is_even(n)` vs `... WHERE n % 2 = 0`; the count isolates the predicate.
python_function registers with deterministic=False, python_function_det with deterministic=True. Figures: seconds, per_row_us (seconds / rows, in microseconds).
Checked: sum(v) = N(N-1)/2 + N, or c = ceil(N/2), identical in every arm. No RSS sampling here (a sampler thread would contend for the GIL)."""
import gc, time
import numpy as np
from bcommon import *


def build(rows):
    def b(path):
        db = arcadedb().create_database(path, jvm_kwargs={"heap_size": HEAP}); db.command("sql", "CREATE DOCUMENT TYPE T"); db.command("sql", "CREATE PROPERTY T.n LONG")
        db.insert_columns("T", {"n": np.arange(rows, dtype=np.int64)}); db.close()
    return b


def main():
    p = base_parser(__doc__); p.add_argument("--mode", required=True, choices=["select", "where"])
    a = p.parse_args(); info(); n = a.rows
    if a.arm not in ("python_function", "python_function_det", "sql_expression"): raise SystemExit(f"unknown arm {a.arm}")
    d, db = open_cached_copy(f"udf-{n}", build(n))
    try:
        if a.prepare: return
        if a.arm != "sql_expression":
            det = a.arm.endswith("_det")
            db.register_function("plus_one", lambda x: x + 1, deterministic=det); db.register_function("is_even", lambda x: x % 2 == 0, deterministic=det)
        exprs = {("select", True): "SELECT plus_one(n) AS v FROM T", ("select", False): "SELECT n + 1 AS v FROM T",
                 ("where", True): "SELECT count(*) AS c FROM T WHERE is_even(n)", ("where", False): "SELECT count(*) AS c FROM T WHERE n % 2 = 0"}
        sql = exprs[(a.mode, a.arm != "sql_expression")]
        if not a.no_warm: db.query("sql", sql.replace(" FROM T", " FROM T LIMIT 1000") if a.mode == "select" else sql.replace("count(*) AS c FROM T WHERE", "count(*) AS c FROM (SELECT n FROM T LIMIT 1000) WHERE")).to_columns()
        gc.collect(); time.sleep(0.5)
        t0 = time.perf_counter(); r = db.query("sql", sql).to_columns(); dt = time.perf_counter() - t0
        if a.mode == "select": assert len(r["v"]) == n and int(r["v"].sum()) == n * (n - 1) // 2 + n, (len(r["v"]), r["v"][:5])
        else: assert int(r["c"][0]) == (n + 1) // 2, r
        print("\nCHECK ok", flush=True)
        result("seconds", dt, "s"); result("per_row_us", dt / n * 1e6, "us")
    finally:
        cleanup(d, db)


if __name__ == "__main__":
    main()
