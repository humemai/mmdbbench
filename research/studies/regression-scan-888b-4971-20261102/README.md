<!-- REMOVE WHEN: the two regressions below are located (SCAN.md names the step SHA), confirmed with run_confirm.sh and filed or fixed upstream. -->
# Regression scan 888b83c926..4971f09ce2 (prepared 2026-11-02, NOT yet run)

Question: where did two upstream regressions enter the 126 commits between 888b83c926 and 4971f09ce2? This study runs the sweep's probes on 14 CI engine jars that sit inside or next to that range and prints, per figure and SHA, the median and min..max.

## Facts (from the 26.11.1-readiness sweeps, verified before this study was written)
- Sweep `../regression-sweep-4971f09ce2-laptop-20261101-full/SUMMARY.md` (A = 26.10.2 e5040d0339, B = 4971f09ce2): set `watch-vector` (JDK 25) "vector search top-N p50" ratio 1.170 [1.113, 1.248] and "total" 1.135 [1.038, 1.261]; set `minmaxsql` (JDK 25 and 21) "count WHERE a = N index" 1.089, "Cypher count WHERE a = N" 1.065, "index API: entries in [..] first key" 1.333 (JDK 25) / 1.212 (JDK 21), "max(a) index" JDK 21 1.745 (wide CI).
- The earlier sweep (B = 888b83c926, `../regression-sweep-888b83c926-laptop-20261027-full`) had vector search p50 better by 8 to 18 % and the minmaxsql counts flat. So the regressions entered in 888b83c926..4971f09ce2. The probes did not change between the sweeps (`WatchProbe.java` identical, `minmax-sql/MinMaxSql.java` sha256 baab298e2964997f, last changed 2026-10-02) and the arms' engine stamps were right.
- Jars: CI-built libraries `~/build-scratch/jars-<sha10>/arcadedb-lib`, the engine jar's `buildNumber` stamp is checked against the full SHA of `shas.txt` at every start (checked 2026-11-02 for all 16; `BUILD-INFO.txt` names the same SHA for all but e5040d0339, the 26.10.2 release library of the sweep, which has no BUILD-INFO.txt and carries the stamp e5040d03399113b4f12081692f556160a7a9f696). The libraries are whole `lib` directories, so other jars (jvector and so on) may differ between SHAs as they do in the real builds; that is part of what a user gets.

