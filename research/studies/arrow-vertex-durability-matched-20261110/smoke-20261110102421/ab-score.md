# ab.py score: matched durability, the released 26.11.1 JVM wheel (A, Z) against the post1 candidate-4 JVM wheel (B), Arrow vertex loads

Kept runs: 16 (rounds 0..1); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster. Rule: README sections 5 to 9.

## Verdicts (B/A median [95% CI], clean pairs, A/A = Z/A)

| figure | role | A median s | B median s | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|
| j_e2_ar_asis | anchor | 0.083 | 0.048 | - | - | - | CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'True', 'False', 'off')] B [('insert_columns', 'commit_every=10000', 'True', 'na', 'on')] |
| j_e2_ar_off | gating | 0.062 | 0.063 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 0 clean pairs or a CI wider than 0.10 x its median |
| j_e2_ar_on | gating | 0.064 | 0.069 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 0 clean pairs or a CI wider than 0.10 x its median |
| j_g1_df_asis | info | 0.067 | 0.118 | - | - | - | INFO |  |
| j_g1_df_off | info | 0.095 | 0.088 | - | - | - | INFO |  |
| j_g1_df_on | info | 0.146 | 0.099 | - | - | - | INFO |  |
| j_l3d_ar_asis | anchor | 0.081 | 0.085 | - | - | - | CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'True', 'False', 'off')] B [('insert_columns', 'commit_every=10000', 'True', 'na', 'on')] |
| j_l3d_ar_off | gating | 0.152 | 0.075 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 0 clean pairs or a CI wider than 0.10 x its median |
| j_l3d_ar_on | gating | 0.094 | 0.080 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 0 clean pairs or a CI wider than 0.10 x its median |
| j_sc_ar_asis | anchor | 0.063 | 0.038 | - | - | - | CONFOUNDED | WAL record A [('graph_batch;use_wal=unset', 'commit_every=unset', 'True', 'False', 'off')] B [('insert_columns', 'commit_every=10000', 'True', 'na', 'on')] |
| j_sc_ar_off | gating | 0.039 | 0.010 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 0 clean pairs or a CI wider than 0.10 x its median |
| j_sc_ar_on | gating | 0.072 | 0.013 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has 0 clean pairs or a CI wider than 0.10 x its median |

## WAL cost of each route (INFO, same arm in two units, paired by round: below 1.00 = the first named condition is faster)

| shape | A with WAL on / A as shipped | B with WAL off / B as shipped |
|---|---|---|
| e2 | - | - |
| l3d | - | - |
| sc | - | - |

## WAL records (read in an untimed probe before the measured calls; route, commit, database flag, GraphBatch flag, observed WAL, with the bytes the engine wrote in the probe and in the measured phase, median of rounds >= 1)

| figure | A | B | A WAL bytes probe / measured | B WAL bytes probe / measured |
|---|---|---|---|---|
| j_e2_ar_asis | graph_batch;use_wal=unset commit_every=unset True False off | insert_columns commit_every=10000 True na on | 0.000 / 0.000 | 196716.0 / 764006.0 |
| j_e2_ar_off | graph_batch;use_wal=unset commit_every=unset False False off | insert_columns commit_every=10000 False na off | 0.000 / 0.000 | 0.000 / 0.000 |
| j_e2_ar_on | graph_batch;use_wal=unset commit_every=unset True True on | insert_columns commit_every=10000 True na on | 196716.0 / 764006.0 | 196716.0 / 764006.0 |
| j_g1_df_asis | graph_batch;use_wal=unset commit_every=unset True False off | insert_columns commit_every=10000 True na on | 0.000 / 0.000 | 72612.0 / 270527.0 |
| j_g1_df_off | graph_batch;use_wal=unset commit_every=unset False False off | insert_columns commit_every=10000 False na off | 0.000 / 0.000 | 0.000 / 0.000 |
| j_g1_df_on | graph_batch;use_wal=unset commit_every=unset True True on | insert_columns commit_every=10000 True na on | 72612.0 / 270527.0 | 72612.0 / 270527.0 |
| j_l3d_ar_asis | graph_batch;use_wal=unset commit_every=unset True False off | insert_columns commit_every=10000 True na on | 0.000 / 0.000 | 262276.0 / 1014434.0 |
| j_l3d_ar_off | graph_batch;use_wal=unset commit_every=unset False False off | insert_columns commit_every=10000 False na off | 0.000 / 0.000 | 0.000 / 0.000 |
| j_l3d_ar_on | graph_batch;use_wal=unset commit_every=unset True True on | insert_columns commit_every=10000 True na on | 262276.0 / 1014434.0 | 262276.0 / 1014434.0 |
| j_sc_ar_asis | graph_batch;use_wal=unset commit_every=unset True False off | insert_columns commit_every=10000 True na on | 0.000 / 0.000 | 65596.0 / 196752.0 |
| j_sc_ar_off | graph_batch;use_wal=unset commit_every=unset False False off | insert_columns commit_every=10000 False na off | 0.000 / 0.000 | 0.000 / 0.000 |
| j_sc_ar_on | graph_batch;use_wal=unset commit_every=unset True True on | insert_columns commit_every=10000 True na on | 65596.0 / 196752.0 | 65596.0 / 196752.0 |

