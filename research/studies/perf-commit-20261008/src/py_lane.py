"""The lane's own Python new-order (l1_tpc.py ArcadeTPC.new_order: begin, query().to_list(), two command() calls, commit)
through the official 26.10.1 wheel, one process, warm-up then ROUNDS batches of BATCH transactions. Reports per round:
wall per transaction (perf_counter over the batch), calling-thread CPU per transaction (time.thread_time over the batch;
the JPype calls run on this OS thread, so it covers Python and the engine work done on it), process CPU, and the p50 of the
per-operation wall times (the statistic the lane stores). Two arms, interleaved batch by batch with the order rotating each round, each on its own 200,000-row database:
"lane" is the lane's code through the bindings; "raw" is the same three statements and begin/commit through the bindings' own
Java database object (raw JPype: Java HashMap, no ResultSet wrapper, no to_list). usage: py_lane.py DIR ROUNDS WARM BATCH"""
import os, random, resource, shutil, statistics, sys, time

d, rounds, warm, batch = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
import arcadedb_embedded as arcadedb
import jpype
shutil.rmtree(d, ignore_errors=True)
os.makedirs(d)
heap = "2g"
PARTS = 200_000
dbs = {}
for n, first in (("lane", True), ("raw", False)):
    if first:
        db = arcadedb.create_database(d + "/lane", jvm_kwargs={"heap_size": heap, "jvm_args": f"-Xms{heap} -Darcadedb.txWalFlush=0"})
    else:
        db = arcadedb.create_database(d + "/raw")
    db.command("sql", "CREATE DOCUMENT TYPE Part")
    db.command("sql", "CREATE PROPERTY Part.p_partkey LONG")
    db.command("sql", "CREATE INDEX ON Part (p_partkey) UNIQUE_HASH")
    db.command("sql", "CREATE DOCUMENT TYPE OrderNew")
    db.command("sql", "CREATE PROPERTY OrderNew.okey LONG")
    db.command("sql", "CREATE INDEX ON OrderNew (okey) UNIQUE_HASH")
    for s in range(0, PARTS, 10_000):
        db.insert_many("Part", [{"p_partkey": k, "p_retailprice": 900.0 + k % 1000, "stock": 100} for k in range(s, s + 10_000)],
                       commit_every=10_000)
    dbs[n] = db
HashMap = jpype.JClass("java.util.HashMap")
JLong = jpype.JLong
SEL = "SELECT p_retailprice, stock FROM Part WHERE p_partkey=:k"
INS = "INSERT INTO OrderNew SET okey=:o, pkey=:p, qty=1, paid=0"
UPD = "UPDATE Part SET stock = stock - 1 WHERE p_partkey=:k"

def new_order_lane(db, i, pkey):
    db.begin()
    db.query("sql", SEL, {"k": pkey}).to_list()
    db.command("sql", INS, {"o": i, "p": pkey})
    db.command("sql", UPD, {"k": pkey})
    db.commit()

def new_order_raw(db, i, pkey):
    j = db.get_java_database() if hasattr(db, "get_java_database") else db._java_db
    j.begin()
    m = HashMap(); m.put("k", JLong(pkey))
    rs = j.query("sql", SEL, m)
    while rs.hasNext():
        rs.next()
    rs.close()
    m = HashMap(); m.put("o", JLong(i)); m.put("p", JLong(pkey))
    j.command("sql", INS, m).close()
    m = HashMap(); m.put("k", JLong(pkey))
    j.command("sql", UPD, m).close()
    j.commit()

FN = {"lane": new_order_lane, "raw": new_order_raw}

def temp():
    for z in os.listdir("/sys/class/thermal"):
        p = f"/sys/class/thermal/{z}"
        if z.startswith("thermal_zone") and open(p + "/type").read().strip() == "x86_pkg_temp":
            return int(open(p + "/temp").read()) // 1000

def thr():
    return sum(int(open(f"/sys/devices/system/cpu/cpu{c}/thermal_throttle/core_throttle_count").read()) for c in range(4))

rnd = random.Random(11)
okey = {n: 10_000_000 for n in FN}
names = list(FN)
for n in names:
    for i in range(warm):
        FN[n](dbs[n], okey[n], rnd.randrange(PARTS)); okey[n] += 1
out = {n: [] for n in names}
envs = []
for r in range(rounds):
    t0 = thr()
    for j in range(len(names)):
        n = names[(j + r) % len(names)]
        db, fn = dbs[n], FN[n]
        lat = []
        w0 = time.perf_counter(); c0 = time.thread_time(); p0 = resource.getrusage(resource.RUSAGE_SELF)
        for _ in range(batch):
            k = rnd.randrange(PARTS)
            t = time.perf_counter()
            fn(db, okey[n], k); okey[n] += 1
            lat.append(time.perf_counter() - t)
        w1 = time.perf_counter(); c1 = time.thread_time(); p1 = resource.getrusage(resource.RUSAGE_SELF)
        out[n].append(((w1 - w0) / batch * 1e6, (c1 - c0) / batch * 1e6,
                       ((p1.ru_utime + p1.ru_stime) - (p0.ru_utime + p0.ru_stime)) / batch * 1e6, statistics.median(lat) * 1e6))
    envs.append((temp(), thr() - t0))
m = lambda n, i: statistics.median(o[i] for o in out[n])
lo = lambda n, i: min(o[i] for o in out[n]); hi = lambda n, i: max(o[i] for o in out[n])
for n in names:
    print("\nPYRESULT %-5s wall %.1f (%.0f-%.0f) thrCPU %.1f (%.0f-%.0f) procCPU %.1f p50 %.1f  us per transaction, %d rounds of %d" %
          (n, m(n, 0), lo(n, 0), hi(n, 0), m(n, 1), lo(n, 1), hi(n, 1), m(n, 2), m(n, 3), rounds, batch))
    print("PYROUNDS %s wall/thrCPU:" % n, " ".join("%.1f/%.1f" % (o[0], o[1]) for o in out[n]))
print("\nPYENV pkgC per round", [e[0] for e in envs], "core_throttle delta cpu0-3", [e[1] for e in envs])
for db in dbs.values():
    db.close()
