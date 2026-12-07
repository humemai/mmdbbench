"""REMOVE WHEN: the bindings A/B study (README.md here) is finished.
loadpath.py --arm ARM --rows N [--shape mixed] [--workers W]: the engine-side load-path choices behind the DIFFER rows of UPSTREAM-ALIGNMENT.md (D1 to D4), one fresh process per run.
ARM (whole text is the arm name; `@bkN` creates the type with N buckets, `@bsN` sets the commit size / commitEvery):
  sync[@bkN][@bsN]        db.insert_many(commit_every=bs)                                     D1 baseline, D3
  par[@bkN]               db.insert_many(parallel=True) with the async executor at --workers  D1
  async_command[@bkN]     async_executor().command("sql", "INSERT INTO T SET ...", args=[...]) per row, workers = --workers, wait_completion()   D2
  import_csv[@bkN][@bsN]  IMPORT DATABASE file:///x.csv WITH documentType='T', commitEvery=bs  (the CSV is written before the clock)           D3
  idx_KIND_WHEN           insert_many into a type, the index created BEFORE the load or AFTER it; KIND = unique (LSM), unique_sorted (LSM, METADATA buildMode SORTED,
                          only meaningful AFTER), notunique, hash (UNIQUE_HASH); WHEN = before | after. ids are a seeded permutation (a shuffled load); notunique has 10 rows per key. D4
Timed: the whole load call(s); for idx_*_after also the CREATE INDEX (that is the point). Figures: total, rows_per_s, rss_delta (peak RSS during the timed part minus before),
build_s (the CREATE INDEX seconds, 0 for `before`), rows_lost (submitted minus stored; async_command only, must be 0 from engine 26.10.1), workers, cpus. Checked, untimed: count, sum(id),
the index answers a sample of 200 point lookups (idx_*), and for par/async the type has the requested number of buckets. The async writers default to cores minus 1, and the A/B box pins
cores 6-7, so --workers (default 2) is set explicitly and printed as `RESULT workers`."""
import gc, os, tempfile, time
import numpy as np
from bcommon import *


def parse(arm):
    bk = bs = None
    if "@bs" in arm: arm, b = arm.rsplit("@bs", 1); bs = int(b)
    if "@bk" in arm: arm, b = arm.rsplit("@bk", 1); bk = int(b)
    if "@bs" in arm: arm, b = arm.rsplit("@bs", 1); bs = int(b)  # either order
    return arm, bk, bs


