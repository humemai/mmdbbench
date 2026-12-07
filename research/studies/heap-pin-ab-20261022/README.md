# heap-pin A/B (2026-10-22)
Question: what does leaving the JVM initial heap (-Xms) unset cost in time, and what does it save in memory, against pinning it to the cap (both -Xmx4g)?
- `probe.py ARM`: one fresh process per run, merged-main wheel (`~/build-scratch/wheel-main-2817fd1c3f`), Python 3.14. ARM `unset` = `start_jvm(heap_size="4g")`; `pin` = `start_jvm(heap_size="4g", jvm_args=["-Xms4g"])`.
  Phases: JVM start + create, insert_columns of 1,000,000 documents, graph_batch 100k vertices + 500k edges, 1,000 two-hop traversals, LSM_VECTOR build (100k x 128-d, EUCLIDEAN, maxConnections 32, beamWidth 100), 1,000 vectorNeighbors, close; plus peak_rss (VmHWM), heap_committed_end, GC count/time.
- `run_ab.sh`: A = unset, B = pin; ABBA, round 0 dropped, cores 6-7, quiet gate, 65 C gate, rounds 0..12 then +2 until every figure has 10 clean pairs (max round 20); `tools/ab.py --noise` per figure into `ab/ab.txt`. Ratio B vs A: above 1 means pin is worse.
- `untimed-*.txt`: one full untimed run per arm on cores 12-13 (not timings).
Start: `cd` here; `WHEEL=<wheel> nohup setsid bash ./run_ab.sh > run.log 2>&1 &`; ends with `ALLDONE` in run.log.
