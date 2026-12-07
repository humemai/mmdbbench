# REMOVE WHEN: the bindings A/B study (README.md here) is finished.
# q2_graphbatch_rss.py: probe (ii) of FINDINGS-2.md. UNTIMED memory probe: GraphBatch peak memory against the number of DISTINCT vertices (fixed batch_size, fixed edge count) and
# against batch_size (fixed vertices, fixed edges). One fresh child process per point; edges go between uniformly random vertices of a V type, bidirectional, expected_edge_count not given.
# The "vertices_only" points (1,000 edges) give the cost of the vertices alone, to subtract. Memory = process peak RSS (VmHWM, /proc), the JVM's peak committed and used heap (MemoryPoolMXBean peaks, summed over the heap pools) and the live heap after a System.gc() once the batch is closed.
# The JVM is started with a serial collector and a tight free ratio so that committed heap follows the live set (ARCADEDB_JVM_ARGS is set by this driver, not run_probes.sh).
import subprocess, sys, os, json, threading, time
from qcommon import *

def child(path, D, E, bs, seed=1):
    import numpy as np, jpype, arcadedb_embedded as adb
    db = adb.create_database(path); db.command("sql", "CREATE VERTEX TYPE V"); db.command("sql", "CREATE EDGE TYPE E")
    R = jpype.JClass("java.lang.Runtime").getRuntime(); rss0 = vm("VmRSS")   # no thread calls into the JVM: a sampler that did crashed the process (JPype, native frame in python3)
    gb = db.graph_batch(batch_size=bs, use_wal=False)
    rids = np.array(gb.create_vertices("V", D)); rng = np.random.default_rng(seed)
    src, dst = rids[rng.integers(0, D, E)], rids[rng.integers(0, D, E)]
    for i in range(0, E, 100_000): gb.new_edges(src[i:i + 100_000].tolist(), "E", dst[i:i + 100_000].tolist())
    gb.close(); n_e = int(db.query("sql", "SELECT count(*) AS c FROM E").first().get("c"))
    hwm = vm("VmHWM"); R.gc(); R.gc(); live = (R.totalMemory() - R.freeMemory()) / 1048576
    mx = jpype.JClass("java.lang.management.ManagementFactory"); pk = 0; pu = 0   # per-pool peaks since JVM start: committed and used, summed over the heap pools
    for pool in mx.getMemoryPoolMXBeans():
        if "Heap" in str(pool.getType()): u = pool.getPeakUsage(); pk += u.getCommitted(); pu += u.getUsed()
    print("\nPOINT " + json.dumps(dict(D=D, E=E, batch_size=bs, edges_stored=n_e, rss_start_mb=round(rss0), rss_peak_mb=round(hwm), jvm_peak_committed_mb=round(pk / 1048576), jvm_peak_used_mb=round(pu / 1048576), jvm_live_after_mb=round(live))), flush=True)
    db.close()

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "child": child(sys.argv[2], *map(int, sys.argv[3:6])); sys.exit()
    env = dict(os.environ, ARCADEDB_JVM_ARGS="-Xms64m -Xmx3g -XX:+UseSerialGC -XX:MinHeapFreeRatio=10 -XX:MaxHeapFreeRatio=20")
    reps = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    axis = [("vertices_only", D, 100_000, 1_000) for D in (20_000, 80_000, 320_000)] + [("distinct_vertices", D, 100_000, 300_000) for D in (20_000, 80_000, 320_000)] \
        + [("batch_size", 100_000, b, 300_000) for b in (10_000, 50_000, 300_000)]
    for rep in range(reps):
        for name, D, bs, E in axis:
            p = fresh(f"q2-{name}-{D}-{bs}-{rep}"); os.makedirs(p)
            r = subprocess.run([sys.executable, os.path.abspath(__file__), "child", os.path.join(p, "db"), str(D), str(E), str(bs)], capture_output=True, text=True, env=env, timeout=600)
            pt = [l for l in r.stdout.splitlines() if l.startswith("POINT ")]
            print(f"{name}\trep{rep}\t" + (pt[0][6:] if pt else "FAILED rc=%s %s" % (r.returncode, (r.stderr or r.stdout)[-300:])), flush=True); shutil.rmtree(p, ignore_errors=True)
