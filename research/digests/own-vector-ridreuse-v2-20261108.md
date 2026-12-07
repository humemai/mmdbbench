# Own-vector record-id reuse probe v2 on the pinned build (amended oldRank1 rule, reader off for the T25 variants)

Generated 2026-11-09 00:48 KST by own-vector-ridreuse-v2-20261108.py from `$BUILD_SCRATCH/own-vector-20261107/ridreuse-v2-981b0b753374/results` (pinned build `981b0b753374`). Read only, nothing typed. Rules are in `research/ridreuse-v2-AMENDMENT-20261108.md`; the counts are not timing claims (no DECISIONS #240 repetition rule).

## Validity (VOID rules of the amendment)

- every variant: header reader mode and `oldrank1=own-score` as expected, java 25, `tier-class` from the intended directory, every planned RUN line and a SUMMARY line, no VOID or EXCEPTION line in R0, X0a, X0b and REAL (Amendment 2: not judged for the mutants), timeouts, coverageFail, tierFailures and readerErrors 0 in every run: all hold

## Question 1 (the investigation's pass condition): two X0 runs are equal

| seed | nine exact counters X0a vs X0b | CASE lines (violations and hard_total, 8 cases) | equal |
|---|---|---|---|
| 11 | equal (all 0 | all 0) | equal (8 and 8 CASE lines) | yes |
| 12 | equal (all 0 | all 0) | equal (8 and 8 CASE lines) | yes |
| 13 | equal (all 0 | all 0) | equal (8 and 8 CASE lines) | yes |

**Q1 HOLDS**: X0a and X0b have equal counters and equal CASE lines for seeds 11, 12, 13: yes. Both pass under the amended rule in every seed (pass=true): yes.

Descriptive (the real tier without the reader against the unchanged copy, the investigation's change 2): R0 equals X0a in counters and CASE lines for every seed: yes.

| seed | counters R0 vs X0a | CASE lines | equal |
|---|---|---|---|
| 11 | equal (all 0 | all 0) | equal (8 and 8 CASE lines) | yes |
| 12 | equal (all 0 | all 0) | equal (8 and 8 CASE lines) | yes |
| 13 | equal (all 0 | all 0) | equal (8 and 8 CASE lines) | yes |

## Question 2 (the pinned build, the race fixed in main): T23 exact counters all zero in every run

| variant | cfg | seed | lostDeletes | staleHits | wrongScore | oldRank1 | dups | unsorted | phantoms | sizeMismatch | badDeleteReturn | oldRank1Any (informational) | pass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| REAL | n3000d32 | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 11 | true |
| REAL | n3000d32 | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | true |
| REAL | n3000d32 | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 7 | true |
| REAL | n3000d128 | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 6 | true |
| REAL | n3000d128 | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 | true |
| REAL | n3000d128 | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | true |
| REAL | n3000d32c | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 11 | true |
| REAL | n3000d32c | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | true |
| REAL | n3000d32c | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 7 | true |
| REAL | n20000d32 | 21 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | true |
| REAL | n20000d32 | 22 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | true |
| REAL | n20000d128 | 21 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | true |
| REAL | n20000d128 | 22 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | true |
| R0 | n3000d32c | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 9 | true |
| R0 | n3000d32c | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 | true |
| R0 | n3000d32c | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 7 | true |
| X0a | n3000d32c | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 9 | true |
| X0a | n3000d32c | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 | true |
| X0a | n3000d32c | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 7 | true |
| X0b | n3000d32c | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 9 | true |
| X0b | n3000d32c | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 | true |
| X0b | n3000d32c | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 7 | true |

**Q2 HOLDS**: in the reader-on real runs (13 RUN lines) all nine exact counters are 0 in every run: yes. In the reader-off runs (R0, X0a, X0b) all nine are 0 in every run: yes.

Sum of each exact counter over every run listed: lostDeletes 0, staleHits 0, wrongScore 0, oldRank1 0, dups 0, unsorted 0, phantoms 0, sizeMismatch 0, badDeleteReturn 0. `staleHits` and `lostDeletes` above 0 would be the #26 race again (a post-#26 build must not show it); `oldRank1` above 0 under the amended rule would be a resurrected ghost.

Carried from T23 to T25 (descriptive for this question): rateFail in REAL: 0 over 13 runs; windowGroups confirmed/total per REAL run: 7/7, 7/7, 7/7, 7/7, 7/7, 7/7, 7/7, 7/7, 7/7, 7/7, 7/7, 7/7, 7/7; concurrent self-miss per REAL run: 0/21375, 0/21592, 0/21624, 0/17397, 0/17449, 0/17621, 0/21336, 0/21426, 0/21689, 0/9852, 0/9820, 0/5267, 0/5255.

## T25 (the probe must still fail on a broken tier), reader off, pinned copy

| variant | clause | per-seed values | result |
|---|---|---|---|
| M1 | staleHits above 0 and case_b_sealed above 0 in every seed | 11: staleHits 49842, case_b_sealed 21914; 12: staleHits 49836, case_b_sealed 21800; 13: staleHits 49775, case_b_sealed 21967 | HOLDS |
| M2 | lostDeletes above 0 and case_b_sealed above 0 in every seed | 11: lostDeletes 37098, case_b_sealed 8915; 12: lostDeletes 36767, case_b_sealed 8783; 13: lostDeletes 35916, case_b_sealed 8019 | HOLDS |
| M3 | case_c2_delete_in_merge above 0 in every seed | 11: case_c2_delete_in_merge 10521; 12: case_c2_delete_in_merge 10393; 13: case_c2_delete_in_merge 10481 | HOLDS |

**T25**: X0 passes in both runs: yes; M1 caught: True; M2 caught: True; M3 caught: True.

## Verdicts

| question | verdict |
|---|---|
| Q1 two X0 runs equal (counters and CASE lines, seeds 11 12 13) | HOLDS |
| Q2 T23 exact counters all zero in every REAL run on the pinned build | HOLDS |
| T25 X0 passes, M1 M2 M3 caught | HOLDS |
| validity | VALID |
