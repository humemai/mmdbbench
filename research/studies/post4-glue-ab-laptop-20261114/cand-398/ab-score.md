# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 126 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:03e9b88bc667

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| n_l3_create_vertices | guard | GUARD | 10.843 | 11.039 | 10.862 | 1.015 [1.004, 1.023] | 17 | 1.003 [0.996, 1.007] | SAME |  |
| n_l3_delete | guard | GUARD | 39.488 | 39.584 | 39.716 | 1.001 [0.999, 1.020] | 17 | 1.003 [1.000, 1.015] | SAME |  |
| n_l3_insert | guard | GUARD | 31.030 | 30.851 | 31.117 | 0.994 [0.988, 0.998] | 17 | 1.005 [0.999, 1.011] | SAME |  |
| n_l3_search | guard | GUARD | 780.0 | 782.4 | 779.7 | 1.004 [1.002, 1.007] | 17 | 1.000 [0.997, 1.003] | SAME |  |
| n_vidx_ctl_find_nearest_d128_k10 | control | control of #398 | 2624.6 | 2440.0 | 2686.6 | 0.889 [0.795, 1.498] | 11 | 1.265 [0.967, 1.454] | WEAK | CI [0.795, 1.498] wider than 0.10 x median 0.889 |
| n_vidx_d128_k1 | target | #398 | 1192.2 | 1172.7 | 1205.5 | 0.954 [0.753, 1.186] | 11 | 1.079 [0.800, 1.222] | WEAK | CI [0.753, 1.186] wider than 0.10 x median 0.954; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k10 | target | #398 | 2927.2 | 2838.0 | 2987.6 | 0.952 [0.850, 1.129] | 11 | 1.019 [0.909, 1.153] | WEAK | CI [0.850, 1.129] wider than 0.10 x median 0.952; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k100 | target | #398 | 12657.8 | 14036.6 | 12369.1 | 1.111 [0.671, 1.219] | 11 | 0.974 [0.755, 1.174] | WEAK | CI [0.671, 1.219] wider than 0.10 x median 1.111; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k10_f64 | target | #398 | 2893.8 | 2820.5 | 2956.4 | 0.953 [0.855, 1.134] | 11 | 1.016 [0.896, 1.163] | WEAK | CI [0.855, 1.134] wider than 0.10 x median 0.953; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d128_k10_filt | target | #398 | 3913.9 | 4265.1 | 3971.6 | 1.065 [0.936, 1.198] | 11 | 1.042 [0.916, 1.184] | WEAK | CI [0.936, 1.198] wider than 0.10 x median 1.065; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d768_k1 | target | #398 | 2673.9 | 2352.9 | 2723.9 | 0.868 [0.844, 0.978] | 11 | 1.040 [0.975, 1.146] | WEAK | CI [0.844, 0.978] wider than 0.10 x median 0.868; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d768_k10 | target | #398 | 3229.5 | 2889.3 | 3265.5 | 0.886 [0.862, 0.977] | 11 | 1.030 [0.971, 1.125] | WEAK | CI [0.862, 0.977] wider than 0.10 x median 0.886; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vidx_d768_k100 | target | #398 | 9481.0 | 9055.9 | 9445.7 | 0.962 [0.946, 0.985] | 11 | 1.018 [0.994, 1.045] | UNRESOLVED |  |

## Parity (decoded values and stored values, A and Z against B; the digest is of the text in the run files)

| figure | A and Z | B |
|---|---|---|
| n_l3_create_vertices | ok 08bdfe94bfda8486 | ok 08bdfe94bfda8486 |
| n_l3_delete | ok ec994a0e72fc54fb | ok ec994a0e72fc54fb |
| n_l3_insert | ok 0b4be8a9564be144 | ok 0b4be8a9564be144 |
| n_l3_search | ok 7c0a907a6680819f | ok 7c0a907a6680819f |
| n_vidx_ctl_find_nearest_d128_k10 | ok 52844f1b860b8254 | ok 52844f1b860b8254 |
| n_vidx_d128_k1 | ok b88da1d8e5eb3471 | ok b88da1d8e5eb3471 |
| n_vidx_d128_k10 | ok 52844f1b860b8254 | ok 52844f1b860b8254 |
| n_vidx_d128_k100 | ok 749ac5b438efb2d8 | ok 749ac5b438efb2d8 |
| n_vidx_d128_k10_f64 | ok 52844f1b860b8254 | ok 52844f1b860b8254 |
| n_vidx_d128_k10_filt | ok 52844f1b860b8254 | ok 52844f1b860b8254 |
| n_vidx_d768_k1 | ok b88da1d8e5eb3471 | ok b88da1d8e5eb3471 |
| n_vidx_d768_k10 | ok 52844f1b860b8254 | ok 52844f1b860b8254 |
| n_vidx_d768_k100 | ok 749ac5b438efb2d8 | ok 749ac5b438efb2d8 |

