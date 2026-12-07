# ab.py score: the vector-conversion fix tree (B, commit 9914e93) against the released 26.11.1 JVM wheel (A, Z), Arrow vertex loads, WAL matched both ways

Kept runs: 12 (rounds 0..1); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the fix is faster. Rule: README sections 5 to 9.

## Verdicts (B/A median [95% CI], clean pairs, A/A = Z/A)

| figure | role | A median s | B median s | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|
| j_e2_ar_off | gating | 0.117 | 0.053 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |
| j_e2_ar_on | gating | 0.084 | 0.057 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |
| j_g1_df_off | info | 0.082 | 0.119 | - | - | - | INFO |  |
| j_g1_df_on | info | 0.076 | 0.076 | - | - | - | INFO |  |
| j_l3d_ar_off | gating | 0.063 | 0.015 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |
| j_l3d_ar_on | gating | 0.044 | 0.081 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |
| j_sc_ar_off | gating | 0.026 | 0.013 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |
| j_sc_ar_on | gating | 0.026 | 0.014 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median |

## WAL records (read in an untimed probe before the measured calls; route, commit, database flag, GraphBatch flag, observed WAL, with the bytes the engine wrote in the probe and in the measured phase, median of rounds >= 1)

| figure | A | B | A WAL bytes probe / measured | B WAL bytes probe / measured |
|---|---|---|---|---|
| j_e2_ar_off | graph_batch;use_wal=unset commit_every=unset False False off | insert_columns commit_every=10000 False na off | 0.000 / 0.000 | 0.000 / 0.000 |
| j_e2_ar_on | graph_batch;use_wal=unset commit_every=unset True True on | insert_columns commit_every=10000 True na on | 196716.0 / 764006.0 | 196716.0 / 764006.0 |
| j_g1_df_off | graph_batch;use_wal=unset commit_every=unset False False off | insert_columns commit_every=10000 False na off | 0.000 / 0.000 | 0.000 / 0.000 |
| j_g1_df_on | graph_batch;use_wal=unset commit_every=unset True True on | insert_columns commit_every=10000 True na on | 72612.0 / 270527.0 | 72612.0 / 270527.0 |
| j_l3d_ar_off | graph_batch;use_wal=unset commit_every=unset False False off | insert_columns commit_every=10000 False na off | 0.000 / 0.000 | 0.000 / 0.000 |
| j_l3d_ar_on | graph_batch;use_wal=unset commit_every=unset True True on | insert_columns commit_every=10000 True na on | 262276.0 / 1014434.0 | 262276.0 / 1014434.0 |
| j_sc_ar_off | graph_batch;use_wal=unset commit_every=unset False False off | insert_columns commit_every=10000 False na off | 0.000 / 0.000 | 0.000 / 0.000 |
| j_sc_ar_on | graph_batch;use_wal=unset commit_every=unset True True on | insert_columns commit_every=10000 True na on | 65596.0 / 196752.0 | 65596.0 / 196752.0 |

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
| j_e2_ar_off | 280.7 | 255.1 | - | 198.6 | 171.3 | - | 1523.7 | 1253.4 | 70.0 | 34.0 | 36.9 | 17.8 |
| j_e2_ar_on | 277.3 | 253.1 | - | 195.3 | 169.2 | - | 981.0 | 1691.6 | 70.0 | 57.0 | 37.8 | 17.5 |
| j_g1_df_off | 262.2 | 248.3 | - | 180.3 | 165.3 | - | 9015.3 | 143.4 | 70.0 | 34.0 | 49.6 | 17.4 |
| j_g1_df_on | 260.7 | 241.4 | - | 178.9 | 158.4 | - | 8351.7 | 247.8 | 70.0 | 29.0 | 50.4 | 20.8 |
| j_l3d_ar_off | 302.4 | 260.5 | - | 219.9 | 176.1 | - | 7678.0 | 198.7 | 181.0 | 34.0 | 49.7 | 23.5 |
| j_l3d_ar_on | 320.2 | 271.5 | - | 237.7 | 187.1 | - | 12056.6 | 18.4 | 177.0 | 54.0 | 76.6 | 18.7 |
| j_sc_ar_off | 340.0 | 261.1 | - | 257.5 | 176.7 | - | 6379.5 | 0.0 | 181.0 | 34.0 | 97.7 | 22.3 |
| j_sc_ar_on | 349.7 | 270.8 | - | 267.2 | 186.4 | - | 6668.3 | 1085.4 | 177.0 | 54.0 | 125.7 | 27.7 |

