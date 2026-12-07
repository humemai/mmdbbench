# Upstream CI triage, 2026-10-22: ArcadeData/arcadedb PR #10577 and PR #10571

Base of both PRs: main at `564fcc964f` (main has not moved since). Heads: #10577 `733686c048`, #10571 `1e2a917795`.

## Evidence gathered from CI (no local run needed)

Recent main push runs of "Java CI - test" (`564fcc964`, `fb6d4c0e6`, `ae1d02ffa`, `416a64a1e`, runs 39700290885, 39695893858, 39695817949, 39681075248): `unit-tests` and `python-e2e-tests` failed in all four.

| check | on PR | on main (4 push runs) | verdict |
|---|---|---|---|
| `Issue7089NaNTransparentSumAvgTest.oneNaNSampleNoLongerPoisonsTheBucketOnAnyPath` (timeseries "Sealed store ... no longer exists on disk" in TestHelper.checkDatabaseIntegrity) | fails on #10577 and #10571 | fails 4 of 4 | fails on main; timeseries code, not touched by either PR |
| `Issue7139RetainedBackupNotDestroyedTest.anInstallIsRefusedWhenTheRetainedBackupCannotBeReconciled` (ha-raft, `.snapshot-backup/schema.json` missing) | fails on #10577 and #10571 | fails 4 of 4 | fails on main; HA snapshot code, not touched by either PR |
| `python-e2e-tests` | fails on both | fails 4 of 4 | `uv pip install --system -e .` aborts with "interpreter at /usr is externally managed" (Python 3.14.4 on the ubuntu26 runner image); the "digest-mismatch: error" line is only the download-artifact input, the digest matched |
| `claude-review` | fails on both | not run on push | `Unable to get ACTIONS_ID_TOKEN_REQUEST_URL` / "Could not fetch an OIDC token": the PR comes from a fork (tae898) and the job has no `id-token: write` |
| `WALGroupCommitTest.aGroupCommitWritesItsWALOutsideTheFileLocks` (#10571 unit-tests) | fails on #10571 | passes on the four main runs and on #10577 | intermittent CI-runner failure, already filed upstream as #10578 by lvca |
| `Issue6132SnapshotBarrierFollowupsTest.aBarrierThatGivesUpBeforePublishingAWindowIsCounted` (#10571 unit-tests) | fails on #10571 | not seen on main | measured locally below |
| `ServerProfilingIT` (#10571 integration-tests; 10 of 13 methods fail, first is `reloadWhileUsingDatabase` line 560 `expected 29 but was 13`, the rest cascade as `Bucket1 already exists`) | fails on #10571 | main push runs do not run it | measured locally below |

The diffs: #10577 touches only `LocalBucket`, `MutablePage`, `BucketPackedScanTest`; #10571 touches only `LSMVectorIndex` and vector/HA-checksum tests. None of the failing classes touches these.

## Local head-vs-base runs

Alternating base and head in the same job (same load), docker `maven:3.9-eclipse-temurin-21`, `job.sh`, one worktree per job and tree under `$BUILD_SCRATCH/tri/`. Raw lines: `summary.tsv`, logs in `logs/`.

Failing rounds out of rounds (base = main 564fcc964f):

| test | base | #10577 head | #10571 head |
|---|---|---|---|
| Issue7089 (engine) | 8/8 fail | 8/8 fail | 8/8 fail |
| Issue7139 (ha-raft) | 0/5 | 0/5 | not run (fails on main CI 4/4) |
| WALGroupCommitTest | 1/8 | 0/8 | 3/8 (not significant; #10578) |
| Issue6132SnapshotBarrierFollowupsTest | 0/8 | 0/8 | 0/8 (not reproduced) |
| ServerProfilingIT (failsafe) | 4/8 | not run | 2/8 |

ServerProfilingIT: first failing method is `resultSetLimit` (1 ms TIMEOUT clause) on base and head alike, the rest cascade. Verdict: none of the failures is ours.

Comments posted as tae898: https://github.com/ArcadeData/arcadedb/pull/10577#issuecomment-6335029538 and https://github.com/ArcadeData/arcadedb/pull/10571#issuecomment-6335029883 (text in c10577.md, c10571.md).
