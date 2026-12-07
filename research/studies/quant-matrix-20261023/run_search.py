#!/usr/bin/env python3
"""run_search.py calib|timed --db DIR --q DIR --arm ARM --n N [--ef E --rerank R|default] [--tuned]

One fresh process = one measurement (the A/B unit). Opens a database prepared by build_index.py with JVM heap $BENCH_HEAP, then:
  timed: warm-up blocks (untimed, held-out queries, BS queries each; block 0 gives `cold_p50_ms`), then ONE timed pass over the NQ timed queries, each query timed alone
         (db.query(...).to_list() of `SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10, { efSearch: E[, rerank: R] })))`, vector via to_java_float_array).
         RESULT lines: p50_ms p95_ms total_s (sum of the per-query times) recall_at_10 cold_p50_ms warm_last_p50_ms first_query_ms io_read_mb (storage reads in the timed pass, /proc/self/io)
         INFO: cgroup memory.peak/anon/file/oom_kill when run in a container, VmHWM. WINDOW t0 t1 (epoch s of the timed pass). CHECK ok after the sanity checks.
  gate: untimed fusedPQ gate sweep (GATE lines, see gate_sweep).
  calib: untimed sweep for matched recall: GRID lines (arm ef rerank recall p50_ms p95_ms) per setting, ascending efSearch, stop at recall >= 0.995;
         --tuned adds the rerank sweep (PRODUCT only). p50 here is only the proxy choose.py uses for PQTUNED.
Recall = mean over queries of |returned ids & exact top-10| / 10 (gt.npy from prep_data.py)."""
import argparse, os, sys, time
import numpy as np
HEAP = os.environ.get("BENCH_HEAP", "4g"); K = 10
EF_ALL = [10, 15, 20, 30, 40, 50, 60, 80, 100, 130, 160, 200, 300, 400, 600]
EF_TUNED = [10, 20, 40, 60, 100, 150, 200, 300]; RERANKS = [1, 2, 3, 5, 15, 20, 30]


def result(fig, val, unit): print(f"\nRESULT {fig} {val:.9g} {unit}", flush=True)
def info(**kw): print("\nINFO " + " ".join(f"{k}={v}" for k, v in kw.items()), flush=True)


def io_read():
    try:
        for l in open("/proc/self/io"):
            if l.startswith("read_bytes:"): return int(l.split()[1])
    except Exception: pass
    return 0


def vm_rss():
    out = {}
    try:
        for l in open("/proc/self/status"):
            if l.startswith(("VmRSS", "VmHWM", "RssAnon", "RssFile")): out[l.split(":")[0].lower() + "_mb"] = int(l.split()[1]) // 1024
    except Exception: pass
    return out


def jvm_mem(tag):
    """Heap after a forced GC (live data: the search cache of float vectors, the PQ codes, anything the index holds) and the process RSS, at one point of the run. Called outside every timed region."""
    out = {}
    try:
        import jpype
        sysc = jpype.JClass("java.lang.System"); sysc.gc(); time.sleep(0.3); sysc.gc()
        rt = jpype.JClass("java.lang.Runtime").getRuntime()
        out["heap_used_gc_mb"] = int(rt.totalMemory()) // 1048576 - int(rt.freeMemory()) // 1048576; out["heap_committed_mb"] = int(rt.totalMemory()) // 1048576; out["heap_max_mb"] = int(rt.maxMemory()) // 1048576
        for b in jpype.JClass("java.lang.management.ManagementFactory").getPlatformMXBeans(jpype.JClass("java.lang.management.BufferPoolMXBean")):
            if str(b.getName()) == "direct": out["direct_used_mb"] = int(b.getMemoryUsed()) // 1048576
    except Exception as e: out["jvm_mem_err"] = type(e).__name__
    out.update(vm_rss())
    return {f"{tag}_{k}": v for k, v in out.items()}


def cgroup():
    out = {}
    for f, keys in (("memory.peak", None), ("memory.events", ("oom", "oom_kill")), ("memory.stat", ("anon", "file"))):
        try:
            txt = open("/sys/fs/cgroup/" + f).read().split("\n")
        except Exception:
            continue
        if keys is None: out[f.split(".")[1]] = int(txt[0]) // 1048576
        else:
            for l in txt:
                kv = l.split()
                if len(kv) == 2 and kv[0] in keys: out[kv[0]] = int(kv[1]) // 1048576 if f == "memory.stat" else int(kv[1])
    try:
        out["vmhwm_mb"] = int([l for l in open("/proc/self/status") if l.startswith("VmHWM")][0].split()[1]) // 1024
    except Exception: pass
    return out


def make_search(db, to_arr, ef, rerank):
    opts = f"efSearch: {ef}" + (f", rerank: {rerank}" if rerank is not None else "")
    sql = f"SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, {K}, {{ {opts} }})))"
    def search(q):
        rows = db.query("sql", sql, to_arr(q)).to_list()
        return [int(r["id"] if isinstance(r, dict) else r.get("id")) for r in rows]
    return search


def run_block(search, Q):
    lat, ids = [], []
    for q in Q:
        t = time.perf_counter(); r = search(q); lat.append((time.perf_counter() - t) * 1000.0); ids.append(r)
    return np.array(lat), ids


def recall(ids, gt):
    return float(np.mean([len(set(r) & set(g.tolist())) / K for r, g in zip(ids, gt)]))


GATE_EF = [10, 50, 100, 200, 400]; GATE_RR = [0, 1, 3, None, 30]   # None = the index default (10); 0 = PQ scores alone


