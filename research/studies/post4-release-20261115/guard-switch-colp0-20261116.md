<!-- REMOVE WHEN: the 26.11.1.post4 release is verified and the guard n_l2_read_point has its recorded reason in the runbook. WRITTEN 2026-11-16 20:40 KST (from `date`), BEFORE the run starts. -->
# Diagnostic: is the guard n_l2_read_point slow because of the new #390 load route? (not a gate)

## What is known (read by script from the three mini scores and the laptop gate)
- `n_l2_read_point` (guard, unit `n_g_l2`) on the MINI, B/A against the CI-built post3 wheel, A/A clean each time: per-PR #390 wheel (cand-390fix) 1.261 [1.230, 1.289] REGRESSION; integration v4 wheel 1.230 (stopped gate); integration v5 shipper wheel 1.230 [1.196, 1.248] PATH-FAIL. Three builds, the same ratio.
- Its sibling `n_l2_read_hop1` on the same builds reads 0.77 to 0.78 (faster), the opposite way.
- LAPTOP: per-PR wheels 1.264 and 1.033; v5 shipper 0.991 [0.973, 1.015] but INVALID (A/A 0.781: the two copies of the same wheel differ by 22 percent on the laptop for this figure).
- The code of the read path is not changed by #390 (it is a create path); the probe says arm B calls `string at` 30 times where the row says never (the new route's RID read-back, in the setup).
- The rule on ArcadeData/arcadedb-python#401: a guard slower on every build is a regression and the candidate stays out; slower on one build only is read against the build spread of #404. This reading does not fit either clause cleanly, so the cause must be found, not argued.

## Design (the registered harness, run_ab.sh UNCHANGED)
- Host: the mini, solo, through `mini_run.sh` (all its guards apply). Candidate selector `integration-v5colp0`: the same B pair as `integration-v5` (the shipper wheels, e83947e646), native only, unit `n_g_l2` only (arms A, B, Z), plus ONE exported variable, `ARCADEDB_NATIVE_GB_COLP=0`, which turns the new #390 load route off inside the B wheel (the JSON route of post3 is used; post3 wheels ignore the variable). Rounds by the registered rule (0..12, +2 while a gating figure is WEAK, cap 20).
- Nothing else differs from the v5 gate run of the same unit (same wheels by sha256, same cores, same turbo-off, same noise sampler).

## What each outcome means (decided now)
- B/A of `n_l2_read_point` with the route OFF within the A/A band (about 0.95 to 1.05) while it was 1.23 with the route ON: the new load route changes the process state of the figure (records laid out by the new route), so reads after a columnar load are slower and hop reads faster: a REAL trade-off of #390. Then #390 is an owner decision with the numbers (graph loads 1.3 to 8.5 times faster against a point read after such a load 23 percent slower), not mine.
- B/A with the route OFF still about 1.2: the route is not the cause; it is the build or other content of the wheel (#404): #390 goes in with that reason recorded in the runbook, and the draw check of step 10 gets this figure added for the published wheel.
- In between (1.05 to 1.15) or WEAK: more rounds are not allowed beyond the cap; report it as unresolved and take the second case's precaution plus an owner decision.
- This run is a diagnostic: none of its figures enters the release notes or the paper.
