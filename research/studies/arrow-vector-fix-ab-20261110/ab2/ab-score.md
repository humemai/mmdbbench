# ab.py score: the vector-conversion fix tree (B, commit 9914e93) against the released 26.11.1 JVM wheel (A, Z), Arrow vertex loads, WAL matched both ways

Kept runs: 78 (rounds 0..12); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the fix is faster. Rule: README sections 5 to 9, amended by section 15 (amendment 1).

## Verdicts (B/A median [95% CI], clean pairs, A/A = Z/A)

| figure | role | A median s | B median s | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|
| j_e2_ar_off | gating | 0.899 | 0.225 | 0.234 [0.213, 0.254] | 12 | 0.997 [0.976, 1.049] | WIN |  |
| j_e2_ar_on | gating | 1.052 | 0.263 | 0.258 [0.230, 0.333] | 12 | 0.936 [0.852, 1.046] | WIN |  |
| j_g1_df_off | info | 1.037 | 0.747 | 0.686 [0.644, 0.790] | 12 | 1.050 [0.988, 1.158] | INFO |  |
| j_g1_df_on | info | 1.035 | 0.679 | 0.681 [0.624, 0.709] | 12 | 1.035 [0.880, 1.186] | INFO |  |
| j_l3d_ar_off | gating | 1.214 | 0.187 | 0.157 [0.149, 0.174] | 12 | 0.993 [0.963, 1.002] | WIN |  |
| j_l3d_ar_on | gating | 1.246 | 0.224 | 0.180 [0.175, 0.188] | 12 | 1.002 [0.972, 1.026] | WIN |  |
| j_sc_ar_off | gating | 0.313 | 0.105 | 0.341 [0.296, 0.356] | 12 | 0.987 [0.889, 1.034] | WIN |  |
| j_sc_ar_on | gating | 0.321 | 0.106 | 0.334 [0.302, 0.359] | 12 | 0.993 [0.870, 1.072] | WIN |  |

## WAL records (read in an untimed probe before the measured calls; route, commit, database flag, GraphBatch flag, observed WAL, with the bytes the engine wrote in the probe and in the measured phase, median of rounds >= 1)

| figure | A | B | A WAL bytes probe / measured | B WAL bytes probe / measured |
|---|---|---|---|---|
| j_e2_ar_off | graph_batch;use_wal=unset commit_every=unset False False off | insert_columns commit_every=10000 False na off | 0.000 / 0.000 | 0.000 / 0.000 |
| j_e2_ar_on | graph_batch;use_wal=unset commit_every=unset True True on | insert_columns commit_every=10000 True na on | 196716.0 / 34976944.0 | 196716.0 / 34976944.0 |
| j_g1_df_off | graph_batch;use_wal=unset commit_every=unset False False off | insert_columns commit_every=10000 False na off | 0.000 / 0.000 | 0.000 / 0.000 |
| j_g1_df_on | graph_batch;use_wal=unset commit_every=unset True True on | insert_columns commit_every=10000 True na on | 72612.0 / 10690628.0 | 72612.0 / 10690628.0 |
| j_l3d_ar_off | graph_batch;use_wal=unset commit_every=unset False False off | insert_columns commit_every=10000 False na off | 0.000 / 0.000 | 0.000 / 0.000 |
| j_l3d_ar_on | graph_batch;use_wal=unset commit_every=unset True True on | insert_columns commit_every=10000 True na on | 262276.0 / 49250406.0 | 262276.0 / 49250406.0 |
| j_sc_ar_off | graph_batch;use_wal=unset commit_every=unset False False off | insert_columns commit_every=10000 False na off | 0.000 / 0.000 | 0.000 / 0.000 |
| j_sc_ar_on | graph_batch;use_wal=unset commit_every=unset True True on | insert_columns commit_every=10000 True na on | 65596.0 / 6996080.0 | 65596.0 / 6996080.0 |

## Route records (the same untimed 500-row probe: core.convert_python_to_java calls, FloatVectors.Matrix constructions, dataframe._float32_matrix calls and takes; A and Z have no _float32_matrix; medians over all runs of the arm)

