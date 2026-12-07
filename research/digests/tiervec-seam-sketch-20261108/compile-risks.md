# tiervec seam and adapter sketch: compile and behavior risk list (2026-11-08)

UNVERIFIED SKETCH. Nothing was compiled: javac and the build tool are denied from a session shell (queue guard). Each item says how I know, or that I did not read the thing. Worktree `$BUILD_SCRATCH/arcadedb-tiervec-sketch`, seam commit `88b3d4d308`, adapter commit `99612c1fc6`.

## A. Things that may not compile (names or signatures I did not read)

| # | risk | basis |
|---|---|---|
| A1 | `bindRid(rid)` in `LSMVectorIndex`: used by `boundRidForProvider`. Declaration, visibility and return type were not read; I assumed it returns `RID` because the search code builds `new Pair<>(bindRid(rid), ...)` into a `List<Pair<RID, Float>>`. | called at the searchNeighbors body, declaration not read |
| A2 | `mutable.getOSFile()` in `directoryForProvider`: `mutable` is the `LSMVectorIndexMutable` field; `getOSFile()` was only seen on `compactedSubIndex` in `drop()` (both extend `PaginatedComponent`). | `drop()` body read |
| A3 | `IndexReplayConclusion.publishIndexReplay()`: my override in `VectorIndexReplayUndo` has no `throws`. The default method's exact signature (throws clause, other overloads) was not read. | note says "default publishIndexReplay() (75)"; file not re-read |
| A4 | `Pair.getSecond()` in `TierVecProvider` (comparator). Only `getFirst()` (line 40) and the constructors were seen. | `utility/Pair.java` head |
| A5 | tiervec API names: `TieredIndex.Stats` accessors `seals()`, `merges()`, `tailSize()`, `segments()`, `bytesHeld()` (taken from the record header at `TieredIndex.java:168`), `Hit.id()`, `Hit.score()`, `TieredIndex.IdVector(long, float[])`, `Config.defaults()`, the 3- and 4-argument `search`. Checked against the public method list only. | grep of the public methods |
| A6 | Definite assignment: `final TieredIndex current;` assigned in the `default ->` arm of a `switch (state)` statement whose other arms `return`. javac should accept it; I did not run it. | reasoning |
| A7 | `fresh.rebuildFrom(() -> new Iterator<>() { ... })`: diamond on an anonymous class inside a lambda whose target is `Iterable<IdVector>`. Legal from Java 9 if the inferred type is denotable. | reasoning |
| A8 | `journal.stagedBatch(Batch::new)` where `Batch` is a private nested class of the caller: inference of `T`. | reasoning |
| A9 | `VectorIndexProvider.ReplayJournal` is implemented by a package-private class and exposed through a public interface; `JVectorProvider` downcasts. Fine for javac, flagged by reviewers. | reasoning |
| A10 | `LSMVectorIndexHost.scanLive` uses `locations.getAllVectorIds().filter(locations::isLive)`: `getAllVectorIds()` returns `IntStream` (line 1035), `isLive(int)` is public (793). | read |
| A11 | `LSMVectorIndexHost.liveCount` casts `getActiveCount()` (long) to int. | read |
| A12 | `TransactionVectorOverlay.forEachPending` reads `entry.vector.length()` and `.get(i)` of jvector's `VectorFloat<?>`; the interface of jvector 4.0.2 was not opened. | jvector 4.0.2 from the engine pom |
| A13 | Module pom: `<release combine.self="override"/>` to turn off the parent's `--release 21` so that `--add-modules jdk.incubator.vector` is accepted. The parent's compiler plugin configuration was not read; the tiervec repo's own pom does the same with source and target. `ai.humem:tiervec:0.1.0-SNAPSHOT` must be installed in the local repository: not checked. | tiervec `pom.xml` lines 26-78 |
| A14 | Name clash: the engine has `VectorApiSupport.configureJVectorProvider()` and a test `JVectorProviderSelectionTest` about jvector's own vectorization provider. I did not grep for an existing class called `JVectorProvider`; the new class is package-private in `index.vector`. | not checked |
| A15 | The pre-commit hooks (xml check) passed on both commits; nothing else of the repo's static gate was run (formatter, license plugin, enforcer, javadoc). The first attempt of the adapter commit failed the xml check on `--` inside an XML comment; fixed. | hook output |

