#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-aot-ab study (README in this folder) is finished. probe.py: one fresh process per run; the JVM flags come from env ARCADEDB_JVM_ARGS (set by run_one.sh).
Part 1 = cold.py of ../jvm-aot-cache-20261022 (import arcadedb_embedded, start_jvm(), create_database, create type, 1 insert, 1 select; phases in ms). Part 2 = steady.py of the same folder in the same process
(300k insert_many in txns of 5000 with a unique index, 3,000 point lookups, 20 GROUP BY scans). RESULT <name> <value> <unit>; CHECK ok only when the counts are right."""
import os, sys, time, tempfile, shutil, random
T = time.perf_counter
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/aot-ab-work")); os.makedirs(WORK, exist_ok=True); d = tempfile.mkdtemp(prefix="aotab-", dir=WORK)
try:
    t0 = T()
    import arcadedb_embedded as adb
    from arcadedb_embedded.jvm import start_jvm
    t1 = T(); start_jvm(); t2 = T()
    with adb.create_database(os.path.join(d, "cold")) as db:
        db.command("sql", "create document type T")
        with db.transaction(): db.command("sql", "insert into T set a=1")
        r = list(db.query("sql", "select from T")); assert len(r) == 1
    t3 = T()
    import jpype
    args = " ".join(str(x) for x in jpype.JClass("java.lang.management.ManagementFactory").getRuntimeMXBean().getInputArguments())
    print("\nINFO jvm_args " + args, flush=True)
    N = 300000
    with adb.create_database(os.path.join(d, "db")) as db:
        db.command("sql", "create document type Doc"); db.command("sql", "create property Doc.id integer"); db.command("sql", "create index on Doc (id) unique")
        rows = [{"id": i, "name": f"row_{i}", "v": i % 97} for i in range(N)]
        t = T(); db.insert_many("Doc", rows, commit_every=5000); ti = (T() - t) * 1000
        ids = random.Random(1).sample(range(N), 3000)
        t = T(); n = 0
        for i in ids: n += len(list(db.query("sql", "select from Doc where id = :i", {"i": i})))
        tq = (T() - t) * 1000; assert n == 3000, n
        t = T()
        for _ in range(20): g = list(db.query("sql", "select v, count(*) c, avg(id) a from Doc group by v order by c desc limit 5")); assert len(g) == 5
        ta = (T() - t) * 1000
        assert db.query("sql", "select count(*) c from Doc").to_list()[0]["c"] == N
    print("\nCHECK ok", flush=True)
    res("cold_total_ms", (t3 - t0) * 1000, "ms"); res("cold_import_ms", (t1 - t0) * 1000, "ms"); res("cold_start_jvm_ms", (t2 - t1) * 1000, "ms"); res("cold_db_ms", (t3 - t2) * 1000, "ms")
    res("insert_300k_ms", ti, "ms"); res("lookups_3000_ms", tq, "ms"); res("scans_20_ms", ta, "ms"); res("peak_rss_mib", vm("VmHWM"), "MiB")
finally:
    shutil.rmtree(d, ignore_errors=True); sys.stdout.flush()
os._exit(0)
