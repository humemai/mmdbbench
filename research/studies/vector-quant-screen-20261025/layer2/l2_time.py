#!/usr/bin/env python3
# REMOVE WHEN: the layer-2 timed stage is decided in ../../../DECISIONS.md. Built 2026-10-26. NOT RUN YET as a timed job (only the plumbing dry run).
"""l2_time.py METRIC ARM DATADIR DBDIR EF RERANK OUT.json: one TIMED measurement of one layer-2 arm, in a fresh process on whichever wheel the interpreter has. Run only through run_ab_l2.sh (timed lock, cores 6,7).
METRIC  lat   : ONE thread, queries one after the other; each call db.query("sql", SQL, float32 ndarray).to_list() + id extraction is timed with perf_counter_ns (the user-layer end-to-end latency). PASSES passes over the NQ queries
                (default 3 x 1000 = 3000 samples for p99) after one untimed warm-up pass. Writes lat50/lat95/lat99 (us), mean, qps1 (= samples / sum of the timed calls) and recall@10 of the first pass (outside the timer).
        qpsN  : NT threads (default 2 = the two timed cores), each running its share of PASSES x NQ queries; qpsN = queries / wall seconds between the start barrier and the last thread's end.
SQL     SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10 [, { efSearch: EF [, rerank: RERANK] }]))): EF 0 = option omitted (default beam), RERANK -1 = option omitted. EF and RERANK come from the arm's matched-recall
        setting (score_l2.py --calib, the cheapest untimed setting with recall@10 >= 0.95). Env: NQ (1000), PASSES (3), NT (2), BENCH_HEAP (JVM wheel -Xmx)."""
import json, os, sys, threading, time
import numpy as np

metric, arm, data, dbdir, ef, rr, out = sys.argv[1:8]; ef = int(ef); rr = int(rr)
NQ = int(os.environ.get("NQ", 1000)); PASSES = int(os.environ.get("PASSES", 3)); NT = int(os.environ.get("NT", 2)); HEAP = os.environ.get("BENCH_HEAP", "2g")
import arcadedb as adb
NATIVE = adb._native.enabled()
Q = np.ascontiguousarray(np.load(os.path.join(data, "q.npy"))[:NQ], dtype=np.float32); gt = np.load(os.path.join(data, "gt.npy")); nq = len(Q)
o = ([f"efSearch: {ef}"] if ef else []) + ([f"rerank: {rr}"] if rr >= 0 else [])
SQL = f"SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10{', { ' + ', '.join(o) + ' }' if o else ''})))"
db = adb.open_database(dbdir, **({} if NATIVE else {"jvm_kwargs": {"heap_size": HEAP}}))
try:
    def one(i): return [r["id"] for r in db.query("sql", SQL, Q[i]).to_list()]
    for i in range(nq): one(i)   # warm-up pass: the first query loads the graph, the JIT (JVM wheel) settles
    res = dict(metric=metric, kind="native" if NATIVE else "jvm", arm=arm, ef=ef, rerank=rr, nq=nq, passes=PASSES)
    if metric == "lat":
        ts = np.empty(PASSES * nq, dtype=np.int64); hit = 0; k = 0
        for p in range(PASSES):
            for i in range(nq):
                t = time.perf_counter_ns(); ids = one(i); ts[k] = time.perf_counter_ns() - t; k += 1
                if p == 0: hit += len(set(int(x) for x in ids) & set(gt[i, :10].tolist()))
        us = ts / 1000.0
        res.update(lat50=float(np.percentile(us, 50)), lat95=float(np.percentile(us, 95)), lat99=float(np.percentile(us, 99)), mean_us=float(us.mean()), qps1=float(len(us) / (ts.sum() / 1e9)), recall10=hit / (10.0 * nq))
    elif metric == "qpsN":
        total = PASSES * nq; bar = threading.Barrier(NT + 1); ends = [0.0] * NT; errs = []
        def work(j):
            try:
                bar.wait()
                for k in range(j, total, NT): one(k % nq)
                ends[j] = time.perf_counter()
            except Exception as e: errs.append(repr(e)); ends[j] = time.perf_counter()
        th = [threading.Thread(target=work, args=(j,)) for j in range(NT)]
        for t in th: t.start()
        bar.wait(); t0 = time.perf_counter()
        for t in th: t.join()
        if errs: raise RuntimeError(errs[0])
        res.update(qpsN=float(total / (max(ends) - t0)), threads=NT)
    else: raise SystemExit("metric lat|qpsN")
    for l in open("/proc/self/status"):
        if l.startswith("VmHWM"): res["vmhwm_mb"] = int(l.split()[1]) // 1024
finally:
    db.close()
json.dump(res, open(out, "w")); print("TIMED ok", json.dumps(res))