| figure | A convert / matrix | B convert / matrix | B f32 calls / taken |
|---|---|---|---|
| j_e2_ar_off | 0.000 / 0.000 | 0.000 / 1.000 | 1.000 / 1.000 |
| j_e2_ar_on | 0.000 / 0.000 | 0.000 / 1.000 | 1.000 / 1.000 |
| j_g1_df_off | 0.000 / 0.000 | 0.000 / 0.000 | 0.000 / 0.000 |
| j_g1_df_on | 0.000 / 0.000 | 0.000 / 0.000 | 0.000 / 0.000 |
| j_l3d_ar_off | 0.000 / 0.000 | 0.000 / 1.000 | 1.000 / 1.000 |
| j_l3d_ar_on | 0.000 / 0.000 | 0.000 / 1.000 | 1.000 / 1.000 |
| j_sc_ar_off | 0.000 / 0.000 | 0.000 / 0.000 | 0.000 / 0.000 |
| j_sc_ar_on | 0.000 / 0.000 | 0.000 / 0.000 | 0.000 / 0.000 |

## Resource profile (INFO): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per loaded row and the JVM heap committed at the end (medians over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/row | B anon B/row | A JVM heap committed MiB | B JVM heap committed MiB | A JVM heap used MiB | B JVM heap used MiB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| j_e2_ar_off | 552.2 | 565.7 | 1.026 [0.964, 1.115] (12 pairs) | 392.4 | 419.6 | 1.078 [0.981, 1.218] (12 pairs) | 839.4 | 678.8 | 220.0 | 304.0 | 126.7 | 167.8 |
| j_e2_ar_on | 513.1 | 595.0 | 1.125 [1.004, 1.197] (12 pairs) | 365.1 | 461.8 | 1.217 [0.946, 1.391] (12 pairs) | 414.6 | 997.2 | 208.0 | 304.0 | 108.1 | 156.8 |
| j_g1_df_off | 478.0 | 443.7 | 0.952 [0.854, 1.024] (12 pairs) | 335.8 | 325.5 | 0.951 [0.849, 1.116] (12 pairs) | 752.5 | 1432.6 | 284.0 | 272.0 | 88.8 | 76.6 |
| j_g1_df_on | 499.2 | 421.5 | 0.843 [0.804, 0.987] (12 pairs) | 360.6 | 333.8 | 0.912 [0.787, 1.175] (12 pairs) | 1235.4 | 1494.6 | 244.0 | 272.0 | 68.7 | 81.8 |
| j_l3d_ar_off | 545.6 | 801.5 | 1.420 [1.353, 1.485] (12 pairs) | 462.3 | 718.6 | 1.487 [1.413, 1.566] (12 pairs) | 101.4 | 1638.3 | 296.0 | 524.0 | 161.6 | 276.8 |
| j_l3d_ar_on | 574.8 | 795.5 | 1.323 [1.277, 1.447] (12 pairs) | 491.8 | 710.3 | 1.379 [1.322, 1.519] (12 pairs) | 356.2 | 1523.9 | 376.0 | 584.0 | 164.4 | 329.9 |
| j_sc_ar_off | 731.0 | 880.0 | 1.200 [1.131, 1.345] (12 pairs) | 647.8 | 780.2 | 1.213 [1.060, 1.307] (12 pairs) | 10.7 | 0.1 | 460.0 | 584.0 | 256.1 | 340.1 |
| j_sc_ar_on | 878.5 | 891.2 | 1.005 [0.912, 1.223] (12 pairs) | 796.2 | 788.3 | 1.003 [0.899, 1.246] (12 pairs) | 972.6 | 0.5 | 600.0 | 592.0 | 295.3 | 412.0 |

## Decision table (README section 8): speed (e2 and l3d decide; closed = NO-CHANGE or WIN, open = REGRESSION, partial = GRAY, undecided = WEAK, INVALID, ERR or missing)

| shape | WAL on both B/A | WAL off both B/A | outcome |
|---|---|---|---|
| e2 | 0.258 [0.230, 0.333] WIN | 0.234 [0.213, 0.254] WIN | CLOSED in both regimes |
| l3d | 0.180 [0.175, 0.188] WIN | 0.157 [0.149, 0.174] WIN | CLOSED in both regimes |
| sc | 0.334 [0.302, 0.359] WIN | 0.341 [0.296, 0.356] WIN | CLOSED in both regimes |

