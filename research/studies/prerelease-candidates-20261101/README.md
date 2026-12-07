REMOVE WHEN: this folder's four checks are run and read, and the 26.11.1 cut is out (milestone due 2026-11-04).

# Pre-release candidates E-06 to E-09, prepared 2026-11-01 (nothing run)

**Finding that changes the plan: all four candidates are already filed and fixed upstream.** Each repro here is therefore a REGRESSION CHECK on current main, not a new report. A `make_issue_*.py` writes an issue body or comment only if its check says REPRODUCED on main.

| Row | Upstream | State | What the repro checks | Expected on main 4971f09ce2 | Expected on 26.10.2 |
|---|---|---|---|---|---|
| E-06 | #10507 (ours, closed 2026-10-22) | fixed by #10508 and #10572 (26.11.1) | READ_ONLY close() rewrites statistics.json / last-tx-id.bin | NOT-REPRODUCED | REPRODUCED (positive control) |
| E-07 | comment of 2026-10-25 on #10712 (closed) | fixed by #10793, verified by us on d37fed8ee2 | REPEATABLE_READ count(*) / countType follow commits | NOT-REPRODUCED | REPRODUCED (positive control) |
| E-08 | #9241 (ours, closed 2026-10-05) | fixed by #9252 (26.10.1), verified by us on 354396071e | vector search misses records during COMPACT INDEX | NOT-REPRODUCED (FIX-HOLDS) | NOT-REPRODUCED (the fix is in 26.10.1) |
| E-09 | #10713 (ours, closed 2026-10-28) | fixed by #10844 | SQL vectorNeighbors ignores fusedPQ | no repro written, see E09-NOTE.md | |

BACKLOG-bindings.md rows E-06 to E-09 are stale: they say UNFILED. E-08's own row already said "filing state not checked".

## Files

