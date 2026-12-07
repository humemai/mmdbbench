# Issue5596MergeCoverageTest.aCleanAppendConflictIsStillMerged vs #10577 (2026-10-22)

Question: did ArcadeData/arcadedb #10577 (merge ee04bd202a, per-page packed-scan summary) make this test fail or flaky?
The test failed in the unit-tests job of our PR #10610 (run 39763839703, job 119776810231).

## What failed

`aCleanAppendConflictIsStillMerged:314 [the edge-append merge must still fire on a fully covered page] Expecting 0L to be greater than 0L`,
method time 0.018 s. So `edgeAppendMerges` stayed 0 over 40 rounds: the two writer threads never produced a conflict on the shared
segments page that the commit-time merge had to absorb. Nothing was lost or corrupted (the count and decline assertions come after, and were not reached).

## Code reasoning

- The packed-scan summary lives on the MutablePage of a record BUCKET page (`LocalBucket.getFreeSpaceInPage`/insert). The page the test contends for is
  a segments (edge-list) page. The summary affects only where a bucket insert looks for a free slot.
- The commit-time merge (`TransactionContext` ~l.1478) builds a NEW `MutablePage` from the committed version, so the summary starts at -1 (`packedScanEnd = -1`),
  and every replayed write passes `updateModifiedRange`, which drops it. `clearContent()` also resets it. A stale summary cannot survive a merge.
- A stale summary would give wrong slot/offset (corruption, wrong counts), not "zero merges".
- The test is timing-based: it needs the two threads to overlap on the same page. A faster bucket insert (#10577) shortens each transaction, which can only
  make the overlap window smaller on a slow or loaded runner; that is a sensitivity of the test, not a defect of the change.

## Measurement

Docker maven:3.9-eclipse-temurin-21, one build per tree (test-compile), then `mvn surefire:test -pl engine -am -Dtest=Issue5596MergeCoverageTest`
alternating the two trees, via quiet_build.sh NEED_GB=6 (inner.sh, results.txt). Each log shows `Tests run: 4`.

| phase | ee04bd202a (#10577) | 4561131188 (parent) |
|---|---|---|
| free CPUs (4-15) | 0 / 20 failed | 0 / 20 failed |
| one CPU (--cpuset-cpus=5) | 0 / 20 failed | 0 / 20 failed |

A third phase (one CPU shared with 4 busy loops, 30 runs per tree) was queued but cancelled: all three heavy slots were held by 8 h jobs.

## Conclusion

No evidence that #10577 caused it: 0/80 failures on either tree, and the failure mode (zero merges) is not one a summary bug can produce.
Most likely a rare no-overlap flake of a timing-based test on a loaded CI runner (JaCoCo). Not reproduced, so the rate is unknown (< ~5% per tree at 95%
confidence from 40 runs each). No fix PR opened. Suggested: re-run the unit-tests job on #10610; if the same method fails again on a clean main push, the test
needs a barrier-based overlap (or a retry until at least one conflict) instead of 40 free-running rounds.
