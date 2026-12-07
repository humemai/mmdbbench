# ab.py score: the vector-conversion fix tree (B, commit 9914e93) against the released 26.11.1 JVM wheel (A, Z), Arrow vertex loads, WAL matched both ways

Kept runs: 150 (rounds 0..24); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the fix is faster. Rule: README sections 5 to 9.

## Verdicts (B/A median [95% CI], clean pairs, A/A = Z/A)

| figure | role | A median s | B median s | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|
| j_e2_ar_off | gating | 0.934 | 0.236 | 0.248 [0.203, 0.292] | 20 | 1.044 [0.980, 1.189] | WEAK | CI [0.203, 0.292] wider than 0.10 x median 0.248; A/A has 22 clean pairs or a CI wider than 0.10 x its median |
| j_e2_ar_on | gating | 1.084 | 0.282 | 0.294 [0.245, 0.320] | 20 | 1.025 [0.911, 1.093] | WEAK | CI [0.245, 0.320] wider than 0.10 x median 0.294; A/A has 21 clean pairs or a CI wider than 0.10 x its median |
| j_g1_df_off | info | 1.038 | 0.706 | 0.674 [0.630, 0.710] | 20 | 1.009 [0.936, 1.077] | INFO |  |
| j_g1_df_on | info | 1.035 | 0.766 | 0.720 [0.666, 0.772] | 20 | 1.041 [0.982, 1.063] | INFO |  |
| j_l3d_ar_off | gating | 1.221 | 0.192 | 0.154 [0.150, 0.163] | 20 | 1.003 [0.998, 1.022] | WIN |  |
| j_l3d_ar_on | gating | 1.271 | 0.210 | 0.168 [0.157, 0.174] | 20 | 1.003 [0.993, 1.019] | INVALID | WAL regime on not in force or the fix route not taken in 9 run(s); first: arm A round 3: measured WAL bytes -37525463 (regime on) |
| j_sc_ar_off | gating | 0.312 | 0.116 | 0.347 [0.325, 0.375] | 20 | 0.995 [0.972, 1.010] | WEAK | CI [0.325, 0.375] wider than 0.10 x median 0.347 |
| j_sc_ar_on | gating | 0.321 | 0.122 | 0.374 [0.342, 0.403] | 20 | 1.002 [0.971, 1.053] | WEAK | CI [0.342, 0.403] wider than 0.10 x median 0.374 |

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
| j_e2_ar_off | 556.0 | 553.3 | 1.043 [0.933, 1.095] (20 pairs) | 403.3 | 399.9 | 1.049 [0.921, 1.188] (20 pairs) | 851.6 | 592.9 | 220.0 | 288.0 | 121.5 | 143.6 |
| j_e2_ar_on | 510.5 | 573.6 | 1.095 [0.966, 1.170] (20 pairs) | 359.9 | 435.9 | 1.170 [0.965, 1.269] (20 pairs) | 377.3 | 801.2 | 228.0 | 288.0 | 108.2 | 138.0 |
| j_g1_df_off | 489.6 | 415.6 | 0.869 [0.820, 0.939] (20 pairs) | 382.8 | 327.8 | 0.922 [0.841, 1.089] (20 pairs) | 1487.0 | 1447.9 | 280.0 | 272.0 | 96.7 | 82.5 |
| j_g1_df_on | 503.7 | 437.6 | 0.878 [0.832, 0.907] (20 pairs) | 367.9 | 334.4 | 0.867 [0.766, 0.984] (20 pairs) | 1235.9 | 1509.5 | 284.0 | 272.0 | 78.7 | 79.9 |
| j_l3d_ar_off | 549.5 | 784.1 | 1.387 [1.326, 1.460] (20 pairs) | 467.2 | 699.8 | 1.448 [1.377, 1.535] (20 pairs) | 100.4 | 1403.6 | 296.0 | 548.0 | 161.7 | 299.9 |
| j_l3d_ar_on | 577.8 | 751.5 | 1.273 [1.237, 1.341] (20 pairs) | 495.1 | 664.6 | 1.314 [1.282, 1.395] (20 pairs) | 415.2 | 1369.0 | 320.0 | 560.0 | 164.2 | 308.0 |
| j_sc_ar_off | 740.2 | 895.8 | 1.255 [1.176, 1.272] (20 pairs) | 657.8 | 811.5 | 1.285 [1.182, 1.305] (20 pairs) | 6.2 | 59.8 | 444.0 | 644.0 | 265.4 | 327.4 |
| j_sc_ar_on | 846.2 | 904.3 | 1.074 [0.975, 1.210] (20 pairs) | 763.4 | 809.7 | 1.012 [0.944, 1.174] (20 pairs) | 828.0 | 0.3 | 560.0 | 612.0 | 295.9 | 291.7 |

## Decision table (README section 8): speed (e2 and l3d decide; closed = NO-CHANGE or WIN, open = REGRESSION, partial = GRAY, undecided = WEAK, INVALID, ERR or missing)

