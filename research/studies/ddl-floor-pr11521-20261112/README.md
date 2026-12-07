# Pre-verification of ArcadeData/arcadedb PR 11521 (fixes #11514), 2026-11-12

REMOVE WHEN: the verdict comment on PR 11521 is posted and the PR is merged or closed (then `rm -rf ~/build-scratch/ddl-pr11521`; jars stay for other studies).

## The question

PR 11521 (lvca) answers our issue #11514 (every schema write costs three device flushes: fsync of `schema.prev.json`, fsync of the new `schema.json`, fsync of the directory; about 17 ms per DDL statement on this laptop). It defers the copy's flush to a clean close (`LocalSchema.close()`), re-secures it after a crash (`LocalDatabase.performRecovery` calls `securePreviousSchemaCopyAfterCrash()`), and flushes the copy on every write when the store lacks atomic rename or on the first write of an open.

Does the head do what it says (two flushes per schema write after the first of an open instead of three), and does a database killed during a DDL burst still reopen with its schema, with `schema.prev.json` whole afterwards?

Commit measured: **head `064dee386b` = `064dee386b70c1b9a4b87a3d5164bde7ff389d97`** (read from `gh api repos/ArcadeData/arcadedb/pulls/11521 --jq .head.sha` on 2026-11-12 before the lines were queued; the PR has three commits: `af4a15c26c`, `c93f65b8b2`, `064dee386b`). Base: **`77dc93d5b3` = `77dc93d5b3ef595bca172b51274b4b0c3938ca37`**, the merge base with main and the parent of the first commit. The sha lives in `common.sh` and `PINS`; `bash set_head.sh FULL_SHA` moves both if lvca pushes again.

## Pass rule (fixed before any run)

1. Per schema write after the first of an open, the schema-file flushes (fsync of `schema.prev.json` + `schema.json` + the database directory, counted by strace and joined to the statements by time) are **2 on the head and 3 on the base**, in every strace run (JDK 25 and 21). Other fsyncs (page files of new types and indexes) are reported, not counted.
2. On the head the first schema write of a REOPENED database flushes the copy as before (3), the writes after it 2 (variant `reopen`).
3. **Every kill of the crash probe reopens complete**, on the head and on the base: 100 percent. Complete = `open` ok, `CHECK DATABASE` row without a nonzero error field, `schemaVersion` of `schema.json` at least `v0 + completed statements`, the schema equals the schema after k statements with k in {completed, completed + 1}, no fallback to `schema.prev.json` (`isLoadedFromPreviousSchema` false, no fallback text in the log).
4. After a simulated power failure of the copy (emptied, zero-filled, cut in half, deleted; applied to a copy of the killed database) the head has a whole `schema.prev.json` right after the reopen: 100 percent. The base is reported, not judged (it has no rebuild).
5. Times are reported with their spread (median, min to max over the JVMs, and the head/base ratio per JVM pair), never compared by eye. A time difference alone never decides the verdict; rules 1 to 4 do.

A rule that cannot be evaluated (a run missing, the harness control failing) is a FAIL of the harness, not a PASS of the PR.

## What the kill probe can and cannot show

`kill -9` leaves the page cache intact, so a process kill cannot tear a file: both arms are expected to show `schema.prev.json` whole after every kill. The state a power failure can leave an unflushed copy in is simulated by damaging the copy of a copy (`CrashProbe check --mutate empty|zeros|half|missing`). A real power failure is NOT tested here (no way to pull the plug on this laptop); say so in the comment.

The fsync sweep uses `strace -f -e inject=fsync:signal=KILL:when=K`: the JVM dies at its K-th fsync for every K of one burst (open, ten statements, close), so every flush of every schema write is a kill point. Kills at the close come from the same sweep (K past the last statement) and from a random delay after `CLOSING` (20 kills per arm and JDK).

## Files