- `lib.sh`: shared; resolves the jar sets and runs one docker container per (jar set, JDK, program) (eclipse-temurin:21-jdk and 25-jdk, cores 14,15, databases in `~/build-scratch/prerelease-20261101`, removed after a cell produced its result). Jar sets: `main` = `~/build-scratch/jars-4971f09ce2/arcadedb-lib` (the regression sweep's own, fetched by its `jars.sh`; falls back to `tb-lib/4971f09ce2/arcadedb-lib`; override with MAIN_LIB), `r26102` = `~/build-scratch/jars-pypi26102/arcadedb-lib` (the 26.10.2 wheel jars; override R26102_LIB). A missing jar directory prints MISSING-JARS for the cell; nothing is fetched. A lib with an ha-raft jar is refused.
- `Repro06ReadOnlyClose.java`, `run_e06.sh`, `make_issue_e06.py`
- `Repro07RrCount.java`, `run_e07.sh`, `make_issue_e07.py` (writes a comment for #10712)
- `Repro08VectorSearchDuringCompaction.java` (copy of the repro filed in #9241 from `../vector-under-load-20261005/src`, class renamed, verdict line added), `run_e08.sh`, `make_issue_e08.py`
- `issuegen.py`: shared by the three generators
- `E09-NOTE.md`: the code-reading finding with file:line at the SHA

Each run script prints one line per cell, `E0N <set> jdk<J> <tag>: REPRODUCED|NOT-REPRODUCED|INCONCLUSIVE|NO-RESULT|MISSING-JARS | <evidence>`, writes `out/E0N-summary.txt` and `out/E0N-<set>-jdk<J>-<tag>.log`, and exits 0 when every cell has a verdict. E-08 prints REPRODUCED for what the filed repro calls REGRESSED and NOT-REPRODUCED for FIX-HOLDS (the RESULT line carries both words). Then, after the runs: `uv run --no-project python make_issue_e0N.py` (reads `out/`, writes `issue-e0N.md` / `comment-e07-10712.md` only on REPRODUCED on main, posts nothing).

## What each repro does

- E-06: three processes on one directory (the same JVM cannot do it: `DatabaseFactory.checkForActiveInstance` refuses a second open of a path, which `inproc` mode records as information). Process 1 writes 1,000 documents and closes; process 2 opens READ_ONLY and stays open; process 3 opens read-write, adds 500 and closes; process 2 closes last. The orchestrator hashes statistics.json and last-tx-id.bin around that last close, then a read-write open reports count(*), a full scan and CHECK DATABASE. REPRODUCED when count(*) != scan, the scan is not 1,500, CHECK DATABASE reports errors, or either file changed. Child JVMs are -Xmx256m, launched by the program itself.
- E-07: one JVM, two databases (one per level). One transaction scans the type (pins its pages), reads count(*), countType, count(id), a WHERE count; another thread commits 50 inserts, 1 update and 1 delete; the same reads again; one own insert. REPRODUCED when at REPEATABLE_READ count(*) or countType moves from 100 or the own insert does not give 101. The READ_COMMITTED rows are a sanity line.
- E-08: the filed repro, unchanged, plus the verdict. 50,000 x 32-dim COSINE LSM_VECTOR with a built graph, 500 more inserts, then COMPACT INDEX on a second thread while the first searches each of the 500 recent and 500 older records with its own vector, modes insert and delete. REPRODUCED (REGRESSED) when any pass misses a record or a record is missing after the compaction. Not included: a concurrent writer during the compaction (the brief's variant). #9241's own repro has nothing else writing, and the writer variant already exists as `../vector-under-load-20261005/src/CompactionUnderLoad.java` if wanted later.

## Proposed MEASURE-QUEUE lines (small memory, cores 14,15)

Run times are estimates (nothing was run): E-06 about 5 minutes for the four cells, E-07 about 3, E-08 about 25 for the eight cells (about 3 minutes each; the two MEASURE lines split it by jar set). The `main` jars must exist first (the sweep's `jars-4971f09ce2.log` was empty when this was prepared); if not, the cell prints MISSING-JARS and the line fails fast.

```
e06-readonly-close-regression | 1 | 3 | 2 | 14,15 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/prerelease-candidates-20261101/run_e06.sh
e07-rr-count-regression | 1 | 3 | 2 | 14,15 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/prerelease-candidates-20261101/run_e07.sh
e08-compact-search-regression-main | 1 | 5 | 4 | 14,15 | SETS=main bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/prerelease-candidates-20261101/run_e08.sh
e08-compact-search-regression-r26102 | 1 | 5 | 4 | 14,15 | SETS=r26102 bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/prerelease-candidates-20261101/run_e08.sh
```

(E-08 uses -Xmx3g in a 4 GB container, as the original study did. If the queue wants a stricter ceiling, MODES=insert halves it: the delete mode is the second cell of each pair.)

## Uncertain, to look at on the first run

- Nothing was compiled or run (rule for this task). `javac` errors would show as NO-RESULT with the compiler tail in the summary. Pattern-matching `instanceof` in Repro06 needs JDK 17 or newer (21 and 25 are used).
- E-06 assumes a read-write open of a path that a read-only process holds open succeeds (it did on 26.10.2 in bindings-robust-20261021); if main refuses it the verdict is INCONCLUSIVE with the refusal text, which would itself be a behaviour change worth a line in #10507.
- E-06 counts a changed file as REPRODUCED even when the counts are right; if the engine legitimately touches one of the two files on a read-only close, the evidence column shows which and the verdict needs a human read (the fix's own words: nothing is written to the directory).
- CHECK DATABASE is read from the result row's property names (totalErrors, corruptedRecords, totalConstraintViolations); the full row is printed in the log.
- The 26.10.2 jar set is the wheel's engine over the e5040d0339 lib (BUILD-INFO.txt in its folder), not the release distribution; fine for the engine-only programs here.
- The positive controls (E-06, E-07 on 26.10.2) are what prove the harness can see the bug; E-08 has none on disk (1addb51950 jars are gone), so a FIX-HOLDS there rests on the harness being the filed one, which showed the window on 12 of 12 runs on the old build.

**Result 2026-11-01 17:35 KST:** all checks on main 4971f09ce2 (JDK 21 and 25) say the fixes hold: E-06 count(*)=scan=1500, no CHECK errors, files untouched (26.10.2 control: count 1000 vs scan 1500, CHECK errors, files rewritten); E-07 REPEATABLE_READ count(*) 100 -> 100 -> 101 (26.10.2: 100 -> 149 -> 150); E-08 0 misses in 95-106 passes, insert and delete (26.10.2 also clean: the fix shipped in 26.10.1). The generators wrote nothing. Nothing to file.
