# Issue6655StaleGraphPrefixReuseTest on ArcadeData/arcadedb PR #10586 (2026-10-23)

Question: does #10586 (head 9b53366512) cause the CI failure of
`Issue6655StaleGraphPrefixReuseTest.reopenWithMoreVectorsThanThePersistedGraphReusesItAsAPrefixInsteadOfBlockingOnAFullRebuild`
(vector-unit-tests job 119877360796, 503 s, graphRebuildCount 0, asyncRebuildInProgress=1 after 4 min)?

## Static reading (00:10 KST)

- The test creates its index with no quantization (`CREATE INDEX ... LSM_VECTOR METADATA {dimensions, similarity, maxConnections, beamWidth}`), so
  `productQuantized` is false on every path it takes. Every #10586 change in `LSMVectorIndex` sits behind `productQuantized`
  (`reusePersistedGraphDespiteDeletions` PQ checks) or in `persistProductQuantization`; `LSMVectorIndexPQFile` is never constructed for a non-PRODUCT index.
  The holder swap, the trailer read and the fingerprint check cannot run in this test.
- The failure shape (asyncRebuildInProgress=1, graphRebuildCount 0 for 4 min) is the rebuild parked on the JVM-wide
  `REBUILD_SEMAPHORE` (single permit). In the same CI log the preceding vector tests ran long: Issue6772WriteBeforeSearchPrefixReuseTest took 653 s,
  Issue10514ApproximateRerankTest 185 s, i.e. the lane already has a rebuild convoy before this test starts.

## Local runs

(see below, filled in when the runs finish)

Isolated class, 3x head (9b53366512) and 3x base (ee04bd202a, the PR's parent), alternating, docker maven:3.9-eclipse-temurin-21 via quiet_build NEED_GB=6,
`surefire:test -Dtest=Issue6655StaleGraphPrefixReuseTest -Dgroups=vector`; logs in ~/build-scratch/pq10586-ab/run-{head,base}-{1,2,3}.log (each shows "Tests run: 1, Failures: 0").
Result 00:11 KST: 3/3 pass on head (11.0, 10.3, 10.5 s), 3/3 pass on base (10.0, 10.1, 10.5 s). Not reproduced in isolation on either tree; the CI run took 503 s.
(Note: `git merge-base` in pq10571-wt against origin/main gave 416a64a1e8 because origin is the humemai repo; the PR's real parent is ee04bd202a.)
Lane-order chain (6772 -> 6797 -> 6655 in one JVM, 2x each tree) running as chain-*.log in the same directory.

## Result (parent, 00:17 KST)

head 9b53366512: 3/3 isolated + 2/2 chain (6772, 6797, 6655 in one JVM) passed; base ee04bd202a: the same 3/3 + 2/2. Triage posted on #10586.
