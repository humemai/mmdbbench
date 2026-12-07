# Close hang at e382db4fbc (#10629): Issue6125SnapshotBarrierAndCapTest

Written 2026-10-23 by a sub-agent for the verify-merges-20261023 campaign. Nothing was posted upstream.
REMOVE WHEN: the hang is explained, or filed upstream, or judged a one-off after the counts below are in.

## What happened
`verify-merges-20261023/vm_job.sh e382db4fbc`, JDK 21 (docker maven, engine tests of the PR plus `com.arcadedb.engine.*Test` ...).
Output stopped at `Running com.arcadedb.engine.Issue6125SnapshotBarrierAndCapTest` (08:43:59 KST); 42 min, CPU 1.3 %; container killed at 09:26 (rc=137).
Dumps: `../verify-merges-20261023/logs/hang-e382db4fbc-jdk21-pid211.jstack` (surefire fork), `...-pid1.jstack` (Maven).

## What the close waits for (source at e382db4fbc, engine/.../engine/PageManager.java)
Main thread (dump line 14-24): `PageManager.beginDatabaseClose(PageManager.java:1349)` <- `LocalDatabase.closeInternal:3903` <- `closeForDrop:457` <- `drop:436` <- `TestHelper.afterTest:190` (JUnit `@AfterEach`), state TIMED_WAITING on `snapshotRegistryLock`.
Line 1349 is the wait in this loop:

    for (int open; (open = countSnapshotWindows(database)) > 0; ) {
      LogManager...log(... "Close of database '%s' is waiting for %d open snapshot window(s) to be released (a backup is reading them)" ...);
      snapshotRegistryLock.wait(CLOSE_WAIT_POLL_MILLIS);          // 10 s poll, unbounded, an interrupt does not end it (#7458)
    }

`countSnapshotWindows(db)` = PageSnapshots of the database still in `activeSnapshots` plus those in `releasingSnapshots`.
A window leaves `releasingSnapshots` only in `PageSnapshot.close()` -> `finally { pageManager.snapshotReleased(this) }`.
So the counter that never cleared is: at least one `PageSnapshot` of database `Issue6125SnapshotBarrierAndCapTest` was opened by `openSnapshot` and never reached the end of `close()`.
Because the poll wakes every 10 s and re-counts, the wait is a real, stable count > 0, not a lost notify.

## Who could have held the window
The dump lists every thread. There is no `issue6125-writer-*`, no `issue6125-blocked-publisher`, no `issue6125-lock-probe`, no thread inside `PageSnapshot.close` (the `inFlightCaptures` spin in `close()` would show a RUNNABLE thread: none), no thread in `openSnapshot`/`capturePreImages`.
`ArcadeDB AsyncFlush` (dump line ~392) is parked in `LinkedBlockingQueue.poll` from `flushPagesFromQueueToDisk:754`: idle, empty queue. WAL housekeeping, CoarseClock, stall monitor: unrelated.
So no other live thread holds or is releasing it: the holder is a window object that was never closed (leaked), or whose close was cut short. Every `openSnapshot` in the test class is in try-with-resources (read: lines 88-434 of the test), so no test-level leak was found by reading; the leaking path is not identified.
Which test method was in `afterTest` is not in the dump (JUnit frames only).

Why the log shows no "Close of database ... waiting" line: ArcadeDB console log lines carry no trailing newline, and surefire forwards fork output per line, so the last log line is held back until the next newline. CI logs show the same joining (`...(a backup is reading them)[INFO] Tests run: 6 ...`, upstream job 120043294720 line 740703). The absent line is not evidence against the loop.