## Resource profile (INFO): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per loaded row and the JVM heap committed at the end (medians over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/row | B anon B/row | A JVM heap committed MiB | B JVM heap committed MiB | A JVM heap used MiB | B JVM heap used MiB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| j_e2_ar_asis | 267.4 | 261.4 | - | 186.7 | 178.9 | - | 1490.9 | 495.6 | 50.0 | 40.0 | 31.2 | 28.4 |
| j_e2_ar_off | 285.8 | 262.3 | - | 204.9 | 179.7 | - | 741.4 | 817.2 | 68.0 | 48.0 | 36.7 | 27.1 |
| j_e2_ar_on | 287.0 | 253.5 | - | 206.2 | 170.9 | - | 1992.7 | 575.5 | 68.0 | 34.0 | 43.7 | 24.9 |
| j_g1_df_asis | 274.2 | 244.2 | - | 193.7 | 162.2 | - | 12124.2 | 1497.1 | 74.0 | 40.0 | 46.3 | 17.3 |
| j_g1_df_off | 273.8 | 238.4 | - | 193.2 | 156.4 | - | 12253.2 | 3739.6 | 68.0 | 48.0 | 46.0 | 20.2 |
| j_g1_df_on | 263.6 | 245.2 | - | 181.6 | 163.1 | - | 10217.5 | 251.9 | 68.0 | 34.0 | 34.4 | 20.2 |
| j_l3d_ar_asis | 307.3 | 270.0 | - | 226.1 | 186.9 | - | 3440.6 | 626.7 | 80.0 | 40.0 | 36.5 | 22.5 |
| j_l3d_ar_off | 294.6 | 269.7 | - | 213.2 | 186.6 | - | 1128.4 | 1245.2 | 114.0 | 48.0 | 35.3 | 20.7 |
| j_l3d_ar_on | 295.2 | 273.2 | - | 213.9 | 190.1 | - | 430.1 | 5312.5 | 68.0 | 68.0 | 34.3 | 27.4 |
| j_sc_ar_asis | 307.9 | 271.1 | - | 226.6 | 188.0 | - | 145.4 | 487.4 | 80.0 | 66.0 | 48.6 | 18.5 |
| j_sc_ar_off | 335.9 | 269.1 | - | 254.6 | 186.1 | - | 9500.7 | 4.1 | 114.0 | 48.0 | 80.2 | 29.3 |
| j_sc_ar_on | 295.6 | 282.3 | - | 214.3 | 199.2 | - | 8.2 | 1259.5 | 68.0 | 68.0 | 23.2 | 36.4 |

## Decision table (README section 9): speed

| shape | as shipped B/A (anchor) | WAL on both B/A | WAL off both B/A | share of the as-shipped gap explained by the WAL (on) | outcome |
|---|---|---|---|---|---|
| e2 | - | - | - | - | NOT DECIDED: a matched cell is WEAK, INVALID or missing; rerun before any reading |
| l3d | - | - | - | - | NOT DECIDED: a matched cell is WEAK, INVALID or missing; rerun before any reading |
| sc | - | - | - | - | NOT DECIDED: a matched cell is WEAK, INVALID or missing; rerun before any reading |

Scalar against vector: NOT DECIDED (a cell is undecided).

## Decision table: memory (INFO; equal = CI inside [0.90, 1.10], higher = lower end above 1.10, lower = upper end below 0.90, open = otherwise)

| shape | regime | peak RSS B/A [CI] | peak | RssAnon B/A [CI] | anon |
|---|---|---|---|---|---|
| e2 | asis | - | undecided | - | undecided |
| e2 | on | - | undecided | - | undecided |
| e2 | off | - | undecided | - | undecided |
| l3d | asis | - | undecided | - | undecided |
| l3d | on | - | undecided | - | undecided |
| l3d | off | - | undecided | - | undecided |
| sc | asis | - | undecided | - | undecided |
| sc | on | - | undecided | - | undecided |
| sc | off | - | undecided | - | undecided |

## Summary

WIN 0, NO-CHANGE 0, REGRESSION 0, GRAY 0, WEAK 6, INVALID 0, CONFOUNDED 3, ERR 0, INFO 3.

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (6 item(s); first: j_e2_ar_off: WEAK 1 clean pairs (< 10); A/A has 0 clean pairs or a CI wider than 0.10 x its median; j_e2_ar_on: WEAK 1 clean pairs (< 10); A/A has 0 clean pairs or a CI wider than 0.10 x its median; j_l3d_ar_off: WEAK 1 clean pairs (< 10); A/A has 0 clean pairs or a CI wider than 0.10 x its median; j_l3d_ar_on: WEAK 1 clean pairs (< 10); A/A has 0 clean pairs or a CI wider than 0.10 x its median; j_sc_ar_off: WEAK 1 clean pairs (< 10); A/A has 0 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 6
