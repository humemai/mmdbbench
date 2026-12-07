"""Scratch probe (laptop, 2026-10-25): the DuckPGQ l2 OLTP reads, op by op, with RSS and a catch on the OOM."""
import os, sys, time, re
os.environ.setdefault("BENCH_GRAPH_SOURCE", "ldbc")
import l2_graph as L, graph_common as G, ldbc_snb as ldbc, duckdb

def rss():
    for l in open("/proc/self/status"):
        if l.startswith("VmRSS"):
            return int(l.split()[1]) / 1024
def cg():
    try: return int(open("/sys/fs/cgroup/memory.current").read()) / 2**20
    except Exception: return -1

qset = os.environ.get("QSET", "nov")
if qset == "oct":
    L.DuckpgqGraph.READS = {
        "point": L.DuckpgqGraph.READS["point"],
        "hop1": ("SELECT count(*) AS n, avg(fage) AS a FROM GRAPH_TABLE (pg MATCH (p:Person WHERE p.id = {id})-[k:knows]->(f:Person) COLUMNS (f.age AS fage))"),
        "hop2": ("SELECT count(DISTINCT fof) AS n FROM GRAPH_TABLE (pg MATCH (p:Person WHERE p.id = {id})-[k1:knows]->(m:Person)-[k2:knows]->(fof:Person) COLUMNS (fof.id AS fof))"),
        "hop3f": ("SELECT count(DISTINCT x) AS n FROM GRAPH_TABLE (pg MATCH (p:Person WHERE p.id = {id})-[k1:knows]->(m1:Person)-[k2:knows]->(m2:Person)-[k3:knows]->(x:Person WHERE x.age > 30) COLUMNS (x.id AS x))"),
    }
only = os.environ.get("ONLY_OPS")
scale = "sf1"; n = L.SCALE_PERSONS[scale]
L.gen_persons = lambda _n: ldbc.gen_persons(scale)
L.gen_edges = lambda _n: ldbc.gen_edges(scale)
ids = ldbc.pick_query_ids(scale, L.SCALE_OLTP_QUERIES[scale])
warm = G.warmup_ids(ldbc.person_ids(scale), ids)
ad = L.ADAPTERS["duckpgq_graph"](); ad._scale = scale; ad._load_messages = False
ad.connect(); t = time.time(); ad.build(n); ad.post_build("oltp")
print(f"VERSION {ad.version} qset={qset} threads={ad._threads} build={time.time()-t:.1f}s rss={rss():.0f}MiB", flush=True)
print("memory_limit", ad.cx.execute("select current_setting('memory_limit')").fetchone()[0], flush=True)
ops = list(G.OLTP_READS)
if only: ops = [o for o in ops if o in only.split(",")]
print("ops", ops, "warm", len(warm), "timed", len(ids), flush=True)
def phase(name, idl):
    for op in ops:
        t0 = time.time(); worst = (0, None); k = 0
        for pid in idl:
            t = time.time()
            try:
                ad.run_read(op, pid)
            except Exception as e:
                deg = ad.cx.execute("select (select count(*) from knows where src=?)+(select count(*) from knows where dst=?)", [int(pid), int(pid)]).fetchone()[0]
                print(f"FAIL phase={name} op={op} pid={pid} degree={deg} after {k} ids of this op, {time.time()-t0:.1f}s: {type(e).__name__}: {str(e).splitlines()[0]} | rss={rss():.0f}MiB cg={cg():.0f}MiB", flush=True)
                print("SQL:", ad.READS[op].format(id=int(pid)), flush=True)
                sys.exit(3)
            dt = time.time() - t; k += 1
            if dt > worst[0]: worst = (dt, pid)
            if k % 250 == 0: print(f"  {name} {op} {k} ids {time.time()-t0:.1f}s rss={rss():.0f}MiB cg={cg():.0f}MiB", flush=True)
        print(f"DONE phase={name} op={op} n={k} total={time.time()-t0:.1f}s worst={worst[0]*1000:.0f}ms@pid{worst[1]} rss={rss():.0f}MiB cg={cg():.0f}MiB", flush=True)
phase("warmup", warm)
phase("cold", ids)
print("ALL-OK", flush=True)
