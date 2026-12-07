# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 126 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1:unknown

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_l2_create_vertices | guard | GUARD | 20.887 | 22.142 | 22.441 | 1.082 [0.707, 1.219] | 9 | 1.003 [0.815, 1.289] | WEAK | 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_delete | guard | GUARD | 623.8 | 671.0 | 667.4 | 1.027 [0.901, 1.181] | 9 | 1.047 [0.894, 1.190] | WEAK | 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_load_total | guard | GUARD | 7.164 | 7.172 | 7.057 | 0.900 [0.858, 1.217] | 9 | 1.006 [0.983, 1.132] | WEAK | 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_new_edges | guard | GUARD | 2.584 | 2.590 | 2.557 | 1.045 [0.859, 1.248] | 9 | 0.953 [0.906, 1.019] | WEAK | 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_hop1 | guard | GUARD | 168.6 | 157.2 | 170.2 | 0.909 [0.493, 1.597] | 9 | 0.923 [0.627, 1.657] | WEAK | 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_point | guard | GUARD | 64.010 | 68.865 | 57.384 | 1.067 [0.970, 1.318] | 9 | 1.064 [0.837, 1.157] | WEAK | 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_update | guard | GUARD | 152.0 | 148.0 | 161.4 | 1.056 [0.864, 1.230] | 9 | 0.972 [0.836, 1.565] | WEAK | 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_write | guard | GUARD | 706.2 | 686.8 | 684.1 | 1.004 [0.863, 1.115] | 9 | 0.986 [0.832, 1.040] | WEAK | 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_ctl_gb_10k | control | control of #396 | 1.469 | 1.413 | 1.486 | 0.926 [0.759, 1.009] | 14 | 0.984 [0.746, 1.035] | WEAK | CI [0.759, 1.009] wider than 0.10 x median 0.926 |
| j_ne_np_1 | target | #396 | 411.2 | 395.0 | 415.6 | 0.967 [0.847, 1.117] | 14 | 1.023 [0.893, 1.185] | WEAK | CI [0.847, 1.117] wider than 0.10 x median 0.967; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_np_100 | target | #396 | 35.031 | 26.209 | 33.879 | 0.754 [0.712, 0.787] | 14 | 1.004 [0.981, 1.084] | WEAK | A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_np_10k | target | #396 | 23.044 | 15.405 | 22.018 | 0.654 [0.628, 0.700] | 14 | 0.942 [0.872, 1.057] | WEAK | CI [0.628, 0.700] wider than 0.10 x median 0.654; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_p3_1 | target | #396 | 271.1 | 263.3 | 230.8 | 0.891 [0.842, 1.110] | 14 | 0.878 [0.698, 0.946] | WEAK | CI [0.842, 1.110] wider than 0.10 x median 0.891; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_p3_100 | target | #396 | 29.047 | 23.404 | 30.133 | 0.802 [0.712, 0.876] | 14 | 1.000 [0.918, 1.054] | WEAK | CI [0.712, 0.876] wider than 0.10 x median 0.802; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ne_p3_10k | target | #396 | 24.317 | 17.097 | 24.216 | 0.691 [0.627, 0.783] | 14 | 1.025 [0.954, 1.069] | WEAK | CI [0.627, 0.783] wider than 0.10 x median 0.691; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |

## Parity (decoded values and stored values, A and Z against B; the digest is of the text in the run files)

| figure | A and Z | B |
|---|---|---|
| j_l2_create_vertices | ok 78c9d05449b3c59d | ok 78c9d05449b3c59d |
| j_l2_delete | ok 440d7f9e98bf9293 | ok 440d7f9e98bf9293 |
| j_l2_load_total | ok 2c9607d8806f1d91 | ok 2c9607d8806f1d91 |
| j_l2_new_edges | ok b136347f09ff3467 | ok b136347f09ff3467 |
| j_l2_read_hop1 | ok 5a1674acb262f56b | ok 5a1674acb262f56b |
| j_l2_read_point | ok 5a1674acb262f56b | ok 5a1674acb262f56b |
| j_l2_update | ok 8601a040e67faf9a | ok 8601a040e67faf9a |
| j_l2_write | ok 5910b0e883a62dcb | ok 5910b0e883a62dcb |
| j_ne_ctl_gb_10k | ok 9f3d6fad3655e211 | ok 9f3d6fad3655e211 |
| j_ne_np_1 | ok 9e53aa1557de494c | ok 9e53aa1557de494c |
| j_ne_np_100 | ok 25fc5971d2faa903 | ok 25fc5971d2faa903 |
| j_ne_np_10k | ok a2aee467d417cec2 | ok a2aee467d417cec2 |
| j_ne_p3_1 | ok 1f7165b5cdc2a4fa | ok 1f7165b5cdc2a4fa |
| j_ne_p3_100 | ok d65504be29dcde91 | ok d65504be29dcde91 |
| j_ne_p3_10k | ok 3bbc0e22145901cb | ok 3bbc0e22145901cb |

