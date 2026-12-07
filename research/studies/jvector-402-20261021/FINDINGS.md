<!-- REMOVE WHEN: the jvector 4.0.2 bump to ArcadeDB is decided (PR opened or dropped). -->
# jvector 4.0.2 as a drop-in for ArcadeDB main (7691ae7571), 2026-10-21

Untimed for claims: latency is indicative only (laptop, 2 cpus, other jobs running). Nothing filed, pushed or committed.

## Verdict

- Drop-in works: the one-jar swap needed no code change, no errors or warnings beyond the usual incubator notice, and the sparse index, reopen after close and INT8 paths all behave as before.
- Recall is identical to four decimals for 4.0.1, 4.0.2 default and 4.0.2 native off (FLAT and INT8, 100k SIFT, 500 queries, exact ground truth computed here). Exact scoring is symmetric, so the duplicate-neighbour fix (#738/#765) changes nothing visible here.
- Highway was active on the default 4.0.2 run (log: `Native Vector API enabled. Using NativeVectorizationProvider.` and `Highway ISA tier: avx2`; float vector class `MemorySegmentVectorFloat`). This laptop is x86_64 avx2 without avx512, JDK 25.0.4.
- Search latency: no difference outside noise at p50 (see table).
- Index build is SLOWER with Highway on this 128-d, 2-cpu setup, in every sample (ratios below); 4.0.2 with native off is about 4.0.1 speed. The mechanism is not tested (likely the per-call FFM cost on 128-d vectors at the avx2 tier); AVX-512 and aarch64 may differ, and the upstream numbers claim up to 29% faster construction on Graviton.

## What changed in the experiment

Copy of `~/build-scratch/jars-7691ae7571/arcadedb-lib` to `~/build-scratch/jars-7691-jv402/arcadedb-lib`. Exactly one file differs:

- removed `jvector-4.0.1.jar` sha256 `1a3294c25654fa0bc257714c6a91abc56dbf9d7959541bb7219e5626920950de`
- added `jvector-4.0.2.jar` sha256 `593d181d2492dec9db05a5ea14a573d72a8abc463f372a3d8e379744a60a2c15` (Maven Central, io.github.jbellis:jvector:4.0.2; same 4 transitive deps and versions as 4.0.1: commons-math3, agrona, slf4j-api, snakeyaml)

No separate native artifact: the 4.0.2 jar carries `META-INF/versions/22/libjvector-x86_64.so` and `libjvector-aarch64.so` (4.0.1 carried one `libjvector.so`). Disable with `-Djvector.enable_native_vectorization=false` (old name `jvector.experimental.enable_native_vectorization` is a deprecated alias). Needs Java 22+, `--add-modules jdk.incubator.vector` and `--enable-native-access=ALL-UNNAMED`; otherwise it silently falls back to Panama.

Program: `Jv402.java` (embedded, GraphBatch load, `CREATE INDEX ... LSM_VECTOR` maxConnections 32, beamWidth 100, addHierarchy, EUCLIDEAN, FLAT or INT8), `run.sh` (docker eclipse-temurin:25-jdk, `--cpuset-cpus 12,13`, nice 10, -Xmx2g, `-m 3g`, named containers `jv402-*`, memory gate 6 GB). Raw output in `out/` and `out/rep2/`. Table by `make_table.py`.

## Results (generated; `table.md`)


### run set: first

| quant | jvector | provider / float vector | index build s | recall@10 ef50 | ef100 | ef200 | p50 ms ef50 | ef100 | ef200 | reopen recall ef100 | open ms | sparse recall |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NONE | 4.0.1 (Panama) | PanamaVectorizationProvider / ArrayVectorFloat | 67.07 | 0.9878 | 0.9980 | 1.0000 | 0.797 | 1.082 | 1.898 | 0.9980 | 21.2 | 1.0000 |
| NONE | 4.0.2 default (Highway) | NativeVectorizationProvider / MemorySegmentVectorFloat | 97.70 | 0.9878 | 0.9980 | 1.0000 | 0.759 | 1.061 | 1.788 | 0.9980 | 30.2 | 1.0000 |
| NONE | 4.0.2 native off (Panama) | PanamaVectorizationProvider / ArrayVectorFloat | 74.28 | 0.9878 | 0.9980 | 1.0000 | 0.746 | 1.043 | 1.713 | 0.9980 | 35.0 | 1.0000 |
| INT8 | 4.0.1 (Panama) | PanamaVectorizationProvider / ArrayVectorFloat | 64.47 | 0.9832 | 0.9918 | 0.9934 | 0.756 | 1.103 | 1.674 | 0.9918 | 22.3 | - |
| INT8 | 4.0.2 default (Highway) | NativeVectorizationProvider / MemorySegmentVectorFloat | 100.71 | 0.9832 | 0.9918 | 0.9934 | 0.817 | 1.180 | 1.847 | 0.9918 | 44.1 | - |
| INT8 | 4.0.2 native off (Panama) | PanamaVectorizationProvider / ArrayVectorFloat | 72.33 | 0.9832 | 0.9918 | 0.9934 | 0.848 | 1.210 | 1.660 | 0.9918 | 16.5 | - |

### run set: rep2

| quant | jvector | provider / float vector | index build s | recall@10 ef50 | ef100 | ef200 | p50 ms ef50 | ef100 | ef200 | reopen recall ef100 | open ms | sparse recall |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NONE | 4.0.1 (Panama) | PanamaVectorizationProvider / ArrayVectorFloat | 67.44 | 0.9878 | 0.9980 | 1.0000 | 0.744 | 1.049 | 1.610 | 0.9980 | 19.5 | 1.0000 |
| NONE | 4.0.2 default (Highway) | NativeVectorizationProvider / MemorySegmentVectorFloat | 87.52 | 0.9878 | 0.9980 | 1.0000 | 0.794 | 1.084 | 1.677 | 0.9980 | 15.5 | 1.0000 |
| NONE | 4.0.2 native off (Panama) | PanamaVectorizationProvider / ArrayVectorFloat | 65.74 | 0.9878 | 0.9980 | 1.0000 | 0.698 | 0.961 | 1.538 | 0.9980 | 14.3 | 1.0000 |

### index build time ratios (indicative, 2 cpus, one sample per cell)

| run set | quant | Highway vs 4.0.1 | Highway vs 4.0.2 off | 4.0.2 off vs 4.0.1 |
|---|---|---|---|---|
| first | NONE | 1.46x | 1.32x | 1.11x |
| first | INT8 | 1.56x | 1.39x | 1.12x |
| rep2 | NONE | 1.30x | 1.33x | 0.97x |

## ArcadeDB side (read at 7691ae7571)

- `engine/pom.xml`: `<jvector.version>4.0.1</jvector.version>` (line 84) and the dependency `io.github.jbellis:jvector:${jvector.version}` (lines 218-222). The comment above the property lists internals to re-check on a bump: `GraphIndexBuilder.build()` unrolled in `buildGraphFromScratchExclusively()`, the tracked `cleanup()` wrapper (its two internal `parallelExecutor.submit(...).join()` calls) and more. The experiment shows the builds complete and close/cancel did not hang, but I did not diff jvector sources against those assumptions.
- No jvector-native artifact and no jvector system properties in the poms. Root pom already passes `--add-modules jdk.incubator.vector` and `--enable-native-access=ALL-UNNAMED` for tests; `package/.../server.sh` passes both (lines 121 and 125); the Python bindings (`jvm.py` lines 562-571) add both. So Highway would switch on by default everywhere we run on JDK 22+ x86_64/aarch64 Linux.
- `VectorApiSupport` sets `jvector.vectorization_provider=default` only for GraalVM native image; I did not test native image with 4.0.2 (new FFM `.so` resource inside the jar).
- No casts to `ArrayVectorFloat` in `index/vector`, `function/vector`, `VectorApiSupport` (only those three were checked out). `VectorUtils` uses `createFloatVector(float[])`, which still works with the native provider.
- No open ArcadeDB PR or issue bumps jvector (searched PRs and issues for "jvector"; the last bump was #8518, 4.0.0-rc.9 to 4.0.1).

## Risks

- Native library on other platforms: only linux x86_64 and aarch64 are bundled. macOS, Windows and musl fall back to Panama (documented, not tested). An unwritable or noexec temp dir, denied native access or a JVM without the flag falls back silently, so behaviour differs by deployment (the same index can run Highway on one host and Panama on another).
- Build time regression with Highway on this class of machine (table). The default is opt-out, so a plain bump would ship it; a bump that also sets `-Djvector.enable_native_vectorization=false` by default would keep 4.0.1 build speed.
- #738/#765: neighbour-ID uniqueness changes graph construction with asymmetric (PQ) scoring; the notes say more distinct edges can improve recall but cost QPS, and old graphs keep duplicates until rebuilt. Not exercised here (our INT8 recall was unchanged).
- #713: the `search(scoreProvider, topK, acceptOrds)` overload (used by ArcadeDB's approximate path, `LSMVectorIndex` line 9475) now defaults its threshold to negative infinity instead of 0.0f, so non-normalized DOT_PRODUCT can return negative scores that were filtered before. ArcadeDB's other `searcher.search` calls pass 0.0f explicitly.
- Unused by ArcadeDB (grep of imports): `OnDiskGraphIndexCompactor` (breaking constructor change), batched file sources, deferred writer.
- Float vectors become `MemorySegmentVectorFloat` (off-heap). Any code path outside the three checked dirs that assumes array backing would break only with Highway on.

## Recommendation

Not a bump PR yet: open it after a proper `tools/ab.py --noise` A/B of index build (and search) with 4.0.1 vs 4.0.2 default vs 4.0.2 native off, on this laptop and ideally on an AVX-512 or aarch64 host. The drop-in itself is safe, search and recall are equal, but the default-on Highway made builds slower here, and that is the number the DBBench lane and users care about. If the A/B confirms it, the PR should bump to 4.0.2 and either default `jvector.enable_native_vectorization=false` (documented, revisit per platform) or accept Highway if build is neutral elsewhere.

If a PR is opened, exactly:

- `engine/pom.xml` line 84: `<jvector.version>4.0.1</jvector.version>` to `4.0.2`
- optionally in `VectorApiSupport` (or server.sh `-D`): default `jvector.enable_native_vectorization` to `false` when unset
- Tests to run: `VectorApiSupportTest`, all `Issue*Vector*`/`LSMVector*` engine tests (reopen, compaction, rebuild admission, graph cancel on close #5872/#6054, delta scan, INT8 `Int8VectorHttpIT`, prefilter and grouped search), `GloVeReopenVerificationTest`, `DuplicateVectorIdGraphBuildTest`, the sparse index tests, and a run of the vector tests once with `-Djvector.enable_native_vectorization=false` and once default. Also build the GraalVM native image once (PR #10077 area).
