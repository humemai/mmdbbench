# verify-11100-20261102

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; correctness check: the verdict does not depend on JVM flags.

Independent verification of ArcadeData/arcadedb#11099 (a full `LSM_VECTOR` rebuild loses the deletes and inserts committed while it reads the index pages), fixed by lvca's PR #11100 (`fix/11099-vector-rebuild-racing-writes`, one commit, open when this was written, 2026-11-02). Written without building or running anything; nothing has been posted.

## The claim

A full rebuild reads the live set from the pages without the index lock, then takes the write lock and publishes a location index built from what it read. Writes committed in between exist only in the location index being replaced, so the publish dropped them:

- a delete is lost: the vector is live again, the graph built from the pages holds it, a search returns the deleted record's RID;
- an insert loses its location: when its record is deleted later no tombstone is written, and the next rebuild reads the vector back from the pages.

The fix (`publishLocationIndex(liveEntries, replaced, idsFrom)`) carries over the tombstone of any id the pages still call live, and every live id handed out since the build's id snapshot (`deltaSnapshotId`) that the pages did not yield. The PR's own test (`LSMVectorIndexRebuildRacingWritesTest`) commits 25 deletes and 9 inserts from a hook between the page read and the publish; it does not duplicate here.

## What this adds

An end-to-end workload with real concurrency and a realistic size, in the style of our agent-memory runs (`repros/agent-memory-20261028`): 64-d COSINE `LSM_VECTOR`, 20000 preloaded vectors (one full rebuild is timed three times and printed), then a writer thread that commits small transactions flat out (2 inserts, the delete of an inserted record queued 30 turns earlier, the delete of a random preloaded record, one search per turn) while full rebuilds run on the same index:

- `trigger=manual` (5 repetitions): `mutationsBeforeRebuild` 100000000 so nothing fires on its own, a rebuilder thread calls `buildVectorGraphNow()` back to back; the last rebuild still runs with the writer going.
- `trigger=async` (3 repetitions): `mutationsBeforeRebuild` 500, the searches fire the engine's own background rebuilds (what an application sees).

Every repetition uses a fresh database and fixed seeds (`1109900 + 7 * rep`, +100 for async). The timing of the race is not deterministic; the repetitions are the answer to that.

| id | what | why it is the right probe |
|---|---|---|
| C1m, C2m | after every rebuild, probe every delete and live insert since the START of the previous rebuild | a loss is seen before the next rebuild heals it; the previous window covers a resurrected lost-insert delete |
| C1 | at idle, search every deleted record with its own (exact) vector, no hit may be a deleted record | a resurrected vector is found at distance 0 |
| C2 | at idle, every live inserted record is in the top 10 of a search with its own vector | top 10, not top 1: an ANN miss at rank 2 is not the bug; below-rank-1 counts are printed |
| C4, C4b | `getStats().activeVectors` and `countEntries()` equal N0 + inserted - deleted | a lost delete makes the count too high |
| C3 | delete all remaining inserted records, one rebuild, none of the inserted vectors returns a deleted record | the lost-tombstone path |
| C5 | live count after the C3 rebuild equals N0 - preloaded deletes | |

Lines: `CHECK ok|FAIL [ID] rep=R trigger=T text: detail`, `NOTE [W] ...` (rebuild counts and durations, writes, writes during a rebuild), `RESULT fails=N ...`. `run.sh` extracts them with `grep -aoE "(NOTE|CHECK|RESULT) .*"` because engine log lines end without a newline.

## Expected result

- head (`1627e44cda`): every check `ok` on JDK 21 and 25.
- parent (`bc35db341d`): FAIL on C1m and/or C1 and/or C3 in some repetitions (it is a race), most likely also C4/C4b/C5 on the same repetitions. The parent failing in no repetition on either JDK means the probe did not hit the window, not that the bug is absent.
- `make_comment.py` exits 2 and writes `comment.unexpected.md` if the head has any FAIL, or the parent shows no FAIL on C1, C1m or C3 on a JDK; that is a finding to read, not a comment to post. Exit 1: an expected line or file is missing, nothing written.

## Commits (ArcadeData/arcadedb, `shas.sh`)

- parent `bc35db341dbcb27b959d8143437cf6957c06f29d`: main at 2026-11-01 10:47Z and the PR's base. The PR is one commit on it, so base, parent and merge-base are the same. Jars already exist (`~/build-scratch/jars-bc35db341d`, built for verify-10863).
- head `1627e44cdabb8db86cbc4fea2c7cf478fbd370ed`: the PR head (moved from 46454bba32 on 2026-11-02). Change `HEAD` in `shas.sh` and rerun `jars.sh` if it moves; after the merge, set HEAD to the squash commit.

## How to run

1. `mkdir -p ~/build-scratch/verify-11100-20261102 && bash jars.sh > ~/build-scratch/verify-11100-20261102/jars.out 2>&1` dispatches one `build-engine-jars.yml` run on GitHub (head only; the parent is present), no laptop cores, up to 45 min.
2. `bash run.sh parent|head` (MEASURE-QUEUE lines in the hand-back): javac and java in `eclipse-temurin:{21,25}-jdk`, cores 8-11 (`CPUS=`), `-m 2g`, `-Xmx1g`; env `N0`, `CHURN_SEC`, `REPS_MANUAL`, `REPS_ASYNC`; about 10 minutes per JDK, so about 20 per arm. Output `~/build-scratch/verify-11100-20261102/ROLE-SHA10-jdkN.{log,txt}`.
3. `uv run --no-project python -I make_comment.py` writes `comment.md`; post it on #11100 (open PR) naming both SHAs.

## Not verified when this was written (no javac, no run)

`Verify11100.java` parses with `javalang` (syntax only), it has not been compiled. The first queue line is the compile check: a compile error shows as `empty run` with javac's output in the log and costs seconds. See the hand-back for the API assumptions (`buildVectorGraphNow` while writers commit, `mutationsBeforeRebuild` in `METADATA`, the stat names).

## Harness fix 2026-11-02 04:57 KST (run 1 superseded, kept in ~/build-scratch/verify-11100-20261102/run1-harness-rid-reuse/)

Run 1 (04:32 to 04:54 KST, parent bc35db341d and head 1627e44cda, JDK 21 and 25) failed C1, C1m, C3 and C5 on BOTH arms, with the same RID (#1:196608) as the example everywhere. Cause: ArcadeDB reuses the record position a delete freed, and the harness kept every RID it had ever deleted in `deleteSeq`, so a live churn-inserted record in a reused slot counted as a ghost; and because every churn insert reused a slot, C3's list of live inserted records was empty ("deleted at the end 0 of 0"), so C3 deleted nothing and C5's expected count missed exactly the inserted records (7,705 + 12,311 = 20,016). The only checks that separated the arms were C4/C4b (live count): parent wrong in 5 of 8 reps per JDK, head right in 8 of 8.
Fix: an insert removes its RID from `deleteSeq` (the set of RIDs deleted NOW), and `latestIns` keeps the latest insLog entry per RID, which C2m, C2 and C3 use (an older entry of a reused RID describes a record that no longer exists). A stale index entry on a reused RID is still caught, as an extra entry in C4/C4b. Expected after the fix: the parent fails C1/C1m with a few real ghosts (its C4 excess was 12 entries) and C4/C4b; the head passes every check. Re-run queued as MEASURE lines v11100-parent-r2 / v11100-head-r2; post on #11100 only on that outcome.
