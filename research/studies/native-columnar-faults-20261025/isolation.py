"""Does a reader scan see PART of a concurrent multi-page commit, and does the isolation level change it? (probe follow-up of case 4, 2026-10-25)

  ENGINE=native|jvm  python isolation.py --iso none|rc|rr --scan ids|count --writer insert_many|sql --total N --chunk C --readers R --reps K --out FILE

One writer commits chunks of C rows (one transaction per chunk) while R reader threads scan the type on the same Database. Every committed
state holds a whole number of chunks, so a scan that returns m rows with m % C != 0 saw part of a commit.
  --iso none  the scan runs on its own, outside any transaction (case 4 of the probe)
  --iso rc    the scan runs in a transaction begun with BEGIN ISOLATION READ_COMMITTED
  --iso rr    the scan runs in a transaction begun with BEGIN ISOLATION REPEATABLE_READ
  (rc and rr first run a pre-flight on the unit's database: a Counter row is read, another thread commits an UPDATE, it is read again in the same
  transaction; the second read must differ at rc and be equal at rr, else the unit is VOID: the level asked for is not the level in effect)
  --scan ids  SELECT id FROM T (the ids must also be the contiguous 0..m-1)      --scan count  SELECT count(*) FROM T
ENGINE=native is the arcadedb_native wheel of the probe env, ENGINE=jvm the arcadedb_embedded (JVM) wheel. No bulk-load API is needed for the effect:
--writer sql commits C plain INSERT statements per transaction.
"""
import argparse, collections, json, math, os, random, shutil, sys, threading, time

ENGINE = os.environ.get("ENGINE", "native")
assert ENGINE in ("native", "jvm"), ENGINE
if ENGINE == "native":
    os.environ.setdefault("ARCADEDB_NATIVE_ISOLATE_ARGS", "-Xmx2g")
    import arcadedb_native as ab
else:
    os.environ.setdefault("ARCADEDB_JVM_ARGS", "-Xmx2g")
    import arcadedb_embedded as ab

WORK = os.environ.get("PROBE_WORK", os.path.expanduser("~/build-scratch/isolation-probe-20261025/work"))
DIM = 8
LEVEL = {"rc": "READ_COMMITTED", "rr": "REPEATABLE_READ"}


def L(*a):
    sys.stdout.write("\n" + " ".join(str(x) for x in a) + "\n"); sys.stdout.flush()


def make_schema(db):
    for stmt in ("CREATE DOCUMENT TYPE T", "CREATE PROPERTY T.id INTEGER", "CREATE PROPERTY T.grp INTEGER", "CREATE PROPERTY T.val DOUBLE",
                 "CREATE PROPERTY T.cat STRING", "CREATE PROPERTY T.txt STRING", "CREATE PROPERTY T.flag BOOLEAN",
                 "CREATE PROPERTY T.vec ARRAY_OF_FLOATS", "CREATE INDEX ON T (id) UNIQUE"):
        db.command("sql", stmt)


def preflight(db, level):
    """(first, second) read of the Counter row in one transaction at this level, with a commit from another thread in between."""
    db.command("sql", "CREATE DOCUMENT TYPE Counter")
    with db.transaction():
        db.command("sql", "INSERT INTO Counter SET v = 1")
    db.command("sql", f"BEGIN ISOLATION {level}")
    try:
        first = db.query("sql", "SELECT v FROM Counter").first().get("v")

        def bump():
            with db.transaction():
                db.command("sql", "UPDATE Counter SET v = v + 1")

        w = threading.Thread(target=bump); w.start(); w.join()
        second = db.query("sql", "SELECT v FROM Counter").first().get("v")
    finally:
        db.commit()
    return first, second


def row(i):
    return {"id": i, "grp": i % 1000, "val": (i * 37 % 10007) / 7.0, "cat": "c%d" % (i % 20),
            "txt": "row-%d-%s%s" % (i, "x" * (i % 24), "é漢" if i % 5 == 0 else ""), "flag": i % 3 == 0,
            "vec": [math.sin(i * 0.001 + j) for j in range(DIM)]}


INSERT_SQL = "INSERT INTO T SET id = ?, grp = ?, val = ?, cat = ?, txt = ?, flag = ?, vec = ?"


def write_chunk(db, writer, lo, hi, C):
    rows = [row(i) for i in range(lo, hi)]
    if writer == "insert_many":
        db.insert_many("T", rows, commit_every=C)
    else:
        with db.transaction():
            for r in rows:
                db.command("sql", INSERT_SQL, r["id"], r["grp"], r["val"], r["cat"], r["txt"], r["flag"], r["vec"])


