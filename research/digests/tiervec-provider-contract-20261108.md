# tiervec provider contract: design note (2026-11-08)

Private notes, never push. Design only: no code written, no queue file edited, no workload started. The user's decision (2026-11-08, "i go with your recommendations"): integrate as option A of the integration note (a provider behind LSM_VECTOR's search and rebuild paths, first PR a no-behavior-change seam with the current jvector graph plus delta buffer as the default provider, tiervec later as an opt-in provider chosen by a metadata key, segment files node-local). The user's question: how much does tiervec have to be designed for ArcadeDB from the beginning? Working answer under test: a thin explicit contract from day one, everything else generic.

Reading marks:

- `[src]` = read in this pass, with file and line. Engine files are at commit a3a5d12457 (the tree the integration note used; I did not check that it carries the tag 26.11.1), read with `git show` from `$BUILD_SCRATCH/arcadedb-main-33e4747`; `LVI` = `engine/src/main/java/com/arcadedb/index/vector/LSMVectorIndex.java`. tiervec files are under `$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/own-vector-20261107/src/`; `TI` = `tier/main/TieredIndex.java`. A `diff` in this pass found `TI` and `graph/Kern.java` byte-identical to `$REPOS/humemai/tiervec/src/main/java/com/humemai/vec/TieredIndex.java` and `Kern.java`, so the class and line cites hold for the public repo too (the public `docs/STATUS.md` says the sources were imported unchanged except for test wrappers).
- `[note]` = taken from one of the three earlier notes and not re-read here: `IN` = `research/tiervec-engine-integration-note-20261108.md`, `SF` = `research/tiervec-segment-format-design-20261108.md`, `SC` = `research/tiervec-scope-now-next-later-20261108.md`, `LC` = `research/engine-vector-lifecycle-20261107.md`, `VP` = `VECTOR-PROGRAM.md`.
- `[reasoning]` = my inference, not run, not proved.
- Nothing here is measured. No number in this note is a result.

## 0. The answer