## B. The SEAM may compile and still change behavior

| # | risk | why |
|---|---|---|
| B1 | `isWarm()` now creates the provider. During a schema reload the engine calls it on the live index; with the default it only reads a field, but creation reads `metadata.provider` and the setting. A bad `provider` name would now throw there. | `LSMVectorIndex.isWarm` |
| B2 | Lazy creation and `setMetadata`: if the metadata object is replaced after the first use (schema reload path), a changed `provider` is ignored until the next instance. | design of A4 point in counts.md |
| B3 | The two moved blocks run inside the same locks and in the same order, but through one virtual call; semantics are the same by construction, not by test. The existing tests that cover them (delta scan, undo, rollback: `DeltaScanVectorSearchTest` and the replay-undo tests) must run. | counts.md |
| B4 | `provider` metadata key: `Issue5607VectorIndexMetadataTest` (or any test that pins `USER_METADATA_KEYS`, the `toJSON` key order, or the list of `GlobalConfiguration` entries and their documentation) may fail. Not read. | metadata class |
| B5 | `getUserMetadataValue("provider")` returns `null` when unset, so the key never shows in the user-metadata listing and `schema.json` stays byte-identical. Checked by reading `IndexMetadata.java:199-214`, not by a test. | read |
| B6 | `searchNeighbors` now has `final int k` in the delegator; the renamed body keeps `int k` (the body reassigns it). | read |

## C. The ADAPTER: semantic risks

| # | risk | why |
|---|---|---|
| C1 | Assumption A1 in `TierVecProvider.apply`: a batch published while the provider is COLD is dropped, because the build that runs later reads the records. That holds only if `publishIndexReplay()` runs after the commit's pages are visible to a reader on another thread. `TransactionContext.reset` and the commit order were not read. | contract note 7.3 |
| C2 | Eager replay with deferred publish leaves a window in which the host already hides the old id (tombstoned) and the tier has not yet got the new one: a committing transaction's own record is briefly in neither. Windows of other transactions are the same as today. | reasoning |
| C3 | `scanLive` runs on the host executor thread; reading pages from a thread with no database context may need `DatabaseContext` initialisation. Not read. | reasoning |
| C4 | `readPersistedVectorArray` for a quantized or BINARY encoding (gap G3). | not read |
| C5 | `admitOnlineRebuild()` may have side effects (cooldown timestamps); `tryAcquireBuild` calls it once per build. | `LSMVectorIndex.java:6504`, body not read |
| C6 | The graph machinery guards cover five entry points. `buildGraphFromScratch*` has 22 mentions and is not guarded: CREATE INDEX over existing records and `compact()` still build a jvector graph for a tiervec index. Grouped, approximate and BINARY search paths would run on a missing graph. | counts.md |
| C7 | Back pressure: `TieredIndex.add` can park the caller up to 10 s while the host holds the index write lock (non-transactional put path only; transactional publish runs on the committing thread under its file locks). | contract gap MU6 |
| C8 | `onRenumber` is called under the write lock and closes the old tier (`close()` joins the tier worker for up to 30 s per the contract note). | `TieredIndex.close` |
| C9 | The id model needs `vectorId` to stay a non-negative int; `(int) id` is used both ways. | contract note F1 |
| C10 | `tiervec` needs `--add-modules jdk.incubator.vector` at run time on the engine JVM, and in a native image the scalar twin of `Kern` does not exist (gap X1). | contract note |
| C11 | Distances: COSINE and EUCLIDEAN conversions are derived, DOT is a guess; a parity test between providers on the same data is the first test to write. | contract gap SE6 |

## D. What I could not determine

- Whether any of A1 to A14 fails: no compiler.
- Run time of the vector unit tests (not measured); how many tests are in `index/vector` (a listing cut at 40 files showed 40).
- Whether the HA node-local checksum test (`Issue9638NodeLocalFilesChecksumTest`) needs more than the extension list, or sub-directories.
- Whether maintainers would accept a public `VectorIndexProvider` (the sketch makes it public so a provider can live in another artifact; a package-private interface would do for a seam-only PR and be widened later).