## Claims by PR (an improvement may be claimed only on a figure named IMPROVED; nothing here is about the paper's cells)

| PR | IMPROVED (claim allowed) | not IMPROVED (no claim) |
|---|---|---|
| #396 | - | j_ne_np_1 (WEAK), j_ne_np_100 (WEAK), j_ne_np_10k (WEAK), j_ne_p3_1 (WEAK), j_ne_p3_100 (WEAK), j_ne_p3_10k (WEAK) |
| GUARD | - | j_l2_create_vertices (WEAK), j_l2_new_edges (WEAK), j_l2_load_total (WEAK), j_l2_write (WEAK), j_l2_update (WEAK), j_l2_delete (WEAK), j_l2_read_point (WEAK), j_l2_read_hop1 (WEAK) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| j_l2_create_vertices | 271.5 | 264.2 | 0.996 [0.891, 1.075] | 225.3 | 215.8 | 0.931 [0.869, 1.093] | 5204.0 | 3889.8 |
| j_l2_delete | 744.1 | 701.4 | 1.087 [0.612, 1.494] | 696.4 | 637.9 | 1.093 [0.583, 1.905] | 134901.8 | 172068.9 |
| j_l2_load_total | 446.8 | 444.4 | 0.987 [0.835, 1.217] | 393.5 | 386.7 | 1.022 [0.816, 1.166] | 512.3 | 532.4 |
| j_l2_new_edges | 367.2 | 327.6 | 0.881 [0.802, 1.138] | 320.3 | 280.9 | 0.940 [0.775, 1.163] | 914.8 | 723.4 |
| j_l2_read_hop1 | 711.5 | 533.1 | 1.060 [0.682, 1.588] | 556.5 | 410.1 | 1.085 [0.527, 1.780] | 917.5 | 954.4 |
| j_l2_read_point | 744.4 | 688.0 | 1.087 [0.605, 1.712] | 696.8 | 626.2 | 1.086 [0.576, 1.629] | 303.1 | 266.2 |
| j_l2_update | 496.3 | 463.8 | 1.023 [0.814, 1.357] | 415.4 | 357.2 | 1.001 [0.782, 1.071] | 780.3 | 215.0 |
| j_l2_write | 604.6 | 604.6 | 0.740 [0.628, 1.024] | 486.5 | 390.0 | 1.026 [0.600, 1.405] | 31293.4 | 16228.4 |
| j_ne_ctl_gb_10k | 334.5 | 358.1 | 1.048 [0.846, 1.325] | 280.2 | 270.7 | 1.020 [0.822, 1.386] | 31.7 | 30.3 |
| j_ne_np_1 | 357.7 | 372.8 | 1.008 [0.986, 1.047] | 308.9 | 313.0 | 1.010 [0.917, 1.057] | 163940.4 | 166580.2 |
| j_ne_np_100 | 349.6 | 330.0 | 0.992 [0.832, 1.054] | 190.3 | 201.4 | 0.933 [0.639, 1.155] | 377.9 | 123.3 |
| j_ne_np_10k | 343.8 | 357.3 | 1.041 [0.836, 1.146] | 237.8 | 267.3 | 1.178 [0.961, 1.254] | 1122.9 | 2264.1 |
| j_ne_p3_1 | 404.9 | 421.8 | 1.066 [0.991, 1.132] | 357.1 | 353.9 | 1.013 [0.834, 1.152] | 106960.9 | 23791.6 |
| j_ne_p3_100 | 366.9 | 404.1 | 1.057 [0.936, 1.278] | 230.4 | 230.5 | 1.023 [0.745, 1.160] | 8.8 | -212.0 |
| j_ne_p3_10k | 360.4 | 361.0 | 0.974 [0.892, 1.205] | 285.7 | 296.3 | 1.039 [0.831, 1.288] | 1348.2 | 1953.0 |

## Summary

IMPROVED 0, FASTER 0, SAME 0, UNRESOLVED 0, REGRESSION 0, SLOWER 0, PARITY-FAIL 0, PATH-FAIL 0, BUILD-SUSPECT 0, WEAK 15, INVALID 0, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (j_l2_create_vertices, j_l2_delete, j_l2_load_total, j_l2_new_edges, j_l2_read_hop1, j_l2_read_point, j_l2_update, j_l2_write, j_ne_np_1, j_ne_np_100, j_ne_np_10k, j_ne_p3_1, j_ne_p3_100, j_ne_p3_10k) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: no control interval excludes 1.00

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (14 item(s); first: j_l2_create_vertices: WEAK 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_l2_delete: WEAK 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_l2_load_total: WEAK 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_l2_new_edges: WEAK 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_l2_read_hop1: WEAK 9 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 14