def one_rep(a, rep):
    d = f"{WORK}/iso-{ENGINE}-{a.iso}-{os.getpid()}-{rep}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    db = ab.create_database(d + "/db"); make_schema(db)
    try:
        buckets = len(db.query("sql", "SELECT buckets FROM schema:types WHERE name = 'T'").to_list()[0]["buckets"])
    except Exception:
        buckets = None
    if a.iso != "none":
        agg_pre = preflight(db, LEVEL[a.iso])
    else:
        agg_pre = None
    C, N = a.chunk, a.total
    st = {"allowed": 0, "required": 0}
    stop = threading.Event(); lock = threading.Lock()
    agg = {"scans": 0, "partial_chunk": 0, "noncontiguous": 0, "regressed": 0, "uncommitted_visible": 0, "committed_invisible": 0, "errors": [],
           "preflight": agg_pre, "partial_m": collections.Counter(), "distinct_m": set(), "buckets": buckets}
    sql = "SELECT id FROM T" if a.scan == "ids" else "SELECT count(*) AS c FROM T"

    def scan():
        if a.iso != "none":
            db.command("sql", "BEGIN ISOLATION " + LEVEL[a.iso])
        try:
            rs = db.query("sql", sql).to_list()
        finally:
            if a.iso != "none":
                db.rollback()
        if a.scan == "ids":
            return [r["id"] for r in rs]
        return int(rs[0]["c"])

    def reader():
        last = 0
        while not stop.is_set():
            try:
                lo = st["required"]
                res = scan()
                hi = st["allowed"]
                if a.scan == "ids":
                    ids = res; m = len(ids)
                    contiguous = (not m) or (min(ids) == 0 and max(ids) == m - 1 and len(set(ids)) == m)
                else:
                    m = res; contiguous = True
                with lock:
                    agg["scans"] += 1; agg["distinct_m"].add(m)
                    if m % C: agg["partial_chunk"] += 1; agg["partial_m"][m] += 1
                    if not contiguous: agg["noncontiguous"] += 1
                    if m < last: agg["regressed"] += 1
                    if a.writer_shape == "calls":
                        if m > hi: agg["uncommitted_visible"] += 1
                        if m < lo: agg["committed_invisible"] += 1
                last = max(last, m)
            except Exception as e:
                with lock:
                    if len(agg["errors"]) < 3: agg["errors"].append(f"{type(e).__name__}: {str(e)[:200]}")

    ths = [threading.Thread(target=reader, daemon=True) for _ in range(a.readers)]
    for t in ths: t.start()
    time.sleep(0.2)
    err = None
    try:
        for k in range(N // C):
            st["allowed"] = (k + 1) * C
            write_chunk(db, a.writer, k * C, (k + 1) * C, C)
            st["required"] = (k + 1) * C
    except Exception as e:
        err = f"{type(e).__name__}: {str(e)[:200]}"
    time.sleep(0.3); stop.set()
    for t in ths: t.join()
    final = db.query("sql", "SELECT count(*) AS c FROM T").to_list()[0]["c"]
    db.close(); shutil.rmtree(d, ignore_errors=True)
    agg["distinct_m"] = len(agg["distinct_m"]); agg.update(writer_error=err, final_count=final)
    return agg


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ("iso", "scan", "writer", "out"): ap.add_argument("--" + k, required=True)
    for k in ("total", "chunk", "readers", "reps"): ap.add_argument("--" + k, type=int, required=True)
    a = ap.parse_args(); a.writer_shape = "calls"
    reps = [one_rep(a, i) for i in range(a.reps)]
    keys = ("scans", "partial_chunk", "noncontiguous", "regressed", "uncommitted_visible", "committed_invisible")
    s = {k: sum(r[k] for r in reps) for k in keys}
    pm = collections.Counter(); pre = [r["preflight"] for r in reps]
    for r in reps: pm.update(r["partial_m"])
    s.update(per_rep_partial=[r["partial_chunk"] for r in reps], per_rep_scans=[r["scans"] for r in reps], buckets=reps[0]["buckets"],
             preflight=pre, partial_m_top=pm.most_common(8), errors=[e for r in reps for e in r["errors"]][:3],
             writer_errors=[r["writer_error"] for r in reps if r["writer_error"]], final_count_ok=all(r["final_count"] == a.total for r in reps),
             distinct_m_min=min(r["distinct_m"] for r in reps))
    void = []
    if a.iso == "rr" and not all(p and p[0] == p[1] for p in pre): void.append(f"REPEATABLE_READ did not repeat the pre-flight read: {pre}")
    if a.iso == "rc" and not all(p and p[0] != p[1] for p in pre): void.append(f"READ_COMMITTED did not see the pre-flight commit: {pre}")
    if s["distinct_m_min"] < 3: void.append(f"readers saw only {s['distinct_m_min']} distinct visible sizes in a rep")
    if s["errors"] or s["writer_errors"] or not s["final_count_ok"]: void.append("reader/writer error or wrong final count")
    res = {"engine": ENGINE, "wheel": ab.__version__, "iso": a.iso, "scan": a.scan, "writer": a.writer, "total": a.total, "chunk": a.chunk, "readers": a.readers,
           "reps": a.reps, "status": "VOID" if void else "OK", "void": void, "summary": s}
    tmp = a.out + ".new"; json.dump(res, open(tmp, "w"), indent=1, default=str); os.replace(tmp, a.out)
    L("UNIT " + json.dumps({k: res[k] for k in ("engine", "wheel", "iso", "scan", "writer", "status", "void")} | {"summary": s}, default=str))
