# Perf hunt 2026-10-13 (laptop; nothing posted, nothing pushed, nothing on mini)

Candidates: WORKLIST 'PRELIMINARY TRIAGE tier 1' line and `repros/triage-26101-tier1-20261008/SUMMARY.md`. Result: **no engine-side defect, no DRAFT-issue written.**

## Why these two

Almost every candidate was already closed or filed (WORKLIST grep, `gh issue` on ArcadeData/arcadedb):
- l3d delete from index 8.1x: HARNESS (unindexed `vid`; `perf-dense-delete-20261008`).
- l2 undirected 3-hop: not a defect (`perf-3hop-undirected-20261008`).
- l4 per-host hourly: engine, filed #9489, fixed by #9503. High-usage: bindings (`perf-ts-ts1000-20261008`).
- l3d ingest+index: engine cost filed as #9233, fixed by #9270 (in 26.10.1).
- docs strict single-record CRUD (about 8 ms): one fdatasync per commit, engine CPU 0.3 ms (`fsync-per-commit`, `perf-commit-20261008`).
- sparse p99: JIT warm-up (harness) and #9482/#9500 (fixed).

Left: (1) sparse top-K p50 floor, which `perf-sparse-20261008` left as 'decode loop, no experiment showing a faster correct decoder'; (2) docs strict-class bulk ingest (strict ingest is 1.65x the median at tpch10 against 1.21x relaxed). Engine under test: upstream main af98f36528 (jars-af98f36528; the first profile ran on 1d65d497ed, and `engine/.../index/sparsevector` is identical between the two). Temurin 25.0.4 with compact headers, one container per JVM, timing cores 10-11, MemAvailable gate. The sweep agent's correctness containers ran on 14-15 at the same time, so the package sat at 72-87 C.

## 1. Sparse top-K per-posting decode (100,000 SPLADE docs, 1,000 dev queries, INT8, `LSMSparseVectorIndex.topK(q, w, 10, null)`, adaptive split)

Harness: `src/SparseDecodeAB.java` (build like the lane; 3 warm + 5 timed passes per JVM), `run.sh`, `ab_sparse.sh`.

JFR with `-XX:+DebugNonSafepoints` (without it samples land on `readPage` and `scanWindowed`, an attribution artifact), main-thread self time, `out/prof-stock-jdk25-dbg.jfr`:
```
== thread main: 1966 samples
  self:
     20.3%  com/arcadedb/index/sparsevector/PaginatedSegmentDimCursor.decodeBlockIfNeeded
     16.4%  com/arcadedb/index/sparsevector/PaginatedSegmentDimCursor.resolveWeight
     10.4%  com/arcadedb/index/sparsevector/BmwScorer.scoreWindowDocument
      9.5%  com/arcadedb/index/sparsevector/BmwScorer.scanWindowed
      4.8%  java/nio/HeapByteBuffer.get
      3.3%  com/arcadedb/index/sparsevector/DimCursor.isTombstone
      2.6%  com/arcadedb/index/sparsevector/PaginatedSegmentDimCursor.seekTo
      2.0%  com/arcadedb/index/sparsevector/PaginatedSegmentDimCursor.isTombstone
      1.9%  com/arcadedb/index/sparsevector/DimCursor.seekTo
      1.9%  com/arcadedb/index/sparsevector/WeightCodec.decodeInt8Level
```
Inclusive: `decodeBlockIfNeeded` 25.3%, `resolveWeight` 22.6%: about half a query is the per-posting RID varint decode plus the per-posting weight read and dequantization.

Hypothesis (`decode-fastpath.patch`, classes first on the classpath): the decode has constant-factor slack. (a) RID decode reads the page's backing `byte[]`, one bounds check per posting, single-byte fast path, same corruption checks; (b) `dequantizeInt8` looks up `level / 253f` in a table (same float) instead of dividing per posting.

A/B, 14 rounds after the warm-up round, order alternated, answers bit-identical (id hash identical in all runs: 1 distinct value). Median of per-run mean query time: A 2.896 ms, B 2.850 ms; p50: A 2.699, B 2.654.

