# tiervec graph read-your-writes miss: trace of the ownvec-graph-full failure

Written 2026-11-09 (read-only analysis, nothing run, nothing edited).

## Verdict

Test too strict for an approximate index. It is the already-known, already-diagnosed miss of tiervec issue #38 (closed by PR #40, commit `7b474f5`). The study copy of the test is the version from before that fix, so the study ran the zero-tolerance check that tiervec has since replaced. No visibility bug in `GraphIndex` is indicated by this log.

## What the failing run was

- Log: `logs/graph-full.out`, step `GraphConcurrencyTest 60` started 07:26:24, JDK 25.0.5, fp32. Line 113: `FAIL: read-your-writes: 1 misses of 3360`, line 117 `RESULT checks=11 failures=1`, exit 1.
- The same step with `sq8` right after (line 133) passed, `RESULT checks=11 failures=0`. Inserts were 67200 in both runs, so probes were 3360 in both (67200 / 20, computed by script).
- Command: `src/graph/test.sh` with `FULL=1`, which runs `GraphConcurrencyTest 60` (argument: seconds, no seed argument).
- Class path: `$BUILD_SCRATCH/own-vector-20261107/graph/classes`, built by `src/graph/build.sh` from `src/graph/*.java` and `src/graph/test/*.java` of the study dir (`build.sh:15`), not from tiervec.

## Q1: what the check asserts

Study copy `src/graph/test/GraphConcurrencyTest.java`:

- Lines 52-56: after every 20th insert of a writer thread (`seq % 20 == 0`), the writer searches with the vector it just inserted: `idx.search(v, 10, null, 100)` (k = 10, no filter, ef = 100) and sets `f` if any of the 10 hits has `id == id`.
- Not rank 1: any position in the top 10 counts. A miss increments `rywMiss`.
- Line 118: `T.check(rywMiss.get() == 0, "read-your-writes: ...")`, zero tolerance.
- Note that this is a graph search, not a membership lookup: it conflates "the index holds the id" (an exact invariant) with "the beam search at ef 100 reaches the id" (a recall property).

## Q2: is one miss in 3360 expected from recall

Yes, as a rate. Evidence from tiervec issue #38 (read with `gh issue view 38`, comment of 2026-11-07T23:38:06Z, counts there were recomputed by its author from job logs by script):

| Mode (default ef, probe = insert then self-search) | Probes | Misses | Rate per probe |
|---|---|---|---|
| concurrent writers and readers, no consolidation | 1,600,000 | 188 | 1.2e-4 |
| same with consolidation | 1,600,000 | 232 | 1.5e-4 |
| single thread with deletes | 1,600,000 | 204 | 1.3e-4 |
| single thread, no deletes, no consolidation | 1,600,000 | 636 | 4.0e-4 |

- The single-thread no-delete mode misses with no concurrency and no consolidation, and its counts per seed are identical on JDK 21 and 25: the miss is deterministic and belongs to the search.
- All 1,260 diagnosed misses had 5 to 16 live in-edges and were reachable by a layer-0 walk from the entry point; 1,254 of 1,260 were found at ef 1000. The top hit of a missed search had similarity about 0.3 to 0.44, so the beam converged to the wrong region.
- One miss in 3360 is a rate of 2.98e-4 per probe (1 / 3360, by script), inside the 1.2e-4 to 4.0e-4 band measured at 100,000 to 200,000 vectors. The issue also measured 1 miss in 112 runs of this exact pattern at under 67,000 vectors, and 4 failing CI jobs among about 50 slow jobs. The gap between 1/112 runs and 4/50 jobs was not explained there; this log adds a fifth failing run (this one) at a size of 54,400 live vectors and 55,328 ordinals.

## Q3: deterministic or flaky

Partly. Inputs are deterministic: `T.Gen(DIM, 31, 60, 0.4f)` at line 34 gives the same vector per id, and writers use ids `wi * 1_000_000 + seq` (line 45). Interleaving is not: 8 writers (the insert order that fixes graph topology differs run to run), time-based pacing (line 48, `seq > 3000 + 90 * t`), a consolidator every 7 s, 8 readers. So which probe misses varies, and the miss count is a draw from a rate of order 1e-4 per probe.

Earlier passes of the same step in this study dir (grep of `logs/` and `$BUILD_SCRATCH/own-vector-20261107`):

