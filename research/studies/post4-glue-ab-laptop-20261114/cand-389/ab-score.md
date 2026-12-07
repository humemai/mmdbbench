# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 78 (rounds 0..12); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:31f773821090

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| n_count_1 | control | #389 | 0.972 | 0.370 | 0.981 | 0.379 [0.375, 0.388] | 11 | 1.004 [0.997, 1.015] | FASTER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_count_100 | control | #389 | 22.842 | 2.999 | 22.933 | 0.131 [0.129, 0.134] | 11 | 0.999 [0.995, 1.016] | FASTER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_count_100k | target | #389 | 228588.6 | 119508.6 | 228822.5 | 0.525 [0.520, 0.527] | 11 | 1.001 [0.996, 1.005] | IMPROVED |  |
| n_l1_crud_delete | guard | GUARD | 139.1 | 139.2 | 138.5 | 0.998 [0.992, 1.009] | 11 | 0.996 [0.988, 1.004] | SAME |  |
| n_l1_crud_insert | guard | GUARD | 66.922 | 85.418 | 66.533 | 1.279 [1.260, 1.287] | 11 | 0.995 [0.986, 1.001] | REGRESSION |  |
| n_l1_crud_read | guard | GUARD | 22.046 | 21.717 | 21.861 | 0.986 [0.979, 0.997] | 11 | 0.995 [0.992, 0.998] | INVALID | A/A CI [0.992, 0.998] excludes 1.00 and the B/A interval does not lie outside it |
| n_l1_crud_update | guard | GUARD | 63.647 | 64.047 | 63.435 | 1.006 [0.999, 1.010] | 11 | 0.996 [0.989, 1.007] | SAME |  |
| n_l1_li_load | guard | GUARD | 4.134 | 4.087 | 4.135 | 0.990 [0.982, 1.001] | 11 | 0.998 [0.994, 1.006] | SAME |  |
| n_l1_new_order | guard | GUARD | 167.3 | 174.0 | 166.8 | 1.039 [1.034, 1.043] | 11 | 0.993 [0.989, 1.000] | REGRESSION |  |
| n_l1_part_load | guard | GUARD | 7.279 | 7.440 | 7.267 | 0.995 [0.983, 1.029] | 11 | 0.997 [0.963, 1.008] | SAME |  |
| n_l1_payment | guard | GUARD | 136.5 | 148.2 | 136.5 | 1.085 [1.079, 1.100] | 11 | 1.007 [0.996, 1.015] | REGRESSION |  |

## Parity (decoded values and stored values, A and Z against B; the digest is of the text in the run files)

| figure | A and Z | B |
|---|---|---|
| n_count_1 | ok aa6e8fc1ce790a60 | ok aa6e8fc1ce790a60 |
| n_count_100 | ok 501c93e751a55f39 | ok 501c93e751a55f39 |
| n_count_100k | ok db8393767dc6253a | ok db8393767dc6253a |
| n_l1_crud_delete | ok 03a9b09b35d993ff | ok 03a9b09b35d993ff |
| n_l1_crud_insert | ok 8db4ea5a5a19b716 | ok 8db4ea5a5a19b716 |
| n_l1_crud_read | ok e5b5f950ce1740d9 | ok e5b5f950ce1740d9 |
| n_l1_crud_update | ok c81e1bede7aa3878 | ok c81e1bede7aa3878 |
| n_l1_li_load | ok 9344b64b27d9540b | ok 9344b64b27d9540b |
| n_l1_new_order | ok 9c208ad8b8ae07a6 | ok 9c208ad8b8ae07a6 |
| n_l1_part_load | ok 7aed1e90f39e2e99 | ok 7aed1e90f39e2e99 |
| n_l1_payment | ok 8f2b47e5ebacb279 | ok 8f2b47e5ebacb279 |

## Claims by PR (an improvement may be claimed only on a figure named IMPROVED; nothing here is about the paper's cells)

| PR | IMPROVED (claim allowed) | not IMPROVED (no claim) |
|---|---|---|
| #389 | n_count_100k | - |
| GUARD | - | n_l1_part_load (SAME), n_l1_li_load (SAME), n_l1_new_order (REGRESSION), n_l1_payment (REGRESSION), n_l1_crud_insert (REGRESSION), n_l1_crud_update (SAME), n_l1_crud_delete (SAME), n_l1_crud_read (INVALID) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| n_count_1 | 180.1 | 180.1 | 1.001 [0.993, 1.002] | 99.4 | 99.0 | 1.000 [0.983, 1.008] | -3128.3 | -3191.3 |
| n_count_100 | 170.4 | 170.2 | 0.999 [0.996, 1.003] | 93.3 | 92.9 | 0.996 [0.989, 1.002] | -3774.5 | -3805.2 |
| n_count_100k | 165.2 | 163.5 | 0.989 [0.986, 0.993] | 83.7 | 88.1 | 1.057 [1.045, 1.062] | -2260172.8 | -1153433.6 |
| n_l1_crud_delete | 201.9 | 202.4 | 1.000 [0.995, 1.008] | 123.1 | 123.3 | 0.992 [0.982, 1.024] | -2483.2 | -2737.2 |
| n_l1_crud_insert | 203.0 | 203.5 | 1.000 [0.994, 1.007] | 128.9 | 129.6 | 0.999 [0.992, 1.012] | -193.5 | -14.3 |
| n_l1_crud_read | 202.9 | 203.4 | 1.000 [0.994, 1.006] | 128.8 | 129.6 | 1.003 [0.994, 1.010] | -44.0 | -114.7 |
| n_l1_crud_update | 202.5 | 203.4 | 1.004 [0.995, 1.010] | 127.8 | 128.5 | 1.004 [0.991, 1.011] | -581.6 | -547.8 |
| n_l1_li_load | 253.0 | 253.2 | 1.000 [0.995, 1.004] | 180.3 | 180.4 | 0.997 [0.992, 1.004] | 354.6 | 352.1 |
| n_l1_new_order | 243.2 | 243.9 | 1.002 [0.997, 1.004] | 156.2 | 157.1 | 1.005 [0.994, 1.008] | -6225.9 | -6235.1 |
| n_l1_part_load | 199.5 | 200.0 | 1.001 [1.001, 1.004] | 130.9 | 131.1 | 1.000 [1.000, 1.004] | 449.7 | 450.9 |
| n_l1_payment | 229.6 | 230.5 | 1.003 [0.996, 1.008] | 128.6 | 129.0 | 0.997 [0.990, 1.009] | -14684.2 | -14723.1 |

## Summary

IMPROVED 1, FASTER 2, SAME 4, UNRESOLVED 0, REGRESSION 3, SLOWER 0, PARITY-FAIL 0, PATH-FAIL 0, BUILD-SUSPECT 0, WEAK 0, INVALID 1, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (n_l1_crud_insert, n_l1_crud_read, n_l1_new_order, n_l1_payment) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: drift reported on n_count_1, n_count_100 (voids nothing)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (1 item(s); first: n_l1_crud_read: INVALID A/A CI [0.992, 0.998] excludes 1.00 and the B/A interval does not lie outside it), not reportable until rerun.**
WEAK 1
