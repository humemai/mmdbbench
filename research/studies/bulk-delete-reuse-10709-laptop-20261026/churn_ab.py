#!/usr/bin/env python3
"""REMOVE WHEN: the bulk-delete-reuse-10709-laptop study is finished. churn_ab.py WL ARM: ONE fresh process, one churn run, on the pinned wheel WL (native | jvm; the tree on PYTHONPATH imports as `arcadedb`).
ArcadeData/arcadedb#10709: after a bulk delete, inserts open NEW pages while pages with room are unlisted until the 5 s gather throttle expires. What does that cost a churn workload through the bindings?
Workload (agent-memory pattern): type D with N documents (id, grp INTEGER; val DOUBLE; cat, txt STRING; vec ARRAY_OF_FLOATS 32 x float32; die INTEGER), UNIQUE index on id, loaded by insert_many (setup, not scored).
Then CYCLES cycles: DELETE FROM D WHERE die = c (a random half of the live documents: the plan below fixes, with seed 7, which cycle deletes which document), then insert_many of N/2 NEW documents (new ids).
  ARM A = the reload starts right after the delete (the first 100,000-row slice is built BEFORE the delete, so no building time sits in the gap); ARM Z = A again (the A/A control);
  ARM B = A with time.sleep(6.0) between the delete (and its count check) and the reload (the 5 s throttle has expired; the pause is not in any timed figure);
  ARM C = A with the maintenance statement `COMPACT INDEX *` between the delete and the reload (the only SQL statement that releases pages: it releases INDEX pages, not bucket pages; it is timed as maint_cN_s, not in the reload).
Timed figure per cycle: reload_cN_s = the sum of the time inside db.insert_many (row building excluded); reloadwall_cN_s = the reload loop's wall clock with the row building of slices 2.. included (reported).
File sizes (deterministic, not timed): after each cycle, once the files have stopped growing: bytes_total_cN (all files of the database directory except *.wal), bytes_bucket_cN (the .bucket files of type D), pages_bucket_cN (bucket bytes / page size from the file name);
cycle 0 = after the setup load. Free pages are not observable through the bindings (no API or statement reports them): the page count is the observable part.
Peak RSS: VmHWM reset (clear_refs) before each cycle's delete, read after its reload. CHECK ok only if: backend matches WL; after every delete count == N - N/2; after every reload count == N and no document with die <= c is left;
at the end all N live documents have die == CYCLES+1, a stored record of the last cycle reads back (cat, txt, vec), and a deleted id is gone.
Env: BENCH_WORK (database root, required), DOCS_N (default 1000000), CYCLES (default 5)."""
import os, shutil, sys, time
import numpy as np
import arcadedb as a
WL, ARM = sys.argv[1], sys.argv[2]
assert WL in ("native", "jvm") and ARM in ("A", "B", "C", "Z")
pc = time.perf_counter
N = int(os.environ.get("DOCS_N", 1_000_000)); H = N // 2; CYCLES = int(os.environ.get("CYCLES", 5)); DIM = 32; SLICE = 100_000
NAMES = ["id", "grp", "val", "cat", "txt", "vec", "die"]
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True)
path = os.path.join(root, f"churn_{WL}_{ARM}"); shutil.rmtree(path, ignore_errors=True)
def res(name, v, unit): print(f"\nRESULT {name} {v:.12g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():  # Linux >= 4.0: writing 5 to clear_refs resets the peak RSS (VmHWM) to the current RSS
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
def heap_facts():  # (max heap MiB, GC names, ok): jvm = what the JVM got; native = the explicit -Xmx the run passed
    if WL == "jvm":
        try:
            import jpype
            mx = int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
            return mx, [str(g.getName()) for g in jpype.JClass("java.lang.management.ManagementFactory").getGarbageCollectorMXBeans()]
        except Exception as e: return None, ["?" + type(e).__name__]
    for t in os.environ.get("ARCADEDB_NATIVE_ISOLATE_ARGS", "").split():
        if t.startswith("-Xmx") and t.endswith("m"): return float(t[4:-1]), ["native"]
    return None, ["native?"]
def cmd(sql):
    r = db.command("sql", sql)
    try: r.close()
    except Exception: pass
def count(where=""): return db.query("sql", "SELECT count(*) AS c FROM D" + where).to_list()[0]["c"]
def sizes():
    tot = bucket = pages = nb = 0; ext = {}
    for dp, _, fn in os.walk(path):
        for f in fn:
            try: s = os.stat(os.path.join(dp, f)).st_size
            except OSError: continue
            e = f.rsplit(".", 1)[-1]; ext[e] = ext.get(e, 0) + s
            if e == "wal": continue
            tot += s
            if f.startswith("D_") and e == "bucket":
                bucket += s; nb += 1
                try: ps = int(f.split(".")[2])
                except Exception: ps = 65536
                pages += s // ps
    return tot, bucket, pages, ext, nb
def settled():  # the page flusher is asynchronous: wait until two reads 0.7 s apart agree (cap 30 s)
    prev, t_end = None, time.time() + 30
    while True:
        cur = sizes()
        if (prev is not None and cur[:3] == prev[:3]) or time.time() > t_end: return cur
        prev = cur; time.sleep(0.7)
# the deletion plan: die[id] = the cycle that deletes the document (CYCLES+1 = never). Cycle c deletes a random H of the N live documents (seed 7); the N/2 documents loaded in cycle c are live from cycle c+1 on.
rng = np.random.default_rng(7); die = np.full(N + CYCLES * H, CYCLES + 1, dtype=np.int64); alive = np.arange(N, dtype=np.int64)
for c in range(1, CYCLES + 1):
    mask = np.zeros(alive.size, dtype=bool); mask[rng.choice(alive.size, size=H, replace=False)] = True
    die[alive[mask]] = c
    alive = np.concatenate([alive[~mask], np.arange(N + (c - 1) * H, N + c * H, dtype=np.int64)])
assert alive.size == N and int((die == CYCLES + 1).sum()) == N
def vec_of(lo, n): return np.random.default_rng([7, lo]).standard_normal((n, DIM), dtype=np.float32)
def rows(lo, hi):
    ids = np.arange(lo, hi, dtype=np.int64); n = hi - lo
    cols = [ids.tolist(), (ids % 1000).tolist(), ((ids * 37 % 10007) / 7.0).tolist(), ["c%d" % (k % 20) for k in range(lo, hi)],
            ["row-%d-%s" % (k, "x" * (k % 24)) for k in range(lo, hi)], vec_of(lo, n).tolist(), die[lo:hi].tolist()]
    return [dict(zip(NAMES, r)) for r in zip(*cols)]
db = a.create_database(path)
heap_mib, gcs = heap_facts()
okb = a.__backend__ == ("jvm" if WL == "jvm" else "native") and heap_mib is not None and (WL != "jvm" or any(n.startswith("G1") for n in gcs))
cmd("CREATE DOCUMENT TYPE D")
for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("vec", "ARRAY_OF_FLOATS"), ("die", "INTEGER")):
    cmd(f"CREATE PROPERTY D.{p} {ty}")