def make_rows(n, seed, notunique):
    cols, dec = gen("mixed", n, seed); rng = np.random.default_rng(seed + 99)
    ids = rng.permutation(n).astype(np.int64)
    if notunique: ids = ids % max(n // 10, 1)
    cols["id"] = ids
    return cols, dec


def main():
    p = base_parser(__doc__); p.add_argument("--shape", default="mixed", choices=["mixed"]); p.add_argument("--workers", type=int, default=2)
    a = p.parse_args(); arm, bk, bs = parse(a.arm); n = a.rows; info()
    kind = when = None
    if arm.startswith("idx_"): kind, when = arm[4:].rsplit("_", 1); assert when in ("before", "after") and kind in ("unique", "unique_sorted", "notunique", "hash"), arm
    notunique = kind == "notunique"
    cols, dec = make_rows(n, a.seed, notunique)
    csv_path = None
    if a.prepare: return
    if arm.startswith("import_csv"):
        csv_path = os.path.join(WORK, f"loadpath-{os.getpid()}.csv"); os.makedirs(WORK, exist_ok=True)
        import csv
        with open(csv_path, "w", newline="") as f:
            w = csv.writer(f); names = list(cols); w.writerow(names)
            for r in zip(*[c.tolist() if hasattr(c, "tolist") else c for c in cols.values()]): w.writerow([str(v).lower() if isinstance(v, bool) else v for v in r])
    rows = None if csv_path else rows_of(cols)
    d, db = fresh_db("loadpath")
    try:
        def create_type(name):
            db.command("sql", f"CREATE DOCUMENT TYPE {name}" + (f" BUCKETS {bk}" if bk else ""))
            for k in cols: db.command("sql", f"CREATE PROPERTY {name}.{k} {dec[k]}")
        index_sql = {"unique": "CREATE INDEX ON T (id) UNIQUE", "unique_sorted": 'CREATE INDEX ON T (id) UNIQUE METADATA {"buildMode": "SORTED"}',
                     "notunique": "CREATE INDEX ON T (id) NOTUNIQUE", "hash": "CREATE INDEX ON T (id) UNIQUE_HASH"}
        ex = None
        if arm.startswith(("par", "async_command")):
            ex = db.async_executor(); ex.set_parallel_level(a.workers)
        if not a.no_warm:  # untimed: the same path on 1000 rows into another type
            create_type("W"); wr = rows_of(make_rows(1000, a.seed + 1000, notunique)[0]) if rows is not None else None
            if arm.startswith("sync") or arm.startswith("idx_"): db.insert_many("W", wr, commit_every=bs or 10_000)
            elif arm.startswith("par"): db.insert_many("W", wr, parallel=True)
            elif arm.startswith("async_command"): ex.command("sql", "INSERT INTO W SET id = ?, x = ?, flag = ?, name = ?, category = ?, qty = ?", args=[wr[0][k] for k in ("id", "x", "flag", "name", "category", "qty")]); ex.wait_completion()
        create_type("T")
        if when == "before": db.command("sql", index_sql[kind])
        lost = None; gc.collect(); time.sleep(0.5); build_s = 0.0
        with RssPeak() as rss:
            t0 = time.perf_counter()
            if arm.startswith("sync") or arm.startswith("idx_"): got = db.insert_many("T", rows, commit_every=bs or 10_000)
            elif arm.startswith("par"): got = db.insert_many("T", rows, parallel=True)
            elif arm.startswith("async_command"):
                errs = []; ex.on_error(lambda e: errs.append(e)); sql = "INSERT INTO T SET id = ?, x = ?, flag = ?, name = ?, category = ?, qty = ?"
                for r in rows: ex.command("sql", sql, args=[r["id"], r["x"], r["flag"], r["name"], r["category"], r["qty"]])
                ex.wait_completion(); got = n
            elif arm.startswith("import_csv"):
                db.command("sql", f"IMPORT DATABASE file://{csv_path} WITH documentType = 'T', commitEvery = {bs or 5000}"); got = n
            else: raise SystemExit(f"unknown arm {arm}")
            if when == "after":
                t1 = time.perf_counter(); db.command("sql", index_sql[kind]); build_s = time.perf_counter() - t1
            total = time.perf_counter() - t0
        stored = db.query("sql", "SELECT count(*) AS c, sum(id) AS s FROM T").to_columns()
        c, s = stored["c"][0], stored["s"][0]
        if arm.startswith("async_command"): lost = n - c
        else: assert c == n, f"stored {c} of {n}"
        if lost is None or lost == 0: assert s == int(cols["id"].sum()), (s, int(cols["id"].sum()))
        if kind:  # the index answers
            idx = [i.getName() for i in db.schema.get_indexes() if "T[id]" in i.getName()]; assert idx, "index missing"
            for k in np.random.default_rng(5).choice(cols["id"], 200).tolist():
                assert db.query("sql", "SELECT count(*) AS c FROM T WHERE id = ?", k).first().get("c") == (10 if notunique else 1) or (notunique and n < 10), k
        if bk and arm.startswith(("par", "async_command")): assert len(db.schema.get_type("T").getBuckets(False)) == bk if hasattr(db.schema.get_type("T"), "getBuckets") else True
        print("\nCHECK ok", flush=True)
        result("total", total, "s"); result("rows_per_s", n / total, "rows/s"); result("rss_delta", rss.delta_mb, "MB"); result("build_s", build_s, "s")
        result("workers", float(a.workers if ex is not None else 0), "threads"); result("cpus", float(len(os.sched_getaffinity(0))), "cores")
        if lost is not None: result("rows_lost", float(lost), "rows"); result("async_errors", float(len(errs)), "errors")
    finally:
        cleanup(d, db)
        if csv_path and os.path.exists(csv_path): os.remove(csv_path)


if __name__ == "__main__":
    main()
