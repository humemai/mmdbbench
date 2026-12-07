<!-- REMOVE WHEN: the native go/no-go is decided and recorded in DECISIONS; fold the numbers there. No number in this folder goes into public docs. -->
# Native preview bulk-load allocation (2026-10-22)

Question: the native image spends 14-20% of a run in Serial GC (see `../native-scale-20261022/README.md`). Which allocation on the docs and graph load paths is ours (glue), and how much can we cut? Branch `native-alloc` (worktree `~/build-scratch/wt-native-alloc`, from origin/native-preview 8505d874c9).

## Method
No perf, no async-profiler. The glue classes (`org.humemai.nativelib.Json`, `BulkOps`, `NativeExtras`) run unchanged on HotSpot, so `harness/AllocHarness.java` calls the same code the C entry points call, on a real database (engine 26.11.1-SNAPSHOT jars of the venv, GraalVM CE 25.4.4.1.1 JDK, `-XX:+UseSerialGC -Xmx1g -Xmn256m`, cores 4-9), and reads `ThreadMXBean.getCurrentThreadAllocatedBytes` around each stage. JFR `jdk.ObjectAllocationSample` (profile settings) gave the per-site split. Old = origin/native-preview code (`harness/old/.../JsonOld.java` is its Json.java verbatim apart from `null` for `WordFactory.nullPointer()`, which HotSpot cannot run). Allocated bytes are exact; GC counts on this small JVM heap are a direction only. `harness/ParityCheck.java`: 2.5M numbers (bit-identical doubles, same longs, same errors) and 47,504 random rows (0-20 keys, escapes, unicode, nesting, tags) compared with the old parser: same values, same entry order, 0 differences (`harness-parity.txt`).

Workload = the scale probe's: docs `{"id","grp","cat","val","txt"}` in 10,000-row chunks into a type with a UNIQUE index on id, commit per chunk; graph = vertices `{"id"}` plus 3 edges per vertex, 10,000 per crossing.

## Where the garbage is (JFR, docs path, share of all allocation, new code)
| share | site | whose |
|---|---|---|
| 23.8% | `RidHashSet.<init>` called from `LSMTreeIndexMutable.get` (`new RidHashSet()` = int[256] + long[256], about 3 KB per call, once per row for the unique-index check) | engine |
| 7.3% | `Json.number` (before the fix: `Double.parseDouble` scratch, `FDBigInteger`, substring Strings) | glue |
| 6.7% | `CachedPage.useAsImmutable` | engine |
| 6.5% | `LSMTreeIndexAbstract.encodeStrings` | engine |
| 4.8% | the harness's own text builder | harness |
| 2.9% | `TransactionIndexContext.addIndexKeyLock`, 2.9% `MutableDocument.putProperty`, 2.7% `Binary.<init>`, 2.5% `BasePage.slice` | engine |

Per docs row about 8.3 KB is allocated end to end; the glue part is the parse (1260 B/row before, 498 B/row after) plus the text copies. The glue was about 14% of allocation, the engine 86%. So allocating less in our glue can cut roughly 10% of garbage on the docs path, not 50%: the engine's per-row unique-index lookup alone is twice the glue's whole share. That is an engine finding (a lazily created or reused RidHashSet in `LSMTreeIndexMutable.get`, and the `HashSet` and `TempIndexCursor` beside it), same on the JVM, where G1 pays 1-2% for it.

## What changed (all in our glue)
1. `arcadedb_n_insert_rows`: no String of the chunk (`CTypeConversion.toJavaString` made a byte[] and a String, 2 copies of the text) and no tree. The C buffer is copied once into a per-thread scratch `byte[]` (`ArcadeNative.chars`), `Json.rows` parses it row by row into ONE reused HashMap (cleared per row; a fresh map after a row with more than 12 entries, because a grown table would iterate a later row in another order than the old fresh map) and `BulkOps.insertRows` sets the properties and saves, in the same entry order as before.
2. `Json`: parses a `byte[]` (same grammar and errors, `String` entry points kept for small callers); short ASCII keys and values come from a 1024-slot direct-mapped cache on inputs of 4 KB or more (no String per key per row); integers of up to 18 digits are summed without a substring; decimals of up to 18 digits with `m <= 2^53` and at most 22 fraction digits take one exact division `m / 10^k` (correctly rounded, equal to `Double.parseDouble`, checked on 2M doubles), others fall back to `parseDouble`.
3. `arcadedb_n_gb` `create_vertices`: rows are streamed into the property arrays the engine takes (no list of maps), and Python (`NativeGraphBatch.create_vertices`) now sends 10,000 vertices per crossing instead of all of them in one JSON text (the scale probe's graph phase sent 1,000,000 rows as one 15 MB text, one parse tree of 1M maps and one 12 MB reply: that is what the Serial GC had to copy, the 1.1-1.9 s pauses in the graph phase). The JPype wrapper chunks at 100,000 already.
4. `new_edges` without properties: Python sends two `;`-joined RID texts per 10,000 edges (as `EdgeBatcher.newEdgesJoined` takes them on JPype) and Java reads each RID straight into `new RID(bucket, position)`; one shared empty property array. 1101 -> 555 B/edge in the harness.

## Harness result (allocated bytes, same machine)
| path | before | after |
|---|---|---|
| docs, parse only | 1260 B/row | 498 B/row |
| docs, whole path (parse + engine) | 9286 B/row | 8344 B/row (-10%) |
| graph, vertices (parse + engine) | 7687 B/vertex | 7405 B/vertex |
| graph, edges (parse + newEdge) | 1101 B/edge | 555 B/edge (-50%) |
| docs, GCs on the 256 MB young JVM Serial heap | 14 | 12 |
| graph, same | 16 | 14 |
(`harness-run2.txt`; run 1 is the same before the double fast path.)

## Native image before/after (untimed, docs + graph phases, T=1 and T=8)
See `compare.py` output below once `probe.done` exists (resume step).


## Native before/after (2026-10-22)

Native image, before (baseline image) vs after (branch native-alloc cc712b83a7), docs and graph phases only, `-Xmx8g`, Serial GC, untimed single runs (directions only; any speed claim goes through ab.py). Parity of the after wheel: 979 passed, 0 failed.

| run | phase | | wall s | pauses | pause total s | max ms | p99 ms | full GCs | max full ms | pause % of wall |
|---|---|---|---|---|---|---|---|---|---|---|
| native-t1 | docs | before | 57.637 | 687 | 14.777 | 76.1 | 59.0 | 38 | 76.1 | 25.6 |
| native-t1 | graph | before | 50.822 | 122 | 20.885 | 1153.1 | 1122.8 | 7 | 1153.1 | 41.1 |
| native-t1 | docs | after | 55.368 | 684 | 13.174 | 81.1 | 49.8 | 37 | 81.1 | 23.8 |
| native-t1 | graph | after | 43.076 | 281 | 13.432 | 657.2 | 334.2 | 13 | 657.2 | 31.2 |
| native-t8 | docs | before | 43.058 | 109 | 19.138 | 368.5 | 351.9 | 10 | 368.5 | 44.4 |
| native-t8 | graph | before | 41.856 | 44 | 11.624 | 1898.6 | 1898.6 | 3 | 1898.6 | 27.8 |
| native-t8 | docs | after | 41.112 | 129 | 17.934 | 305.6 | 290.0 | 13 | 305.6 | 43.6 |
| native-t8 | graph | after | 36.517 | 46 | 6.591 | 1415.9 | 1415.9 | 4 | 1415.9 | 18.0 |
