# bucket-freespace-20261022: does the per-insert slot walk in LocalBucket.getFreeSpaceInPage cost real time on a JIT JVM?

Answer: yes, linearly in records per page. About 19% of the main-thread CPU of `db.newDocument().save()` into small documents
(nv.py's 4-field T, ~1500 rows/page), 10% at ~800 rows/page, 2% at ~90, 0.3% at ~8. A fix that keeps a record-table summary on
the transaction's own MutablePage removes it (0.9% left) and takes the steady warm cost from ~1.37 to ~0.94 us/row (untimed, indicative).

## Code history
- `getFreeSpaceInPage` is a loop over every slot of the page (`getRecordPositionInPage` -> `Binary.getInt`), called from
  `getAvailableSpaceInPage` for every insert, also when `freeSpaceInPages` (the statistics map) picked the page: the map only chooses
  the page, the slot/offset are always re-derived by the walk. It also builds a `RID` and calls `isDeletedInTransaction` for each hole.
- The loop is old: `git log -S` shows it already in 5ba05710ae (2023-11, rename) and c0b6973a70 (2023-12). No per-page free-space
  cache was ever removed; bcaad22c02 (#1539, 2025-02) only moved it into the named method; later commits (#5594, #6349, #6096) touch it for delete/restore.
- Related but different: #9901 (appends no longer arm a full-bucket scan), #9515/#9483 (hole-free writes skip the commit-time hole proof;
  `MutablePage.beginPackedWrite`), #10121 (gather scan bound). No open or closed issue/PR/comment mentions this walk (searched ArcadeData/arcadedb issues, PRs, comments, ruispereira's issues).

## Method
`BucketProbe.java`: one bucket (`CREATE DOCUMENT TYPE T BUCKETS 1`), `db.newDocument("T").set(..).save()`, 10k-row transactions, JDK 25 host JVM
(JIT, -Xmx4g), engine jar of upstream main 564fcc964f. Per config one plain run (us/row per chunk) and one async-profiler 4.6 run
(`event=itimer,interval=1ms,threads,collapsed`; perf_events are off, paranoid=4), counting main-thread samples whose stack contains the frame (`share.py`).
Mode `delete`: after the fill, 30% of the records are deleted at random, then N*0.3 more are inserted (hole-reuse path).
All through quiet_build.sh (NEED_GB=6 / 9). Untimed: the us/row numbers come from a busy laptop and are not claims.

## Shares and scaling (baseline = upstream main 564fcc964f; main-thread samples with the frame on the stack)
| config | rows/page | rows | getFreeSpaceInPage | getAvailableSpaceInPage | steady us/row (plain run, chunks 4-10) |
|---|---|---|---|---|---|
| tiny (nv.py T) | ~1530 | 1M | 18.6% | 23.1% | 1.34-1.38 (chunk 6: 1.65) |
| pad 30 B | ~790 | 500k | 9.9% | 14.3% | 1.36-1.57 |
| pad 600 B | ~89 | 300k | 2.2% | 4.3% | 2.49-2.64 |
| pad 6400 B | ~8 | 100k | 0.3% | 0.9% | 15.8 (page-bound) |
| tiny + 30% random delete, then reinsert | ~1370 | 1M + 300k | 25.5% | 26.7% | reinsert phase 9.9 / 8.8 / 2.9 |
| pad 600 + delete | ~69 | 300k + 90k | 0.7% | 1.6% | reinsert 3.7 |

Leaves under getFreeSpaceInPage (tiny): the loop itself 287 of 358 samples, getRecordPositionInPage 31, byte-order conversion 19.
In the delete case the hole path adds `RidHashSet.contains`, `ConcurrentHashMap.get`, `DatabaseContextTL.getLastTransaction` (one per hole, via
isDeletedInTransaction) and the `new RID` per hole. The slow reinsert phase (8-10 us/row vs 1.4) is mostly `commit` (54% of that phase) plus this walk
(~28%); the hole path is NOT fixed by the branch below (see "Not covered").

## Fix (branch `perf/bucket-freespace` in the fork worktree $BUILD_SCRATCH/wt-freespace, sha 733686c04854790723b462a86880b70ba1a24dc4, one commit on upstream main 564fcc964f)
`MutablePage` keeps a summary of its record table (slot count, highest record offset) valid while no write touches the header or the used record-table slots
(`updateModifiedRange` drops it: the same invariant the hole-free shortcut of #9483 stands on). `getFreeSpaceInPage` answers from it for a page that has no hole;
`createRecordInternal` re-states it after a plain append to the end of a described (or brand-new) page. The size of the last record is re-read every time
(`contentEndOffset`), so in-place content updates cannot stale it. 62 lines in LocalBucket/MutablePage plus `BucketPackedScanTest` (random model of appends,
same-tx deletes, growing updates, hole reuse across transactions, chunked >64 KB records; reopen + CHECK DATABASE).
Checks: docker maven `-pl engine -am package` with `-Dtest=BucketPackedScanTest,com.arcadedb.engine.*Test,*Delete*,*Insert*,*Crash*,*Recover*,*Rollback*,*Reopen*,*ConcurrentBucket*,*Wal*,*WAL*,*Transaction*`:
1725 tests, 0 failures, 2 skipped (build-733686c048.log / .summary). No separate kill -9 crash test beyond the engine's crash/WAL/recover tests in that selection.

After (same probe, jar of the branch):
| config | getFreeSpaceInPage before -> after | steady us/row before -> after (untimed) |
|---|---|---|
| tiny 1M | 18.6% -> 0.9% | 1.37 -> 0.94 (chunks 4,5,7,8,9) |
| pad 30 B | 9.9% -> 1.0% | 1.36-1.57 -> 1.15-1.37 |
| pad 600 B | 2.2% -> 0.4% | no change within noise |
| pad 6400 B | 0.3% -> 0.3% | no change |
| tiny + delete | 25.5% -> 19.9% (hole path remains) | fill phase 1.38 -> 0.95; reinsert phase 9.9/8.8 -> 9.6/8.0 |

26.10.2: the tag has the same per-slot loop in getFreeSpaceInPage (1 match of the loop header); not profiled separately.

## Not covered by the branch (follow-ups)
- Hole reuse: a page with holes still walks every slot per insert, builds a RID and asks `isDeletedInTransaction` per hole. A summary with "first usable hole" would need the in-transaction delete set in its key.
- The reinsert-after-delete phase is dominated by commit, not the walk.
- Only a JIT JVM was profiled (the lead said native-image sees a third of per-row cost in this loop; the interpreter-like AOT code makes the 0.5 ns/iteration loop dearer).

## What an ab.py study should compare
A = upstream main 564fcc964f engine jar, B = branch 733686c048 engine jar (`work`: jars-564fcc964f/arcadedb-lib with the engine jar swapped; the branch jar is in
~/build-scratch/freespace-733686c048/after-lib). Workloads: BucketProbe `fresh` tiny 1M and pad-30 500k (expect B faster, ~25-30% per save() call), pad-600 and pad-6400 (expect no change,
the control), and nv.py `sql` INSERT per row and `doc` (expect ~7% and ~25%). Report per-row us with A/A first. Delete-mode is a no-regression check only.

## Files
BucketProbe.java, probe-suite.sh, share.py, engine-build.sh, results-main-564fcc964f/, results-fix-733686c048/ (summary.txt + collapsed stacks), build-733686c048.log/.summary, issue-draft.md.