def gate_sweep(db, to_arr, Qt, gt, phase, arm):
    """fusedPQ gate (README): the same (efSearch, rerank) grid on PRODUCT and FUSED databases. One GATE line per setting: recall@10, queries with fewer than K results (short), queries with a
    duplicate id (dup). build_index.py runs it in the process that built the index (phase=build), calib.sh in a fresh process after the reopen (phase=reopen); fused_gate.py compares."""
    for rr in GATE_RR:
        for ef in GATE_EF:
            _, ids = run_block(make_search(db, to_arr, ef, rr), Qt)
            short = sum(len(r) < K for r in ids); dup = sum(len(set(r)) != len(r) for r in ids)
            print(f"\nGATE phase={phase} arm={arm} ef={ef} rerank={'default' if rr is None else rr} recall={recall(ids, gt):.5f} short={short} dup={dup}", flush=True)


def main():
    p = argparse.ArgumentParser(); p.add_argument("mode", choices=["calib", "timed", "gate"]); p.add_argument("--db", required=True); p.add_argument("--q", required=True)
    p.add_argument("--arm", required=True); p.add_argument("--n", type=int, required=True); p.add_argument("--ef", type=int, default=100); p.add_argument("--rerank", default="default")
    p.add_argument("--tuned", action="store_true"); a = p.parse_args()
    import arcadedb_embedded as adb
    from arcadedb_embedded import to_java_float_array
    Qt = np.load(os.path.join(a.q, "q_timed.npy")); Qw = np.load(os.path.join(a.q, "q_warm.npy")); gt = np.load(os.path.join(a.q, "gt.npy"))
    if a.arm == "ENC8": Qt = (Qt - 128.0) / 127.0; Qw = (Qw - 128.0) / 127.0   # the engine dequantizes stored bytes as value / 127: same scale for the query (order of squared L2 is unchanged)
    BS = min(1000, len(Qw)); nb = max(1, len(Qw) // BS)
    info(mode=a.mode, arm=a.arm, n=a.n, heap=HEAP, nq=len(Qt), warm_blocks=nb, block=BS, ef=a.ef, rerank=a.rerank, arcadedb_embedded=getattr(adb, "__version__", "?"), numpy=np.__version__)
    t = time.perf_counter(); db = adb.open_database(a.db, jvm_kwargs={"heap_size": HEAP}); info(opened_s=f"{time.perf_counter() - t:.2f}"); info(**jvm_mem("open"))
    try:
        rr = None if a.rerank == "default" else int(a.rerank)
        if a.mode == "gate":
            gate_sweep(db, to_java_float_array, Qt, gt, "reopen", a.arm); info(**cgroup()); print("\nCHECK ok", flush=True); return
        warm_p50 = []; io0 = io_read()
        s0 = make_search(db, to_java_float_array, a.ef, rr)
        t = time.perf_counter(); s0(Qw[0]); first_ms = (time.perf_counter() - t) * 1000.0
        for b in range(nb):
            lat, _ = run_block(s0, Qw[b * BS:(b + 1) * BS]); warm_p50.append(float(np.percentile(lat, 50)))
        io_warm = io_read() - io0
        if a.mode == "timed": info(**jvm_mem("warm"))   # after the warm-up passes (graph, PQ codes and the search cache loaded), before the timed pass
        if a.mode == "calib":
            def sweep(efs, rerank):
                for ef in efs:
                    lat, ids = run_block(make_search(db, to_java_float_array, ef, rerank), Qt); rec = recall(ids, gt)
                    print(f"\nGRID arm={a.arm} ef={ef} rerank={'default' if rerank is None else rerank} recall={rec:.5f} p50_ms={np.percentile(lat, 50):.4f} p95_ms={np.percentile(lat, 95):.4f}", flush=True)
                    if rec >= 0.995: break
            sweep(EF_ALL, rr)   # rr: --rerank 30 for the PQ30 arm (PRODUCT database), default otherwise
            if a.tuned and a.arm == "PRODUCT":
                for r in RERANKS: sweep(EF_TUNED, r)
            info(**cgroup()); print("\nCHECK ok", flush=True); return
        search = make_search(db, to_java_float_array, a.ef, rr)
        io1 = io_read(); t0 = time.time(); lat, ids = run_block(search, Qt); t1 = time.time(); io_timed = io_read() - io1
        full = all(len(r) == K for r in ids); dup = sum(len(set(r)) != len(r) for r in ids)
        cnt = db.query("sql", "SELECT count(*) AS c FROM Doc").first().get("c")
        assert full and dup == 0 and cnt == a.n, ("full", full, "queries with duplicate ids", dup, "count", cnt)
        print("\nCHECK ok", flush=True); print(f"\nWINDOW {t0:.3f} {t1:.3f}")
        result("p50_ms", np.percentile(lat, 50), "ms"); result("p95_ms", np.percentile(lat, 95), "ms"); result("p99_ms", np.percentile(lat, 99), "ms"); result("total_s", lat.sum() / 1000.0, "s")
        result("recall_at_10", recall(ids, gt), "fraction"); result("cold_p50_ms", warm_p50[0], "ms"); result("warm_last_p50_ms", warm_p50[-1], "ms")
        result("first_query_ms", first_ms, "ms"); result("io_read_mb", io_timed / 1048576.0, "MB"); result("io_read_warm_mb", io_warm / 1048576.0, "MB")
        info(**jvm_mem("end")); info(**cgroup())
    finally:
        db.close()


if __name__ == "__main__":
    main()
