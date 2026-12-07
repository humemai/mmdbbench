"""REMOVE WHEN: the bindings A/B study (README.md here) is finished.
callbacks.py --arm none|after_create_noop|before_create_noop|before_create_veto_none|after_create_count --rows N --via insert_many|insert_columns:
the cost of a db.on(...) callback on type T while N documents (id LONG, v DOUBLE) are bulk-inserted into a fresh database.
before_create_veto_none returns True (allows the write). after_create_count counts its calls and reports `RESULT fired <count> calls` (does the event
fire on this bulk path at all?); it is the only arm that asserts anything about firing, and only that the count is printed, not that it equals N.
Figures: seconds, per_record_us (seconds / rows in microseconds; the overhead against `none` is the difference of the two arms, taken per round in gen_tables.py).
Checked: count and sum(id) after the load, identical in every arm. No RSS sampling (the sampler thread would contend for the GIL with the callbacks)."""
import gc, time
import numpy as np
from bcommon import *


def main():
    p = base_parser(__doc__); p.add_argument("--via", required=True, choices=["insert_many", "insert_columns"])
    a = p.parse_args(); info(); n = a.rows; rng = np.random.default_rng(a.seed)
    fired = [0]
    def count(rec): fired[0] += 1
    cb = {"none": None, "after_create_noop": ("after_create", lambda rec: None), "before_create_noop": ("before_create", lambda rec: None),
          "before_create_veto_none": ("before_create", lambda rec: True), "after_create_count": ("after_create", count)}
    if a.arm not in cb: raise SystemExit(f"unknown arm {a.arm}")
    if a.prepare: return
    cols = {"id": np.arange(n, dtype=np.int64), "v": rng.random(n)}
    rows = rows_of(cols) if a.via == "insert_many" else None
    d, db = fresh_db("callbacks")
    try:
        db.command("sql", "CREATE DOCUMENT TYPE T"); db.command("sql", "CREATE PROPERTY T.id LONG"); db.command("sql", "CREATE PROPERTY T.v DOUBLE")
        if not a.no_warm:  # untimed, on type W without callbacks
            db.command("sql", "CREATE DOCUMENT TYPE W"); wc = {k: v[:1000] for k, v in cols.items()}
            db.insert_many("W", rows_of(wc), commit_every=10_000) if a.via == "insert_many" else db.insert_columns("W", wc, commit_every=10_000)
        if cb[a.arm]: db.on(cb[a.arm][0], cb[a.arm][1], "T")
        gc.collect(); time.sleep(0.5)
        t0 = time.perf_counter()
        got = db.insert_many("T", rows, commit_every=10_000) if a.via == "insert_many" else db.insert_columns("T", cols, commit_every=10_000)   # explicit: the native default is 1000, the JVM default 10,000
        dt = time.perf_counter() - t0
        assert got == n
        r = db.query("sql", "SELECT count(*) AS n, sum(id) AS s FROM T").to_columns(); assert int(r["n"][0]) == n and int(r["s"][0]) == n * (n - 1) // 2, r
        print("\nCHECK ok", flush=True)
        result("seconds", dt, "s"); result("per_record_us", dt / n * 1e6, "us")
        if a.arm == "after_create_count": result("fired", fired[0], "calls")
    finally:
        cleanup(d, db)


if __name__ == "__main__":
    main()
