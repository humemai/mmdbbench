# vector-unit-tests failure on ArcadeData/arcadedb#10585 (2026-10-23)

Question: is the red `vector-unit-tests` job 120313067824 (run 39922725198, head 9fea0da076, JDK Temurin 21.0.12) caused by the PR?

Failure: `Issue6772WriteBeforeSearchPrefixReuseTest.aSessionThatInsertsBeforeItSearchesStillReusesThePersistedGraphAsAPrefix`, line 205, `deltaVectorsCount` expected 201 but was 202 (the assertion "every vector missing from the persisted prefix must be buffered exactly once"). Method 107 s, class 209 s (about 20 s locally).
The earlier assertions of the same block passed (`stalePrefixGraphReuses` 1, `graphRebuildCount` 0, `graphNodeCount` 20000), so the reuse ran and published the prefix graph; the delta buffer held one entry more than the 200 crashed-session vectors plus the 1 in-session vector.

## Verdict: not caused by the PR; a pre-existing flake of this test (mechanism not pinned)

1. The failing value is an in-memory counter of the vector index (`LSMVectorIndex.deltaVectors`, filled by `put()` and by `reuseStalePrefixGraph()`); the test never reads a bucket slot or position. #10585 changes three files: `LocalBucket` (line 2863 reads `recordCountBefore` only when `packedAppend`, otherwise 0; its two other uses, 2864 and 2904, are inside `packedAppend && ...` and `keepsSlotScan`, so every non-plain-append path sees the same values as before), a Javadoc and a getter rename in `MutablePage`, and `BucketPackedScanTest`.
2. The CI merge ref (e044445fec) is the PR head merged into 3ff2a7ce14, which is the PR's own parent: nothing else was in it.
3. The identical failure (same assertion, same 201 vs 202, class 150 s and 234 s) is in two main push runs before the PR: run 39485914943 on 890a7f4797 (2026-10-20, which has no packed-scan code at all: #10577 ee04bd202a is not an ancestor) and run 39802537499 on 990b2127b1 (2026-10-22, after #10577). Artifacts `vector-unit-test-reports` of both runs were downloaded and read.
4. Counts: of the 300 most recent runs of "Java CI - test" (2026-10-20 18:01 UTC to now), `vector-unit-tests` completed in 131 jobs: 128 green, 3 red; all 3 red are this one assertion (main 890a7f4797, main 990b2127b1, PR #10585 9fea0da076). 154 jobs were cancelled (superseded) and 11 not finished, not counted. About 2.3 % per job, on main as on PRs. Per-job list: `history-vector-unit-tests-jobs.json`.
5. Older notes on the same class: 2026-10-17 on #10197 the class was red at 479 s (assertion not recorded), 2026-10-23 on #10586 it took 653 s in another job (repros/issue6655-check-20261023). It is a slow test (a 20,000-vector rebuild convoy on the JVM-wide REBUILD_SEMAPHORE) that has failed on timing before.
6. No upstream issue or PR names this class as flaky: search of ArcadeData/arcadedb for `Issue6772WriteBeforeSearchPrefixReuseTest` finds only the fix PRs (#6784, #6859, #6879, ...) and #8176 (a different test, Issue7357, in the same lane).

Mechanism (hypothesis, not tested): the delta buffer is de-duplicated by vector id (`alreadyQueued` and `appendToDeltaBuffer`), so one entry more means one more live vector id than expected for the crashed session's 200 plus the in-session one, for example a record whose vector was registered twice by the WAL recovery after `kill()`, or a second publisher on the timer path. The code of `reuseStalePrefixGraph()` is single-threaded in this test and looks right; a recovery-side duplicate would also explain why it is rare and independent of the bucket code. Worth an upstream issue of its own only if it keeps recurring; three in 131 jobs on three different commits is already a pattern.

## The other red jobs on #10585 (same merge ref)

`unit-tests` job 120313067873 fails on `Issue7089NaNTransparentSumAvgTest` (main is red on it, #10638) and `com.arcadedb.mongo.Issue10553MongoHeldDatabaseTest` (3 of 3, "Expecting code to raise a throwable"). Both fail in main's own run on 3ff2a7ce14 (run 39921613009, unit-tests job 120309422784) too. The Mongo test first fails on main at 4ffa8ca240 (#10619, run 39814048792; green at c0f96479da, #10564, run 39802444920): #10619 lets `ping` through before authorization, so the test's `ping` no longer reaches a held database and raises nothing. #10631 (e1aa2ba9b0) changes the test's `ping()` to `find` for exactly that reason, so #10631 is the fix, not a regression. Main's own run on e1aa2ba9b0 (39923972611) was still in progress when this was written; see `main-e1aa2ba9b0.txt` if it was filled in.

## Local reproduction

`rep.sh` (behind tools/quiet_build.sh): the class alone, JDK 21 docker maven, head 9fea0da076 and its parent 3ff2a7ce14 side by side, 2 CPUs each, up to 30 alternating rounds, `-Dgroups=vector`. Queued 18:01 KST behind about ten other quiet_build waiters. Read it with `cat logs/state; cat logs/results.tsv` (columns: round, side, tests, failures, errors, seconds); `logs/DONE` marks the end. Base runs equal head runs by construction (rare-race rule). Result: see the section below.

### Result

(not started when this was written, 18:2x KST)