| file | what |
|---|---|
| `DdlFloor.java` | copy of `repros/ddl-floor-20261111/DdlFloor.java`, plus a `reopen` variant (create, one type, close, open, ten statements) and a wall-clock `MARK` line per statement (the old stat() marker never showed in strace) |
| `CrashProbe.java` | setup / burst / hold / bigopen / check roles; never kills anything itself |
| `crash_probe.py` | the driver: control run, strace fsync sweep, barrier kills, close kills, simulated power failures, big-schema opens; one JSON line per run |
| `common.sh`, `jars_ci.sh`, `smoke.sh`, `run.sh`, `crash_probe.sh` | environment and sha, CI jars, smoke, DDL timing and strace, crash probe |
| `summarize.py` | `ddl RAW`, `crash RAW`, `smoke DIR`: every number from the raw files, the pass rule evaluated |
| `PINS`, `set_head.sh` | queue pin (PR open, head sha), and the one command that moves the sha |
| `DRAFT-COMMENT.md` | the comment to post when the results are in (numbers are placeholders, check with `tools/numcheck.py`) |

Outputs: `raw/` and `RESULTS-ddl.md` (run.sh), `raw-crash/` and `RESULTS-crash.md` (crash_probe.sh), `smoke/`, `jars.out`. Scratch (databases, classes, traces): `~/build-scratch/ddl-pr11521`.

## Queue lines (MEASURE-QUEUE.txt, in this order, all `MEASURE 0`, one line at a time)

1. `pr11521-jars`: CI engine jars of the head and the base into `~/build-scratch/jars-064dee386b` and `jars-77dc93d5b3` (cores 14,15; GitHub runner does the work).
2. `pr11521-smoke`: compile, 1 repetition of both arms on both JDKs, one strace run, `crash_probe.py --quick` on both arms; writes `~/build-scratch/ddl-pr11521/smoke.OK`. Cores 14,15.
3. `pr11521-ddl`: `run.sh`, 5 JVMs per arm and JDK (arms alternate), 4 strace runs. Cores 8-11 (as `ddl-floor-26111`), nice 19.
4. `pr11521-crash`: `crash_probe.sh`. Cores 14,15, nice 19, one JVM of 1 GB at a time.

Lines 3 and 4 exit 3 (`.fail`) while `smoke.OK` is missing. Nothing in these lines posts anywhere.

## Exact commands (what the queue runs; never from a session shell)

```
bash REPRO/jars_ci.sh > REPRO/jars.out 2>&1
bash REPRO/smoke.sh > REPRO/smoke.out 2>&1
bash REPRO/run.sh > REPRO/run.out 2>&1                 # CPUS=8-11 JVMS=5 REPS=10 BIG=100000 by default
bash REPRO/crash_probe.sh > REPRO/crash.out 2>&1       # CPUS=14,15
```

with `REPRO=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/ddl-floor-pr11521-20261112`. Afterwards (the scripts write them too): `uv run --no-project --python 3.12 python -I summarize.py ddl raw`, `... summarize.py crash raw-crash`.

## Expected time (estimates, not measured)

jars about 50 min (two CI builds, staggered 150 s, up to 45 min each), smoke about 10 min, ddl about 10 min (the 2026-11-11 run took under 3 minutes for 10 JVMs and 2 strace runs; this has 20 and 4), crash about 60 to 80 min (about 100 fsync points per arm on JDK 25, a third of them on JDK 21, about 7 s per kill including the reopen check). About 2 to 2.5 hours of lane time in all, after `eix-jvm-100k`.

## Not compiled by the writing session

The laptop guard keeps `javac` out of a shell, so `DdlFloor.java` (patched) and `CrashProbe.java` were never compiled before the smoke line. A compile error shows up as `pr11521-smoke` failing in its first minute; fix the source, delete `~/build-scratch/measure-queue/pr11521-smoke.fail`, and the lines behind it stay refused until `smoke.OK` exists. The Python and the shell were checked with `compile()`, pyflakes, `bash -n`, and the summarizer was tried on synthetic raw files.

**Head history (2026-11-12):** the PR head moved while the runs were being queued: af4a15c26c, then 3e15726aca (the three CodeRabbit findings), then 5d6afda50d at 17:2x UTC on 2026-11-11 (lvca: the lock file is kept when `schema.close()` throws, which closes point 1 of the reading review posted as a PR comment; a recovery copy must carry settings and types to count as whole). Point 2 of that review (a failed rebuild of a missing copy at recovery, then a close that finds no copy) was still open at 5d6afda50d. then 56c70a9173 (lvca: when the recovery rebuild fails the copy is marked as needing a rebuild, which closes point 2 of the reading review). then 064dee386b (lvca: a test only). The runs measure 064dee386b; if the head moves again, `set_head.sh` rewrites the pins.
