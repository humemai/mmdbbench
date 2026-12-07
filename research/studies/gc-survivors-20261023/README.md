<!-- REMOVE WHEN: the verdict is folded into the native GC decision in DECISIONS and the issue draft is posted or dropped. No number here goes into public docs. -->
# What survives ArcadeDB's young collections in the bulk-load phases (2026-10-23)

Question: native Serial GC spends most of its time copying live objects in young collections (`gc-split-native-20261023`: young = 72-74% of GC time, 80-82% of that is `scanGreyObjects`). Hypothesis to test: ArcadeDB's 64 KB bucket pages (cached `byte[]`) are the survivors, while 256 KB index pages sit above native's 128K large-array threshold and are not copied. UNTIMED: GC counts and bytes only, no speed claim.

## Verdict
**The hypothesis is false for bucket pages; true only for a small part.**
- Page defaults on main (`GlobalConfiguration`): buckets 64 KB (`bucketDefaultPageSize` 65,536), plain LSM indexes 256 KB (`indexDefaultPageSize` 262,144), paired external-property buckets 256 KB. So the premise about sizes is right.
- By bytes, pages are at most 7% of what survives in the docs phase: after the 2M-row load the full-GC live histogram holds 217 MB of `byte[]` in total (all cached pages and everything else), against 2,999 MB of objects that survived at least one young GC.
- By copy work, pages are about 13%: with the page cache shrunk to 4 MB (`arcadedb.maxPageRAM=4`), the JVM copy volume in docs goes 7.37 -> 6.44 GB and the survivors of age 3 or more (the long-lived part, copied again and again) go 9.3 -> 1.7 MB per GC.
- On the real native library, moving bucket pages above the threshold did **not** reduce the copy volume: `bucketDefaultPageSize=262144` docs 10.51 -> 11.97 GB. The control agrees with the threshold theory for index pages: `indexDefaultPageSize=65536` (index pages now copied) 10.51 -> 13.08 GB (+24%). So the 256 KB index pages already cost nothing; the 64 KB bucket pages are not where the copying is.
- What survives is the transaction's per-record state, about 1.5 KB per inserted document (see the table): the `MutableDocument` with its `LinkedHashMap`/`Binary`/`HeapByteBuffer`/`byte[]`, the `TransactionIndexContext` entry (`IndexKey`, `ComparableKey`, `TreeMap$Entry`, a new `HashMap` per key), the slot-rebase body copy. It lives from `save()` to commit (10,000 records, about 1.7 young collections on the native-like young size), so it is copied once or twice per collection it lives through.
- The multiplier is the number of young collections. Native's young generation is not 2,730 MB in these phases: the collections run with an eden of about 48 MB (docs and graph, 1 thread; `native_copy.py` below), so a 10,000-record transaction spans several of them and every collection copies 16-21 MB. On the JVM the same load with the full 2,730 MB young generation copies 0.96 GB in total (8 collections); with eden 48 MB it copies 7.37 GB (342 collections). Copy work is therefore roughly (young collections) x (about 20 MB), and the collection count follows allocation: dropping the UNIQUE index (about 60% of docs allocation, `../alloc-rank-20261023`) takes docs from 342 to 77 collections and 7.37 to 1.83 GB. The allocation issues already filed (#10654-#10656) are the lever for copy work as well; a survivors fix alone moves about 6% (slot merge) to 13% (page cache).
- No prototype built. Page buffers do not dominate, so the page-buffer change was not worth a build; the ablations below measure the upper bound of each candidate instead. No native engine build either.

