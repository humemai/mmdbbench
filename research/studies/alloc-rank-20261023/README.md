<!-- REMOVE WHEN: the drafts below are posted or dropped, and the numbers are folded into the native go/no-go in DECISIONS. No number in this folder goes into public docs. -->
# Next ArcadeDB allocation hotspots after the RidHashSet fix (2026-10-23)

Question: native (GraalVM CE, Serial GC only) loses 14-20% of large runs to GC (`../native-scale-20261022`, `../native-alloc-20261022`). The RidHashSet fix (#10582, upstream #10621, merged d8ea9ec589) took one site out. Which engine allocation sites are next, by bytes?

UNTIMED. Bytes only, no speed claim anywhere in this folder.

## Method
- Engine: upstream main 1e0507a522. Its engine is byte-identical to d8ea9ec589 (the only commit between them removes the Python bindings), so the jar `~/build-scratch/jars-d8ea9ec589` is main's engine, JDK 21 (`maven:3.9-eclipse-temurin-21` container, `-XX:+UseSerialGC -Xmx4g -Xmn256m`), run through `quiet_build.sh` (NEED_GB=8, cores 4,5,8-15).
- `AllocPhases.java` = the scale probe's phases in plain Java, one client thread, one JVM: docs (2M rows `{id,grp,cat,val,txt}`, UNIQUE index on id, 10,000 per tx), graph (`GraphBatch`, 600k vertices with indexed id, 1.8M edges, parallel flush), reads (150k point lookups `WHERE id=?`, 150k `expand(out('E'))`, 30 full scans `count(*) WHERE grp=?`), vector (200k x 128 floats load, `CREATE INDEX LSM_VECTOR`, 3,000 `vectorNeighbors`). Exact bytes per phase from `ThreadMXBean.getTotalThreadAllocatedBytes` (all threads); the split by site from JFR `jdk.ObjectAllocationSample` (profile settings, throttle 5000/s), `Analyze.java` (RecordingFile) buckets samples by phase window and prints three views: top frame, first `com.arcadedb` frame (with line), and inclusive (any `com.arcadedb` method in the stack).
- Repeat: run 1 (`out-d8ea9ec589-run1`, reads in one phase) and run 2 (`out-d8ea9ec589`) agree: docs 8530 vs 8498 B/row.
- Prototype: `proto.patch` (two small fixes, below) built on 1e0507a522, same harness, `out-proto-alloc`.
- Caveat on JFR: weights are TLAB-refill samples, so shares are statistical (hundreds to thousands of samples per phase), and a site that runs once per task can be over-credited. `DatabaseContext.init:76` (`ThreadLocalMap.set`, 12% of the scan phase) is such an artifact (a once-per-task call cannot allocate 2 GB); it is not a candidate.

## Bytes per phase (current main, run 2)
| phase | units | total | per unit |
|---|---|---|---|
| docs | 2,000,000 rows | 17.0 GB | 8498 B/row |
| graph | 600k vertices + 1.8M edges | 5.5 GB | 2306 B per vertex-or-edge |
| reads_point | 150,000 | 1.5 GB | 10,114 B/query |
| reads_expand | 150,000 | 4.0 GB | 26,962 B/query |
| reads_scan | 30 scans x 2M rows | 21.0 GB | 351 B/scanned row |
| vec_load | 200,000 | 0.83 GB | 4175 B/row |
| vec_build | 200,000 | 7.2 GB | 35,989 B/row, 87% inside jvector (`NodeArray`, score-provider lambdas), not ArcadeDB code |
| vec_search | 3,000 | 0.27 GB | 89,616 B/query |
(The docs figure here, 8.5 KB, is higher than the 5.0 KB of the #10582 PR: that was one thread on a 200k-row index; this is all threads, 2M rows, so the index has more pages to walk per lookup.)

## Already fixed
- `RidHashSet` in `LSMTreeIndexMutable.get`: #10582, fixed by #10621. On main it is gone as a 3 KB site (the empty `RidHashSet` object, 0.4% of docs, and the two `HashSet`s and `TempIndexCursor`, ~1%, are what is left of it).
- Nothing else in the engine changed between d8ea9ec589 and main. No upstream issue or PR found for any site below (searched issues and PRs on ArcadeData/arcadedb 2026-10-23 for: PageId hashCode, useAsImmutable, ImmutablePage/Binary/ByteBuffer wrap, bloom filter allocation, mightContain, searchInNonCompactedIndex, PositionalParameter, String.valueOf paramNumber, ScanWithFilterStep, per-row scan allocation, getUnsignedNumberAndSize, Objects.hash). Closest: #10582/#10621 (ours; the #10621 PR text says the per-page `Binary`/`slice()` and `useAsImmutable` "are left for a separate change"), #5522 (bloom filter per compacted series, lvca, merged; its own comment calls the probe allocation-free), #10007 (LIKE no longer compiles a regex per row; shows per-row fixes are taken). Search rate limit hit once during the run; the six queries that failed were repeated afterwards and returned nothing.

## Ranked table (plausibly avoidable sites, by bytes)
Shares are of the phase's bytes; B/op = share x the phase's B/unit above.
| # | site (current main) | phase | share | B/op | state |
|---|---|---|---|---|---|
| 1 | `PageManager.getImmutablePage` -> `CachedPage.useAsImmutable` -> `new ImmutablePage` + `Binary` + `ByteBuffer.wrap` for every page a lookup touches; plus `new Binary(currentPage.slice())` per page in `searchInNonCompactedIndex` | docs (unique check at commit, `LSMTreeIndexMutable.get`; 57.5% of docs bytes inclusive) | 27.9% useAsImmutable inclusive, ~11% slice+Binary+PageId (lines 416-417, `BasePage.slice`) | ~2.4 KB/row + ~0.9 KB/row | open, no fix yet; draft |
| 2 | `PageId.hashCode` = `Objects.hash(database, fileId, pageNumber)`: varargs `Object[3]` + boxed ints on every `new PageId` (the cached hash never helps because the PageId is new each time) | docs 7.6%, graph 4.6%, reads_point 5.3%, vec_search 3% | | 650 B/row docs | prototype: docs -628 B/row (-7.4%), graph -3.8%, point reads -6.5%; draft |
| 3 | Bloom probe `LSMTreeIndexBloomFilter.mightContain`: documented as "allocation-free", but calls `getImmutablePage` (wrapper chain of row 1) and `new PageId` once per series per lookup | docs, 12.0% inclusive | | ~1.0 KB/row (overlaps rows 1 and 2) | open; draft (same issue as 1) |
| 4 | Scan, per scanned row: `PositionalParameter.getValue` builds `String.valueOf(paramNumber)` on every filter evaluation (13.1%); `ScanWithFilterStep` builds a `ResultInternal` for every row, also rejected ones (17.6%); `BucketIterator.readSlot` builds a `RID` that `upgradeRID` replaces by a `DatabaseRID` (8.6% + 5.6%) | reads_scan | 45% together | 46 + 62 + 50 B/row of 351 | prototype of the first: -13.7% scan bytes (351 -> 303 B/row); draft |
| 5 | `Binary.getUnsignedNumberAndSize` / `BasePage.readNumberAndSize` return a new `long[2]` per varint read (61 references in engine/src/main) | scan 7.7%, graph 3.6%, vec_search 4.0% | | ~27 B/row scan, ~83 B per unit graph | open; draft |

Not drafted (weak or not ours):
- vec_build: 87% jvector internals (`NodeArray`, `BuildScoreProvider` lambdas, `IntHashSet`); a third-party library, and it is a one-off build.
- Page copy-on-write (`MutablePage.<init>`, `Binary.copyOfContent`, WAL buffer `createTransactionBuffer`): one page copy per modified page per tx, inherent to the design; 11% of vec_load, 4% of graph.
- `trackRebasableInsert` `Arrays.copyOfRange` per single-slot insert (3.9% of graph): needed for the rebase replay.
- Point/expand query planning: 10 KB and 27 KB per query spread over AST `copy()` (`PCollection`, `BaseExpression`, `FunctionCall`, `Expression`), `FetchFromIndexStep.copy`, `findBestIndexFor`, `ArrayList.grow`; no single site above 5%. A plan-cache or lazy-copy question for the SQL owners, not a one-line fix.
- `vec_search`: `VectorHeapBudget.liveHeapBytes:100` (13%: `ObjectName.construct` per search, JMX) and `deserializeValue` of the float[] per reranked candidate (26.5%); small in absolute bytes (0.27 GB). Worth a line in a later vector issue, not now.
- `ThreadLocalMap.set` under `DatabaseContext.init` in scans: sampling artifact, see above.
- `slice()` doing `duplicate()` then `slice()`: JFR shows no `HeapByteBuffer.duplicate` allocations, so escape analysis already removes the duplicate; switching to `ByteBuffer.slice(index, length)` would save nothing measurable. Checked and dropped.

## Prototype (proto.patch, two lines of intent, behaviour unchanged)
1. `PageId.hashCode`: `31 * (31 * (31 + Objects.hashCode(database)) + fileId) + pageNumber`, the same value `Objects.hash` gives, no varargs, no boxing.
2. `PositionalParameter`: the lookup key for 0..63 comes from a static `String[]`, others from `String.valueOf` as before (getValue and bindFromInputParams).
Result (all threads, same sizes; run 2 -> proto): docs 8498 -> 7870 B/row; graph 2306 -> 2219 B/unit; reads_point 10,114 -> 9,452; reads_expand 26,962 -> 26,424; reads_scan 351 -> 303 B/row; vec_search 89,616 -> 86,320. Tests were NOT run on the prototype; it is evidence for the size of the effect, not a PR.

## Files
`AllocPhases.java`, `Analyze.java`, `run.sh` (usage: `NEED_GB=8 JOB_MEM_GB=9 quiet_build.sh ./run.sh <jars sha>`; `jars-proto-alloc` for the patch via `build_proto.sh`), `out-*/analysis.txt` (top 25 per view), `out-d8ea9ec589/analysis70.txt` (top 70), `phases.tsv` (phase windows and exact bytes; run.log is gitignored). JFR files are not kept (3 MB, in `out-*/alloc.jfr`, untracked). Drafts: `issue-lsm-lookup-page-access.md`, `issue-sql-scan-per-row.md`, `issue-varint-long-array.md`.