## Does #10629 touch this path
No. `git diff e382db4fbc^1 e382db4fbc --stat`: LocalBucket, MutablePage (the insert-cursor summary `packedScan*` -> `slotScan*` with `slotScanFirstFree`), TransactionContext (an `isDeletedInTransaction(bucketId, position)` overload), FunctionOptions + vector SQL functions, BasicCommandContext/CommandTimeoutOverride/ParallelTypeScan/SelectExecutionPlanner (#10609), NumberUtils, tests.
PageManager.java, PageSnapshot.java, PageManagerFlushThread.java, PageUndoLog.java: 0 commits and 0 changed lines in the PR. `grep -iE 'snapshot|PageManager|flush'` over the main-code diff finds only a comment about the WAL ack in MutablePage.
Between the parent (624c9e5ba9) and e382db4fbc nothing else touched them (one merge commit). Upstream main after e382db4fbc has 3 commits (d8ea9ec589, 91c537ec00, 1e0507a522); none changes PageManager/PageSnapshot/flush thread. No fix on main, none needed by the PR.
The page code of the PR is exercised by the test's 4 writer threads (inserts into pages), but an insert-cursor bug would give a wrong record, an exception or a failed assertion in the test, not an unclosed window.

## Upstream search (ArcadeData/arcadedb)
- Issues/PRs for `Issue6125SnapshotBarrierAndCapTest`, `beginDatabaseClose`, "open snapshot window", "close hangs": only the design issues #6125/#6132/#6394/#7458 (the unbounded close wait is #7458, by design) and #9306. No report of this hang.
- Java CI - test on main: e382db4fbc (run 39840680801), d8ea9ec589, 1e0507a522 (run 39866196294) all ran `Issue6125SnapshotBarrierAndCapTest` to a pass: 10 tests, 6.17 s and 6.48 s, in the full `unit-tests` JVM. Those runs fail the job for other reasons (Issue7089NaNTransparentSumAvgTest, Gremlin/Mongo tests), not this test.
- Our own run of the same job on the same commit on JDK 25 (`verify-merges-20261023/logs/build-e382db4fbc-jdk25.log`): 1225 tests, 0 failures; this class passed in 6.48 s.
- `gh run` logs of other main/PR runs were not swept beyond these; a hang would show as a cancelled/timed-out job.

## Reproduction (this folder)
`loop_job.sh` (part A): ONLY the Issue6125 class, fresh JVM per run, 20 interleaved rounds of merge e382db4fbc and its first parent 624c9e5ba9, JDK 21 then 25, per-run timeout 120 s (jstack saved on timeout). A normal run is about 11 s.
`loop_job_pkg.sh` (part B): the engine test set of vm_job.sh (the way the hang happened: whole set in one JVM, about 3.5 min), 8 rounds each, JDK 21, timeout 600 s.
`chain.sh` runs A then B behind `tools/quiet_build.sh` (NEED_GB=4, JOB_MEM_GB=5, container -m 5g, cores 4,5,8-15, never 6-7). Started 2026-10-23 about 09:34 KST; A ends about 09:55, B about 11:00 KST (B is a ~3.5 min run times 16).
Read the result: `bash summarize.sh` (counts per JDK/commit: PASS / HANG / FAIL_rc), `logs/results.tsv`, `logs/results-pkg.tsv`, `logs/hang-*.jstack` and `logs/pkghang-*.jstack` for any hang, `CHAIN-DONE` marks the end. Lines are `jdk commit(merge|parent) round verdict seconds`.
`logs/aborted-run1/` is a first start I killed (I started part B while part A still used the same build directories: its FAIL_rc127/rc1 rows are my collision, not test results). Its 12 + 12 clean rows (JDK 21, merge and parent) were all PASS.

## Hypothesis and verdict
Single observation: 1 hang in 1 JDK 21 full-set run; 0 hangs in 2 upstream CI runs, 1 JDK 25 run of the same job, and (aborted run, before the collision) 12/12 merge and 12/12 parent runs of the class alone.
Mechanism: a snapshot window of the test database is never released, so the unbounded close wait of #7458 never ends. Nothing in #10629 is on that path, so the evidence points to a rare pre-existing race or leak in the snapshot window/close code (or an environment stall), not a regression of the PR. This is not proven: only a second hang, on the parent or on main, would prove "pre-existing", and only hangs on the merge alone with none on the parent would make "regression" plausible. See part B for that.
Verdict now: pre-existing/unknown, leaning pre-existing; not a regression of #10629 by code path.
