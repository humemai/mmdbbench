# l4 / ts1000 / arcadedb_ts_doc kernel kill (2026-10-08): what grew (2026-10-22)

## Verdict: harness-side wheel pin, not JVM configuration and not an engine leak

The Oct 8 rep-1 kill is the **`insert_many` whole-input path of the 26.10.1 bindings wheel**, which the ts_doc arm called since F115 (2026-09-23). That wheel has no `_INSERT_MANY_CHUNK`: it turns the whole generator into ONE JSON text (Python), hands it across JPype as one Java String, and the engine parses it into one Gson JSON array on the Java heap before inserting anything. The chunked rewrite (ArcadeData/arcadedb-embedded-python#294, commit `e6e9f95b2f`, #295) first ships in **26.10.2** (checked in the wheel files: the 26.10.2 wheel and the synced 26.11.1.dev0 wheel contain `_INSERT_MANY_CHUNK`, the 26.10.1 image's `core.py` does not). The September rows (5/5 complete, 24.7 GiB) are not a counter-example: they predate F115 and ran the per-point `INSERT` loop (`engine_commit 417314c18`, 26.10.1.dev0, 34k pts/s, 755-778 s), which streams.

So the "~14 GiB unexplained" is the cost of materialising 25.92M rows at once, in three places that a JVM `-Xmx` does not bound (Python's JSON str, JPype's conversion copy, the JVM's native/String copies) plus a Gson tree that wants about 1 KB per row on the heap (about 25 GB at ts1000 against a 16g heap). Direct memory is not involved: `Other` stays at 1 MiB and the direct buffer pool at 0 in every run, so an explicit `MaxDirectMemorySize` is **not** indicated and no JVM flag is proposed.

## Evidence (laptop, scaled by the ts1000 ratio)

Setup: cap 6g (`-m 6g`, swap off), `-Xmx3g` (50%), `-XX:NativeMemoryTracking=summary`, the first 4.86M lines of `cpu_influx_s1000.lp` (1,000 hosts, the same rows-per-GiB-of-cap as 25.92M rows at 32g, 0.81M rows/GiB), the arm's own sequence (`create_database`, `CREATE DOCUMENT TYPE Point`, UNIQUE `(host, ts)`, `insert_many(commit_every=10_000)`), sampled every 3 s (`probe.py`: cgroup `memory.stat`, NMT through the in-process DiagnosticCommand MBean, buffer pools, heap). Everything ran inside `tools/quiet_build.sh` (one job, declared 7 GB for the 6g container). The ts1000 rows are in the old-instrument archive (`logs/rows/`: the Oct 8 rep-1 clientlog, the Sept r2-r5 rows).

| engine (wheel) | result at 4.86M rows, cap 6g, heap 3g | non-heap NMT growth |
|---|---|---|
| 26.10.1 (`dbbench:arcadedb`, the October wheel) | **killed** (rc 137); Java stack: `OutOfMemoryError: Java heap space` inside `DocumentBatcher.insertManyJson`, Gson `JsonReader at line 1 column 233,880,794 path $[3093337].uu`; cgroup anon 5,000 MiB at the last sample, Java heap 2,944 of 3,072 MiB committed | not sampled past 24 s (the sampler thread starves while Python builds the JSON), heap saturated |
| 26.10.2 (`dbbench:arcadedb-26102`) | completes, ingest 51.2 s, peak anon 2,613 MiB | none (see table) |
| 26.11.1.dev0 (synced wheel `sync-7f65a6e642`, overlaid on the 26.10.1 image) | completes, ingest 49.4 s | none (see table) |
| 26.9.1 (PyPI wheel, same overlay) | **killed** (rc 137), same whole-input path (all 4.86M rows read in 6 s, anon 2,889 MiB at the first sample) | heap saturated |

Scaling of the kill: the JSON text is 75.6 bytes per row (233.9M characters at row 3,093,337), i.e. 1.96 GB for 25.92M rows, and the heap held about 0.95 KB per parsed row at the OOM (2.9 GiB at 3.09M rows), i.e. about 24 GB wanted against a 16g heap at ts1000: a Java heap OOM is certain at ts1000, and the kernel kill came first because everything else (Python text, JPype copy, JVM-side copies) sits in the same 32g cgroup. At the 3g run the anon beyond NMT and the Python corpus was 1,474 MiB at the kill; it scales to about 7.9 GiB at 5.33x the rows. That is the right order of magnitude for the 14 GiB but **not a measured match**: I did not run ts1000 on the 26.10.1 wheel (it would need mini).

Fixed path (26.10.2 and synced wheel): every non-heap NMT category is flat over the ingest (Class 4, Thread 3, Code 14-15, GC 64 to 85, Other 1, Metaspace 22 MiB; direct pool 0), `anon - NMT - python` stays at 120-165 MiB, and only `Java Heap` grows (about 223 MiB per million rows, committed, bounded by `-Xmx`: the page cache is a quarter of the heap and the index). After the ingest the anon stays at the same value through the idle phase (no leak). Python baseline per run differs (416 MiB parsed vs about 1 GiB from the pickle cache the probe uses to avoid re-parsing); the residual column subtracts each run's own baseline.

## Fix

Nothing to change in the harness code. The 2026-11 pass pins a 26.11.1 wheel (`make_2611_stages.py`, "dist/ one wheel, sha256, `dbbench:arcadedb carries wheel` check"), which has the chunked path. Two cheap guards worth adding (proposed, not applied, no PR):

1. In the stage's wheel check, refuse a wheel whose `arcadedb_embedded/core.py` lacks `_INSERT_MANY_CHUNK` (`unzip -p "$W" arcadedb_embedded/core.py | grep -q _INSERT_MANY_CHUNK`), so a pass can never again ingest a 26M-row generator through the whole-input path. Reason on record: this one cell was killed by exactly that.
2. Do not run any l4 ts1000 ts_doc cell on an image that still carries 26.10.1 (`dbbench:arcadedb` on this laptop is 26.10.1; `dbbench:arcadedb-26102` is 26.10.2).

No upstream issue: this is the bindings' own fixed bug, not an engine behaviour, and the JVM guidance in ArcadeData/arcadedb#9167 (embedded: 50% of the budget, up to 75% for a dedicated process; the cap also covers metaspace, stacks, direct buffers) is what the arm already follows. The memory-envelope audit's verdict 2 ("unattributed, rerun on mini") is superseded by this.

## Mini confirmation before Nov 5?

Not required to explain the kill. A full-scale ts1000 ts_doc cell on the Nov wheel with the phase beat is still the first cell worth running in the pass (it is in the pass anyway); expected peak is about heap 16 GiB + 1-2 GiB non-heap + the 2.2 GiB corpus list, roughly 19-20 GiB of the 32g cap. If it exceeds 25 GiB, something outside this finding is growing and `probe.py` (NMT) should be rerun at the same cap.

## Files

`probe.py` (probe), `run_one.sh` (one container run), `chain.sh` (the whole matrix, one `quiet_build.sh` job), `make_table.py` (timeline tables), `logs/` (`*.jsonl` samples, `*.stdout` JVM/Python output, `rc.txt`, `chain.log`, `timeline.md`, `rows/` the extracted archive rows). Containers were `--rm` and removed; the overlay and pickle cache directories were deleted after the run.

## NMT timeline (generated by `make_table.py logs`, MiB; every run's down-sampled timeline plus the per-category slope)


### r26101

engine `26.10.1`, java `25.0.4.1`, corpus rows 4860000, Python RssAnon after corpus 416 MiB, ingest None s, rows ingested None; JVM args: `-XX:NativeMemoryTracking=summary -XX:+UseCompactObjectHeaders -Xmx3g -XX:ErrorFile=./log/hs_err_pid%p.log`

| t s | phase | rows | cg anon | cg file | cg shmem | heap used | heap commit | Java Heap | Class | Thread | Code | GC | Compiler | Internal | Other | Symbol | Native Memory Tracking | Arena Chunk | Metaspace | Tracing | Module | Serviceability | Safepoint | String Deduplication | NMT total | direct pool used | anon - NMT - python |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 14 | setup | 0 | 559 | 1801 | 0 | 11 | 34 | 34 | 3 | 1 | 10 | 59 | 37 | 0 | 0 | 4 | 1 | 18 | 16 | 0 | 0 | 0 | 0 | 0 | 189 | 0 | -46 |
| 20 | ingest | 4,860,000 | 2358 | 1804 | 0 | 570 | 860 | 860 | 4 | 2 | 11 | 76 | 0 | 0 | 0 | 5 | 1 | 6 | 20 | 0 | 0 | 0 | 0 | 0 | 990 | 0 | 952 |
| 24 | ingest | 4,860,000 | 5000 | 1119 | 0 | 1067 | 1804 | 2944 | 4 | 1 | 11 | 118 | 0 | 0 | 0 | 5 | 1 | 0 | 20 | 0 | 0 | 0 | 0 | 0 | 3110 | 0 | 1474 |

Peak cgroup anon 5000 MiB (peak incl. cache 6144 MiB).

### r26102

engine `26.10.2`, java `25.0.4.1`, corpus rows 4860000, Python RssAnon after corpus 1011 MiB, ingest 51.2 s, rows ingested 4860000; JVM args: `-XX:NativeMemoryTracking=summary -XX:+UseCompactObjectHeaders -Xmx3g -XX:ErrorFile=./log/hs_err_pid%p.log`

| t s | phase | rows | cg anon | cg file | cg shmem | heap used | heap commit | Java Heap | Class | Thread | Code | GC | Compiler | Internal | Other | Symbol | Native Memory Tracking | Arena Chunk | Metaspace | Tracing | Module | Serviceability | Safepoint | String Deduplication | NMT total | direct pool used | anon - NMT - python |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | setup | 0 | 1153 | 183 | 0 | 11 | 34 | 34 | 3 | 1 | 10 | 59 | 0 | 0 | 0 | 5 | 1 | 39 | 16 | 0 | 0 | 0 | 0 | 0 | 174 | 0 | -32 |
| 8 | ingest | 560,000 | 1685 | 301 | 0 | 122 | 406 | 406 | 4 | 3 | 14 | 67 | 0 | 0 | 1 | 6 | 1 | 28 | 22 | 0 | 0 | 0 | 0 | 0 | 558 | 0 | 116 |
| 14 | ingest | 1,190,000 | 1778 | 367 | 0 | 314 | 488 | 488 | 4 | 3 | 14 | 69 | 0 | 0 | 1 | 6 | 1 | 16 | 22 | 0 | 0 | 0 | 0 | 0 | 631 | 0 | 136 |
| 20 | ingest | 1,810,000 | 1780 | 430 | 0 | 421 | 488 | 488 | 4 | 3 | 14 | 69 | 0 | 0 | 1 | 6 | 1 | 5 | 22 | 0 | 0 | 0 | 0 | 0 | 619 | 0 | 150 |
| 26 | ingest | 2,330,000 | 2066 | 467 | 0 | 501 | 770 | 770 | 4 | 3 | 15 | 74 | 0 | 0 | 1 | 6 | 1 | 18 | 22 | 0 | 0 | 0 | 0 | 0 | 920 | 0 | 135 |
| 32 | ingest | 2,950,000 | 2078 | 533 | 0 | 683 | 778 | 778 | 4 | 3 | 15 | 75 | 0 | 0 | 1 | 6 | 1 | 18 | 22 | 0 | 0 | 0 | 0 | 0 | 929 | 0 | 138 |
| 38 | ingest | 3,440,000 | 2289 | 567 | 0 | 490 | 984 | 984 | 4 | 3 | 14 | 79 | 0 | 0 | 1 | 6 | 1 | 1 | 22 | 0 | 0 | 0 | 0 | 0 | 1121 | 0 | 157 |
| 47 | ingest | 4,190,000 | 2565 | 756 | 0 | 964 | 1250 | 1250 | 4 | 3 | 14 | 84 | 0 | 0 | 1 | 6 | 1 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 1391 | 0 | 163 |
| 53 | ingest | 4,840,000 | 2613 | 708 | 0 | 1052 | 1296 | 1296 | 4 | 3 | 14 | 85 | 0 | 0 | 1 | 6 | 1 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 1438 | 0 | 164 |
| 59 | idle | 4,860,000 | 2612 | 715 | 0 | 767 | 1296 | 1296 | 4 | 3 | 14 | 85 | 0 | 0 | 1 | 6 | 1 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 1438 | 0 | 163 |
| 65 | idle | 4,860,000 | 2612 | 715 | 0 | 767 | 1296 | 1296 | 4 | 3 | 14 | 85 | 0 | 0 | 1 | 6 | 1 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 1438 | 0 | 163 |
| 71 | idle | 4,860,000 | 2612 | 715 | 0 | 767 | 1296 | 1296 | 4 | 3 | 14 | 85 | 0 | 0 | 1 | 6 | 1 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 1438 | 0 | 163 |
| 77 | idle | 4,860,000 | 2612 | 715 | 0 | 767 | 1296 | 1296 | 4 | 3 | 14 | 85 | 0 | 0 | 1 | 6 | 1 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 1438 | 0 | 163 |
| 83 | idle | 4,860,000 | 2612 | 715 | 0 | 767 | 1296 | 1296 | 4 | 3 | 14 | 85 | 0 | 0 | 1 | 6 | 1 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 1438 | 0 | 163 |

Peak cgroup anon 2613 MiB (peak incl. cache 3358 MiB).

Growth over the ingest phase, MiB per million rows (least squares), first and last value:

| series | MiB per M rows | first | last |
|---|---|---|---|
| Java Heap | 222.8 | 260 | 1296 |
| Class | 0.0 | 4 | 4 |
| Thread | 0.0 | 3 | 3 |
| Code | -0.1 | 15 | 14 |
| GC | 4.5 | 64 | 85 |
| Compiler | 0.0 | 0 | 0 |
| Internal | 0.0 | 0 | 0 |
| Other | 0.0 | 1 | 1 |
| Symbol | 0.0 | 6 | 6 |
| Native Memory Tracking | 0.0 | 1 | 1 |
| Arena Chunk | -6.5 | 52 | 0 |
| Metaspace | 0.0 | 22 | 22 |
| Tracing | 0.0 | 0 | 0 |
| Module | 0.0 | 0 | 0 |
| Serviceability | 0.0 | 0 | 0 |
| Safepoint | 0.0 | 0 | 0 |
| String Deduplication | 0.0 | 0 | 0 |
| NMT total | 220.8 | 434 | 1438 |
| cgroup anon | 233.6 | 1512 | 2613 |
| heap used | 170.9 | 169 | 1052 |
| anon - NMT - python | 12.8 | 67 | 164 |

### rsep

engine `26.9.1`, java `25.0.4.1`, corpus rows 4860000, Python RssAnon after corpus 1011 MiB, ingest None s, rows ingested None; JVM args: `-XX:NativeMemoryTracking=summary -XX:+UseCompactObjectHeaders -Xmx3g -XX:ErrorFile=./log/hs_err_pid%p.log`

| t s | phase | rows | cg anon | cg file | cg shmem | heap used | heap commit | Java Heap | Class | Thread | Code | GC | Compiler | Internal | Other | Symbol | Native Memory Tracking | Arena Chunk | Metaspace | Tracing | Module | Serviceability | Safepoint | String Deduplication | NMT total | direct pool used | anon - NMT - python |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | setup | 0 | 1204 | 236 | 0 | 14 | 34 | 34 | 3 | 1 | 10 | 59 | 5 | 0 | 0 | 4 | 0 | 66 | 14 | 0 | 0 | 0 | 0 | 0 | 202 | 0 | -9 |
| 6 | ingest | 4,860,000 | 2889 | 240 | 0 | 630 | 1362 | 1362 | 4 | 1 | 11 | 86 | 0 | 0 | 0 | 5 | 1 | 6 | 19 | 0 | 0 | 0 | 0 | 0 | 1501 | 0 | 377 |
| 10 | ingest | 4,860,000 | 5643 | 240 | 0 | 3071 | 3072 | 3072 | 4 | 1 | 11 | 121 | 0 | 0 | 0 | 5 | 1 | 6 | 19 | 0 | 0 | 0 | 0 | 0 | 3246 | 0 | 1386 |

Peak cgroup anon 5643 MiB (peak incl. cache 5899 MiB).

### rsync

engine `26.11.1.dev0`, java `25.0.4.1`, corpus rows 4860000, Python RssAnon after corpus 1011 MiB, ingest 49.4 s, rows ingested 4860000; JVM args: `-XX:NativeMemoryTracking=summary -XX:+UseCompactObjectHeaders -Xmx3g -XX:ErrorFile=/root/.local/state/arcadedb-embedded/log/hs_err_pid%p.log`

| t s | phase | rows | cg anon | cg file | cg shmem | heap used | heap commit | Java Heap | Class | Thread | Code | GC | Compiler | Internal | Other | Symbol | Native Memory Tracking | Arena Chunk | Metaspace | Tracing | Module | Serviceability | Safepoint | String Deduplication | NMT total | direct pool used | anon - NMT - python |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | setup | 0 | 1166 | 59 | 0 | 9 | 28 | 28 | 3 | 1 | 10 | 59 | 47 | 0 | 0 | 4 | 1 | 7 | 16 | 0 | 0 | 0 | 0 | 0 | 182 | 0 | -27 |
| 8 | ingest | 680,000 | 1753 | 136 | 0 | 255 | 496 | 496 | 4 | 3 | 15 | 69 | 0 | 0 | 1 | 6 | 1 | 2 | 22 | 0 | 0 | 0 | 0 | 0 | 625 | 0 | 117 |
| 14 | ingest | 1,340,000 | 1774 | 144 | 0 | 267 | 496 | 496 | 4 | 3 | 15 | 69 | 0 | 0 | 1 | 6 | 1 | 21 | 22 | 0 | 0 | 0 | 0 | 0 | 644 | 0 | 119 |
| 20 | ingest | 1,960,000 | 1876 | 208 | 0 | 530 | 596 | 596 | 4 | 3 | 15 | 71 | 0 | 0 | 1 | 6 | 1 | 5 | 22 | 0 | 0 | 0 | 0 | 0 | 730 | 0 | 135 |
| 26 | ingest | 2,530,000 | 1998 | 234 | 0 | 549 | 712 | 712 | 4 | 3 | 15 | 73 | 0 | 0 | 1 | 6 | 1 | 5 | 22 | 0 | 0 | 0 | 0 | 0 | 849 | 0 | 138 |
| 32 | ingest | 3,030,000 | 2215 | 379 | 0 | 729 | 910 | 910 | 4 | 3 | 15 | 77 | 0 | 0 | 1 | 6 | 1 | 2 | 22 | 0 | 0 | 0 | 0 | 0 | 1047 | 0 | 157 |
| 38 | ingest | 3,630,000 | 2247 | 361 | 0 | 795 | 940 | 940 | 4 | 3 | 15 | 78 | 0 | 0 | 1 | 6 | 1 | 3 | 22 | 0 | 0 | 0 | 0 | 0 | 1079 | 0 | 157 |
| 44 | ingest | 4,120,000 | 2454 | 478 | 0 | 790 | 1144 | 1144 | 4 | 3 | 15 | 82 | 0 | 0 | 1 | 6 | 1 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 1284 | 0 | 159 |
| 50 | ingest | 4,700,000 | 2513 | 414 | 0 | 991 | 1200 | 1200 | 4 | 3 | 15 | 83 | 0 | 0 | 1 | 6 | 1 | 2 | 22 | 0 | 0 | 0 | 0 | 0 | 1344 | 0 | 158 |
| 53 | idle | 4,860,000 | 2533 | 451 | 0 | 1056 | 1224 | 1224 | 4 | 3 | 15 | 84 | 0 | 0 | 1 | 6 | 1 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 1366 | 0 | 156 |
| 56 | idle | 4,860,000 | 2533 | 451 | 0 | 1056 | 1224 | 1224 | 4 | 3 | 15 | 84 | 0 | 0 | 1 | 6 | 1 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 1366 | 0 | 156 |
| 62 | idle | 4,860,000 | 2533 | 451 | 0 | 1056 | 1224 | 1224 | 4 | 3 | 15 | 84 | 0 | 0 | 1 | 6 | 1 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 1366 | 0 | 156 |
| 68 | idle | 4,860,000 | 2533 | 391 | 0 | 1056 | 1224 | 1224 | 4 | 3 | 15 | 84 | 0 | 0 | 1 | 6 | 1 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 1366 | 0 | 156 |
| 74 | idle | 4,860,000 | 2533 | 130 | 0 | 1056 | 1224 | 1224 | 4 | 3 | 15 | 84 | 0 | 0 | 1 | 6 | 1 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 1366 | 0 | 156 |
| 80 | idle | 4,860,000 | 2533 | 130 | 0 | 1056 | 1224 | 1224 | 4 | 3 | 15 | 84 | 0 | 0 | 1 | 6 | 1 | 0 | 22 | 0 | 0 | 0 | 0 | 0 | 1366 | 0 | 156 |

Peak cgroup anon 2533 MiB (peak incl. cache 3045 MiB).

Growth over the ingest phase, MiB per million rows (least squares), first and last value:

| series | MiB per M rows | first | last |
|---|---|---|---|
| Java Heap | 186.2 | 496 | 1200 |
| Class | 0.0 | 4 | 4 |
| Thread | 0.0 | 3 | 3 |
| Code | 0.1 | 15 | 15 |
| GC | 3.7 | 69 | 83 |
| Compiler | -0.8 | 0 | 0 |
| Internal | 0.0 | 0 | 0 |
| Other | 0.0 | 1 | 1 |
| Symbol | 0.0 | 6 | 6 |
| Native Memory Tracking | 0.0 | 1 | 1 |
| Arena Chunk | -5.4 | 55 | 2 |
| Metaspace | 0.0 | 22 | 22 |
| Tracing | 0.0 | 0 | 0 |
| Module | 0.0 | 0 | 0 |
| Serviceability | 0.0 | 0 | 0 |
| Safepoint | 0.0 | 0 | 0 |
| String Deduplication | 0.0 | 0 | 0 |
| NMT total | 184.0 | 678 | 1344 |
| cgroup anon | 211.5 | 1609 | 2513 |
| heap used | 157.1 | 229 | 991 |
| anon - NMT - python | 27.5 | -80 | 158 |

### smoke

engine `26.10.2`, java `25.0.4.1`, corpus rows 100000, Python RssAnon after corpus 14 MiB, ingest 1.2 s, rows ingested 100000; JVM args: `-XX:NativeMemoryTracking=summary -XX:+UseCompactObjectHeaders -Xmx1g -XX:ErrorFile=./log/hs_err_pid%p.log`

| t s | phase | rows | cg anon | cg file | cg shmem | heap used | heap commit | Java Heap | Class | Thread | Code | GC | Compiler | Internal | Other | Symbol | Native Memory Tracking | Arena Chunk | Metaspace | Tracing | Module | Serviceability | Safepoint | String Deduplication | NMT total | direct pool used | anon - NMT - python |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | setup | 0 | 151 | 89 | 0 | 16 | 34 | 34 | 3 | 1 | 10 | 59 | 27 | 0 | 0 | 4 | 1 | 14 | 15 | 0 | 0 | 0 | 0 | 0 | 174 | 0 | -37 |
| 4 | idle | 100,000 | 563 | 114 | 0 | 105 | 320 | 320 | 4 | 3 | 14 | 65 | 0 | 0 | 1 | 6 | 1 | 61 | 22 | 0 | 0 | 0 | 0 | 0 | 503 | 0 | 46 |

Peak cgroup anon 563 MiB (peak incl. cache 689 MiB).
