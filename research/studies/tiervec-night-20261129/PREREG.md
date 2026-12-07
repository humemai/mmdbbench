<!-- REMOVE WHEN: humemai/tiervec#165 is closed. PRIVATE (this notes repository has no remote). Written 2026-11-29 KST before any timed run of this kit. -->
# tvnight-20261129: many small collections (tiervec#165) on the laptop

The rules that decide the result are in `PREREG-comment-165.md`, which is the text posted on tiervec#165 (comment id in STATE below). This file adds the paths and the operation.

## Why tiervec#169 is not in this night

The #169 study was registered on 2026-11-27 (comment 7224291468, kit `../vkern169-20261128`) for the mini with turbo off. It ran there on 2026-11-29, 21:20 to 22:46 KST (job `vkern169-20261128@main`), and its report reads all 14 figures (`mini:humem-drill/repros/vkern169-20261128/main/analysis.txt`). The laptop has turbo on and cannot switch it off without root, and the posted rules allow one unchanged rerun only for a WEAK or INVALID figure. So nothing of #169 runs here.

## Files

| file | role |
| --- | --- |
| `night.sh` | the queue (MODE=full or smoke) |
| `score.py` | judges each timed run, writes `OUT/summary.md` |
| `harness/ai/humem/tiervec/ManyTiers.java` | the benchmark, public API of tiervec `7d954a3aa2d54258469755a031ba32e112b24270` |
| `PREREG-comment-165.md` | the rules |
| `SHA256SUMS` | pins the four files above except this one; the job refuses to start when one differs |

Work folder (disk, not in git): `~/build-scratch/tvq-165` (`jdk25` Temurin 25.0.5+8, `src`, `classes`, `data`, `data-smoke`, `scratch-reopen`). Remove it only after the results are recorded in the repository.

## Start, stop, resume

    systemd-run --user --unit=tvnight-20261129 --collect -p TimeoutStopSec=60 --setenv=MODE=full --setenv=NIGHT_DEADLINE="$(date -d '2026-11-30T10:00:00+09:00' +%s)" /usr/bin/bash $REPOS/humemai/mmdbbench/.notes/bench/repros/tiervec-night-20261129/night.sh

Stop: `systemctl --user stop tvnight-20261129`. Resume: the same command (a later deadline if the old one has passed). Log: `main/night.log`. Summary: `main/summary.md`, rewritten after each block and cell. A step that failed twice is skipped until its file in `main/fail/` is deleted.

One cell may be run once more, unchanged, when it is "not read" (rules): move `main/search/<cell>` to `main/search-run1/<cell>` and start the same command; the second run is the one reported.

## Afterwards

CONTRIBUTING of tiervec: the result files go into `results/165/` in the pull request that records the result, and the harness goes with them. Build data is not committed.

## STATE

- 2026-11-29 22:49 to 22:57 KST: smoke (`MODE=smoke`, started as the unit) passed: every cell at its smallest scale, every check passed, no failed step. No figure was read.
- 2026-11-29 22:58 KST: rules posted on tiervec#165 as comment 7256944338, before any timed run; the posted text equals `PREREG-comment-165.md`.
- The full run has not been started by the preparing session.
- 2026-11-29 22:59 to 23:33 KST: rehearsals with the real gates on the smoke shapes. `systemctl --user stop` in the wait for the lock and in a gate left no process and no held lock; the same command resumed and skipped finished steps; the deadline ended the job cleanly. Three gated reopen runs were judged clean; one gated search run finished (the second arm was waiting in the temperature gate, other agents' builds held the package at 82 to 100 C, when the rehearsal's own time limit stopped it). A gated search round has therefore not been judged end to end.
- 2026-11-29 23:15 KST: heap of n10000r200 and n1000r2000 set to 12 GB (tail footprint of n10000r200: 14 GB), sized from the smoke. Before any timed run of the study.
- 2026-11-29 23:33 KST: dry run of `MODE=full` as the unit with a deadline 8 s ahead: setup checks passed, deadline stop worked.

## Start the night only when

No build or test runs (a shared lock holder starves the exclusive lock, and heat makes each gate wait up to 7 minutes), the laptop is on AC with sleep off, `tools/laptop_noise.py` runs, and at least 14 GB of memory are available.