## Claims by PR (an improvement may be claimed only on a figure named IMPROVED; nothing here is about the paper's cells)

| PR | IMPROVED (claim allowed) | not IMPROVED (no claim) |
|---|---|---|
| #398 | - | n_vidx_d128_k1 (WEAK), n_vidx_d128_k10 (WEAK), n_vidx_d128_k100 (WEAK), n_vidx_d768_k1 (WEAK), n_vidx_d768_k10 (WEAK), n_vidx_d768_k100 (UNRESOLVED), n_vidx_d128_k10_f64 (WEAK), n_vidx_d128_k10_filt (WEAK) |
| GUARD | - | n_l3_create_vertices (SAME), n_l3_search (SAME), n_l3_insert (SAME), n_l3_delete (SAME) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| n_l3_create_vertices | 234.5 | 241.4 | 1.029 [1.029, 1.030] | 164.7 | 170.6 | 1.036 [1.035, 1.036] | 5699.7 | 6004.4 |
| n_l3_delete | - | - | - | - | - | - | - | - |
| n_l3_insert | 285.6 | 292.3 | 1.024 [1.022, 1.024] | 198.5 | 204.6 | 1.031 [1.031, 1.031] | 965.1 | 978.9 |
| n_l3_search | 271.2 | 277.6 | 1.024 [1.023, 1.025] | 189.4 | 195.4 | 1.032 [1.032, 1.032] | -909.3 | -917.5 |
| n_vidx_ctl_find_nearest_d128_k10 | 252.4 | 260.4 | 1.039 [1.009, 1.119] | 166.0 | 172.8 | 1.058 [1.003, 1.195] | -10861.2 | -12137.8 |
| n_vidx_d128_k1 | 169.6 | 171.3 | 1.000 [0.995, 1.006] | 88.6 | 89.5 | 0.978 [0.975, 1.000] | 6178.1 | 4225.7 |
| n_vidx_d128_k10 | 177.4 | 178.5 | 1.007 [0.997, 1.022] | 96.5 | 96.3 | 1.014 [0.989, 1.026] | 34679.5 | 34788.7 |
| n_vidx_d128_k100 | 330.0 | 330.4 | 1.004 [0.995, 1.009] | 249.0 | 248.6 | 1.003 [0.990, 1.009] | 533954.6 | 531770.0 |
| n_vidx_d128_k10_f64 | 275.2 | 297.4 | 1.099 [1.044, 1.145] | 176.3 | 191.4 | 1.108 [1.036, 1.278] | -67481.6 | -69836.8 |
| n_vidx_d128_k10_filt | 251.6 | 268.8 | 1.078 [1.064, 1.163] | 163.2 | 169.4 | 1.055 [0.988, 1.186] | -22309.5 | -64293.5 |
| n_vidx_d768_k1 | 370.6 | 376.1 | 1.029 [0.996, 1.079] | 283.5 | 288.0 | 1.036 [0.995, 1.099] | -17756.2 | -14656.9 |
| n_vidx_d768_k10 | 382.2 | 384.5 | 1.005 [1.002, 1.006] | 300.4 | 301.9 | 1.004 [1.000, 1.005] | 70751.6 | 55016.1 |
| n_vidx_d768_k100 | 1180.6 | 1181.4 | 1.001 [1.000, 1.001] | 1098.8 | 1098.7 | 1.000 [1.000, 1.000] | 2871930.9 | 2851034.5 |

## Summary

IMPROVED 0, FASTER 0, SAME 4, UNRESOLVED 1, REGRESSION 0, SLOWER 0, PARITY-FAIL 0, PATH-FAIL 0, BUILD-SUSPECT 0, WEAK 8, INVALID 0, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (n_vidx_d128_k1, n_vidx_d128_k10, n_vidx_d128_k100, n_vidx_d128_k10_f64, n_vidx_d128_k10_filt, n_vidx_d768_k1, n_vidx_d768_k10) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: no control interval excludes 1.00

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (7 item(s); first: n_vidx_d128_k1: WEAK CI [0.753, 1.186] wider than 0.10 x median 0.954; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; n_vidx_d128_k10: WEAK CI [0.850, 1.129] wider than 0.10 x median 0.952; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; n_vidx_d128_k100: WEAK CI [0.671, 1.219] wider than 0.10 x median 1.111; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; n_vidx_d128_k10_f64: WEAK CI [0.855, 1.134] wider than 0.10 x median 0.953; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; n_vidx_d128_k10_filt: WEAK CI [0.936, 1.198] wider than 0.10 x median 1.065; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 7
