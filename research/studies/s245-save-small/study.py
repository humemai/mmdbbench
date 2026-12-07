"""One timed cell of a bindings study. Run by run_one.sh inside `uv run --with <wheel>`; the last stdout line is JSON with the key
`value` (what paired timing scores; lower is better) and information fields next to it.

usage: study.py CELL        env: STUDY_ARM (A, B or Z), STUDY_SCALE (full | smoke, default full), STUDY_WORK (scratch dir)

Cells (issue in arcadedb-python):
  first_latency   #381  query(...).first() on a tiny and a 256-row result, microseconds (value: median of LIMIT 1)
  ragged_lists    #561  native insert_many of ragged int and float list properties (value: seconds); the control path (a scalar
                        insert_many of the same row count) is timed first in the same process and reported, not scored
  list_columns    #388  insert_columns with a list-of-float column that crosses as one column (value: seconds)
  date32          #316  insert_arrow of 10 columns with l_shipdate as int32 (arms A and Z) or date32 (arm B) (value: wall seconds of 4 calls)
  vector_mem      #348  insert_arrow of a vertex type with a 96-wide float32 vector column, 10 calls (value: peak resident MiB)
  save_small      #245  save() of a saved small vertex, one property changed (value: microseconds per save); controls reported
  save_medium     #245  the same on a medium record (20 properties and a 768-float vector)
  tiny_db_rss     #370  create a database, 1,000 rows, one count, close (value: peak resident MiB)
"""

import json
import os
import resource
import shutil
import sys
import tempfile
import time

SCALE = os.environ.get("STUDY_SCALE", "full")
ARM = os.environ.get("STUDY_ARM", "A")
SMOKE = SCALE == "smoke"


def status():
    d = {}
    with open("/proc/self/status") as f:
        for line in f:
            k, _, v = line.partition(":")
            if k in ("VmRSS", "VmHWM", "RssAnon", "RssFile"):
                d[k] = int(v.split()[0])
    return d


def mib(kib):
    return round(kib / 1024, 2)


def new_db(prefix):
    import arcadedb

    root = os.environ.get("STUDY_WORK") or tempfile.gettempdir()
    os.makedirs(root, exist_ok=True)
    path = tempfile.mkdtemp(prefix=prefix, dir=root)
    return arcadedb.create_database(os.path.join(path, "db")), path


def finish(path, db, out):
    try:
        db.drop()
    except Exception:  # nosec B110 - cleanup only
        pass
    shutil.rmtree(path, ignore_errors=True)
    import arcadedb

    out["backend"] = getattr(arcadedb, "__backend__", "?")
    out["package_version"] = getattr(arcadedb, "__version__", "?")
    out["arm"] = ARM
    out["scale"] = SCALE
    print("\n" + json.dumps(out))  # a log line of the JVM may end without a newline: the JSON is the last line


