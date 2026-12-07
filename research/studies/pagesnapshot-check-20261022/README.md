# PageSnapshotTest.barrierProducesAConsistentPointInTimeUnderConcurrentWriters vs #10577 / #10585 (2026-10-22/23)

Question: did ArcadeData/arcadedb #10577 (merge ee04bd202a, packed-scan summary on MutablePage) or our follow-up #10585 (head a724149f08) make this test fail?
It failed in the unit-tests job of #10585 (run 39790011891, job 119865614342): `PageSnapshotTest:243  Expecting actual: 2014L to be between: [2013L, 2013L]`.

## Answer: neither. The test has a pre-existing off-by-one race; the parent commit fails it just as often.

## Code reasoning

- The snapshot copies raw page bytes: `PageShadow.store` does `System.arraycopy` of the page content, and the restored files are plain bytes. No `MutablePage` copy
  constructor or `packedScanEnd` is involved (the summary is derived, per-instance, dropped by `updateModifiedRange`/`clearContent`). A stale summary would corrupt slots
  (check database errors, wrong or lost records), not give one record MORE than the upper bound.
- The assertion at l.243 is `restored.countType(...)` between `committedBeforeBarrier` and `committedAfterBarrier`, both read with `database.countType` = the bucket's
  CACHED record count. `TransactionContext.commit2ndPhase` publishes the pages first (`publishPages`, ~l.2973, under the page-manager lock the barrier also takes) and bumps
  the cached count afterwards (`setCachedRecordCount`, ~l.2992), outside that lock. A commit whose pages are published before t0 but whose count bump lands after the test's
  `countAfter` read is in the snapshot and not in the count: restored = after + 1 (up to one per writer thread, 4). The failing values are always exactly +1.

## Measurement

Docker maven:3.9-eclipse-temurin-21, one build per tree, then `mvn surefire:test -pl engine -am -Dtest=PageSnapshotTest` alternating trees, via quiet_build.sh NEED_GB=6
(inner.sh, inner2.sh, results.txt). Every log shows `Tests run: 12`. Free = CPUs 4-15, one = `--cpuset-cpus=5`.

| tree | free CPUs | one CPU | total |
|---|---|---|---|
| ee04bd202a (#10577) | 0 / 10 | 3 / 70 | 3 / 80 |
| 4561131188 (parent) | 0 / 10 | 3 / 70 | 3 / 80 |
| a724149f08 (#10585 head) | 0 / 5 | 0 / 5 | 0 / 10 |

All 6 failures are the same +1 assertion at :243 (parent: 2002 vs [2001], 2026 vs [2025]; ee04: 2006 vs [2005], 2015 vs [2014]). Identical rate on both trees (~4% pinned):
the race predates #10577. #10585 0/10 is simply too few runs (expected 0.4 failures), not evidence of anything.

Upstream CI (Java CI - test, unit-tests, 100 most recent runs, 58 with this class run): 1 failure, the #10585 run itself; 0 / 47 before ee04bd202a's merge time, 1 / 11 after.
Consistent with a rare race (CI runners rarely starve one of the writer threads at the right moment).

## Suggested fix (not applied; the user decides)

Account for commits in flight at the barrier: `isBetween(committedBeforeBarrier, committedAfterBarrier + writers.size())` (each writer has at most one commit between
`publishPages` and the cached-count bump). Keep `check database` totalErrors == 0 as the torn-snapshot detector.
