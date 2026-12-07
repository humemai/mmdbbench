# ab.py score: matched durability, the released 26.11.1 JVM wheel (A, Z) against the post1 candidate-4 JVM wheel (B), Arrow vertex loads

Kept runs: 120 (rounds 0..14); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster. Rule: README sections 5 to 9.

## Verdicts (B/A median [95% CI], clean pairs, A/A = Z/A)

| figure | role | A median s | B median s | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|
| j_e2_ar_asis | anchor | 0.922 | 1.460 | 1.576 [1.349, 1.777] | 12 | - | DURABILITY-CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'True', 'False', 'off')] B [('insert_columns', 'commit_every=10000', 'True', 'na', 'on')] |
| j_e2_ar_off | gating | 0.884 | 1.478 | 1.697 [1.415, 1.727] | 11 | 1.032 [0.993, 1.305] | WEAK | CI [1.415, 1.727] wider than 0.10 x median 1.697; A/A has 12 clean pairs or a CI wider than 0.10 x its median |
| j_e2_ar_on | gating | 1.042 | 1.455 | 1.324 [1.305, 1.580] | 13 | 0.964 [0.791, 1.069] | WEAK | CI [1.305, 1.580] wider than 0.10 x median 1.324; A/A has 14 clean pairs or a CI wider than 0.10 x its median |
| j_g1_df_asis | info | 0.998 | 0.704 | 0.693 [0.632, 0.775] | 12 | - | INFO |  |
| j_g1_df_off | info | 1.057 | 0.702 | 0.673 [0.611, 0.704] | 11 | 0.962 [0.883, 1.073] | INFO |  |
| j_g1_df_on | info | 1.021 | 0.684 | 0.671 [0.566, 0.835] | 13 | 1.018 [0.823, 1.138] | INFO |  |
| j_l3d_ar_asis | anchor | 1.219 | 1.732 | 1.433 [1.402, 1.466] | 12 | - | DURABILITY-CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'True', 'False', 'off')] B [('insert_columns', 'commit_every=10000', 'True', 'na', 'on')] |
| j_l3d_ar_off | gating | 1.221 | 1.674 | 1.386 [1.346, 1.423] | 11 | 1.008 [0.991, 1.018] | REGRESSION |  |
| j_l3d_ar_on | gating | 1.275 | 1.702 | 1.338 [1.315, 1.384] | 13 | 0.987 [0.953, 1.021] | REGRESSION |  |
| j_sc_ar_asis | anchor | 0.313 | 0.109 | 0.355 [0.308, 0.415] | 12 | - | DURABILITY-CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'True', 'False', 'off')] B [('insert_columns', 'commit_every=10000', 'True', 'na', 'on')] |
| j_sc_ar_off | gating | 0.313 | 0.112 | 0.335 [0.316, 0.352] | 11 | 0.979 [0.906, 1.149] | WEAK | CI [0.316, 0.352] wider than 0.10 x median 0.335; A/A has 12 clean pairs or a CI wider than 0.10 x its median |
| j_sc_ar_on | gating | 0.313 | 0.114 | 0.350 [0.329, 0.443] | 13 | 1.021 [0.984, 1.154] | WEAK | CI [0.329, 0.443] wider than 0.10 x median 0.350; A/A has 14 clean pairs or a CI wider than 0.10 x its median |

## WAL cost of each route (INFO, same arm in two units, paired by round: below 1.00 = the first named condition is faster)

| shape | A with WAL on / A as shipped | B with WAL off / B as shipped |
|---|---|---|
| e2 | 1.018 [0.978, 1.286] (13 pairs) | 0.995 [0.964, 1.049] (10 pairs) |
| l3d | 1.047 [1.035, 1.071] (13 pairs) | 0.961 [0.939, 1.004] (10 pairs) |
| sc | 0.947 [0.888, 1.006] (13 pairs) | 0.956 [0.852, 1.024] (10 pairs) |

## WAL records (read in an untimed probe before the measured calls; route, commit, database flag, GraphBatch flag, observed WAL, with the bytes the engine wrote in the probe and in the measured phase, median of rounds >= 1)