def cell_first_latency():
    n_rows = 200 if SMOKE else 2000
    calls = 20 if SMOKE else 300
    db, path = new_db("first_")
    db.command("sql", "CREATE DOCUMENT TYPE T")
    with db.transaction():
        for i in range(n_rows):
            db.command("sql", "INSERT INTO T SET i = ?, s = ?, f = ?", i, "x" * 20, i * 0.5)
    for _ in range(5):
        db.query("sql", "SELECT FROM T LIMIT 1").first()
    one, many = [], []
    for _ in range(calls):
        t = time.perf_counter()
        db.query("sql", "SELECT FROM T LIMIT 1").first()
        one.append(time.perf_counter() - t)
        t = time.perf_counter()
        db.query("sql", "SELECT FROM T LIMIT 256").to_list()
        many.append(time.perf_counter() - t)
    one.sort()
    many.sort()
    out = {
        "value": round(one[len(one) // 2] * 1e6, 2),
        "limit256_to_list_us": round(many[len(many) // 2] * 1e6, 2),
        "calls": calls,
    }
    finish(path, db, out)


def cell_ragged_lists():
    import random

    n = 2000 if SMOKE else 50000
    rnd = random.Random(1)
    db, path = new_db("ragged_")
    db.command("sql", "CREATE DOCUMENT TYPE Ctl")
    db.command("sql", "CREATE DOCUMENT TYPE Rag")
    ctl = [{"a": i, "b": i * 0.5, "c": "k%d" % i} for i in range(n)]
    rag = [
        {
            "tok": [rnd.randrange(30000) for _ in range(rnd.randrange(5, 50))],
            "w": [rnd.random() for _ in range(rnd.randrange(5, 50))],
        }
        for _ in range(n)
    ]
    t = time.perf_counter()
    db.insert_many("Ctl", ctl)
    control = time.perf_counter() - t
    t = time.perf_counter()
    db.insert_many("Rag", rag)
    value = time.perf_counter() - t
    out = {"value": round(value, 4), "control_s": round(control, 4), "rows": n}
    finish(path, db, out)


def cell_list_columns():
    import numpy as np

    n = 5000 if SMOKE else 100000
    width = 8
    rnd = np.random.default_rng(1)
    db, path = new_db("listcols_")
    db.command("sql", "CREATE DOCUMENT TYPE W")
    ids = np.arange(n, dtype=np.int64)
    vec = rnd.random((n, width)).astype(np.float64).tolist()
    t = time.perf_counter()
    db.insert_columns("W", {"id": ids, "vec": vec})
    value = time.perf_counter() - t
    count = db.query("sql", "SELECT count(*) AS c FROM W").first().get("c")
    if count != n:
        raise SystemExit("wrong row count %s != %s" % (count, n))
    finish(path, db, {"value": round(value, 4), "rows": n})


def cell_date32():
    import numpy as np
    import pyarrow as pa

    rows = 4096 if SMOKE else 122880
    rnd = np.random.default_rng(1)
    days = rnd.integers(8000, 11000, rows).astype(np.int32)

    def table():
        cols = {"n%d" % k: rnd.random(rows) for k in range(6)}
        cols.update({"s%d" % k: ["v%d" % (j % 50) for j in range(rows)] for k in range(3)})
        names = list(cols)
        arrays = [pa.array(cols[k]) for k in names]
        names.append("l_shipdate")
        arrays.append(pa.array(days, type=pa.date32()) if ARM == "B" else pa.array(days, type=pa.int32()))
        return pa.table(arrays, names=names)

    db, path = new_db("date32_")
    ptype = "DATE" if ARM == "B" else "INTEGER"
    for name in ("Warm", "Main"):
        db.command("sql", "CREATE DOCUMENT TYPE " + name)
        db.command("sql", "CREATE PROPERTY %s.l_shipdate %s" % (name, ptype))
    db.insert_arrow("Warm", table())
    tabs = [table() for _ in range(4)]
    c0 = time.process_time()
    t = time.perf_counter()
    for tab in tabs:
        db.insert_arrow("Main", tab)
    value = time.perf_counter() - t
    cpu = time.process_time() - c0
    count = db.query("sql", "SELECT count(*) AS c FROM Main").first().get("c")
    if count != 4 * rows:
        raise SystemExit("wrong row count %s" % count)
    finish(path, db, {"value": round(value, 4), "cpu_s": round(cpu, 4), "rows": 4 * rows, "ptype": ptype})


def cell_vector_mem():
    import numpy as np
    import pyarrow as pa

    calls, rows, dim = (2, 2000, 96) if SMOKE else (10, 10000, 96)
    rnd = np.random.default_rng(1)
    db, path = new_db("vecmem_")
    db.command("sql", "CREATE VERTEX TYPE V")
    db.command("sql", "CREATE PROPERTY V.id INTEGER")
    db.command("sql", "CREATE PROPERTY V.vec ARRAY_OF_FLOATS")
    t = time.perf_counter()
    for call in range(calls):
        flat = pa.array(rnd.random(rows * dim).astype(np.float32))
        vec = pa.FixedSizeListArray.from_arrays(flat, dim)
        ids = pa.array(np.arange(call * rows, (call + 1) * rows, dtype=np.int32))
        db.insert_arrow("V", pa.table([ids, vec], names=["id", "vec"]))
    seconds = time.perf_counter() - t
    out = {"seconds": round(seconds, 3), "rows": calls * rows}
    try:  # the JVM build only: the heap after a collection, what the JVM holds, direct buffers
        import jpype

        if jpype.isJVMStarted():
            rt = jpype.JClass("java.lang.Runtime").getRuntime()
            rt.gc()
            out["heap_used_mib"] = mib(int(rt.totalMemory() - rt.freeMemory()) // 1024)
            out["heap_committed_mib"] = mib(int(rt.totalMemory()) // 1024)
            mx = jpype.JClass("java.lang.management.ManagementFactory")
            pools = mx.getPlatformMXBeans(jpype.JClass("java.lang.management.BufferPoolMXBean"))
            out["direct_mib"] = mib(sum(int(p.getMemoryUsed()) for p in pools) // 1024)
    except Exception as e:  # nosec B110 - information only
        out["jvm_probe_error"] = str(e)[:80]
    st = status()
    out.update({"value": mib(st["VmHWM"]), "rss_anon_mib": mib(st["RssAnon"]), "rss_file_mib": mib(st["RssFile"])})
    finish(path, db, out)


def cell_tiny_db_rss():
    db, path = new_db("tiny_")
    db.command("sql", "CREATE VERTEX TYPE T")
    db.command("sql", "CREATE PROPERTY T.k INTEGER")
    with db.transaction():
        for i in range(1000):
            db.command("sql", "INSERT INTO T SET k = ?, v = ?", i, "x" * 100)
    n = db.query("sql", "SELECT count(*) AS n FROM T").to_list()[0]["n"]
    st = status()
    out = {
        "value": mib(st["VmHWM"]),
        "rss_anon_mib": mib(st["RssAnon"]),
        "rss_file_mib": mib(st["RssFile"]),
        "rows": n,
        "ru_maxrss_mib": mib(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
    }
    finish(path, db, out)


def cell_save_changed(shape):
    """#245: save() of a saved record with one property changed (value: microseconds per save, median of 5 blocks of calls).
    shape small: vertex P (id, n), set("n"); shape medium: document M (20 properties and a 768-float vector), set("name").
    The UPDATE's parameter map is probed untimed first: arms A and Z must carry every value, arm B exactly the changed one, else the run fails.
    Controls timed in the same process and reported, not scored: save() of a NEW small record, and a point read."""
    import gc

    from arcadedb._native import database as dbmod

    k = 200 if SMOKE else 1000
    calls = 400 if SMOKE else 4000
    dim = 768
    db, path = new_db("save_")
    db.command("sql", "CREATE VERTEX TYPE P")
    db.command("sql", "CREATE PROPERTY P.id INTEGER")
    db.command("sql", "CREATE PROPERTY P.n INTEGER")
    db.command("sql", "CREATE INDEX ON P (id) UNIQUE")
    db.command("sql", "CREATE DOCUMENT TYPE I")
    db.command("sql", "CREATE DOCUMENT TYPE M")
    db.command("sql", "CREATE PROPERTY M.id INTEGER")
    db.command("sql", "CREATE PROPERTY M.vec ARRAY_OF_FLOATS")
    db.command("sql", "CREATE INDEX ON M (id) UNIQUE")

    def vec_of(i):
        return [((i * 7 + j) % 64) * 0.25 for j in range(dim)]  # exact in float32: a saved vector is stored as sent

    def medium_row(i):
        r = {"id": i, "name": "n%d-%s" % (i, "x" * (i % 17))}
        for j in range(5):
            r["i%d" % j] = (i * (j + 3)) % 100003
            r["d%d" % j] = ((i * (j + 7)) % 10007) / 7.0
            r["s%d" % j] = "s%d-%d-%s" % (j, i % 997, "y" * ((i + j) % 12))
        for j in range(3):
            r["b%d" % j] = bool((i >> j) & 1)
        r["vec"] = vec_of(i)
        return r

    with db.transaction():
        p_rids = [str(db.command("sql", "CREATE VERTEX P SET id = ?, n = 0", [i]).first().get_rid()) for i in range(k)]
    db.insert_many("M", [medium_row(i) for i in range(k)])
    m_rids = [str(r.get_rid()) for r in db.query("sql", "SELECT FROM M ORDER BY id")]
    if len(m_rids) != k:
        raise SystemExit("setup: %d medium records, wanted %d" % (len(m_rids), k))
    rids = p_rids if shape == "small" else m_rids
    prop = "n" if shape == "small" else "name"

    seen = []
    real_exec = dbmod.NativeDatabase._exec

    def rec_exec(self, flags, prefix, language, command, args):
        if command.startswith("UPDATE") and args:
            seen.append(sorted(args[0]["row"]))
        return real_exec(self, flags, prefix, language, command, args)

    dbmod.NativeDatabase._exec = rec_exec
    try:
        with db.transaction():
            rec = db.lookup_by_rid(rids[k - 1]).modify()
            rec.set(prop, -1 if shape == "small" else "probe")
            rec.save()
    finally:
        dbmod.NativeDatabase._exec = real_exec
    if len(seen) != 1:
        raise SystemExit("probe: %d UPDATE statements, wanted 1" % len(seen))
    keys = seen[0]
    if ARM == "B" and keys != [prop]:
        raise SystemExit("probe: arm B carried %s, wanted [%r]" % (keys, prop))
    if ARM != "B" and not (len(keys) >= (2 if shape == "small" else 21) and prop in keys):
        raise SystemExit("probe: arm %s carried %s, wanted every value" % (ARM, keys))

    def timed(fn):
        """Median of 5 blocks of calls, microseconds per call; begin() before and commit() after every 100 calls."""
        for c in range(max(100, calls // 20 // 100 * 100)):  # a multiple of 100: every transaction of the warm-up is committed
            if c % 100 == 0:
                db.begin()
            fn(c)
            if c % 100 == 99:
                db.commit()
        blocks = []
        gc.collect()
        gc.disable()
        c = 0
        for _ in range(5):
            t = time.perf_counter()
            for _ in range(calls // 5):
                if c % 100 == 0:
                    db.begin()
                fn(c)
                c += 1
                if c % 100 == 0:
                    db.commit()
            blocks.append((time.perf_counter() - t) / (calls // 5) * 1e6)
        if c % 100:
            db.commit()
        gc.enable()
        blocks.sort()
        return blocks[2]

    def f_save(c):
        r = db.lookup_by_rid(rids[c % k]).modify()
        r.set(prop, c if shape == "small" else "sv%d" % c)
        r.save()

    def f_insert(c):
        d = db.new_document("I")
        d.set("id", c)
        d.set("name", "n%d" % c)
        d.save()

    def f_read(c):
        db.query("sql", "SELECT FROM P WHERE id = ?", c % k).first()

    out = {"value": round(timed(f_save), 3), "probe_keys": len(keys)}
    out["control_insert_us"] = round(timed(f_insert), 3)
    out["control_read_us"] = round(timed(f_read), 3)
    finish(path, db, out)


CELLS = {
    "first_latency": cell_first_latency,
    "ragged_lists": cell_ragged_lists,
    "list_columns": cell_list_columns,
    "date32": cell_date32,
    "vector_mem": cell_vector_mem,
    "tiny_db_rss": cell_tiny_db_rss,
    "save_small": lambda: cell_save_changed("small"),
    "save_medium": lambda: cell_save_changed("medium"),
}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in CELLS:
        sys.exit("usage: study.py CELL, one of " + ", ".join(CELLS))
    CELLS[sys.argv[1]]()