## What runs
| file | role |
|---|---|
| `shas.txt` | the 16 SHAs in scan order: e5040d0339, 888b83c926 (REFERENCE), 1993631cad, 8b99f38712, 33e4747899, 6ed5af5354, 1501a6ff13, 9d9aa076ab, 021c7c61ed, e353330c5c, 9b171025bb, 313f23e234, c92aafe785, 2940064d75, 4971f09ce2 (range end), 195354fd74 (main after the range). Commit counts after 888b83c926 come from `git rev-list` (0, 8, 19, 26, 35, 46, 63, 69, 73, 82, 93, 110, 111, 126, 176). Neighbouring SHAs are 1 to 17 commits apart (largest: 1501a6ff13..9d9aa076ab and 313f23e234..c92aafe785, 17 each); c92aafe785 and 2940064d75 are adjacent, and 2940064d75 is the vector search perf commit (#11003). |
| `sets.tsv` | three units: `watch-vector` JDK 25 (`WatchProbe.java vector 20000`, -Xmx2g, container 3g, timeout 900 s), `minmaxsql` JDK 25 and JDK 21 (`MinMaxSql.java 1000000`, 2g/3g, 1800 s). Taken from the sweep's `figures.tsv`; same `run1.sh` (from `../regression-sweep-66e6cadca0-20261021`), same images (`eclipse-temurin:25-jdk` with compact headers, `:21-jdk`), cores 6-7, nice 0. `WatchProbe.java` is a byte-identical copy of the sweep's. |
| `run_ab.sh` | the scan (default script of the queue). Rounds are the outer loop; a round x unit holds the shared timed lock for one run of every SHA (about 4 to 5 min), the SHA order rotated per round (start offset 5 k mod 16). Warm-up round 0 is run and never scored (`WARMUP=0` skips it). Resumable per run, exit 75 at `NIGHT_DEADLINE`, `night_arm_gate` before every run (quiet flag, quiet sampler, 65 C gate, start temperature within 2 C of the unit's first run). Uses only jars already held (exit 2 when one is missing: no CI fetch, no build). Pins the engine jar hashes in `jars.sha` at the first start. Env: `OUT` (default `scan`), `ROUNDS` (default 3), `WARMUP`, `SETS`, `JDKS_ONLY`, `SHAS_ONLY`. |
| `score_scan.py` | run at the end (and by hand: `python3 -I score_scan.py . scan`). Writes `SCAN.md` and `scan/values.tsv`. |
| `run_confirm.sh`, `confirm_score.py` | the confirm step, not queued now (below). |

## The rule (score_scan.py)
- Figures are taken as the sweep takes them (`ab_stats.figures`: number plus unit, keyed by the line text without numbers). All are lower-is-better.
- A run is dropped and counted when a `laptop_noise.jsonl` sample overlapping `t0 - 5 s .. t1 + 5 s` is noisy, shows two timed trees, or shows other benchmark load above 0.5 cores (the same tests as `tools/ab.py`), or when its throttled share of the wall time is above 1 %.
- Per SHA and figure: median and min..max over the clean rounds (round 0 excluded). The ratio is median / median of 888b83c926.
- STEP SHA: among the in-range SHAs after the reference (through 4971f09ce2), the first whose median is more than 5 % worse than the reference and every later in-range SHA with data stays more than 5 % worse (mirror image for better). The regression is in `git log --oneline <SHA before the step>..<step SHA>`. "clear" means the step SHA's min..max does not overlap the reference's min..max, "overlap" means it does. e5040d0339 and 195354fd74 are printed but never decide the step.
- The focus figures are the ones named in the sweep SUMMARY (sets.tsv column 9); they are printed first, in bold with a star, with a per-SHA table each.
- 3 rounds put a sign on a step, not a verdict (a 5 % threshold with 3 samples per SHA and the sweep's 1.7 % to 15 % spread): every step is confirmed with the A/B of the adjacent pair before anything is said upstream. Per `repetitions-scale-with-the-claim`, a 1.1 to 1.3x effect needs 5 to 10 pairs, which is what the confirm step runs.

## Run time (model from the sweep's own run times)
Container wall per run in the sweep's `ab/*.meta`: watch-vector 9.3 s, minmaxsql JDK 25 12.2 s, JDK 21 13.0 s (26 runs each); the sweep's log shows 14.7 s between two minmaxsql runs, about 2 s of gate and start-up on top. One round of all three units: 16 x (11.5 + 14.5 + 15.0) s = about 11 min. Warm-up plus 3 rounds: **about 45 min**, about 1 h at the 1.3x the laptop usually costs (cooling waits of the arm gate, quiet-gate waits, other studies taking the lock between units). `ROUNDS=5` is about 70 min. A resume after a stop re-runs only unfinished runs.

## Queue line (not added by this preparation; format of `../laptop-night-queue-20261022/queue.txt`)
```
regression-scan-888b-4971-20261102 OUT=scan ROUNDS=3
```

## Confirm step (later, not queued)
`run_confirm.sh` runs one adjacent pair of `shas.txt` (A = the SHA before the step, B = the step SHA) with the sweep's A/B rule: ABBA, round 0 dropped by `ab.py`, rounds 0..12 then +2 until every figure has 10 clean pairs (cap 22), each pair under the timed lock, `night_gate` before every run, every figure through `tools/ab.py --noise`, same units as the scan (`SETS`, `JDKS_ONLY` narrow it). `confirm_score.py` writes `CONFIRM-<A>-<B>.md` with the sweep's classification (REGRESSION: >= 10 clean pairs, CI above 1, ratio >= 1.05); it posts no inbox event, adds no queue line and does not touch the swept SHA. If the step SHA is not adjacent to a held SHA, the pair spans up to 17 commits: bisect inside it with `../regression-sweep-888b83c926-laptop-20261027-full/build.sh` style local builds (`tools/quiet_build.sh`), a new scan row set, not this folder's runs. Queue line pattern:
```
regression-scan-888b-4971-20261102 SCRIPT=run_confirm.sh OUT=confirm-<A>-<B> A_SHA=<sha10> B_SHA=<sha10>
```
Example: `A_SHA=9d9aa076ab B_SHA=021c7c61ed`. Estimated 12 to 22 pairs per unit, about 1 to 1.5 h for the three units.

## Checks done at preparation (no docker, java or maven run)
`bash -n` on both scripts; `compile(src, name, "exec")` and `pyflakes` on both Python files; `run_ab.sh` end to end with `NIGHT_DRY=1`, a fake `run1.sh` that copies sweep output, 3 SHAs, `ROUNDS=2` (every file name, the rotation, resume-free loop, `score_scan.py` and its `ALLDONE`); `score_scan.py` on synthetic data with a planted step at 021c7c61ed (found, flagged "overlap" because the copied data has wide min..max); `confirm_score.py` on the sweep's `ab-verdicts.log`. The real gates, timing and docker path were not run. Untimed dry run through `quiet_build` (`NIGHT_DRY=1 RW_RUN1=<run1.sh copy without the quiet wait> ROUNDS=1 SHAS_ONLY=888b83c926,4971f09ce2 OUT=<scratch>`) is still to do before queueing; it needs no timing claim.

## Amendment 2026-11-02 23:29 KST: sub-scans (scan2 slip, scan3)
- scan2 (`SHAS_ONLY=4971f09ce2,bc35db341d,f9d9942762,d955107174,195354fd74`) ran only 4971f09ce2 and 195354fd74: `SHAS_ONLY` filters `shas.txt`, and the middle three were not in it. Nothing warned. The rows are now in `shas.txt` (note `added-for-scan3`, generated by `git rev-parse` / `git rev-list --count 888b83c926..`).
- `score_scan.py` always took 888b83c926 as the reference, so a sub-scan without it scored every cell n/a. It now keeps only the scanned SHAs as columns and, without the REFERENCE, uses the first and last scanned SHAs as reference and range end. Re-scoring `scan` gives a byte-identical `SCAN.md` and `scan/values.tsv` (cmp).
- `run_ab.sh` rotated the SHA order by (5 k) mod N, which never rotates with N = 5. The step is now 5 when 5 does not divide N, else 1 (N = 16 keeps its old order).
- scan2 result (re-scored, `SCAN-scan2.md`): JDK 21 `count(*) WHERE a = N` is a clear step from 4971f09ce2 to 195354fd74 (all 5 rounds above 4971f09ce2's max); JDK 25 moves 1.025 there, as its change spreads over 888b83c926..195354fd74 (scan) instead.
- scan3 = the five held jars between 4971f09ce2 and 195354fd74 (first-parent positions 0, 21, 25, 26, 30), both JDKs, 6 rounds, queued as `OUT=scan3 ROUNDS=6 SETS=minmaxsql SHAS_ONLY=...`.

## Verdict 2026-11-03 01:30 KST
Not filed upstream. scan4 (steady state) shows no regression on either JDK, so the confirmed count regression is cold-code only (the first ~20 calls); the note with every figure is NOT-FILED-count-regression.md, generated by issue/make_issue.py (rule fixed before the data). make_issue.py unit label fixed the same night (values.tsv holds ms).