## Method
- Engine: upstream main 1e0507a522 (engine identical to d8ea9ec589, jar `~/build-scratch/jars-d8ea9ec589`), JDK 21 container, `-XX:+UseSerialGC -Xmx8g -Xms8g`, 4,5,8-15 cores, through `quiet_build.sh`. Workload `SurvivorPhases.java` = docs (2M rows, UNIQUE index, 10,000 per tx) and graph (`GraphBatch`, 600k vertices, 1.8M edges) of `../alloc-rank-20261023/AllocPhases.java`, one client thread.
- Young sizes: `-Xmn2730m` (native's maximum young), `-Xmn512m`, and `-Xmn144m -XX:SurvivorRatio=1` (eden 48 MB, what native shows in docs/graph). Copied bytes per young GC = survivor space after + (tenured after - tenured before), from `-Xlog:gc,gc+age=trace,gc+heap=debug` (`jvm_copy.py`). Age tables from `gc+age`.
- Survivors by type: `-XX:MaxTenuringThreshold=0` promotes whatever is alive at a young GC at once; `GC.class_histogram -all` (no forced full GC) at phase begin and end; the difference is the bytes of objects that survived at least one young GC (dead ones included, no full GC ran in docs). `hist_diff.py`. Mid-transaction live histograms (forced full GC, separate run, `out-base-hist-xmn2730`): 5,000 documents into a transaction hold 5.4 `LinkedHashMap$Entry`, 1.1 `LinkedHashMap`, 1.1 `HeapByteBuffer`, 1.2 `HashMap` per record.
- JFR `OldObjectSample` (for `byte[]` array lengths) produced no events in this setup and was dropped; the `byte[]` average size (103 B) and the 217 MB total stand in for it.
- Native: dev1 wheel (sha256 b9a486...c2da6), `-Xmx8g -XX:+PrintGC -XX:+VerboseGC -XX:+PrintGCTimes` as in `gc-split-native-20261023`, 1 client thread, `SP_STOP=graph`, 3M docs / 1M vertices / 3M edges. Copied per collection = Survivor after + (Old after - Old before) from the Eden/Survivor/Old lines (`native_copy.py`). The only difference between arms is an engine page-size system property. Native heap histograms: not available in the library, not tried.
- Caveats: one run per arm, so differences of a few percent are noise; the graph survivor table is approximate (negative `[I` counts show arrays that were freed during the stretch); the JVM Serial collector is HotSpot's, not Graal's (it copies large arrays too, which is why the page-size test is on native).

## Survivors by type
Docs (2M inserts), `-Xmn144m -XX:SurvivorRatio=1 -XX:MaxTenuringThreshold=0`:
docs-begin -> docs-end: 2999 MB net new in heap
| class | count | MB | % | avg B |
|---|---|---|---|---|
| [B | 7933220 | 785.9 | 26.2 | 103 |
| java.util.LinkedHashMap$Entry | 9963722 | 380.1 | 12.7 | 40 |
| [Ljava.util.HashMap$Node; | 3981211 | 352.4 | 11.7 | 92 |
| java.util.HashMap$Node | 7948283 | 242.6 | 8.1 | 32 |
| java.util.LinkedHashMap | 1989928 | 121.5 | 4.0 | 64 |
| java.nio.HeapByteBuffer | 2098240 | 112.1 | 3.7 | 56 |
| java.lang.Integer | 7253456 | 110.7 | 3.7 | 16 |
| java.util.HashMap | 1997963 | 91.5 | 3.0 | 48 |
| java.lang.String | 3958039 | 90.6 | 3.0 | 24 |
| com.arcadedb.database.Binary | 2091778 | 79.8 | 2.7 | 40 |
| com.arcadedb.database.MutableDocument | 1990000 | 75.9 | 2.5 | 40 |
| com.arcadedb.database.TransactionIndexContext$IndexKey | 1988000 | 75.8 | 2.5 | 40 |
| java.util.TreeMap$Entry | 1985476 | 75.7 | 2.5 | 40 |
| [J | 824 | 69.3 | 2.3 | 88217 |
| com.arcadedb.database.DatabaseRID | 2000602 | 61.1 | 2.0 | 32 |
| [Ljava.lang.Object; | 2101084 | 48.7 | 1.6 | 24 |

Graph (600k vertices, 1.8M edges), same settings, approximate:

graph-begin -> graph-end: 2267 MB net new in heap
| class | count | MB | % | avg B |
|---|---|---|---|---|
| [B | 5706818 | 540.0 | 23.8 | 99 |
| [Ljava.util.HashMap$Node; | 1799767 | 223.2 | 9.8 | 130 |
| java.util.HashMap$Node | 7091709 | 216.4 | 9.5 | 32 |
| java.nio.HeapByteBuffer | 3602680 | 192.4 | 8.5 | 56 |
| [J | 88868 | 147.1 | 6.5 | 1736 |
| com.arcadedb.database.Binary | 3602615 | 137.4 | 6.1 | 40 |
| com.arcadedb.database.RID | 5229923 | 119.7 | 5.3 | 24 |
| [I | -1290 | 98.1 | 4.3 | 102862696 |
| java.util.LinkedHashMap$Entry | 2281893 | 87.0 | 3.8 | 40 |
| java.util.LinkedHashMap | 1198537 | 73.2 | 3.2 | 64 |
| java.lang.Integer | 4444186 | 67.8 | 3.0 | 16 |
| com.arcadedb.graph.MutableVertex | 1198525 | 54.9 | 2.4 | 48 |

Per record in docs: 4 `byte[]` (average 103 B: record body, rebase body, others), 5 `LinkedHashMap$Entry`, 2 `HashMap$Node[]`, 4 `HashMap$Node`, 3.6 `Integer`. Graph survivors are the batch buffers and the record objects (`RID` 5.2M, `Binary` + `HeapByteBuffer` 3.6M, `MutableVertex` 1.2M, edge lists as `long[]`/`int[]`).

## Young GC copy volume (JVM)

| arm | young GCs | copied GB | copied per GC MB |
|---|---|---|---|
| Xmn2730m (native max young), docs | 8 | 0.96 | 131.1 |
| Xmn2730m (native max young), graph | 2 | 1.32 | 677.6 |
| Xmn512m, docs | 40 | 1.28 | 31.6 |
| Xmn512m, graph | 13 | 2.18 | 187.7 |
| native-like eden 48 MB, docs | 342 | 7.37 | 23.1 |
| native-like eden 48 MB, graph | 112 | 5.32 | 52.0 |

## Ablations (JVM, docs, native-like young size)
Each arm switches one structure off to see how much copy work it carries. 'No index' also removes about 4/5 of the allocation, so its GC count is lower: compare copied per GC, not the total.

| arm (JVM, docs 2M rows, one client) | young GCs | copied GB | copied per GC MB | age 1 / age 2 / age 3-15 MB (GCs 20-60) |
|---|---|---|---|---|
| base (eden 48 MB, survivor 48 MB, threshold 15) | 342 | 7.37 | 23.1 | 11.6 / 1.0 / 9.3 |
| txPageSlotMerge=false | 330 | 6.93 | 21.8 | 11.9 / 1.0 / 10.6 |
| page cache 4 MB (maxPageRAM=4) | 351 | 6.44 | 19.3 | 12.3 / 1.8 / 1.7 |
| no UNIQUE index on id | 77 | 1.83 | 25.9 | 7.5 / 1.9 / 13.3 |
| no index, no slot merge | 67 | 1.74 | 27.0 | 5.6 / 2.1 / 17.1 |
| no index, cache 4 MB | 77 | 1.05 | 14.8 | 7.7 / 1.9 / 3.8 |

Age 1 = first collection survived, age 3-15 = long-lived (copied at every collection until promotion). Shrinking the page cache empties the age 3-15 column (pages are what lives that long); slot merge off barely moves it.

## Native (dev1 wheel)

| arm (native dev1, 1 thread, 3M docs, 1M vertices, 3M edges) | phase | young GCs | eden MB | copied GB | copied per GC MB | young GC s |
|---|---|---|---|---|---|---|
| default (bucket 64K, index 256K) | docs | 652 | 48 | 10.51 | 16.3 | 10.7 |
| default (bucket 64K, index 256K) | graph | 273 | 45 | 16.37 | 20.8 | 11.5 |
| bucketDefaultPageSize=262144 | docs | 615 | 48 | 11.97 | 19.8 | 10.3 |
| bucketDefaultPageSize=262144 | graph | 266 | 51 | 17.80 | 29.0 | 10.2 |
| indexDefaultPageSize=65536 | docs | 787 | 48 | 13.08 | 16.5 | 11.7 |
| indexDefaultPageSize=65536 | graph | 321 | 42 | 17.64 | 19.5 | 11.9 |

Eden is about 48 MB in every arm (the policy, not a setting of ours); each collection copies 16-29 MB.

## Files
`SurvivorPhases.java`, `run_jvm.sh` (usage in header; `chain_jvm.sh`, `chain2-5.sh` = the arms), `run_native.sh`, `jvm_copy.py`, `native_copy.py`, `hist_diff.py`, `tables.md` (generated tables), `out-*` (run.log, phases.tsv, histograms; `gc.log` and the native logs are gitignored, 1-2 MB each). Issue: `issue-tx-pending-insert-footprint.md` (posted as ArcadeData/arcadedb#10661, no prototype behind it). Native GC policy: `oracle-issue-draft.md` (draft for oracle/graal, NOT posted, awaiting review; made by `make_oracle_draft.py` from `out-native*/` with `eden_stats.py`).

## Why native's eden is 48 MB (2026-10-23, GraalVM CE 25.4.4.1.1 source, tag vm-25.4.4.1.1)
- It is the initial size, never changed: Adaptive2 starts with a 128 MB heap, `INITIAL_NEW_RATIO = 1` (young 64 MB) and `INITIAL_SURVIVOR_RATIO = 8` (8 MB per survivor space), so eden = 64 - 16 = 48 MB, the `Eden: 48.42M` of GC(0). It only grows when `mutatorTimePercent() < throughputGoal` (`GC_TIME_RATIO = 1`, a 50% goal) or when collections are closer than `MIN_GC_DISTANCE_SECOND = 0.020`. Young GC is about 20% of the docs phase and collections are about 74 ms apart, so neither fires. The pause goal is unbounded. Copy volume is not an input.
- `-Xms8g` (initial heap = max heap) takes the `initialYoung = maxYoung` branch. Confirming native run (`run_native_xms.sh`, `out-native-xms`, untimed, one run): docs 16 young GCs and 2.12 GB copied (was 652 and 10.51 GB), eden about 1.8 GB; graph 8 young GCs and 3.16 GB copied (was 273 and 16.37 GB).
- So for the bindings: a native process that loads big batches should start with `-Xms` equal to `-Xmx` (a decision for DECISIONS, not made here).
