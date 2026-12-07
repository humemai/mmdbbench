# 26.11.1 dress rehearsal, 2026-10-09

Candidate: upstream main 54721c49f8 (#9528 admission gate at HEAD) + bindings origin/main b1956b29b8 (incl. #295). Reference: official 26.10.1 pair (arcadedb-c25:d36b4ca3a + wheel3), same laptop, same harness, back to back per stage.

Result: one real problem upstream can still fix: LSQB q4/q7 with the view off are 2.3x slower (draft written). The view-on graph slowdown is #9534, merged as 31930bb8bb after the candidate was built. Everything else passes. Answers are identical; tpch1 analytics are 2-2.5x faster; the heap-budget failure behind tpch10 olap on 26.10.1 is fixed (proxy evidence).

## Phase A: build
- CI jars run 37865360499: 85 jars, no ha-raft shaded jar, buildNumber verified. Same jar set as 26.10.1 official.
- Built arcadedb-c25:rehearsal-54721c49f (Corretto 25; upstream bin and config, lib swapped), wheel 26.11.1, and rehearsal-dbbench-arcadedb:54721c49f, plus rehearsal-dbbench-arcadedb:ref26101. verify_pair_c25.sh: PAIR VERIFIED on both pairs. After every stage the shared dbbench:arcadedb tag went back to 21258d762513.
- No build failure. Bindings suite (origin/main tests) on the candidate wheel: 974 passed, 7 failed. All 7 are environment only (missing upstream fixtures, benchmarks/ not mounted). The same suite on the 26.10.1 wheel had 50 failures, as expected.
- Removed afterwards: lib-ci, the server context and the worktree. Re-download with gh run download 37865360499 -n arcadedb-lib. Kept: the wheel in ~/build-scratch/rehearsal-2611/wheel and the three images.

## Phase B (reps 1, sweep, workers 1, cpuset 4-11)
| lane | cells | result |
|---|---|---|
| l2 oltp | micro, sf1, micro strict | PASS: digests equal (sf1 matches mini too); timing noise only |
| l2 olap, view off | micro, sf1full capped | FLAG: q4 2.29x/2.22x and q7 2.55x/2.41x slower (embedded/served); q3 6x and q8 5x faster; digests equal |
| l2 olap, view on | micro, sf1full capped | KNOWN: every LSQB query 3-55x slower, the same as view off. This is #9534 |
| l1tpc | micro, tpch1, micro strict | PASS: q1 2.3x and top_parts 2.5x faster, olap memory -25% |
| l1tpc heap proxy | tpch1 olap at 1g heap | FIXED: 26.10.1 fails "Query heap budget exceeded" (mini tpch10 olap error); the candidate passes |
| l3d | micro, small | PASS: recall, build and query unchanged |
| l3s | micro (synthetic), tiny | PASS; small not runnable on the laptop (no base_1M corpus, rc1 on both pairs) |
| l4 | ts100 | PASS; ts_doc memory -35% (#295) |
| e2, e4 | e2 | PASS; recall_retrieval within mini's rep spread |
| lifecycle | lc10k | PASS: cold_open delta is noise (two rechecks); sparse +40% at lc10k is gone at lc100k |

Memory projection (mini 26.10.1 peak_anon x laptop cand/ref ratio, server arms against server_mem_cap): no arm above 80%. The highest is deep10m at 77-78%, which is unchanged. Linear extrapolation from the laptop points was dropped: it overshoots mini's measured peaks several times over.

Budget projection: q4/q7 with the view off at sf1full come to 289-349 s against 300 s (130-137 s uncensored on 26.10.1), so about two new censored cells. View-on overruns are #9534.

Noise: the q4/q7 stage window had 1 noisy sample out of 102, and the standalone repro confirms the slowdown.

## Phase C
- lsqb-q4q7/ (LsqbQ4Q7.java, run.sh, ISSUE-DRAFT.md): 26.10.1 28/25 ms vs main 60/60 ms on JDK 25, 25.5/24.8 vs 58.6/59.1 on JDK 21. The bisect between existing CI builds puts it from d0b8c6e0d0 (fast) to fd407f1bc0 (slow). Cause: a1dff2af38 (our #9484 fix) removed DegreeProductOp.executeOLTPDegreeMap.
- Nothing filed or posted. Mini untouched.

## Not covered
l3s small/medium, ts1000, sf10, tpch10, e2_500k and deep10m are too big for the laptop and are covered by projection only. Strict durability was run at micro only.

Evidence: rows/, scripts/, compare-phaseB.txt, projection.txt, pytest-*-summary.txt, phaseB-STATUS.txt.