## Decision table (README section 8): speed (e2 and l3d decide; closed = NO-CHANGE or WIN, open = REGRESSION, partial = GRAY, undecided = WEAK, INVALID, ERR or missing)

| shape | WAL on both B/A | WAL off both B/A | outcome |
|---|---|---|---|
| e2 | - | - | NOT DECIDED: a matched cell is WEAK, INVALID, ERR or missing; rerun, report nothing |
| l3d | - | - | NOT DECIDED: a matched cell is WEAK, INVALID, ERR or missing; rerun, report nothing |
| sc | - | - | NOT DECIDED: a matched cell is WEAK, INVALID, ERR or missing; rerun, report nothing |

**Decision (e2 and l3d, WAL on and off): NOT DECIDED (a gating cell of e2 or l3d is WEAK, INVALID, ERR or missing): rerun, report nothing.**

Control sc (non-vector, probe role gating, not part of the decision): WAL on undecided, WAL off undecided. g1 is INFO.

## REFERENCE: the matched-durability probe's own B/A for the same units (a DIFFERENT study: B was the post1 candidate-4 JVM wheel, another day, its own A/A; read from reference/probe-ab-score.md by script; NO cross-study claim is made from this table)

| figure | probe B/A [CI] (pairs) | probe verdict | this study B/A [CI] (pairs) | this study verdict |
|---|---|---|---|---|
| j_e2_ar_off | 1.697 [1.415, 1.727] (11) | WEAK | - | WEAK |
| j_e2_ar_on | 1.324 [1.305, 1.580] (13) | WEAK | - | WEAK |
| j_g1_df_off | 0.673 [0.611, 0.704] (11) | INFO | - | INFO |
| j_g1_df_on | 0.671 [0.566, 0.835] (13) | INFO | - | INFO |
| j_l3d_ar_off | 1.386 [1.346, 1.423] (11) | REGRESSION | - | WEAK |
| j_l3d_ar_on | 1.338 [1.315, 1.384] (13) | REGRESSION | - | WEAK |
| j_sc_ar_off | 0.335 [0.316, 0.352] (11) | WEAK | - | WEAK |
| j_sc_ar_on | 0.350 [0.329, 0.443] (13) | WEAK | - | WEAK |

## Decision table: memory (INFO; equal = CI inside [0.90, 1.10], higher = lower end above 1.10, lower = upper end below 0.90, open = otherwise; the probe's REFERENCE peak and RssAnon B/A of the same cell beside it, a different study)

| shape | regime | peak RSS B/A [CI] | peak | RssAnon B/A [CI] | anon | probe REFERENCE peak B/A | probe REFERENCE anon B/A |
|---|---|---|---|---|---|---|---|
| e2 | on | - | undecided | - | undecided | 1.221 [1.081, 1.247] (13 pairs) | 1.358 [1.142, 1.391] (13 pairs) |
| e2 | off | - | undecided | - | undecided | 1.156 [0.988, 1.249] (11 pairs) | 1.280 [1.019, 1.365] (11 pairs) |
| l3d | on | - | undecided | - | undecided | 1.413 [1.328, 1.461] (13 pairs) | 1.484 [1.374, 1.532] (13 pairs) |
| l3d | off | - | undecided | - | undecided | 1.357 [1.284, 1.476] (11 pairs) | 1.412 [1.333, 1.487] (11 pairs) |
| sc | on | - | undecided | - | undecided | 1.115 [1.091, 1.211] (13 pairs) | 1.126 [1.098, 1.232] (13 pairs) |
| sc | off | - | undecided | - | undecided | 1.148 [1.085, 1.337] (11 pairs) | 1.168 [1.091, 1.385] (11 pairs) |

## Summary

WIN 0, NO-CHANGE 0, REGRESSION 0, GRAY 0, WEAK 6, INVALID 0, CONFOUNDED 0, ERR 0, INFO 2.

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (6 item(s); first: j_e2_ar_off: WEAK 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median; j_e2_ar_on: WEAK 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median; j_l3d_ar_off: WEAK 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median; j_l3d_ar_on: WEAK 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median; j_sc_ar_off: WEAK 1 clean pairs (< 10); A/A has 1 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 6
