# verify-11125-20261102

Independent verification of lvca's ArcadeData/arcadedb PR #11125 (head `a492fb6c36`, one commit, open when this was written, 2026-11-02), which fixes two issues we filed: #11119 (`GlobalConfiguration` starts a daemon `java.util.Timer` whatever `arcadedb.dumpMetricsEvery` says, and nothing cancels it) and #10973 (SQL `vectorNeighbors` reads the record of every neighbour even when only `@rid` is projected). Written without building or running anything; nothing has been posted.

## The claims

- #11119: the metrics-dump timer exists only while a positive `arcadedb.dumpMetricsEvery` is set; every write of the setting replaces it, and 0 or `reset()` cancels it. Before: reading any setting started `Timer-0`, and a database create and close left it running.
- #10973: a `vectorNeighbors` row now holds an unread record and reads it on the first property asked of the row (`ScoredRecordRow`), so a projection of `@rid`, `@type` and the distance reads none. Before, the page cache after rid-only SQL queries on an INT8 index was about five times the Java API figure (issue #73: about 217 MiB against about 44 MiB).

## What the study checks

`Verify11125.java` (one class, four modes, one fresh JVM per step) on both JDKs and both arms:

| file | what | ids |
|---|---|---|
| `ARM-SHA10-jdkN-timer.txt` | threads of class `java.util.TimerThread` in a fresh JVM: after reading one setting (`dumpMetricsEvery` = 0), after a database create and close, after setting a positive period (one `ArcadeDB-DumpMetrics` thread), after a second positive write (old thread ends, one remains), after setting 0, after `reset()` | T0 to T6 |
| `ARM-SHA10-jdkN-rid.txt` | `RidOnlyPageCache` of the issue #73 repro (`schema-pattern-73-20261030/issue`): the page cache after `REPS` repetitions of the same queries through the Java API and through `SELECT @rid AS r FROM (SELECT expand(vectorNeighbors(...)))`, INT8 index, fresh JVM per repetition, the index built once per arm and JDK | `OBS [P]` lines |
| `ARM-SHA10-jdkN-shape.txt` | row shapes after the change, on a small `Doc` type with `id`, `name` and an embedding, for quantization NONE and INT8: S1 `SELECT vectorNeighbors(...) as res` gives records with their stored properties and a numeric distance (the form in `bindings/python/tests/test_vector.py` near line 594 and in our harnesses); S2 `SELECT FROM (SELECT expand(vectorNeighbors(...)))` gives `id`, `name`, `embedding` and `distance`; S3 `SELECT @rid AS r, @type AS t, distance FROM (...)`; S4 the three answer sets agree | S1 to S4 |

The timer probe counts every `java.util.TimerThread`, the way the PR's own test does, and prints the thread names, so the base shows `Timer-0`. `ce_teardown.py` of `global-timer-teardown-20261102` is not reused: it needs a 20 GB native build, and the PR's claim is checked at the Java level here.

## Expected result

- HEAD: every CHECK `ok` on both JDKs; SQL page cache close to the Java API figure.
- BASE: T1, T2, T3, T5 and T6 FAIL (the eager `Timer-0`; T3 fails because the thread is not named `ArcadeDB-DumpMetrics`); S1 to S4 ok (the shapes the PR must keep); SQL page cache several times the Java API figure.
- `make_comment.py` exits 2 and writes `comment.unexpected.md` if HEAD has any FAIL or a SQL/API ratio above `HEAD_RATIO_MAX` (1.5), if BASE shows T1 ok, an S FAIL, or a ratio below `BASE_RATIO_MIN` (2.0). The thresholds are in the script. A BASE that does not show the old behaviour means the probe did not reproduce the report; that is a finding to read, not a comment to post. Exit 1: an expected file or line is missing, nothing written.

## Commits (ArcadeData/arcadedb, `shas.sh`)

- BASE `195354fd74528a9bf874cda6d79bb015ab703a60`: the merge-base of the PR head with main (GitHub compare API `main...a492fb6c36`: ahead 1, behind 1) and the only parent of the PR commit. The PR's `base.sha` field (`814d20f0ca`) is main's tip at the last sync, not the base of the change; it is not used.
- HEAD `a492fb6c3678a01bb16c6568599b4c0bf2cac831`: the PR head. If the PR merges first, set HEAD to the merge commit and BASE to its first parent (`gh api repos/ArcadeData/arcadedb/commits/<merge> --jq '.parents[0].sha'`), rerun `jars.sh` and the queue lines with the new SHA10 in the paths. If lvca pushes again, change HEAD only.

## How to run

1. `mkdir -p ~/build-scratch/verify-11125-20261102 && bash jars.sh > ~/build-scratch/verify-11125-20261102/jars.out 2>&1`: dispatches one `build-engine-jars.yml` run per missing commit on GitHub (no laptop cores, up to 45 min each, staggered 150 s). It was started detached on 2026-11-02 when this folder was made; `ls ~/build-scratch/jars-195354fd74/BUILD-INFO.txt ~/build-scratch/jars-a492fb6c36/BUILD-INFO.txt` says whether both exist. Rerun it if one is missing; it reuses what is present.
2. `bash run.sh base` and `bash run.sh head` (MEASURE-QUEUE lines in the hand-back): javac and java in `eclipse-temurin:{21,25}-jdk` through `inner.sh`, cores 8,9 (`CPUS=`), `-m 6g`, `-Xmx1g` for the timer and shape steps, `-Xmx3g` for the page-cache steps; env `N` (50000), `DIM` (768), `NQ` (2000), `REPS` (3). MEASURE 0: no timing is reported. Output in `~/build-scratch/verify-11125-20261102/`.
3. `uv run --no-project python -I make_comment.py` writes `comment.md`; post it on #11125 (and mention it on #11119 and #10973), naming both SHAs.

## Not verified when this was written (no javac, no run)

`Verify11125.java` was parsed with tree-sitter-java (syntax only, no errors); it has not been compiled. Pattern matching for `instanceof` and arrow `switch` need JDK 21, which both containers have. The first queue line is the compile check: a compile error shows as `javac failed` with the output in `ARM-SHA10-jdkN-container.log` and costs seconds. API assumptions: `Identifiable.getRecord()`, `Document.get`, `Result.getProperty("distance")` for a row of `expand(vectorNeighbors(...))`, `PageManager.INSTANCE.getReadCacheRAM()` (all used by the existing repros or the PR's own tests), and the key `distance` of the elements of `vectorNeighbors(...) as res` (as in our Python test). `make_comment.py` was exercised on synthetic result files only (exit codes 0, 1 and 2 each seen).
