# Own-vector record-id reuse probe: rules T23 to T25 scored mechanically (counts and rates, no timing)

Generated 2026-11-08 20:31 KST by own-vector-t23-t25-rid-reuse-20261108.py from the probe outputs `REAL.out`, `X0.out`, `M1.out`, `M2.out`, `M3.out` (`$BUILD_SCRATCH/own-vector-20261107/ridreuse/results`), with the rule text quoted from `PREREGISTRATION.md` and `logs/ridreuse-test.out` used only as a cross-check. Read only, nothing typed. Run: queue line `ownvec-tier-ridreuse-test` (finished; the marker is `.fail`, not `.done`, because the line writes `.done` only when T23, T24 and T25 all pass). The rules are counts and rates, not timing claims: no DECISIONS #240 repetition rule applies, and the probe's runs are the rule's n (seeds x configs).

The pre-registration has no 'reading in advance' sentence for T23 to T25. The nearest statement of how a failing result is read is part of the T23 rates rule and is quoted with it below.

Real tier runs read: 13 (rule: 5 configs, 13 runs); tier class loaded from `file:$BUILD_SCRATCH/own-vector-20261107/ridreuse/harness/classes/`.

## T23: exact counters, every run, every case

Rule: T23 (reuse): in every run, in every case, with every counter exactly 0: `lostDeletes` (a deleted id returned), `staleHits` (a live reused id returned with an older vector's score), `wrongScore`, `oldRank1` (a reused id at rank 1 for a query equal to one of its OLD vectors), `dups` (an id twice in one result), `unsorted`, `phantoms` (an id never added), `sizeMismatch`, `badDeleteReturn` (`delete` returning something else than "id was live").

| cfg | seed | lostDeletes | staleHits | wrongScore | oldRank1 | dups | unsorted | phantoms | sizeMismatch | badDeleteReturn | pass flag of the probe |
|---|---|---|---|---|---|---|---|---|---|---|---|
| n3000d32 | 11 | 0 | 0 | 0 | 11 | 0 | 0 | 0 | 0 | 0 | false |
| n3000d32 | 12 | 0 | 0 | 0 | 4 | 0 | 0 | 0 | 0 | 0 | false |
| n3000d32 | 13 | 0 | 0 | 0 | 7 | 0 | 0 | 0 | 0 | 0 | false |
| n3000d128 | 11 | 0 | 0 | 0 | 6 | 0 | 0 | 0 | 0 | 0 | false |
| n3000d128 | 12 | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | false |
| n3000d128 | 13 | 0 | 0 | 0 | 4 | 0 | 0 | 0 | 0 | 0 | false |
| n3000d32c | 11 | 0 | 0 | 0 | 11 | 0 | 0 | 0 | 0 | 0 | false |
| n3000d32c | 12 | 0 | 1 | 0 | 4 | 0 | 0 | 0 | 0 | 0 | false |
| n3000d32c | 13 | 0 | 0 | 0 | 7 | 0 | 0 | 0 | 0 | 0 | false |
| n20000d32 | 21 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | true |
| n20000d32 | 22 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | true |
| n20000d128 | 21 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | false |
| n20000d128 | 22 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | true |

| counter | sum over the real runs | runs with the counter above 0 | bar |
|---|---|---|---|
| lostDeletes | 0 | 0 of 13 | exactly 0 in every run |
| staleHits | 1 | 1 of 13 | exactly 0 in every run |
| wrongScore | 0 | 0 of 13 | exactly 0 in every run |
| oldRank1 | 58 | 10 of 13 | exactly 0 in every run |
| dups | 0 | 0 of 13 | exactly 0 in every run |
| unsorted | 0 | 0 of 13 | exactly 0 in every run |
| phantoms | 0 | 0 of 13 | exactly 0 in every run |
| sizeMismatch | 0 | 0 of 13 | exactly 0 in every run |
| badDeleteReturn | 0 | 0 of 13 | exactly 0 in every run |

Per case (the `CASE` lines: `violations` is the case's increase of the probe's hard counter, which adds the nine counters above and `tierFailures`, `coverageFail`, `timeouts`, `readerErrors`):

| case | runs with violations above 0 | sum of violations over the real runs | runs |
|---|---|---|---|
| a_tail | 2 | 3 | 13 |
| a2_tail_and_segments | 5 | 10 | 13 |
| b_sealed | 6 | 14 | 13 |
| c1_reuse_in_merge | 6 | 29 | 13 |
| c2_delete_in_merge | 0 | 0 | 13 |
| e_floor_chain | 0 | 0 | 13 |
| s_seal_window | 0 | 0 | 13 |
| f_fuzz_background | 3 | 3 | 13 |

T23 rates (per run: the share for reused (touched live) ids against the bar max(floor, 3 x the share for untouched ids)):

Rule: T23 rates (the ANN allowance, not an exactness claim): the share of reused (touched live) ids not found at rank 1 by the allow-one search is at most max(0.002, 3 x the same share for untouched ids), the share not found at rank 1 by the plain self query at most max(0.01, 3 x untouched) and not found in the top 10 at most max(0.005, 3 x untouched). A failing rate with every exact counter at 0 is reported as RATE and is read against the control rate first, not called a reuse bug.

| rate | runs meeting the bar | worst reused share | worst bar | pooled reused share (all runs) | pooled untouched share (all runs) |
|---|---|---|---|---|---|
| allow-one search not at rank 1 | 13 of 13 | 0.00000 | 0.00200 | 0 of 190790 (0.00000) | 0 of 143500 (0.00000) |
| plain self query not at rank 1 | 13 of 13 | 0.00000 | 0.01000 | 0 of 190790 (0.00000) | 0 of 143500 (0.00000) |
| plain self query not in the top 10 | 13 of 13 | 0.00000 | 0.00500 | 0 of 190790 (0.00000) | 0 of 143500 (0.00000) |

The probe's own `rateFail` counter summed over the real runs: 0.

**T23 FAILS**: exact counters not 0: staleHits (sum 1, 1 of 13 runs), oldRank1 (sum 58, 10 of 13 runs); the three rates meet their bars in every run: yes. Counters at exactly 0 in every run: lostDeletes, wrongScore, dups, unsorted, phantoms, sizeMismatch, badDeleteReturn.

## T24: survival (cases c2_delete_in_merge, s_seal_window, f_fuzz_background)

Rule: T24 (survival): in the cases `c2_delete_in_merge`, `s_seal_window` and `f_fuzz_background`, `lostDeletes` = 0 and `staleHits` = 0 (a lost delete and a resurrected ghost), and a delete followed by a re-add inside the window gives a found new vector (the allow-one rate above); the concurrent reader's self-query miss rate at most 0.01. No `tierFailures` (worker error, `stats().failures()` above 0), no `timeouts` (`awaitIdle` or a helper thread above its bound).

| cfg | seed | c2_delete_in_merge violations | s_seal_window violations | f_fuzz_background violations | run lostDeletes | run staleHits | concSelfMiss | tierFailures | timeouts |
|---|---|---|---|---|---|---|---|---|---|
| n3000d32 | 11 | 0 | 0 | 1 | 0 | 0 | 0 of 21377 | 0 | 0 |
| n3000d32 | 12 | 0 | 0 | 0 | 0 | 0 | 0 of 21230 | 0 | 0 |
| n3000d32 | 13 | 0 | 0 | 0 | 0 | 0 | 0 of 21436 | 0 | 0 |
| n3000d128 | 11 | 0 | 0 | 0 | 0 | 0 | 0 of 16857 | 0 | 0 |
| n3000d128 | 12 | 0 | 0 | 1 | 0 | 0 | 0 of 16817 | 0 | 0 |
| n3000d128 | 13 | 0 | 0 | 0 | 0 | 0 | 0 of 17303 | 0 | 0 |
| n3000d32c | 11 | 0 | 0 | 1 | 0 | 0 | 0 of 21051 | 0 | 0 |
| n3000d32c | 12 | 0 | 0 | 0 | 0 | 1 | 0 of 21176 | 0 | 0 |
| n3000d32c | 13 | 0 | 0 | 0 | 0 | 0 | 0 of 21251 | 0 | 0 |
| n20000d32 | 21 | 0 | 0 | 0 | 0 | 0 | 0 of 9832 | 0 | 0 |
| n20000d32 | 22 | 0 | 0 | 0 | 0 | 0 | 0 of 9876 | 0 | 0 |
| n20000d128 | 21 | 0 | 0 | 0 | 0 | 0 | 0 of 4981 | 0 | 0 |
| n20000d128 | 22 | 0 | 0 | 0 | 0 | 0 | 0 of 4889 | 0 | 0 |

How lostDeletes and staleHits are attributed to a case: the `CASE` line gives only the total violations of a case. A case with violations above 0 in a run whose own `lostDeletes` and `staleHits` are both 0 cannot have its violations in those two counters, so the T24 reading below counts a T24 case as clean for them in that run. Its violations are then in another counter of the hard sum (in these runs: oldRank1), which T24 does not list.

**T24 HOLDS**: runs meeting every T24 clause (lostDeletes 0 and staleHits 0 in the three cases, concurrent reader self-query miss rate at most 0.01, no tierFailures, no timeouts): 13 of 13; the allow-one and self-query rates of T23 meet their bars in every run: yes. Violations of any counter in the T24 cases (information, not the T24 clause): c2_delete_in_merge 0 in 0 runs, s_seal_window 0 in 0 runs, f_fuzz_background 3 in 3 runs.

## Coverage

Rule: Coverage (a case that did not reach its window is not a pass): `coverageFail` = 0: `a_tail` has 0 segments and n vectors in the tail when the reuse starts, `b_sealed` has 3 segments and an empty tail, every operation group of `c1`/`c2` is confirmed inside the running merge, `s_seal_window` ran both hooks with n vectors in the frozen tail at entry, `f_fuzz_background` completed at least 3 seals and 1 merge, `e_floor_chain` has at least n/100 floor entries after generation 2.

- `coverageFail` summed over the real runs: 0; output lines of REAL.out that say VOID: 0; windowGroups confirmed inside the running merge: 91 of 91 groups over 13 runs.

**Coverage HOLDS**: no case went without its window.

## T25: the probe must fail on a broken tier

Rule: T25 (the probe must fail on a broken tier): the runner copies `TieredIndex.java` at build time, applies ONE single-line mutation (anchor counted once, diff printed), compiles the copy into its own directory placed first on the class path, and runs the same probe class (n3000d32c, seeds 11, 12, 13). `X0` (no change) must pass; `M1` (`add` removes the floor entry instead of raising it) must give `staleHits` above 0 in every run and `case_b_sealed` above 0; `M2` (a delete takes a version but writes no floor entry) must give `lostDeletes` above 0 in every run and `case_b_sealed` above 0; `M3` (`cleanupFloor` drops every floor entry after a merge, needed or not) must give a violation in `case_c2_delete_in_merge` in every run. The probe prints the class file's location (`tier-class=`) and the runner requires the mutant directory in it.

| variant | runs | runs with pass=true | tier class from the variant's own directory | clause | per-run values | clause result |
|---|---|---|---|---|---|---|
| X0 | 3 | 0 | yes | must pass (no change) | pass flags false, false, false | FAILS |
| M1 | 3 | 0 | yes | staleHits above 0 in every run and case_b_sealed above 0 | seed 11: staleHits 108214, case_b_sealed 21915; seed 12: staleHits 107708, case_b_sealed 21800; seed 13: staleHits 107889, case_b_sealed 21970 | HOLDS |
| M2 | 3 | 0 | yes | lostDeletes above 0 in every run and case_b_sealed above 0 | seed 11: lostDeletes 66501, case_b_sealed 8917; seed 12: lostDeletes 66460, case_b_sealed 8783; seed 13: lostDeletes 65423, case_b_sealed 8023 | HOLDS |
| M3 | 3 | 0 | yes | a violation in case_c2_delete_in_merge in every run | seed 11: case_c2_delete_in_merge 10521; seed 12: case_c2_delete_in_merge 10394; seed 13: case_c2_delete_in_merge 10487 | HOLDS |

X0 is a copy of `TieredIndex.java` with no change (an empty diff, printed in `logs/ridreuse-test.out`). The same configuration and seeds on the real tier and on X0, side by side (counters of the nine that are not 0 in either):

| seed | variant | lostDeletes | staleHits | oldRank1 | pass |
|---|---|---|---|---|---|
| 11 | real | 0 | 0 | 11 | false |
| 11 | X0 | 1 | 0 | 11 | false |
| 12 | real | 0 | 1 | 4 | false |
| 12 | X0 | 0 | 0 | 4 | false |
| 13 | real | 0 | 0 | 7 | false |
| 13 | X0 | 0 | 0 | 7 | false |

**T25 FAILS**: X0 does not pass; M1 caught; M2 caught; M3 caught (as the rule defines each clause).

## Cross-check against `logs/ridreuse-test.out`

- RUN lines: log 25, here 25, identical sets: yes
- the runner's verdict lines: real tier `FAIL`, T25 `X0=WRONG M1=ok M2=ok M3=ok`; this script: T23 FAILS, T24 HOLDS, T25 X0 WRONG, M1 ok, M2 ok, M3 ok
- cross-check result: agrees on every item above (the runner folds T23 and T24 into one verdict, FAIL, here T23 fails and T24 holds)

## Verdicts

| rule | verdict | bar | measured |
|---|---|---|---|
| T23 exact counters | FAILS | nine counters exactly 0 in every run and case | staleHits 1 (in 1 of 13 runs), oldRank1 58 (in 10 of 13 runs) |
| T23 rates | HOLDS | max(floor, 3 x untouched share), per run | see the rate table above |
| T24 | HOLDS | lostDeletes 0, staleHits 0, reader miss rate at most 0.01, no tierFailures or timeouts | 13 of 13 runs |
| Coverage | HOLDS | coverageFail 0 | 0 |
| T25 | FAILS | X0 passes; M1, M2, M3 caught | X0 does not pass; M1 caught; M2 caught; M3 caught |