cmd("CREATE INDEX ON D (id) UNIQUE")
t = pc()
for lo in range(0, N, SLICE): db.insert_many("D", rows(lo, min(N, lo + SLICE)))
setup = pc() - t
ok = okb and count() == N
tot0, bk0, pg0, ext0, nb0 = settled()
res("setup_load_s", setup, "s"); res("bytes_total_c0", tot0, "B"); res("bytes_bucket_c0", bk0, "B"); res("pages_bucket_c0", pg0, "pages")
rel, relw, dele, maint, rss = [], [], [], [], []
for c in range(1, CYCLES + 1):
    lo = N + (c - 1) * H; hi = lo + H
    first = rows(lo, min(hi, lo + SLICE))                      # built before the delete: the reload of arm A starts at once
    reset_hwm()
    t = pc(); db.begin(); cmd(f"DELETE FROM D WHERE die = {c}"); db.commit(); dele.append(pc() - t)
    ok = ok and count() == N - H
    m = 0.0
    if ARM == "C": t = pc(); cmd("COMPACT INDEX *"); m = pc() - t
    maint.append(m)
    if ARM == "B": time.sleep(6.0)
    ins = 0.0; w0 = pc(); s = lo
    while s < hi:
        e = min(hi, s + SLICE); rw = first if s == lo else rows(s, e)
        t1 = pc(); db.insert_many("D", rw); ins += pc() - t1; s = e
    rel.append(ins); relw.append(pc() - w0); rss.append(vm("VmHWM"))
    ok = ok and count() == N and count(f" WHERE die <= {c}") == 0
    tot, bk, pg, ext, nb = settled()
    res(f"reload_c{c}_s", rel[-1], "s"); res(f"reloadwall_c{c}_s", relw[-1], "s"); res(f"delete_c{c}_s", dele[-1], "s"); res(f"maint_c{c}_s", m, "s"); res(f"rss_c{c}_mib", rss[-1], "MiB")
    res(f"bytes_total_c{c}", tot, "B"); res(f"bytes_bucket_c{c}", bk, "B"); res(f"pages_bucket_c{c}", pg, "pages")
last = N + CYCLES * H - 1; lo5 = N + (CYCLES - 1) * H; sl = lo5 + ((last - lo5) // SLICE) * SLICE; sn = min(lo5 + H, sl + SLICE) - sl
r = db.query("sql", f"SELECT FROM D WHERE id = {last}").to_list()
rec_ok = len(r) == 1 and r[0]["cat"] == "c%d" % (last % 20) and r[0]["txt"] == "row-%d-%s" % (last, "x" * (last % 24)) and r[0]["die"] == CYCLES + 1 \
    and np.array_equal(np.asarray(r[0]["vec"], dtype=np.float32), vec_of(sl, sn)[last - sl])
gone = int(np.nonzero(die[:N] == 1)[0][0]); gone_ok = len(db.query("sql", f"SELECT FROM D WHERE id = {gone}").to_list()) == 0
ok = ok and rec_ok and gone_ok and count(f" WHERE die = {CYCLES + 1}") == N
res("reload_c25_s", sum(rel[1:]), "s"); res("reload_all_s", sum(rel), "s"); res("reloadwall_c25_s", sum(relw[1:]), "s"); res("delete_c25_s", sum(dele[1:]), "s"); res("maint_all_s", sum(maint), "s")
res("peak_rss_mib", max(rss), "MiB"); res("heap_max_mib", heap_mib or 0, "MiB")
files = sorted(ext.items(), key=lambda kv: -kv[1])[:8]
info = f"{WL} arm={ARM} n={N} cycles={CYCLES} backend={a.__backend__} version={a.__version__} heap_max_mib={heap_mib} gc={'+'.join(gcs)} reload_s={[round(x, 2) for x in rel]} bucket_files={nb} pages={pg0}->{pg} ext_bytes={files}"
print(f"\nINFO {info}", flush=True)
print(f"\nCHECK ok {WL}" if ok else f"\nCHECK FAILED {WL} ok={ok} rec_ok={rec_ok} gone_ok={gone_ok} {info}", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
