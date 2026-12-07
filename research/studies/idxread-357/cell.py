"""One cell of the read-side index study: one wheel, one key type, one index kind, one build order, in a fresh process.

Prints one line `RESULT_JSON {...}`. Every figure is the per-call time in microseconds of the same SQL text, rows read out with to_list().
The stored data and the answers are checked: a wrong answer makes the cell invalid.
"""
import json
import os
import random
import resource
import shutil
import sys
import time

KINDS = {"none": None, "notunique": "NOTUNIQUE", "unique": "UNIQUE", "unique_hash": "UNIQUE_HASH"}


def key_of(ktype, i):
    return i if ktype == "int" else "u%09d" % i


def timed(db, sql, args_list, check, warm):
    for a in args_list[:warm]:
        check(db.query("sql", sql, *a).to_list(), a)
    us = []
    for a in args_list:
        t0 = time.perf_counter_ns()
        rows = db.query("sql", sql, *a).to_list()
        us.append((time.perf_counter_ns() - t0) / 1000.0)
        check(rows, a)
    us.sort()
    n = len(us)
    return {"n": n, "median_us": us[n // 2], "p90_us": us[min(n - 1, int(n * 0.9))], "mean_us": sum(us) / n}


def main():
    spec = json.loads(sys.argv[1])
    wheel, ktype, kind, order, rows, seed, work = (spec[k] for k in ("wheel", "ktype", "kind", "order", "rows", "seed", "work"))
    scan_calls = spec["scan_calls"]
    out = {"ok": False, "spec": {k: v for k, v in spec.items() if k != "work"}}
    db = None
    try:
        import arcadedb as a

        out["identity"] = {
            "backend": a.__backend__, "version": a.__version__, "file": os.path.dirname(a.__file__),
            "python": sys.version.split()[0], "cpus": sorted(os.sched_getaffinity(0)),
            "heap_args": os.environ.get("ARCADEDB_JVM_ARGS", "") or os.environ.get("ARCADEDB_NATIVE_ISOLATE_ARGS", ""),
        }
        if a.__backend__ != wheel:
            raise RuntimeError("wheel identity: backend %s, wanted %s" % (a.__backend__, wheel))
        dbpath = os.path.join(work, "db")
        shutil.rmtree(dbpath, ignore_errors=True)
        db = a.create_database(dbpath)
        out["identity"]["engine"] = str(db.query("sql", "SELECT version() AS v").to_list()[0]["v"])
        sqltype = "INTEGER" if ktype == "int" else "STRING"
        db.command("sql", "CREATE DOCUMENT TYPE T")
        db.command("sql", "CREATE PROPERTY T.k %s" % sqltype)
        db.command("sql", "CREATE PROPERTY T.v INTEGER")
        db.command("sql", "CREATE PROPERTY T.p STRING")
        ddl = None if KINDS[kind] is None else "CREATE INDEX ON T (k) %s" % KINDS[kind]
        t_index = 0.0
        if ddl and order == "before":
            t0 = time.perf_counter()
            db.command("sql", ddl)
            t_index = time.perf_counter() - t0
        rng = random.Random(seed)
        ids = list(range(rows))
        rng.shuffle(ids)  # a shuffled load: the keys do not arrive in key order
        data = [{"k": key_of(ktype, i), "v": i % 1000, "p": "payload-%d" % (i % 97)} for i in ids]
        t0 = time.perf_counter()
        db.insert_many("T", data)
        t_load = time.perf_counter() - t0
        del data
        if ddl and order == "after":
            t0 = time.perf_counter()
            db.command("sql", ddl)
            t_index = time.perf_counter() - t0
        n_rows = db.query("sql", "SELECT count(*) AS c FROM T").to_list()[0]["c"]
        if n_rows != rows:
            raise RuntimeError("stored %s rows, wanted %s" % (n_rows, rows))
        # the index must be exactly the one asked for (none for 'none'); the rows of schema:indexes carry indexType and unique
        idx = [r for r in db.query("sql", "SELECT FROM schema:indexes").to_list() if str(r.get("typeName", "")) == "T"]
        got = sorted({(str(r.get("indexType")), bool(r.get("unique"))) for r in idx})
        want = {"none": [], "notunique": [("LSM_TREE", False)], "unique": [("LSM_TREE", True)], "unique_hash": [("HASH", True)]}[kind]
        out["indexes"] = got
        if got != want:
            raise RuntimeError("indexes on T are %s, wanted %s" % (got, want))
        scan = kind in ("none",)
        n_pt = scan_calls if scan else 2000
        n_rng = scan_calls if scan or kind == "unique_hash" else 500  # a hash index cannot serve a range: it scans too
        n_ord = scan_calls  # an ORDER BY with LIMIT sorts the whole type on every build here: few calls
        rr = random.Random(seed + 1)
        hit_keys = [rr.randrange(rows) for _ in range(n_pt)]
        miss_keys = [rows + 1 + rr.randrange(rows) for _ in range(n_pt)]
        starts = [rr.randrange(rows - 100) for _ in range(n_rng)]

        def chk_hit(r, a):
            if len(r) != 1 or r[0]["k"] != a[0]:
                raise RuntimeError("wrong answer for a point hit %r: %r" % (a, r[:2]))

        def chk_miss(r, a):
            if r:
                raise RuntimeError("a miss returned rows: %r" % (a,))

        def chk_rng(r, a):
            if len(r) != 100:
                raise RuntimeError("a range returned %d rows, wanted 100" % len(r))

        def chk_ord(r, a):
            ks = [x["k"] for x in r]
            if len(ks) != 100 or ks != sorted(ks) or ks[0] != key_of(ktype, 0):
                raise RuntimeError("order by returned a wrong list")

        figs = {}
        kk = lambda x: key_of(ktype, x)  # noqa: E731
        figs["point_hit"] = timed(db, "SELECT FROM T WHERE k = ?", [(kk(x),) for x in hit_keys], chk_hit, 20)
        figs["point_miss"] = timed(db, "SELECT FROM T WHERE k = ?", [(kk(x),) for x in miss_keys], chk_miss, 20)
        figs["range100"] = timed(db, "SELECT FROM T WHERE k >= ? AND k < ?", [(kk(s), kk(s + 100)) for s in starts], chk_rng, min(10, len(starts)))
        figs["order_limit100"] = timed(db, "SELECT FROM T ORDER BY k LIMIT 100", [()] * n_ord, chk_ord, 3)
        out["figs"] = figs
        out["info"] = {
            "rows": rows, "load_s": t_load, "index_build_s": t_index,
            "db_bytes": sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(dbpath) for f in fs),
            "peak_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        }
        out["ok"] = True
    except BaseException as e:  # noqa: BLE001 - every failure is a recorded finding
        import traceback

        out["error"] = ("%s: %s" % (type(e).__name__, e))[:600]
        traceback.print_exc()
    print("RESULT_JSON " + json.dumps(out), flush=True)
    if db is not None:
        try:
            db.close()
        except Exception as e:  # noqa: BLE001 - after the result line
            print("close failed: %s: %s" % (type(e).__name__, e), file=sys.stderr)
    shutil.rmtree(os.path.join(work, "db"), ignore_errors=True)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