**Decision (e2 and l3d, WAL on and off): FIX CONFIRMED: e2 and l3d are closed in both WAL regimes; ship it in post2.**

Control sc (non-vector, probe role gating, not part of the decision): WAL on closed, WAL off closed. g1 is INFO.

## REFERENCE: the matched-durability probe's own B/A for the same units (a DIFFERENT study: B was the post1 candidate-4 JVM wheel, another day, its own A/A; read from reference/probe-ab-score.md by script; NO cross-study claim is made from this table)

| figure | probe B/A [CI] (pairs) | probe verdict | this study B/A [CI] (pairs) | this study verdict |
|---|---|---|---|---|
| j_e2_ar_off | 1.697 [1.415, 1.727] (11) | WEAK | 0.234 [0.213, 0.254] (12) | WIN |
| j_e2_ar_on | 1.324 [1.305, 1.580] (13) | WEAK | 0.258 [0.230, 0.333] (12) | WIN |
| j_g1_df_off | 0.673 [0.611, 0.704] (11) | INFO | 0.686 [0.644, 0.790] (12) | INFO |
| j_g1_df_on | 0.671 [0.566, 0.835] (13) | INFO | 0.681 [0.624, 0.709] (12) | INFO |
| j_l3d_ar_off | 1.386 [1.346, 1.423] (11) | REGRESSION | 0.157 [0.149, 0.174] (12) | WIN |
| j_l3d_ar_on | 1.338 [1.315, 1.384] (13) | REGRESSION | 0.180 [0.175, 0.188] (12) | WIN |
| j_sc_ar_off | 0.335 [0.316, 0.352] (11) | WEAK | 0.341 [0.296, 0.356] (12) | WIN |
| j_sc_ar_on | 0.350 [0.329, 0.443] (13) | WEAK | 0.334 [0.302, 0.359] (12) | WIN |

## Decision table: memory (INFO; equal = CI inside [0.90, 1.10], higher = lower end above 1.10, lower = upper end below 0.90, open = otherwise; the probe's REFERENCE peak and RssAnon B/A of the same cell beside it, a different study)

| shape | regime | peak RSS B/A [CI] | peak | RssAnon B/A [CI] | anon | probe REFERENCE peak B/A | probe REFERENCE anon B/A |
|---|---|---|---|---|---|---|---|
| e2 | on | 1.125 [1.004, 1.197] (12 pairs) | open | 1.217 [0.946, 1.391] (12 pairs) | open | 1.221 [1.081, 1.247] (13 pairs) | 1.358 [1.142, 1.391] (13 pairs) |
| e2 | off | 1.026 [0.964, 1.115] (12 pairs) | open | 1.078 [0.981, 1.218] (12 pairs) | open | 1.156 [0.988, 1.249] (11 pairs) | 1.280 [1.019, 1.365] (11 pairs) |
| l3d | on | 1.323 [1.277, 1.447] (12 pairs) | higher | 1.379 [1.322, 1.519] (12 pairs) | higher | 1.413 [1.328, 1.461] (13 pairs) | 1.484 [1.374, 1.532] (13 pairs) |
| l3d | off | 1.420 [1.353, 1.485] (12 pairs) | higher | 1.487 [1.413, 1.566] (12 pairs) | higher | 1.357 [1.284, 1.476] (11 pairs) | 1.412 [1.333, 1.487] (11 pairs) |
| sc | on | 1.005 [0.912, 1.223] (12 pairs) | open | 1.003 [0.899, 1.246] (12 pairs) | open | 1.115 [1.091, 1.211] (13 pairs) | 1.126 [1.098, 1.232] (13 pairs) |
| sc | off | 1.200 [1.131, 1.345] (12 pairs) | higher | 1.213 [1.060, 1.307] (12 pairs) | open | 1.148 [1.085, 1.337] (11 pairs) | 1.168 [1.091, 1.385] (11 pairs) |

## Summary

WIN 6, NO-CHANGE 0, REGRESSION 0, GRAY 0, WEAK 0, INVALID 0, CONFOUNDED 0, ERR 0, INFO 2.

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: ok (every gating figure has a verdict that is not WEAK or INVALID).**
ok
