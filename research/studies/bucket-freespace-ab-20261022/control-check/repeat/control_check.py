#!/usr/bin/env python3
"""REMOVE WHEN: the bucket-freespace-ab study is finished. control_check.py ARM: UNTIMED. Where do the rows of the probe's `reinsert_tiny` phase land (old pages = holes, or new pages)?
Same sizes as probe.py: N=400,000 tiny rows in a 1-bucket type, DELETE a % 10 < 3, insert_many 0.3*N. Extra: a second type with a 0.1*N reinsert (fewer rows than holes). SQL only (SELECT @rid).
RID position -> page: position // MAXREC, MAXREC = the bucket's getMaxRecordsInPage() (2048; a first-gap guess gave 151552 and was wrong: pages are filled to 2048 records first); cross-checked against the engine's getTotalPages(). Prints `CC key=value` lines."""
import os, sys, glob, hashlib, shutil, tempfile, collections
ARM = sys.argv[1]; assert ARM in ("A", "B", "M")
N = 400_000 // max(1, int(os.environ.get("SCALE", "1")))
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/bucket-freespace-ab-work")); os.makedirs(WORK, exist_ok=True)
d = tempfile.mkdtemp(prefix="bfcc-", dir=WORK); db = None
def cc(k, v): print(f"CC arm={ARM} {k}={v}", flush=True)
try:
    from arcadedb_embedded.jvm import start_jvm
    start_jvm(heap_size="4g")
    import jpype, arcadedb_embedded as adb
    jar = glob.glob(os.path.join(os.path.dirname(adb.__file__), "jars", "arcadedb-engine-*.jar"))[0]
    sha = hashlib.sha256(open(jar, "rb").read()).hexdigest(); want = os.environ.get("PROBE_EXPECT_ENGINE_SHA", "")
    assert not want or sha == want, f"engine jar {sha} is not the pinned {want}"
    try: jpype.JClass("com.arcadedb.engine.MutablePage").class_.getDeclaredField("packedScanEnd"); fix = True
    except Exception: fix = False
    assert ARM == "M" or fix == (ARM == "B"), f"arm {ARM} has_packedScanEnd={fix}"
    cc("engine_sha256", sha[:16]); cc("has_packedScanEnd", fix)
    db = adb.create_database(os.path.join(d, "db"))
    def cmd(sql):
        r = db.command("sql", sql)
        if r is not None: r.close()
    def rows(t):  # {a: (cluster, position)} for every live row
        out = {}
        for r in db.query("sql", f"SELECT a, @rid AS rid FROM {t}").to_list():
            s = str(r["rid"]).lstrip("#"); c, p = s.split(":"); out[int(r["a"])] = (int(c), int(p))
        return out
    def docs(n, off): return [{"a": off + i, "b": (off + i) * 7, "c": "x" * 0, "d": (off + i) % 1000} for i in range(n)]
    def jb(t):  # diagnostic only (not SQL): the engine's own page counters for the type's single bucket
        b = db.java_db.getSchema().getType(t).getBuckets(False).get(0) if hasattr(db, "java_db") else db._java_db.getSchema().getType(t).getBuckets(False).get(0)
        return b
    def jpages(t, tag, stage):
        b = jb(t); cc(f"{tag}.{stage}.engine_total_pages", int(b.getTotalPages())); cc(f"{tag}.{stage}.engine_page_size", int(b.getPageSize()))
        for m in ("getMaxRecordsInPage", "getMaxRecordsPerPage"):
            if hasattr(b, m): cc(f"{tag}.{stage}.engine_{m}", int(getattr(b, m)()))
    maxrec = None
    for tag, frac in [("f" + x.replace(".", "_"), float(x)) for x in os.environ.get("FRACS", "0.1").split(",")]:
        t = "T" + tag; cmd(f"CREATE DOCUMENT TYPE {t} BUCKETS 1")
        db.insert_many(t, docs(N, 0))
        r0 = rows(t); assert len(r0) == N; jpages(t, tag, "fill")
        pos = sorted(p for _, p in r0.values()); assert len({c for c, _ in r0.values()}) == 1
        if maxrec is None:
            maxrec = int(jb(t).getMaxRecordsInPage()); cc("maxrec_engine", maxrec); cc("min_max_position", f"{pos[0]}..{pos[-1]}")
        pg = lambda p: p // maxrec
        pages0 = collections.Counter(pg(p) for p in pos); npages0 = max(pages0) + 1
        cc(f"{tag}.pages_after_fill", npages0); cc(f"{tag}.rows_per_page_median", sorted(pages0.values())[len(pages0) // 2])
        gone = [i for i in range(N) if i % 10 < 3]
        with db.transaction(): cmd(f"DELETE FROM {t} WHERE a % 10 < 3")
        jpages(t, tag, "delete"); r1 = rows(t); assert len(r1) == N - len(gone)
        pages1 = collections.Counter(pg(p) for _, p in r1.values())
        cc(f"{tag}.pages_with_live_rows_after_delete", len(pages1)); cc(f"{tag}.max_page_after_delete_plus1", max(pages1) + 1)
        holes_pos = {r0[i][1] for i in gone}
        nmore = int(N * frac); db.insert_many(t, docs(nmore, N))
        jpages(t, tag, "reinsert"); r2 = rows(t); assert len(r2) == N - len(gone) + nmore
        new = [r2[N + i] for i in range(nmore)]
        assert all(c == r0[0][0] for c, _ in new)
        newpos = [p for _, p in new]; newpg = [pg(p) for p in newpos]
        old = sum(1 for g in newpg if g < npages0); same_slot = sum(1 for p in newpos if p in holes_pos)
        pages2 = collections.Counter(pg(p) for _, p in r2.values())
        cc(f"{tag}.rows_deleted", len(gone)); cc(f"{tag}.rows_reinserted", nmore)
        cc(f"{tag}.reinserted_on_old_pages", old); cc(f"{tag}.reinserted_on_new_pages", nmore - old)
        cc(f"{tag}.frac_old_pages", f"{old / nmore:.6f}"); cc(f"{tag}.frac_new_pages", f"{(nmore - old) / nmore:.6f}")
        cc(f"{tag}.reinserted_in_deleted_slot_positions", same_slot); cc(f"{tag}.frac_deleted_slot", f"{same_slot / nmore:.6f}")
        cc(f"{tag}.pages_after_reinsert", max(pages2) + 1); cc(f"{tag}.pages_after_reinsert_matches_engine", max(pages2) + 1 == int(jb(t).getTotalPages())); cc(f"{tag}.pages_with_live_rows_after_reinsert", len(pages2))
        cc(f"{tag}.new_pages_used", len({g for g in newpg if g >= npages0}))
        cc(f"{tag}.old_pages_touched", len({g for g in newpg if g < npages0})); cc(f"{tag}.old_pages_total", npages0)
        cc(f"{tag}.rows_per_new_page_median", sorted(collections.Counter(g for g in newpg if g >= npages0).values() or [0])[len({g for g in newpg if g >= npages0}) // 2])
    r = db.command("sql", "CHECK DATABASE").to_list()[0]; cc("check_database_totalErrors", int(r["totalErrors"]))
    print("CC DONE", flush=True)
finally:
    try:
        if db is not None: db.close()
    except Exception: pass
    shutil.rmtree(d, ignore_errors=True)
