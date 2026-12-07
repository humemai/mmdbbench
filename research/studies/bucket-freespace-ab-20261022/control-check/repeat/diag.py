#!/usr/bin/env python3
"""REMOVE WHEN: the bucket-freespace-ab study is finished. diag.py ARM FRAC [PRE]: UNTIMED. Per-10,000-row chunk placement of a reinsert into a type with 30% holes. PRE=0.3 first runs a 0.3N fill/delete/reinsert in ANOTHER type of the same database (the order control_check.py used). Prints `DG` lines."""
import os, sys, glob, shutil, tempfile, collections
ARM = sys.argv[1]; FR = float(sys.argv[2]); PRE = os.environ.get("PRE", "")
N = 400_000; MAXREC = 2048
WORK = os.path.expanduser("~/build-scratch/bucket-freespace-ab-work"); os.makedirs(WORK, exist_ok=True)
d = tempfile.mkdtemp(prefix="bfdg-", dir=WORK); db = None
def dg(k, v): print(f"DG arm={ARM} frac={FR} pre={PRE or '-'} {k}={v}", flush=True)
try:
    from arcadedb_embedded.jvm import start_jvm
    start_jvm(heap_size="4g")
    import arcadedb_embedded as adb
    db = adb.create_database(os.path.join(d, "db"))
    def cmd(sql):
        r = db.command("sql", sql)
        if r is not None: r.close()
    def docs(n, off): return [{"a": off + i, "b": (off + i) * 7, "c": "", "d": (off + i) % 1000} for i in range(n)]
    def pages_of(t, lo, hi):
        out = {}
        for r in db.query("sql", f"SELECT a, @rid AS rid FROM {t} WHERE a >= {lo} AND a < {hi}").to_list():
            out[int(r["a"])] = int(str(r["rid"]).lstrip("#").split(":")[1]) // MAXREC
        return out
    def run(t, frac, report):
        cmd(f"CREATE DOCUMENT TYPE {t} BUCKETS 1"); db.insert_many(t, docs(N, 0))
        with db.transaction(): cmd(f"DELETE FROM {t} WHERE a % 10 < 3")
        import time
        if os.environ.get("SLEEP"): time.sleep(float(os.environ["SLEEP"]))
        if os.environ.get("SCAN"): dg("scan_rows", len(db.query("sql", f"SELECT a, @rid AS rid FROM {t}").to_list()))
        n = int(N * frac); db.insert_many(t, docs(n, N))
        try:
            b = db.java_db.getSchema().getType(t).getBuckets(False).get(0) if hasattr(db, "java_db") else db._java_db.getSchema().getType(t).getBuckets(False).get(0)
            import jpype
            def priv(name):
                m = jpype.JClass("java.lang.Class")@None if False else None
            cls = b.getClass()
            for nm in ("getGatherScanCountForTesting", "getGatherPagesReadForTesting", "getListedFreeSpacePagesForTesting"):
                try:
                    m = cls.getDeclaredMethod(nm); m.setAccessible(True); v = m.invoke(b)
                    dg(nm, len(v) if nm.startswith("getListed") else int(v))
                except Exception as e: dg(nm, "n/a " + type(e).__name__)
        except Exception as e: dg("reflect", repr(e))
        if not report: return
        dg("env", f"SLEEP={os.environ.get('SLEEP','')} SCAN={os.environ.get('SCAN','')}")
        pg = pages_of(t, N, N + n); old_pages = 200
        allp = collections.Counter(int(str(r["rid"]).lstrip("#").split(":")[1]) // MAXREC for r in db.query("sql", f"SELECT @rid AS rid FROM {t}").to_list())
        for c in range(0, n, 10000):
            ps = [pg[N + i] for i in range(c, min(n, c + 10000))]
            new = sum(1 for p in ps if p >= old_pages); runs = 1 + sum(1 for i in range(1, len(ps)) if ps[i] != ps[i - 1])
            dg(f"chunk{c // 10000}", f"rows={len(ps)} on_new={new} distinct_pages={len(set(ps))} min={min(ps)} max={max(ps)} runs={runs} first_new_at={next((i for i, p in enumerate(ps) if p >= old_pages), -1)}")
        # old pages that still hold deleted-slot room: live rows per old page below the original per-page count
        dg("old_pages_below_1980_live", sum(1 for p in range(old_pages) if allp[p] < 1980)); dg("pages_total", max(allp) + 1)
        dg("old_rows_total", n and sum(1 for p in pg.values() if p < old_pages)); dg("old_pages_with_2048", sum(1 for p in range(old_pages) if allp[p] >= 2048))
        dg("old_live_rows_min_median_max", f"{min(allp[p] for p in range(old_pages))} {sorted(allp[p] for p in range(old_pages))[100]} {max(allp[p] for p in range(old_pages))}")
    if PRE: run("TPRE", float(PRE), False)
    run("T1", FR, True)
    print("DG DONE", flush=True)
finally:
    try:
        if db is not None: db.close()
    except Exception: pass
    shutil.rmtree(d, ignore_errors=True)
