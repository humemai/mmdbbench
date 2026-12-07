# mergepol4c: the confirmatory run of tiervec#4

The one confirmatory run named in tiervec#4 comment 7298727816 (2026-12-01, copy: `CONFIRM-comment-7298727816.md`): the deciding arms `def`, `defaa`, `r10`, and `ref`, under the rules of comment 7213369181 (copy: `RULES-comment-7213369181.md`, not edited since it was posted) with the write bound of comment 7202728329 (copy: `BOUND-comment-7202728329.md`, at most 13 rebuilt rows per added row), on current `main`, which has #234 (the tail is sealed beside a long merge, so `add` need not wait). The first study's kit is `../mergepol4-20261127` and its output stays as it is.

## What differs from mergepol4-20261127

| What | mergepol4 | mergepol4c |
| --- | --- | --- |
| tiervec (`src/` is `git archive` of it) | `608880487b817e219eee75c270de3433cd7b3aaf` | `4acabf013c7d9dfafe39e1f9bae94520e6ef93b8` (origin/main on 2026-12-01) |
| Arms of `main` | all 8 | `def`, `defaa`, `r10`, `ref` (`report.GATING`, the arms that rule 5 already keeps for rounds 6 to 8) |
| Arms of `smoke` | `def`, `r10`, `cap1`, `ref` | `def`, `r10`, `ref` (never a result) |
| Busy share | sum of seal and merge time | the union of the seal and merge intervals (`PacedWrites` since #234: a seal beside a merge lies inside it, so the sum would count it twice; the figure is still the share of the stream during which a seal or a merge ran) |
| `report.py` | DECISION line | the same DECISION line (the rules as posted), and below it a CONFIRMATORY READING line: gates 1, 2, and 3 decide, the revert line is reported beside them (comment 7298727816) |
| `study.py` | | the dry-run fault `fail` hits `sift.r10.r02` (the old target `sift.r20.r02` no longer runs); docstring |

Everything else is the same: JDK Temurin 25.0.5+8-LTS and its folder, JVM flags, the two data sets and their sums (`data-*.sha256`), the host and its checks (mini, solo lane, cores 0 to 11, 12 cpus, turbo off, governor `powersave`, 4 build threads), the workload, the figures, gates 1 to 3, the revert line, the validity and throttle rules (1 percent of wall time, start at most 70 C after at most 600 s), the stopping rule (rounds 1 to 5, then rounds 6 to 8 only for a data set that lacks clean pairs), one unchanged rerun of a data set after INVALID or WEAK (`main-sift-r2`, `main-dbpedia-r2`), and every number printed by `report.py`.

## Decision (comment 7298727816)

If gate 3 passes and gates 1 and 2 still pass on both data sets, the candidate (`maxSegments` 2, `mergeFan` 2, `mergeTriggerRatio` 0.10, `splitBeam` true) becomes the default in a separate pull request, with the revert-line figures written beside it. Otherwise the default stays. GRAY counts as not shown. There is no further rerun after PASS, FAIL, or GRAY.

## Labels

`smoke` first (about 0.35 h), judged (every run clean, no failed run), then `main` (about 6.8 h at 1.36 h per round; at most about 11 h with rounds 6 to 8, plus heat waits of at most 600 s per run).