- No earlier 60 s run exists in the study. Only `GraphConcurrencyTest 15` (`logs/graph-test.out:29-38`, 17:57, 34,800 inserts so about 1,740 probes, passed) and a 12 s smoke (`logs/graph-conc-smoke.log`, 32,640 inserts so about 1,632 probes, passed). Both are about half the probe count of the 60 s run; their pass is weak evidence (expected misses at 1.2e-4 to 4.0e-4 per probe: about 0.2 to 0.7).
- CHANGELOG fix8 (`CHANGELOG.md:176-180`) states the 60 s run "had not been run privately before the CI found" the consolidate race. So `ownvec-graph-full` at 07:26 is the first private 60 s run, and it is a sample of one.
- Single-thread read-your-writes in `GraphTest` passes in every log (`graph-test.out:7`, `graph-test-quick-1.log:6`, `graph-test-quick-2.log:6`, `graph-test-all-1.log:6`, and `graph-full.out` GraphTest all): that test is a different, smaller probe.
- The sq8 60 s run passed in the same queue line (3360 probes).

## The test the study ran is not the pinned test

The pinned tiervec commit `981b0b753374` has `GraphConcurrencyTest.java` changed by `7b474f5` ("Check read-your-writes by exact membership, self-search as a recall check", #40):

- Line 14-15 of the pinned test: read-your-writes is exact membership of the id (`ryw.probe`, line 55; `GraphIndex.containsForTest`, which reads `idMap` and the node state, added in the pinned `GraphIndex.java`, around line 781) with zero misses allowed.
- `Ryw` (lines 143-176): the self-search runs at `efSearch() * SELF_SEARCH_EF_FACTOR` (10, so ef 1000 at the default 100) and allows `SELF_SEARCH_TOLERANCE = 1` miss per run. Its failure message is `self-search recall: ...`, never `read-your-writes: 1 misses of 3360`.
- The study dir still has the pre-#40 test: `src/graph/test/GraphConcurrencyTest.java` (line 118 message matches the log line) and its `GraphIndex.java` has no `containsForTest` (diff against the pinned file shows only the `filterScanBelow` additions and `containsForTest` as differences; checked with `diff`). So the pin `981b0b753374` is newer than the study copy on the test side only; the engine code that is exercised is the same apart from the filter-scan option.

## Q4: classification, and the visibility code

Classification: test too strict for an approximate index (not a race inside the test, not a visibility bug in `GraphIndex`).

Why a visibility bug is not indicated, reading `src/graph/GraphIndex.java` (the study copy; byte-identical up to the `filterScanBelow` diff to the pin):

- Header contract, lines 23-27: neighbour lists are copy-on-write `int[]` arrays published with release/acquire VarHandles; a node publishes its own forward lists first, then state LIVE (release), then reverse links (each a release store), and the entry point last; a node is returnable only when LIVE.
- `add` (line 238 on): `idMap.put` at 253, `setRelease(state, LIVE)` at 313 (and at 285 for the first node), entry update under `entryLock` at 319. Since `add` returns after all of that, the inserting thread's own later `search` sees LIVE (program order) and its own reverse links.
- `search` reads `entry` (volatile, line 480) and filters results by `stateOf == LIVE` (line 508). A search that misses the id returns a wrong region, not an inconsistent state.
- The exact invariant (id present and LIVE right after `add`) is what `containsForTest` checks in the pinned test, and it held in every run reported in issue #38 (a miss there "is a bug every time"). The study copy cannot tell the two apart: the 07:26 log has no membership figure.

A caveat that this log cannot remove: the study test reports only "not in top 10", so from this run alone we cannot prove the missed id was in the index. What makes the approximate-search reading the one to act on is the measured rate and the reachability diagnosis in #38 (1,260 of 1,260 reachable, 1,254 found at ef 1000), not anything in `graph-full.out`.

## Q5: smallest next step

1. Do not touch `GraphIndex`. No race repro is needed.
2. Make the study's own test the pinned one: copy the pinned `GraphConcurrencyTest.java` (and its `containsForTest` support in `GraphIndex.java`, plus `GraphT.java` naming differences, since the pinned test uses `GraphT` where the study uses `T`) as a `git show 981b0b753374:path` overlay into a new file and compile it first, or re-queue the line from the tiervec build at the pin instead of the study copy. Reason: the study copy measures a stricter, superseded check, so a red result there is not a finding about the engine.
3. Record the 07:26 failure as an expected tail event of the known approximate self-search miss (issue #38, rates above), not as a defect, and do not re-run it as a gate. The paper pin is the stable release, and the study only needs the 60 s concurrency program to show zero exceptions, zero phantoms, size equal inserts minus deletes: those checks all passed in this run (11 checks, the single failure is the read-your-writes line).
4. If a repro is wanted anyway, it is a cold-JVM repeat of the pinned test on the untimed lane cores 8-11 (about 62 s per run); at 3,360 probes and a rate near 1.2e-4 to 4.0e-4, expect 0.4 to 1.3 misses per run, so tens of runs are needed to say anything; the issue already has 112 runs of this pattern. Not recommended: nothing here changes a decision.