| figure | A | B | A WAL bytes probe / measured | B WAL bytes probe / measured |
|---|---|---|---|---|
| j_e2_ar_asis | graph_batch;use_wal=unset commit_every=unset True False off | insert_columns commit_every=10000 True na on | 0.000 / 0.000 | 196716.0 / 34976944.0 |
| j_e2_ar_off | graph_batch;use_wal=unset commit_every=unset False False off | insert_columns commit_every=10000 False na off | 0.000 / 0.000 | 0.000 / 0.000 |
| j_e2_ar_on | graph_batch;use_wal=unset commit_every=unset True True on | insert_columns commit_every=10000 True na on | 196716.0 / 34976944.0 | 196716.0 / 34976944.0 |
| j_g1_df_asis | graph_batch;use_wal=unset commit_every=unset True False off | insert_columns commit_every=10000 True na on | 0.000 / 0.000 | 72612.0 / 10690628.0 |
| j_g1_df_off | graph_batch;use_wal=unset commit_every=unset False False off | insert_columns commit_every=10000 False na off | 0.000 / 0.000 | 0.000 / 0.000 |
| j_g1_df_on | graph_batch;use_wal=unset commit_every=unset True True on | insert_columns commit_every=10000 True na on | 72612.0 / 10690628.0 | 72612.0 / 10690628.0 |
| j_l3d_ar_asis | graph_batch;use_wal=unset commit_every=unset True False off | insert_columns commit_every=10000 True na on | 0.000 / 0.000 | 262276.0 / 49250406.0 |
| j_l3d_ar_off | graph_batch;use_wal=unset commit_every=unset False False off | insert_columns commit_every=10000 False na off | 0.000 / 0.000 | 0.000 / 0.000 |
| j_l3d_ar_on | graph_batch;use_wal=unset commit_every=unset True True on | insert_columns commit_every=10000 True na on | 262276.0 / 49250406.0 | 262276.0 / 49250406.0 |
| j_sc_ar_asis | graph_batch;use_wal=unset commit_every=unset True False off | insert_columns commit_every=10000 True na on | 0.000 / 0.000 | 65596.0 / 6996080.0 |
| j_sc_ar_off | graph_batch;use_wal=unset commit_every=unset False False off | insert_columns commit_every=10000 False na off | 0.000 / 0.000 | 0.000 / 0.000 |
| j_sc_ar_on | graph_batch;use_wal=unset commit_every=unset True True on | insert_columns commit_every=10000 True na on | 65596.0 / 6996080.0 | 65596.0 / 6996080.0 |

## Resource profile (INFO): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per loaded row and the JVM heap committed at the end (medians over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/row | B anon B/row | A JVM heap committed MiB | B JVM heap committed MiB | A JVM heap used MiB | B JVM heap used MiB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| j_e2_ar_asis | 576.5 | 664.1 | 1.206 [1.110, 1.300] (12 pairs) | 430.4 | 532.8 | 1.276 [1.193, 1.521] (12 pairs) | 1061.5 | 1968.1 | 268.0 | 396.0 | 141.8 | 176.3 |
| j_e2_ar_off | 572.6 | 634.4 | 1.156 [0.988, 1.249] (11 pairs) | 410.7 | 491.7 | 1.280 [1.019, 1.365] (11 pairs) | 841.3 | 1384.9 | 244.0 | 344.0 | 131.4 | 188.8 |
| j_e2_ar_on | 541.0 | 627.4 | 1.221 [1.081, 1.247] (13 pairs) | 400.3 | 495.9 | 1.358 [1.142, 1.391] (13 pairs) | 754.3 | 1310.4 | 240.0 | 320.0 | 120.0 | 161.9 |
| j_g1_df_asis | 494.5 | 421.0 | 0.901 [0.826, 0.944] (12 pairs) | 357.1 | 334.5 | 0.920 [0.784, 1.215] (12 pairs) | 1109.0 | 1500.8 | 304.0 | 272.0 | 91.4 | 77.4 |
| j_g1_df_off | 498.1 | 419.7 | 0.849 [0.803, 0.943] (11 pairs) | 341.8 | 327.8 | 0.927 [0.818, 1.217] (11 pairs) | 1031.7 | 1432.0 | 288.0 | 272.0 | 70.6 | 83.7 |
| j_g1_df_on | 470.1 | 417.0 | 0.951 [0.841, 1.040] (13 pairs) | 301.4 | 332.8 | 1.030 [0.816, 1.194] (13 pairs) | 655.8 | 1483.1 | 136.0 | 272.0 | 73.3 | 78.3 |
| j_l3d_ar_asis | 560.9 | 858.5 | 1.518 [1.374, 1.684] (12 pairs) | 479.8 | 776.5 | 1.608 [1.434, 1.798] (12 pairs) | 136.5 | 3116.6 | 296.0 | 588.0 | 161.9 | 340.9 |
| j_l3d_ar_off | 577.6 | 809.5 | 1.357 [1.284, 1.476] (11 pairs) | 497.1 | 723.8 | 1.412 [1.333, 1.487] (11 pairs) | 87.0 | 2267.1 | 296.0 | 516.0 | 161.7 | 268.9 |
| j_l3d_ar_on | 575.0 | 812.3 | 1.413 [1.328, 1.461] (13 pairs) | 494.3 | 730.3 | 1.484 [1.374, 1.532] (13 pairs) | 253.3 | 2213.2 | 348.0 | 540.0 | 164.3 | 313.4 |
| j_sc_ar_asis | 740.9 | 966.4 | 1.314 [1.217, 1.403] (12 pairs) | 660.5 | 884.5 | 1.350 [1.240, 1.451] (12 pairs) | 31.1 | 0.1 | 456.0 | 700.0 | 263.7 | 397.3 |
| j_sc_ar_off | 730.4 | 832.0 | 1.148 [1.085, 1.337] (11 pairs) | 650.1 | 749.5 | 1.168 [1.091, 1.385] (11 pairs) | 14.6 | 0.1 | 436.0 | 536.0 | 284.1 | 313.5 |
| j_sc_ar_on | 811.8 | 954.9 | 1.115 [1.091, 1.211] (13 pairs) | 731.5 | 873.1 | 1.126 [1.098, 1.232] (13 pairs) | 252.3 | 0.8 | 508.0 | 776.0 | 289.8 | 394.4 |