| shape | WAL on both B/A | WAL off both B/A | outcome |
|---|---|---|---|
| e2 | 0.294 [0.245, 0.320] WEAK | 0.248 [0.203, 0.292] WEAK | NOT DECIDED: a matched cell is WEAK, INVALID, ERR or missing; rerun, report nothing |
| l3d | 0.168 [0.157, 0.174] INVALID | 0.154 [0.150, 0.163] WIN | NOT DECIDED: a matched cell is WEAK, INVALID, ERR or missing; rerun, report nothing |
| sc | 0.374 [0.342, 0.403] WEAK | 0.347 [0.325, 0.375] WEAK | NOT DECIDED: a matched cell is WEAK, INVALID, ERR or missing; rerun, report nothing |

**Decision (e2 and l3d, WAL on and off): NOT DECIDED (a gating cell of e2 or l3d is WEAK, INVALID, ERR or missing): rerun, report nothing.**

Control sc (non-vector, probe role gating, not part of the decision): WAL on undecided, WAL off undecided. g1 is INFO.

## REFERENCE: the matched-durability probe's own B/A for the same units (a DIFFERENT study: B was the post1 candidate-4 JVM wheel, another day, its own A/A; read from reference/probe-ab-score.md by script; NO cross-study claim is made from this table)

| figure | probe B/A [CI] (pairs) | probe verdict | this study B/A [CI] (pairs) | this study verdict |
|---|---|---|---|---|
| j_e2_ar_off | 1.697 [1.415, 1.727] (11) | WEAK | 0.248 [0.203, 0.292] (20) | WEAK |
| j_e2_ar_on | 1.324 [1.305, 1.580] (13) | WEAK | 0.294 [0.245, 0.320] (20) | WEAK |
| j_g1_df_off | 0.673 [0.611, 0.704] (11) | INFO | 0.674 [0.630, 0.710] (20) | INFO |
| j_g1_df_on | 0.671 [0.566, 0.835] (13) | INFO | 0.720 [0.666, 0.772] (20) | INFO |
| j_l3d_ar_off | 1.386 [1.346, 1.423] (11) | REGRESSION | 0.154 [0.150, 0.163] (20) | WIN |
| j_l3d_ar_on | 1.338 [1.315, 1.384] (13) | REGRESSION | 0.168 [0.157, 0.174] (20) | INVALID |
| j_sc_ar_off | 0.335 [0.316, 0.352] (11) | WEAK | 0.347 [0.325, 0.375] (20) | WEAK |
| j_sc_ar_on | 0.350 [0.329, 0.443] (13) | WEAK | 0.374 [0.342, 0.403] (20) | WEAK |

## Decision table: memory (INFO; equal = CI inside [0.90, 1.10], higher = lower end above 1.10, lower = upper end below 0.90, open = otherwise; the probe's REFERENCE peak and RssAnon B/A of the same cell beside it, a different study)

| shape | regime | peak RSS B/A [CI] | peak | RssAnon B/A [CI] | anon | probe REFERENCE peak B/A | probe REFERENCE anon B/A |
|---|---|---|---|---|---|---|---|
| e2 | on | 1.095 [0.966, 1.170] (20 pairs) | open | 1.170 [0.965, 1.269] (20 pairs) | open | 1.221 [1.081, 1.247] (13 pairs) | 1.358 [1.142, 1.391] (13 pairs) |
| e2 | off | 1.043 [0.933, 1.095] (20 pairs) | equal | 1.049 [0.921, 1.188] (20 pairs) | open | 1.156 [0.988, 1.249] (11 pairs) | 1.280 [1.019, 1.365] (11 pairs) |
| l3d | on | 1.273 [1.237, 1.341] (20 pairs) | higher | 1.314 [1.282, 1.395] (20 pairs) | higher | 1.413 [1.328, 1.461] (13 pairs) | 1.484 [1.374, 1.532] (13 pairs) |
| l3d | off | 1.387 [1.326, 1.460] (20 pairs) | higher | 1.448 [1.377, 1.535] (20 pairs) | higher | 1.357 [1.284, 1.476] (11 pairs) | 1.412 [1.333, 1.487] (11 pairs) |
| sc | on | 1.074 [0.975, 1.210] (20 pairs) | open | 1.012 [0.944, 1.174] (20 pairs) | open | 1.115 [1.091, 1.211] (13 pairs) | 1.126 [1.098, 1.232] (13 pairs) |
| sc | off | 1.255 [1.176, 1.272] (20 pairs) | higher | 1.285 [1.182, 1.305] (20 pairs) | higher | 1.148 [1.085, 1.337] (11 pairs) | 1.168 [1.091, 1.385] (11 pairs) |

## Summary

WIN 1, NO-CHANGE 0, REGRESSION 0, GRAY 0, WEAK 4, INVALID 1, CONFOUNDED 0, ERR 0, INFO 2.

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (5 item(s); first: j_e2_ar_off: WEAK CI [0.203, 0.292] wider than 0.10 x median 0.248; A/A has 22 clean pairs or a CI wider than 0.10 x its median; j_e2_ar_on: WEAK CI [0.245, 0.320] wider than 0.10 x median 0.294; A/A has 21 clean pairs or a CI wider than 0.10 x its median; j_l3d_ar_on: INVALID WAL regime on not in force or the fix route not taken in 9 run(s); first: arm A round 3: measured WAL bytes -37525463 (regime on); j_sc_ar_off: WEAK CI [0.325, 0.375] wider than 0.10 x median 0.347; j_sc_ar_on: WEAK CI [0.342, 0.403] wider than 0.10 x median 0.374), not reportable until rerun.**
WEAK 5