`tools/ab.py` with its filter: 0 clean pairs (thermal throttling of 20-10466 ms per run on the two cores while the sweep ran), official verdict 'too few clean pairs'. Filter off (NOT ab.py-clean, quote with that caveat):
```
clean pairs 14, dropped 0
median ratio B vs A 0.983  95% CI [0.957, 1.009]  (>1 = B worse)
sign test: B worse in 6, better in 8 of 14 pairs, p = 0.791
VERDICT: no detectable difference
```
```
clean pairs 14, dropped 0
median ratio B vs A 0.987  95% CI [0.966, 1.007]  (>1 = B worse)
sign test: B worse in 5, better in 9 of 14 pairs, p = 0.424
VERDICT: no detectable difference
```

**Reading.** The patch does not change latency (interval within about 4% either side of 1), so the decode instruction path is not the cost; the JFR share is most likely first-touch memory latency on the posting bytes and weights (inference, not measured). No draft. The 'decode loop' lead from the 10-08 hunt is now an experiment with a negative result. JDK 21 not run.

## 2. Docs strict-class bulk ingest (async createRecord, `BUCKETS` = writers, executor `transactionSync` NO vs YES_NOMETADATA, 1,000,000 synthetic LineItem rows with the lane's ten columns, 3 writers on 2 cores, then the `l_shipdate` index)

Harness: `src/StrictIngest.java`, `ab_ingest.sh`, `ab_nosync.sh`. Disk floor on this filesystem (`src/FsyncFloor.java`, append then fdatasync): 1 MiB append 6.410 ms, 1 MiB into a preallocated file 5.761 ms, 4 KiB append 5.269 ms.

- Commit count (setting A/B): commitEvery 10,240 (A) against 51,200 (B), both YES_NOMETADATA: median ingest A 3.070 s, B 2.985 s. ab.py (filter on): 5 clean pairs of 14 (too few); unfiltered:
```
clean pairs 14, dropped 0
median ratio B vs A 1.000  95% CI [0.961, 1.041]  (>1 = B worse)
sign test: B worse in 7, better in 7 of 14 pairs, p = 1
VERDICT: no detectable difference
```
- Strict against relaxed (A = NO, B = YES_NOMETADATA, default commitEvery): median ingest A 2.816 s, B 3.127 s; ab.py with filter and noise log: 1 clean pair (too few); unfiltered:
```
clean pairs 14, dropped 0
median ratio B vs A 1.124  95% CI [1.049, 1.217]  (>1 = B worse)
sign test: B worse in 12, better in 2 of 14 pairs, p = 0.0129
VERDICT: B worse by 5 to 22 percent
```

**Reading.** In the engine's async path the strict class costs about 12% on this laptop (1.12 [1.05, 1.22], unfiltered), against 1.36x in the lane at tpch10 on mini (456 s / 334 s, triage rows); a 5x lower commit count did not move it (1.000 [0.96, 1.04]), so the penalty is not simply commits x fsync. The remainder is not reproduced here: candidates are mini's disk and the lane's per-call `waitCompletion()` barrier (one commit per writer per Python call, nothing overlapped), neither testable on the laptop. No engine defect shown, no draft.

## Not done / caveats

- ab.py's cleanliness filter rejected nearly every pair because the sweep kept the package at 72-87 C; the unfiltered intervals are the only intervals I have. Rerun both with the laptop quiet (`~/build-scratch/.laptop-quiet` was not mine to create) if either result should be quoted.
- JDK 21 not run. Sparse at 1M and 8.84M not run (data not on the laptop).
- The mini asymmetry (ArcadeDB strict commit 8 ms against SQLite 2.5 ms there, equal on the laptop) cannot be probed from here.

## Files

`src/` (SparseDecodeAB, StrictIngest, FsyncFloor, jfr_hot.py), `run.sh`, `ab_sparse.sh`, `ab_ingest.sh`, `ab_nosync.sh`, `decode-fastpath.patch`, `out/` (raw rounds, ab.py outputs, JFR, floor). Scratch `~/build-scratch/perf-hunt-20261013` removed.