## Decision table (README section 9): speed

| shape | as shipped B/A (anchor) | WAL on both B/A | WAL off both B/A | share of the as-shipped gap explained by the WAL (on) | outcome |
|---|---|---|---|---|---|
| e2 | 1.576 [1.349, 1.777] CONFOUNDED | 1.324 [1.305, 1.580] WEAK | 1.697 [1.415, 1.727] WEAK | 0.38 | NOT DECIDED: a matched cell is WEAK, INVALID or missing; rerun before any reading |
| l3d | 1.433 [1.402, 1.466] CONFOUNDED | 1.338 [1.315, 1.384] REGRESSION | 1.386 [1.346, 1.423] REGRESSION | 0.19 | GLUE: the gap stays with the WAL matched both ways; the Arrow-to-columns conversion is a fix target |
| sc | 0.355 [0.308, 0.415] CONFOUNDED | 0.350 [0.329, 0.443] WEAK | 0.335 [0.316, 0.352] WEAK | - | NOT DECIDED: a matched cell is WEAK, INVALID or missing; rerun before any reading |

Scalar against vector: NOT DECIDED (a cell is undecided).

## Decision table: memory (INFO; equal = CI inside [0.90, 1.10], higher = lower end above 1.10, lower = upper end below 0.90, open = otherwise)

| shape | regime | peak RSS B/A [CI] | peak | RssAnon B/A [CI] | anon |
|---|---|---|---|---|---|
| e2 | asis | 1.206 [1.110, 1.300] (12 pairs) | higher | 1.276 [1.193, 1.521] (12 pairs) | higher |
| e2 | on | 1.221 [1.081, 1.247] (13 pairs) | open | 1.358 [1.142, 1.391] (13 pairs) | higher |
| e2 | off | 1.156 [0.988, 1.249] (11 pairs) | open | 1.280 [1.019, 1.365] (11 pairs) | open |
| l3d | asis | 1.518 [1.374, 1.684] (12 pairs) | higher | 1.608 [1.434, 1.798] (12 pairs) | higher |
| l3d | on | 1.413 [1.328, 1.461] (13 pairs) | higher | 1.484 [1.374, 1.532] (13 pairs) | higher |
| l3d | off | 1.357 [1.284, 1.476] (11 pairs) | higher | 1.412 [1.333, 1.487] (11 pairs) | higher |
| sc | asis | 1.314 [1.217, 1.403] (12 pairs) | higher | 1.350 [1.240, 1.451] (12 pairs) | higher |
| sc | on | 1.115 [1.091, 1.211] (13 pairs) | open | 1.126 [1.098, 1.232] (13 pairs) | open |
| sc | off | 1.148 [1.085, 1.337] (11 pairs) | open | 1.168 [1.091, 1.385] (11 pairs) | open |

## Summary

WIN 0, NO-CHANGE 0, REGRESSION 2, GRAY 0, WEAK 4, INVALID 0, CONFOUNDED 3, ERR 0, INFO 3.

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (4 item(s); first: j_e2_ar_off: WEAK CI [1.415, 1.727] wider than 0.10 x median 1.697; A/A has 12 clean pairs or a CI wider than 0.10 x its median; j_e2_ar_on: WEAK CI [1.305, 1.580] wider than 0.10 x median 1.324; A/A has 14 clean pairs or a CI wider than 0.10 x its median; j_sc_ar_off: WEAK CI [0.316, 0.352] wider than 0.10 x median 0.335; A/A has 12 clean pairs or a CI wider than 0.10 x its median; j_sc_ar_on: WEAK CI [0.329, 0.443] wider than 0.10 x median 0.350; A/A has 14 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 4