1. The working answer holds in one half and needs correcting in the other. The interface is thin (about 14 operations, section 2). What is not thin is three things that are bytes and threads, not signatures: the key and version of every row, who owns the threads and permits, and what the manifest binds to. Those go in from day one.
2. Bake in 1, the key: an opaque, host-minted `long`, never an RID, plus an id-space token (epoch) written in the manifest. Reason: the engine's `vectorId` is a dense `int` that every explicit `compact()` reissues from 0 (`LVI:728-748, 805-815, 884`), and an RID is 96 bits (`RID.java:41-42`: `int bucketId`, `long offset`) so it cannot be a tiervec `long` without loss. Retrofit cost: a segment format major bump, a changed floor meaning and every persisted segment invalid.
3. Bake in 2, the replay protocol: the host applies in serialized batches with strictly increasing add ids per epoch, the provider derives `hwmId` from them, deletes are reconciled by an `isLive(id)` check at open, and the provider drops every id above the host's recovered max id. Reason: the engine does not persist a commit sequence per vector, and a segment written before a crash can hold an id the host never durably committed and later hands out again (section 2.6). Retrofit cost: manifest and recovery semantics, so format-level.
4. Bake in 3, deferred apply: the host calls `apply(batch)` only when the transaction's changes stand (`IndexReplayConclusion.publishIndexReplay`), so the provider needs no retract. Reason: the engine's own precedent (issue #7933, `IndexReplayConclusion.java` doc) says derived state that seals itself to disk on its own schedule must not be published eagerly, because no in-memory compensation reaches a sealed segment. Retrofit cost: the tier's concurrency protocol and test suite, and the window semantics of every concurrency test.
5. Bake in 4, resource ownership: no thread creation inside the provider; a host executor, a host build permit with an estimated peak, a host memory budget, and back pressure as a pre-check that never blocks inside `apply`. Reason: `TI:345` and `TI:845` start threads, `TI:437-445` parks the writer for up to 10 s, while the engine applies under `lock.writeLock()` (`LVI:11296-11331` per `LC`) and gates rebuilds with a JVM-wide permit (`LVI:176`). Retrofit cost: small in code (two thread sites), large in evidence, because every p99 row measured so far (T13 to T21) ran with the tier's own threads.
6. Bake in 5, the hot-loop and error shape: a search context with a deadline and cancel check, an allowed-id predicate with an optional size hint, and an unchecked, classified error model (corrupt, cancelled, closed, invalid). Reason: the engine passes a `WorkGuard` and an allow-list into the one search door (`LVI:10708-10709`); checked exceptions added later break every caller. Retrofit cost: every signature plus the inner beam loops.
7. Bake in 6, persistence framing: `open`, `flush`, `drop`, a manifest with fingerprint, epoch, `hwmId`, format version and contract version, and a corruption exception that tells the host to call `rebuildFrom`. Retrofit cost: format.
8. Bake in 7, a scalar twin of `Kern`: the engine forces scalar in native images (`SC` criterion 9, engine PR 10077), and `Kern` has none (`graph/Kern.java:16-18`, public `docs/STATUS.md`, "What does not exist yet"). It is a gate, not a rewrite.
9. Stays generic (inside the provider, changeable later without touching the contract): graph parameters, merge policy, tail quantizer, section layout and mmap, IVF, filter plan thresholds, build kernels, stats record shape.
10. Stays OUT of tiervec: any `arcadedb` jar dependency, any engine class in an API (`RID`, `Pair`, `WorkGuard`, `Set<RID>`, `GlobalConfiguration`, `TransactionContext`, `IndexInternal`), any RID type, any transaction or overlay notion, Micrometer, page files. The engine SPI interface is owned by the engine PR; tiervec core defines only neutral host interfaces (`HostEnv`, `RecordSource`, `SearchContext`) and a separate adapter module (outside core) implements the engine SPI against them.

## 1. What this pass read that the earlier notes did not say

| # | fact | source |
|---|---|---|
| F1 | `vectorId` is an `int` from `AtomicInteger nextId`; `allocateVectorId()` is `nextId.getAndIncrement()` and documents the id as "an id no live or tombstoned vector of this index has ever used". | `LVI:316, 1661-1675` [src] |
| F2 | A renumbering compaction reissues every id densely from 0 in ascending old-id order (`newId` = rank among live ids), "the one moment in the index's life where reissuing every id costs nothing extra". It is the explicit `compact()` (and the maintenance paths that call it), runs under the index write lock, and the engine translates its own resident ordinal maps and delta entries with `renumberResidentIds` (`LVI:918, 1029`). The undo doc says "A renumbering compaction reuses id numbers". | `LVI:728-748, 805-815, 884, 918, 1023-1029, 12382`; `VectorIndexReplayUndo.java:81-82` [src] |
| F3 | `undoReplay` forgets the ids the aborted replay allocated (`locations.forget(id)`) and removes their delta entries; `nextId.set` appears only at `LVI:884` (compaction) and `LVI:6841` (location load: `max(maxVectorId + 1, residentLocations.getNextId())`), so a rollback does not rewind the allocator inside one process, but after a restart `nextId` restarts from the highest id found on disk, which can be below an id handed out to a transaction that never became durable. | `LVI:6841, 11584-11642` [src]; the "can be below" half is [reasoning] |
| F4 | `IndexReplayConclusion` has two shapes. `LSMVectorIndex` is EAGER (it allocates ids and writes them onto the transaction's pages during replay, so it must undo). `LSMSparseVectorIndex` is LAZY (the replay fills a buffer, `publishIndexReplay()` writes it) and the doc says deferring is "the only correct option (issue #7933)" because the memtable seals itself into an on-disk segment on its own schedule, so an eagerly published posting can be baked into a sealed segment before the rollback runs. Both methods run on the transaction's thread while it holds its file locks. | `IndexReplayConclusion.java` doc and methods (printed in this pass; the earlier note cites 25-28, 39-47, 64, 75) [src] |
| F5 | The replay journal doc says the transaction keeps the index file's commit lock from replay to conclusion, which "keeps a concurrent TRANSACTION from having moved the same ids meanwhile". So replay-to-conclusion is serialized per index across transactions (a single `put` or `remove` takes and drops the index write lock per call; one replay is not one locked section). | `VectorIndexReplayUndo.java:54-63, 105-107` [src] |
| F6 | Distance convention of `findNeighbors`: lower is better, `COSINE` `2*(1-score)`, `EUCLIDEAN` `1/score - 1` (score is the jvector similarity), `DOT_PRODUCT` `-score`. tiervec: score is higher-is-better, cosine and dot as is, L2 as the negative squared distance. | `LVI:7859-7865` [src]; `common/Hit.java` doc [src] |
| F7 | `TieredIndex.rebuildFrom` holds `work` and `mu` for the whole build (`TI:921-922`, the build call at `TI:943` runs inside `mu.lock()`), so writers wait for the full build, and it takes an `Iterable<IdVector>`, not an `Iterator`; it copies every vector into a `LinkedHashMap` first (`TI:924-937`). | `TI:920-956` [src] |
| F8 | A provider that stays off the engine's lock discipline is possible: `TI` search takes no lock (`TI:69-70, 463-505`), the engine's search holds the index read lock through the whole walk and delta scan (`LVI:9488-9646` per `LC`), and `LC` gap 11 lists that as a problem. | [src] and [note] |

## 2. The contract

Two roles. HOST = the engine side (`LSMVectorIndex` after the seam PR). PROVIDER = a vector index implementation behind it: the default jvector-plus-delta provider (today's code moved behind the seam) or tiervec through an adapter. Names below are descriptive, not final.

Neutral interfaces tiervec defines for itself (dependency inversion, no engine types): `HostEnv` (executor, build permit, memory budget, metric sink), `RecordSource` (the host's records and liveness), `SearchContext` (deadline and cancel). The engine SPI mirrors them with engine types; the adapter module converts.

### 2.1 Identity (the two options)

| | Option A: key = the engine record id (RID) | Option B: key = a provider-visible monotone id, minted by the host (recommended) |
|---|---|---|
| key | an RID packed into a `long`. RID is `int bucketId` plus `long offset` (`RID.java:41-42`): 96 bits, so packing needs a width limit and an overflow check [reasoning]; widening tiervec's key to 128 bits changes every id array in the segment format | the engine's `vectorId` (an `int`, `LVI:316`) used as the `long` key, bound to an epoch kept in the manifest |
| record-id reuse | a freed RID that is reused maps to the same key. Correct only through the version floor (`TI:48-57, 408`), which must then be rebuilt after a reopen from the durable delete events. Those exist: a tombstone entry in the index pages carries the vector id, the RID (bucket and position) and a deleted byte (`LVI:7028-7053` [src]), appended in replay order. Using them needs a page position as the high-water mark and an ordered entry iterator from the host, neither of which the engine offers a provider today, and a compaction rewrites the file and discards the tombstones (`LVI:728-748, 805-815`), so every position dies with it: the same epoch problem as B [reasoning]. `ownvec-tier-ridreuse-test` is not started (`SC` rank 5) | impossible inside an epoch: the engine never reuses an id (`LVI:1661-1675`, F1), and an RID reuse just gets a new id. This is how the engine already avoids the hazard (`IN` 4.2: id indirection plus REMOVE-before-ADD) and the provider inherits it unchanged |
| update | `add(sameKey)` replaces; the old copy is hidden by a floor raise | host sends `ADD(newId)` and `DELETE(oldId)` in one batch. `TieredIndex` handles it with no change (two ids, the delete hides the old copy). The floor degenerates to a dead set |
| delete and tombstones | floor raise by key | `DELETE(id)`; on disk, tombstones are an optimization only, because open reconciles liveness with `isLive` (2.6), so the first persistence cut can write none |
| replay and ordering | REMOVE must precede ADD of the same key (`TransactionIndexContext.commit` 520-545, `IN` 2.1); idempotence needs host-supplied versions, because an internal counter (`TI:403`) re-issues versions on replay | no ordering rule for the provider (ids are unique). Idempotence is "ADD of an id already held is a replace of the same vector, DELETE of an absent id returns false", both already true (`TI:396-435`) |
| `AUX_RID` section (`SF` 3.4 row 15) | not needed, the key is the record | not needed and unsafe: an RID cached in a segment goes stale when its record is deleted and the RID reused. Mark the section "reserved, never written" |
| result mapping | none | host maps id to RID with its location index, one probe per hit, which `findNeighbors` already does through `ordinalToVectorId` and the location map (`LVI:9507-9512, 9571-9592` per `LC`) |
| allow-list | host builds a `LongPredicate` from `Set<RID>` by unpacking | host builds a `LongPredicate`: id to RID by the location index, then `PredicateRidSet.contains(rid)` (`PredicateRidSet.java:43` per `IN`) |
| epoch | none needed | needed: F2. A compaction renumbers. The provider keeps no state across an epoch change (drop and rebuild; compaction already costs a full graph rebuild, `LC` 2H) |
| what tiervec changes | the key packing and a floor persisted in the format | `rebuildFrom` gets an epoch, the manifest gets an epoch and `hwmId`, `AUX_RID` is dropped from the write path. The in-memory tier is unchanged |
| residual risk | the reuse hazard across a reopen is closed only by replaying the page stream in order, which is host work (a position and an entry iterator) that B does not need | the epoch must survive a crash between a compaction's commit and the provider's notice (below) |

Recommendation: Option B. Reasons, all from the table: no reuse hazard inside an epoch, no width problem, no reconstruction of a floor from events the engine does not store, the host mapping already exists, and the in-memory tier needs no change.

The residual risk of B: `compact()` rewrites the data file and reissues ids (`LVI:805-815`). The provider is told in process (the seam calls `provider.onRenumber(newEpoch)` where it calls `renumberResidentIds`, `LVI:918`), but a crash after the compaction commits and before the provider's manifest changes leaves persisted segments in the old id space. The epoch must therefore be persisted by the host with the pages (metadata or file header), or the provider must fall back to a content check at open (the id-space fingerprint: live count, `nextId` at checkpoint, a hash of the live ids in order; detects a renumbering with high probability, does not prove it) [reasoning]. That is open question Q1.

What a maintainer answer would change:

- "vectorId is internal and may change shape, or RID-direct locations are planned": go to Option A, and the contract gains a mandatory host-supplied version per op and the REMOVE-before-ADD rule.
- "No persisted epoch and none will be added": keep B, make the provider's persistence version-checked by the content fingerprint, and accept a rebuild after every compaction plus a small residual risk; or keep segments in memory only until an epoch exists.
- "The compaction can notify the provider synchronously and an epoch is cheap": B as written.
- "`int` ids will widen to `long`": nothing changes, tiervec's key is already `long`.

### 2.2 Append, delete, replace: semantics and ordering

| id | line | host does | provider guarantees |
|---|---|---|---|
| MU1 | `apply(batch)` | calls it with an ordered list of `ADD(id, vector)` and `DELETE(id)`; one call per transaction per index, serialized per index (F5); add ids strictly increasing within an epoch, gaps allowed | the whole batch is atomic for searches (all or none); after return, a search started later by any thread sees the adds and not the deletes (read-your-writes, the `VecIndex` contract); a batch is never partially visible, so an update never shows both ids nor neither [reasoning: add first, delete second, under one lock] |
| MU2 | idempotence | may re-apply a batch after a crash replay | `ADD` of a held id replaces with the same vector, `DELETE` of an absent id is a no-op returning false; re-applying a batch changes nothing visible |
| MU3 | replace | sends `ADD(new)` plus `DELETE(old)` | also supports `ADD(existing id)` as replace for generic hosts (kept from `VecIndex`) |
| MU4 | ordering | needs no REMOVE-before-ADD for the provider | none required (Option B); the host keeps its own order for its location index |
| MU5 | apply timing | `CAP_DEFERRED_APPLY` (tiervec): the host stages the batch in the replay journal and calls `apply` from `publishIndexReplay()` only. `CAP_EAGER` (the default provider): the host applies during replay and undoes in `undoIndexReplay()`, exactly as `LSMVectorIndex` does today | a deferred provider never sees an id of a rolled-back transaction, so it needs no retract. An eager provider must support retract (delete of the added ids, re-add with the vector for an undone delete, which the version floor makes possible: `TI:408`, `DESIGN.md` "Tombstones and the version floor") |
| MU6 | back pressure | calls `awaitCapacity(deadlineMs)` before taking its write lock (the place `checkIdAllocatorIsComplete` is called, `LVI:1695, 11272-11283`) | `apply` never blocks on the provider's own maintenance. If capacity is exhausted `awaitCapacity` waits or returns false; the host maps false to a retryable error |

Why deferred is the recommendation (reasoning on F4): a tier segment is immutable and fsynced on the tier's schedule. An eagerly appended vector of a transaction that then loses the MVCC check can be sealed into a segment before the rollback runs. The floor hides it, but the segment file still carries a row for an id the host forgot (`locations.forget`, `LVI:11620-11627`), and after a restart `nextId` may hand that id to another record (F3). Deferred apply removes the whole class, at the price that a concurrent search between replay and publish does not see the new vectors, which is correct because they are not yet validated. It also closes the window `IN` 2.2 could not close, for the tier (not for the default provider, which stays eager).

### 2.3 Search

| id | line | host does | provider guarantees |
|---|---|---|---|
| SE1 | `search(q, k, params, ctx)` | passes a query vector, `k`, an effort knob `ef` (negative or zero means provider default, as `efSearch` negative means index default in `findNeighbors`), an allow predicate and a context | returns at most `k` hits best first, each `(id, score)`, score higher is better, no duplicate ids, no id deleted before the call started; fewer than `k` only when fewer qualify (the `VecIndex` contract); a flag `exact` (no segment searched and tail scan exact, `TI:83, 503`) |
| SE2 | allow | a `LongPredicate`, lazy, plus `sizeHint` (a count, or -1 unknown) and `liveCount()` from the provider so the host or provider can plan | called only on candidates, possibly several times per id, from the searching thread only, must be side-effect free and cheap; the provider applies it inside the beam, so the top `k` of the qualifying set is correct (`TI:507-515`) |
| SE3 | pre-filter plan | (default provider keeps its `prefilterMaxSelectivity` 0.2 and 0.05 plans, `GlobalConfiguration.java:1453-1488` per `IN` 4.3) | a provider with `CAP_SELECTIVE_PLAN` plans itself from `sizeHint / liveCount`; others get the plain predicate |
| SE4 | context | supplies `ctx.expired()` (deadline, cancel) | polls it at least every 1024 distance computations and at each segment boundary; on expiry throws `SearchCancelledException` (unchecked) with no partial result unless the host asked for partial |
| SE5 | overlay | see 2.3.1 | the tiervec core has no overlay parameter |
| SE6 | score and metric | converts score to the engine's distance by metric (F6), COSINE and L2 exactly, DOT as `-score` only after a parity test | returns the tiervec score (cosine, dot, negative squared L2); a parity test between providers on the same data checks the converted distances to 1e-5 relative |
| SE7 | locks | holds none of its own across `search` | takes no lock on the query path (`TI:69-70`); a swap never waits for a query |
| SE8 | freshness | none | `FRESH` by default; `SEALED_ONLY` is an extra not needed by the engine |
| SE9 | capabilities not offered | does not call grouped search, the PQ approximate path or BINARY rerank on a provider that lacks the flag | tiervec offers none of `findNeighborsFromVectorGrouped` (`LVI:9771`), `findNeighborsFromVectorApproximate` (`LVI:10645`), BINARY rerank (`LVI:9314`); the host refuses such an index definition at CREATE or on the metadata key, never at query time |

#### 2.3.1 The overlay of uncommitted rows: three ways, compared

The engine's `TransactionVectorOverlay` carries what the open transaction wrote (pending rows, superseded RIDs) and merges into the delta scan and the walk filter (`LVI:11137-11172`, `IN` 2.2).

| | (a) host merges, provider is unaware | (b) provider accepts an overlay object | (c) split: SPI passes it, core ignores it |
|---|---|---|---|
| mechanism | superseded ids go into the allow predicate (masked, traversed but not collected); the host scores its pending rows exactly and merges by score | `search(..., Overlay)`; the provider scans the pending rows and masks superseded ids itself | the engine SPI `search` takes the overlay; the default provider consumes it exactly as today; the tiervec adapter does (a) |
| default provider, no behavior change | must change: its walk filter and delta scan consume the overlay (`LVI:9467, 9582` per `LC`), so extracting it to the host touches three sites | none | none |
| tiervec core | none | learns a transaction notion (pending rows, supersession) | none |
| cost on the tier | one exact scan of pending rows per query (bounded by the transaction), a mask in the predicate | same | same |
| score parity | the host needs the provider's exact scorer for pending rows: a public `score(Metric, float[], float[])` that tiervec lacks (`Metric.java` is a bare enum) | inside the provider | adapter uses that public scorer |

Recommendation: (c). The seam PR needs (b) at the SPI because the default provider already consumes the overlay (no behavior change); tiervec core stays unaware, and its adapter does (a). The tiervec gap is a public scalar scorer, small.

### 2.4 Visibility and publish

| id | line | statement |
|---|---|---|
| VP1 | who sees a write, when | the writing transaction: its own rows through the host overlay. Any other session before commit: nothing (the rows live in `TransactionIndexContext` until replay, `IN` 2.2). Any session after commit: the batch, from the moment `apply` returned, which happens inside `publishIndexReplay()` on the committing thread before `commit()` returns, so the committing thread's next query and any later query anywhere sees it (F4; read-your-writes) [reasoning from the doc]. A follower: through the page-apply path (`LVI:13900-13911`), where the host calls `apply` for the ids found on the applied page; vector payloads must come from that page (the follower's delta entries today carry none, `LVI:13880-13896` per `IN`) |
| VP2 | atomic publish of a segment list | one volatile write of an immutable view (`TI:241-252, 288, 709`); a search reads the view once (`TI:466`) |
| VP3 | reader pinning | an in-flight search finishes on the view it read; retired segments stay valid until the last reader leaves (heap: garbage collection; mmap later: reference count before unmap or delete, deletion of a mapped file is safe on Linux only, `SF` 4.2 step 8) |
| VP4 | seal and merge never block a search or an `apply` for more than a short critical section | `mu` is held for one flat add and a few binary searches (`TI:69-70`) |
| VP5 | close with searches in flight | later calls throw `ClosedException`; an in-flight search may complete or throw it, never return a wrong id |

### 2.5 Lifecycle

| id | line | host does | provider guarantees |
|---|---|---|---|
| LC1 | `open(config, fingerprint, env, source, dir)` | passes the index definition (dim, metric), the configuration string map and its fingerprint, `HostEnv`, `RecordSource`, and a node-local directory (or null for memory only) | returns READY (state loaded and reconciled) or COLD (must be built on first use). A fingerprint, dim or metric mismatch discards persisted state and returns COLD, never a wrong answer |
| LC2 | `awaitReady(deadline)` / `warmUp()` | calls it from the engine's `warmUp`/`isWarm` hooks (`IndexInternal` 210/219 per `IN`) and before the first search of a COLD provider | builds from `RecordSource` on the host executor under a host permit; never on the caller's query thread unless the caller passes `inline = true` |
| LC3 | `rebuildFrom(source snapshot, hwmId)` | calls it for REBUILD INDEX, COMPACT INDEX, the first build, the CORRUPT fallback, and after `onRenumber` | replaces all derived state; does not block `apply` or `search`; adds with id above `hwmId` that arrive during the build are kept and applied after the swap (the analog of `deltaSnapshotId`, `LVI:3573, 3769, 4494-4498`); streams the iterator rather than copying it all first |
| LC4 | `flush()` | calls it where `LSMVectorIndex.flush()` runs (`LVI:12554`) | writes the manifest and any dirty state, returns when durable; idempotent; it is not called implicitly by `close` unless the host asks |
| LC5 | `close()` | calls it from `close` (`LVI:12711`) and `releaseBackgroundResources` (`LVI:12734`) | stops accepting work, waits for its submitted tasks to finish or cancel, releases files and mappings; idempotent; never creates a thread |
| LC6 | `drop()` and `clear()` | `drop()` on DROP INDEX (`LVI:12873`), `clear()` on TRUNCATE | removes every file it wrote and every in-memory state; idempotent |
| LC7 | suspend and resume | `suspendBackgroundMaintenance`/`resume` (`LVI:14854`, `IndexInternal` 237/247) | no seal or merge starts while suspended (bulk load); apply still works |
| LC8 | `verify()` | `checkIntegrity` (`LVI:8314`) | returns a list of problems (strings), never throws for a corrupt file |
| LC9 | `onRenumber(newEpoch)` | calls it where `renumberResidentIds` runs (`LVI:918`) | drops derived state and rebuilds in the new id space |
| LC10 | files | declares the directory node-local (`NodeLocalFiles.java:84-105` per `IN`) | never registers a file with the engine's file manager; writes only inside the directory it was given; a restored database or an installed HA snapshot has no segments and the provider returns COLD |

### 2.6 Recovery

| id | line | statement |
|---|---|---|
| RC1 | what the host replays | after `open` returns READY with `hwmId = H` (from the manifest): the host's `RecordSource.scanLiveAbove(H)` gives every live record with id above H; the provider appends them to the tail |
| RC2 | what the host does not replay | deletes. At open the provider calls `isLive(id)` for every id in its segments and marks the not-live ones dead (one hash probe each, after the host's own location load, which is an O(N) page scan the engine pays at open anyway: `LC` 5, `LVI:1583-1590`). This is O(held ids), not O(pages): the fallback `SF` 4.5 named and said breaks R8, which is cheaper here than it was written [reasoning, not measured] |
| RC3 | the durable-prefix rule | `RecordSource.recoveredMaxId()` is the highest id the host found after its own recovery; the provider drops every held id above it. Reason (reasoning on F3): with deferred apply the provider receives only ids of transactions whose changes stand, but a commit that stands in the engine's view can still miss the disk (an asynchronous WAL flush mode), and a segment fsynced earlier would then hold an id that restart hands to another record. Ids are monotone in commit order (F5), so the lost ids are exactly the ones above the recovered max |
| RC4 | position per vector | none persisted by the engine; the provider's `hwmId` is the max added id covered by sealed segments (the tail's ids are all above it, because a seal takes the whole frozen tail, `TI:645-700`) |
| RC5 | corruption | a segment that fails verification throws `CorruptStateException` from `open`; the host calls `rebuildFrom` over its records (the path `TI:22-27` already names). A second failure is a host error |
| RC6 | epoch | the manifest stores the epoch; a mismatch with `RecordSource.epoch()` is a discard and COLD |
| RC7 | kill -9 | the first persistence cut makes only the claim `SF` 4.3 makes (generation N or N+1 after a process kill); no power-loss claim |

### 2.7 Resources

| id | line | host does | provider guarantees |
|---|---|---|---|
| RS1 | executor | `HostEnv.executor()`: a bounded executor the engine owns (a `DedicatedThreadPool`-backed one, `utility/DedicatedThreadPool.java` per `IN` 5) | submits every seal, merge and build task (including the parallel part of a build) to it; creates no thread, no pool, no timer |
| RS2 | build permit | `HostEnv.acquireBuild(kind, estimatedPeakBytes)` returns a permit or a refusal; the default host implementation wraps the JVM-wide `REBUILD_SEMAPHORE` (`LVI:176`, default 1 permit, `LC` 2) and the heap gate `admitOnlineRebuild` (`LC` 2, `rebuildMaxHeapPercent` 90) | asks before each seal, merge and rebuild, with an estimate from the segment sizes (`bytesHeld()` arithmetic, `SF` 3.6 or `BLD` 4); on refusal defers and retries with back-off, never proceeds without a permit |
| RS3 | memory budget | `HostEnv.memoryBudgetBytes()` (a number read at each decision, as `VectorHeapBudget` is read: `VectorHeapBudget.java:65-141` per `IN`) | keeps its resident bytes (`bytesHeld()`, `TI:961-969`) below the budget by deferring merges and shrinking its tail limit; reports the figure through the sink |
| RS4 | throttle | none | the merge insert-rate cap (`mergeRatePerSec`, `TI:866-877`) stays a provider-internal knob; it is a politeness limit on the host's executor threads, not a substitute for a permit |
| RS5 | back pressure | MU6 | bounded tail, and `awaitCapacity` as in MU6; never a sleep inside `apply` (the `TI:437-445` loop parks up to 10 s) |
| RS6 | threads in the JVM | accepts that the provider's search runs on the caller's thread | no search-time thread creation, no allocation proportional to n on the query path (`TI` class doc 65-67) |

### 2.8 Configuration, metrics, errors, versioning, capabilities

| id | line | statement |
|---|---|---|
| CF1 | configuration | a `Map<String,String>` parsed by the provider (index metadata key `vector.provider` selects it, `vector.provider.<key>` values) plus a fingerprint: a canonical string and hash of the data-affecting subset only (dim, metric code, id width, M, efConstruction, alpha, sq8, layer-0 layout, tail quantizer is not data-affecting). The host stores the fingerprint in the index metadata and passes it back at open (`SF` 4.1 already lists these fields) |
| CF2 | unknown keys | rejected at CREATE INDEX with the key named; ignored with a warning at load (a downgrade must open) |
| CF3 | mutability | search-time knobs (`ef`, `splitBeam`) may change at runtime; data-affecting keys never |
| MT1 | metrics sink | `MetricSink.counter(name)` returning an incrementable handle and `MetricSink.gauge(name, LongSupplier)`; names `tiervec.<thing>` (seals, merges, failures, backpressure waits, tail size, segments, bytes held, floor or dead entries, write amplification as a gauge in thousandths). No Micrometer dependency; the host maps the sink into its `Map<String, Long>` `getStats()` (`LVI:12956` per `IN` 5). A pull `metrics()` returning `Map<String, Long>` is the minimum, and the sink is the push form |
| ER1 | exceptions | unchecked only: `VectorProviderException` base; `CorruptStateException` (host falls back to `rebuildFrom`), `SearchCancelledException`, `ClosedException`, `BuildRefusedException`; programming errors stay `IllegalArgumentException` and `IllegalStateException` (dimension mismatch is `IllegalArgumentException` today, `TI:397, 464`) |
| ER2 | background failures | a failed seal or merge never throws into `apply` or `search`; it is counted, kept as `lastError()` (`TI:356, 574-579`) and retried with back-off (`TI:578`); `health()` returns OK, DEGRADED (a task failing repeatedly) or FAILED (worker dead, `TI:357`) |
| SV1 | contract version | `contractVersion()` returns major.minor; the host refuses a provider with a larger major; a larger minor is accepted and extra capabilities are ignored; new operations are added as default methods. The segment file has its own versions (`SF` R5) |
| CP1 | capabilities | a bit set: `DEFERRED_APPLY`, `EAGER_APPLY`, `SELECTIVE_PLAN`, `PERSISTENCE`, `GROUPED`, `APPROX_PQ`, `BINARY_RERANK`, `SNAPSHOT_REBUILD`. The host checks them at CREATE and at metadata change |

### 2.9 What the operations add up to

Provider interface (about 14): `open`, `awaitReady`, `apply`, `search`, `awaitCapacity`, `rebuildFrom`, `flush`, `close`, `drop`, `clear`, `verify`, `onRenumber`, `metrics`/`bindMetrics`, `contractVersion`/`capabilities`/`health`. Host interfaces: `HostEnv` (4 methods), `RecordSource` (`epoch`, `scanLive`, `scanLiveAbove`, `isLive`, `recoveredMaxId`), `SearchContext` (1 method).

## 3. The adapter shim map

Engine lines are `LVI` unless a file is named. "Default keeps" means the default provider is today's code moved behind the seam, byte for byte where possible (a no-behavior-change PR). The engine call sites are those of `IN` section 6 plus the lines checked in this pass.

| engine call site | what it does today | contract operation that replaces it (provider: tiervec) | default provider keeps |
|---|---|---|---|
| `findNeighbors` 10708-10709 | the one search door; branches BINARY to `rerankedBinarySearch` (9314) | host unchanged; for a provider with the flags it calls `search` after building the predicate and overlay (SE1 to SE4) | the whole path |
| `searchNeighbors` 9421-9652 | validates, ensures graph, rebuild check, read lock, walk, delta merge, brute-force fallback | replaced by `search`; the provider takes no engine lock | the body, as `DefaultProvider.search` |
| `ensureGraphAvailable` 2016-2063 | first search after open decides: load persisted graph, reuse stale prefix, or build | `awaitReady` (LC2); for tiervec the COLD path is `rebuildFrom` on the host executor | the body |
| `loadPersistedGraphOrDecidePrefix` 2151+, `reuseStalePrefixGraph` 2796-2935 | reuses a verified stale prefix and queues the gap into `deltaVectors` | this is exactly `open` plus RC1 (the tier's rule: replay everything above `hwmId` into the tail, `SF` 4.5, `SF` 5 last paragraph) | the body |
| `rebuildGraphBeforeSearch` 5726-5758 | decides to rebuild before a query: small arm synchronous with no count threshold, large arm async | none: the tiervec provider decides inside, on its executor, so nothing runs on the query path. The host does not call a provider "before search" hook | the body (a known gap, `LC` gap 1, not touched by the seam) |
| `startAsyncGraphRebuild` 5874-5978, `REBUILD_SEMAPHORE` 176, `admitOnlineRebuild` | a thread per index, a JVM permit, a heap gate | `HostEnv.acquireBuild` and `HostEnv.executor` (RS1, RS2); the default `HostEnv` wraps these three, so tiervec and the default provider share one gate | the thread and the semaphore, now behind the default `HostEnv` |
| `buildGraphFromScratchExclusively` 3526+ (builder at 4220-4230), `buildGraphForSearch` 6093, `...UnderRebuildPermit` 6266 | full from-scratch jvector build over all live vectors | `rebuildFrom(snapshot, hwmId)` (LC3) | the build |
| publish 4465-4533 | under the write lock: graph and ordinal map assigned together, delta list trimmed to `vectorId >= deltaSnapshotId` | inside the provider: one volatile view write (VP2); the host sees nothing | the publish |
| `mergeWithDeltaScan` 8550-8657, `queueDeltaEntry` 7308, `deltaVectors` | exact scan of the unbounded delta list merged into graph hits | the tier's bounded exact tail inside `search`; `ADD` (MU1) replaces `queueDeltaEntry` | the delta list and its scan |
| `put` 11204 / `putReplay` 11212 | queues an ADD in the transaction; at replay under the write lock allocates the id, writes the page entry, queues the delta entry, flips the graph to MUTABLE | the page write and id allocation stay host-side (`persistVectorWithLocation`, 11309); the provider part (`queueDeltaEntry` at 11317) becomes `ADD` in the staged batch, applied at `publishIndexReplay` for tiervec | the eager apply |
| `remove` / `removeReplay` 11923+ | marks every live id of the RID deleted, persists tombstones, `deltaVectors.removeIf` | host unchanged for locations and tombstones; the provider part becomes `DELETE(id)` for each id the host just tombstoned | the delta sweep |
| `undoReplay` 11584-11680 and `VectorIndexReplayUndo` | takes back eager publication | nothing to undo for a deferred provider (the batch is dropped); an eager provider supports retract (MU5) | the whole undo |
| `publishIndexReplay` (default no-op, `IndexReplayConclusion.java:75`) | nothing (eager) | the new hook: apply the staged batch (MU5). One-line override in `VectorIndexReplayUndo` when the provider is deferred | no-op |
| `applyReplicatedPageUpdate` 13900-13911 | follower or recovery page apply moves the id allocator, locations, delta entries | the host calls `apply` with the ids and vectors on the page (follower path); recovery path (`fromPeer == false`) leaves the provider COLD and `awaitReady` reconciles at first search (`LVI:13906-13909` per `IN`) | the whole method |
| `flush` 12554-12640 | on close: build now (below 1000) or defer the build and write the manifest | `flush()` (LC4); provider writes its manifest or nothing (first cut) | the body |
| `close` 12711, `releaseBackgroundResources` 12734 | stops timers and pools | `close()` (LC5) | the body |
| `drop` 12873 | drops files | `drop()` (LC6) | the body |
| `suspendBackgroundMaintenance` 14854 | bulk-load hold-off | LC7 | the body |
| `checkIntegrity` 8314 | structural check | `verify()` (LC8) | the body |
| `getFileIds` 12185-12192 | page files in the commit lock set, including the graph file | unchanged: provider files are not page components and are not in it (LC10) | unchanged |
| `compact()` 12382 and `renumberResidentIds` 918 | renumber and rebuild | `onRenumber(newEpoch)` (LC9), then `rebuildFrom` | the code |
| `getStats` 12956 | counter map | `bindMetrics`/`metrics()` (MT1), merged into the same map | the counters |
| `hasLiveVector(rid)` 11160 | liveness for the SQL layer | stays host-side (location index) | unchanged |
| `findNeighborsFromVectorGrouped` 9771, `...ForGroups` 9803, `...Approximate` 10645-10741 | grouped, group top-up and PQ paths | not offered by tiervec (SE9, CP1); host refuses at CREATE | the code |
| `NodeLocalFiles.isNodeLocalFileName` (`NodeLocalFiles.java:84-105` per `IN`) | declares `.vecgraph*` and side files node-local | add the provider directory's extensions (one method edit) | unchanged |
| `LocalSchema` metadata and `LSMVectorIndexMetadata` | per-index settings | one key `vector.provider` (default `jvector`) plus provider keys; `toJSON` (`LVI:12460` per `IN`) carries them | unchanged |

## 4. The gap table

State: SAT = satisfied by the named code; PART = partly; MISS = missing. "Blocks" says how much the gap blocks an engine integration of tiervec (not the seam PR, which uses the default provider only): 0 = nothing runs without it, 1 = blocks a correct run inside the engine, 2 = blocks a measurement or an operational property, 3 = cosmetic or mechanical.

| id | contract line | state | what exists (class, method) | what is missing | blocks |
|---|---|---|---|---|---|
| ID1 | opaque `long` key | SAT | `VecIndex.add(long id, ...)`, `Hit(long id, ...)`, `TI:86` `IdVector` | nothing | |
| ID2 | epoch in the manifest | MISS | none; `rebuildFrom` clears the floor (`TI:949`) and continues the counter (`TI:942`) | an `epoch` parameter on `open` and `rebuildFrom`, a manifest field (`SF` 4.1 has none) | 0 (a decision first, Q1) |
| ID3 | `AUX_RID` not written | PART | `SF` 3.4 lists it as optional section 15; nothing implements the format | edit the format note to "reserved, never written" under B | 3 |
| MU1 | atomic multi-op batch | MISS | `add` (`TI:396-417`) and `delete` (`TI:420-435`) are each atomic under `mu`; a replace is atomic inside `add` | an `apply(batch)` that takes `mu` once for ADD-then-DELETE | 1 |
| MU2 | idempotent apply | PART | `add` of a held id replaces, `delete` of an absent id returns false (`TI:396-435`) | tests that prove re-apply changes nothing visible (U9 of `SF` 6 covers tail replay only after a serializer exists) | 2 |
| MU3 | replace by same key | SAT | `add` replaces; floor raise (`TI:408`) | a RID-reuse or id-reuse test: none, `SC` rank 5 not started, and no tier case found by grep in `SC` criterion 2 | 2 |
| MU5 | deferred apply, eager with retract | PART | the tier has no transaction notion, which suits deferred; eager retract is expressible with delete and re-add (`TI:408`) | the host-side staging and the `publishIndexReplay` override live in the engine seam PR, not in tiervec | 1 (engine side) |
| MU6 | `awaitCapacity` and no block in `apply` | MISS | `awaitBackpressure` (`TI:437-445`) parks the writer up to 10 s inside `add` (called at `TI:399`, before `mu`, but on the host's thread under the host's write lock) | split into `awaitCapacity` (pre-check) and a non-blocking `apply`; define behavior at the hard tail (`hardTailFactor` 4 times `max(tailLimit, smallLimit)`, `TI:343`) | 1 |
| SE1 | `search` with ef, allow, k | SAT | `search(q,k,allow)` (`TI:450`), `search(q,k,allow,ef)` (`TI:459`), `searchImpl` (`TI:463-505`), best first, dedup newest source first (`TI:523-551`) | nothing | |
| SE2 | allow predicate, lazy, size hint | PART | `LongPredicate` through tails and segments (`TI:476, 483, 497-499`, `segFilter` `TI:507-515`); `GraphIndex` falls back to an exact scan after a visit budget (`DESIGN.md`, "Graph index"); filtered recall only unit-asserted (`TierTests`, `SC` criterion 5); `Bench.java` has 0 allow-list uses | `sizeHint` and `liveCount()`, a selective plan (`SC` rank 7 is the measurement, not started) | 2 |
| SE3 | selective plan | MISS | none (no pre-filter plan in the tier) | `SC` rank 7 (`ownvec-<ds>-tier-filter`) decides thresholds | 2 |
| SE4 | search context, deadline | MISS | none: `searchImpl` (`TI:463-505`) polls nothing | a `SearchContext` parameter polled in the tail scan, the beam and between segments | 1 |
| SE5 | overlay unaware | SAT | no overlay in core (by design) | nothing in core | |
| SE6 | score convention, public scorer | PART | `Hit` doc: higher is better; kernels exist (`Kernels`, `VKernels`, `Kern`) | a public `score(Metric, float[], float[])` and a provider-parity test of converted distances (F6); `DOT` conversion unverified (see section 7) | 2 |
| SE7 | no lock on the query path | SAT | `TI:69-70` | nothing | |
| SE9 | capabilities not offered | MISS | none | a capability bit set (CP1) | 3 |
| VP2 | atomic view publish | SAT | `View` (`TI:241-252`), swaps `TI:709` and the merge swap; concurrent test 11 checks (`SC` criterion 3, `logs/tier-test.out`) | nothing | |
| VP3 | reader pinning | SAT (heap) | `TI:466` pins the view; garbage collection holds retired segments | reference counting once segments are mmapped (`SF` R2) | 2 |
| LC1 | `open` with persisted state | MISS | constructor only (`TI:338-348`); `rebuildFrom` (`TI:920`) is the fallback | the whole serializer (`SC` rank 8, L; `SF` 7 first cut: `SegmentWriter`, `SegmentReader`, `Manifest`, `TieredIndex.checkpoint(Path)` and `open(Path, Config)`, all plans, none coded) | 1 for reopen and crash, 0 for an in-memory-only first provider |
| LC2 | `awaitReady`, `warmUp` | MISS | none; `awaitIdle(timeoutMs)` (`TI:902-913`) waits for seal and merge, a different thing | a readiness state and a build on the host executor | 1 |
| LC3 | non-blocking `rebuildFrom` with a snapshot position | PART | `rebuildFrom(Iterable<IdVector>)` (`TI:920-956`): correct and complete, but `mu` and `work` are held for the whole build (F7), it takes an `Iterable` and copies everything into a `LinkedHashMap` (`TI:924-937`), no position, no catch-up | take a snapshot id (`hwmId`), release `mu` during the build, queue adds above `hwmId` and apply after the swap, stream the iterator, take an epoch | 1 |
| LC4 | `flush` | MISS | none | the manifest write, `SF` 4.2 steps 1 to 8 | 1 (with LC1) |
| LC5 | idempotent `close`, no leaks | PART | `close()` (`TI:998-1007`): sets `closed`, interrupts and joins the worker for 30 s, `addRange` aborts on `closed` (`TI:869`); `GraphIndex` and `FlatIndex` have `close()` (`FlatIndex.java:452`) | defined behavior for searches in flight (`ClosedException`), file release when files exist | 2 |
| LC6 | `drop`, `clear` | MISS | `rebuildFrom` of an empty iterable clears memory only | file removal, idempotence | 1 (with LC1) |
| LC7 | suspend and resume | MISS | none; `setSealHooks` (`TI:366`) is a test hook | a flag checked by `sealDue`/`pickMerge` | 2 |
| LC8 | `verify` | MISS | none; unit tests only | `SF` 4.4 step 6 CRC pass as a method | 2 |
| LC9 | `onRenumber` | MISS | `rebuildFrom` is the mechanism | an epoch parameter (ID2) | 0 (decision first) |
| LC10 | node-local files only | n/a | no files exist | the engine edit is one method (`NodeLocalFiles.java:84-105`), the provider must never register a file | 3 |
| RC1 | replay above `hwmId` | PART | `add` is the replay op (`TI:396`) | `hwmId` tracking and persistence; `RecordSource.scanLiveAbove` is host side | 1 |
| RC2 | liveness reconcile at open | MISS | none | an `isLive` loop over segment ids at `open`, dead bits set (`SealedGraph.delete`, soft delete by bitset, `SealedGraph.java` `dead`) | 1 |
| RC3 | durable-prefix rule | MISS | none | `recoveredMaxId` check at `open` | 1 |
| RC4 | `hwmId` derived from seals | MISS | a seal takes the whole frozen tail (`TI:645-700`) so the property holds in memory | the manifest field and a checkpoint rule (`SF` 4.5) | 1 (with LC4) |
| RC5 | corruption exception, fallback | MISS | `FlatIndex.load` throws `IOException` (`FlatIndex.java:518`), the only checked path; no corruption class | `CorruptStateException` and the host fallback | 1 (with LC1) |
| RS1 | host executor, no own threads | MISS | `tiered-worker` (`TI:345`), `tiered-build-N` (`TI:845-851`), no pool, `buildThreads` in `Config` (`TI:101-119`) | `HostEnv.executor()` use at the two sites; a default `HostEnv` for standalone that keeps today's behavior | 1 |
| RS2 | build permit and estimate | MISS | none; only the writer back pressure | `acquireBuild(kind, estimatedPeakBytes)` before each seal, merge, rebuild; an estimator from `bytesHeld()` arithmetic | 1 |
| RS3 | memory budget | MISS | `bytesHeld()` (`TI:961-969`) reports; nothing consumes a budget; merge peak is computed, not measured (`SC` rank 11) | a budget read at each decision | 2 |
| RS4 | merge throttle | SAT | `addRange` rate loop (`TI:866-877`), `mergeRatePerSec` | nothing | |
| CF1 | string map and fingerprint | MISS | `Config` record with 13 components, validation (`TI:115-119`), `with...` copies (`TI:126-159`), `Config.defaults()` (`TI:121`) | `Config.fromMap`, `toMap`, `fingerprint()` over the data-affecting subset | 2 |
| CF2 | unknown keys | MISS | n/a | rule in `fromMap` | 3 |
| MT1 | metric sink | PART | `stats()` (`TI:975-984`) returns a 26-component `Stats` record (`TI:168-171`), `activity()` (`TI:355`), `pendingTail()` (`TI:360`) | counter and gauge sink, a `Map<String,Long>` form | 3 |
| ER1 | unchecked classified errors | PART | unchecked `IllegalArgumentException`/`IllegalStateException` (`TI:397, 464, 944`) | the exception types | 3 |
| ER2 | background failure policy | PART | `workerLoop` catches `Throwable`, sets `lastError`, counts `failures`, parks 200 ms and retries (`TI:574-579`); `lastError()` (`TI:356`) | `health()` states; a retry cap with back-off growth | 3 |
| SV1 | contract version | MISS | none | two ints | 3 |
| CP1 | capabilities | MISS | none | the bit set | 3 |
| X1 | scalar twin of `Kern` | MISS | `Kernels` has a scalar twin and a once-per-JVM choice (`DESIGN.md` "Kernels and the scalar twin"); `Kern` uses `VectorSpecies` directly (`graph/Kern.java:16-18`) with no twin; `GraphIndex`, `SealedGraph`, `TieredIndex` need `jdk.incubator.vector` at run time (public `docs/STATUS.md`) | `ownvec-tier-scalar-test` (proposal in `SC` rank 12) | 1 for a native-image engine build, 3 for the JVM |
| X2 | known failing | n/a | `GraphConcurrencyLongTest` and the SQ8 variant fail in CI 6 of 8 runs: `consolidate()` throws `ArrayIndexOutOfBoundsException` when a concurrent add makes a node allocated after the scan the entry point (tiervec issue #3, public `docs/STATUS.md`). The tier does not call `consolidate()` (`SealedGraph` has no consolidate; grep of `TI` shows none) | fix before any engine run uses `GraphIndex.consolidate`; not on the tier path | 2 |

First ordering of the gaps (by how much each blocks an engine integration; reasoning, not a schedule):

1. The id model decision (ID2, Q1). It is a decision, not code, and it fixes the format fields (`AUX_RID`, epoch, `hwmId`). Nothing else in the format work can be finalized before it.
2. The resource and back-pressure shape (RS1, RS2, MU6, SE4). Small in code, but it changes what is measured: every timed row so far used the tier's own threads and a 10 s writer park. Land it before the standard row and any `vcc-tier` run (`SC` rank 8 to 9), by the same rule as "land changes before the campaign".
3. Atomic `apply` and a non-blocking, snapshot-based `rebuildFrom` (MU1, LC3, RC1). These make a commit visible correctly and make REBUILD INDEX possible without stalling commits.
4. The serializer with manifest, `hwmId`, liveness reconcile and the durable-prefix rule (LC1, LC4, LC6, RC2 to RC5). Large (L); the reopen and crash claims wait for it; the first provider can ship memory-only (COLD at every open) without it.
5. The allow predicate size hint and the selective plan (SE2, SE3). Gated by the filter measurement (`SC` rank 7).
6. The scalar twin (X1), before any native-image claim.
7. The mechanical items (CF1, CF2, MT1, ER1, ER2, SV1, CP1, SE9, SE6 scorer): one API PR together with item 2.

## 5. Open questions for the maintainers

Cut to what changes the contract, in priority order. All are for the one upstream issue the integration note drafted (`IN` 7), which is gated on the 16:00 KST checkpoint (`SC` 3). None has been posted.

| # | question | what the answer changes |
|---|---|---|
| Q1 | The engine's `vectorId` is a dense `int` that every explicit `compact()` reissues (`LVI:805-815, 884`). May an external derived structure key on it if the engine exposes a persisted per-index id epoch that every renumbering changes, and the compaction calls the provider synchronously (`onRenumber`) at the point it calls `renumberResidentIds` (`LVI:918`)? | Option B (recommended) as written; no epoch and no notification: B with a content fingerprint and a rebuild after any compaction, or Option A with the version floor and a host-supplied version on every op |
| Q2 | Would you accept that a provider's derived state is applied lazily from `publishIndexReplay()`, following `LSMSparseVectorIndex` (issue #7933), while the default provider stays eager? Does `publishIndexReplay` run after MVCC validation and before `commit()` returns on the committing thread (`IndexReplayConclusion.java` doc)? | MU5: deferred apply (no retract in tiervec) or eager with retract (the tier must support un-delete by re-add and the segment contains uncommitted rows after a crash unless the durable-prefix rule holds) |
| Q3 | Is there, or can there be cheaply, an enumeration of "live vectors with id above H" and a durable record of the highest id after recovery (`recoveredMaxId`) so a provider can reconcile at open without scanning all pages again? | RC1 to RC3: enumerate and check liveness (as written), or replay the page stream (tombstone entries carry vector id and RID, `LVI:7028-7053`) from a page position, which needs a host iterator and dies at each compaction |
| Q4 | Would the engine hand a provider a `DedicatedThreadPool`-backed executor, the JVM-wide rebuild permit (`LVI:176`, default 1 permit, 600 s wait) and a heap budget, and may a provider's seal and merge use the same permit as a graph rebuild? | RS1, RS2: if the permit is per index kind or absent, the provider carries its own bounded pool and the contract keeps only the estimate and budget |
| Q5 | May a provider directory (several files with provider-chosen names) be declared node-local, and does DROP INDEX, TRUNCATE and restore call a provider hook for plain side files (not read, `IN` 3.3)? | LC6, LC10: the extension set to add to `NodeLocalFiles`, and whether `drop()` is needed or the directory is removed by the engine |
| Q6 | May a provider refuse an index definition (grouped search, PQ approximate path, BINARY rerank) at CREATE with a clear error, or must every provider implement all search paths? | SE9, CP1: capability bits and a CREATE-time check, or a scoring fallback inside the adapter |

Not asked, read from source instead: the distance convention (F6). Not asked: the seam acceptance itself (A or B), because the user decided A and the question's wording is in `IN` 7.

## 6. What I would put in the public repo: `docs/PROVIDER-CONTRACT.md`

Once reviewed. The public repo has no benchmark numbers and no engine names beyond the host role, so the document is written in host and provider terms, in the docs voice (impersonal or "we", no em dashes, one paragraph per line). It does not mention `.notes`, issue drafts or any number from a result file.

Outline:

1. Purpose and non-goals. What a host needs from a vector index and what tiervec promises. No dependency on any database; the host interfaces are defined in `com.humemai.vec.host` (or the final package) and use only `long`, `float[]`, `Map<String,String>`, `Executor` and `java.util.function` types.
2. Roles and the three host interfaces: `HostEnv`, `RecordSource`, `SearchContext`.
3. Identity: opaque `long` ids minted by the host, unique inside an epoch, the epoch rule, why the key is not a record id, what a host with reusable ids does (use the version floor and a monotone id on its side).
4. Mutation: `apply(batch)`, atomicity, idempotence, ordering, deferred versus eager (the tier supports deferred apply and needs no retract).
5. Search: arguments, result order, score convention (higher is better; cosine, dot, negative squared L2) and the host's conversion, allow predicate rules, search context.
6. Visibility: who sees a write and when, the atomic publish of the segment list, reader pinning.
7. Lifecycle: `open`, readiness, `rebuildFrom` with a snapshot id, `flush`, `close`, `drop`, `clear`, `verify`, `onRenumber`.
8. Recovery: manifest, `hwmId`, liveness reconcile, the durable-prefix rule, corruption and the rebuild fallback. The statement of what is claimed: kill -9, not power loss, until a test says otherwise.
9. Resources: executor, build permit, memory budget, back pressure as a pre-check.
10. Configuration: string map, data-affecting fingerprint, unknown keys.
11. Metrics: the sink interface and the names.
12. Errors: the unchecked hierarchy and the fallback rule.
13. Versioning: contract major.minor and the segment format version; compatibility rules.
14. Capabilities and what the tier does not offer.
15. Status table: which lines are implemented today (from the gap table, written without numbers), and the open items.

Do not publish in the first version: the engine call-site map (section 3), the maintainer questions (they live in the upstream issue), the id-model option table (keep only the conclusion and the epoch rule), anything about `.vecgraph` or node-local declarations beyond "a host may keep provider files outside its own storage".

## 7. What I could not determine

1. How the engine's id epoch could be persisted (metadata field, file header) and whether `compact()` is the only path that reissues ids. I read the compaction (`LVI:728-748, 805-915`) and the `renumber` grep hits; I did not trace every caller of the renumbering routine or `REBUILD INDEX` (which, by `LVI:1150-1152`, carries the id sequence over and does not renumber).
2. Whether the rollback path can reissue an id inside one process. The grep shows `nextId.set` only at `LVI:884` and `LVI:6841`, so it is not rewound; I did not read every line of `undoReplay` after 11680 or the `putBatch` path.
3. Whether `publishIndexReplay` runs after MVCC validation and before `commit()` returns, as section 2.4 assumes. The doc I read says it runs for the committed path through `reset()` on the transaction's thread while it holds the file locks; I did not read `TransactionContext.reset` itself (`TC:4039-4048`, `IN`).
4. Whether the engine's WAL can lose a commit that the engine had already treated as standing (the premise of RC3). It depends on the WAL flush mode; I did not read it. RC3 is cheap and does not depend on the answer.
5. The `DOT_PRODUCT` distance mapping in absolute terms: `LVI:7859-7865` returns `-score` of the jvector similarity, and I did not read the jvector dot similarity, so I do not know whether it is `dot` or `(1 + dot) / 2`. The provider parity test (SE6) settles it.
6. How much a liveness probe at open costs at 1M ids (RC2). Not measured. The estimate that it is cheap rests on the location index already being materialized at open (`LC` 5).
7. Whether the engine runs with `jdk.incubator.vector` on every supported path, so whether the missing scalar twin of `Kern` is a gate on the JVM build too (X1). `LC` says the engine forces scalar in native images; I did not check the JVM launcher flags.
8. The effect of a deferred apply on a long transaction (the batch holds all its vectors until publish): memory held by the journal is the transaction's own, but I did not size it.
9. Whether maintainers want a second implementation behind the seam at all (`IN` 8 item 8). The contract is written so that the default provider is the first user and tiervec the second; it is an interface the seam PR needs even if tiervec never lands.
10. Everything marked `[note]`: I did not re-read those lines (`TransactionIndexContext.commit` 497-545, `NodeLocalFiles.java`, `IndexInternal` method lines, `VectorHeapBudget`, `PredicateRidSet`, `DedicatedThreadPool`).
11. Not run: no compile of any interface, no adapter written, no test. The contract has had no second implementation to push against; the first review of it should be the seam PR's default provider.
