Generated 2026-11-09 02:09 KST by research/own-vector-native-rung-20261108.py from $BUILD_SCRATCH/own-vector-20261107/results-native-rung-sift128-981b0b753374-gv25.4.4.1.1 (sidecars native-rung-run-sift128-981b0b753374-gv25.4.4.1.1), queue name ownvec-sift128-native-rung3. Build native-rung-981b0b753374-gv25.4.4.1.1; P0 verdict simd=yes (repros/own-vector-20261107/native-rung/P0-results/). Unedited scorer output follows.

# Tiervec native rung, sift128 (rules T50 to T57)

Runs read: 265, VOID: 0 (shown, left out of every verdict).


## T50 regression and validity: J-G1 of NBench against the T17 rows (p50, within 10 percent at ef 50 and 100)

| layout | ef | T17 row p50 us | J-G1 median p50 us | ratio | status |
|---|---|---|---|---|---|
| T1-200 | 50 | 100.9 | 101.4 | 1.005 | ok |
| T1-200 | 100 | 180.3 | 179.7 | 0.997 | ok |
| T2s-200 | 50 | 109.7 | 110.0 | 1.002 | ok |
| T2s-200 | 100 | 189.0 | 189.4 | 1.002 | ok |
| T1t-200 | 50 | 116.0 | 116.3 | 1.002 | ok |
| T1t-200 | 100 | 196.3 | 193.9 | 0.988 | ok |

## T51 query speed, C1 (p50 per cell, medians of the valid runs, N-V over J-G1)

| layout | ef | valid N-V / J-G1 | recall gap | q = N-V / J-G1 | range N-V p50 | range J-G1 p50 | comparable |
|---|---|---|---|---|---|---|---|
| T1-200 | 50 | 5 / 5 | 0.0003 | 1.305 | 131.4 to 133.6 | 100.5 to 102.2 | yes |
| T1-200 | 100 | 5 / 5 | 0.0001 | 1.296 | 232.3 to 234.8 | 178.8 to 180.3 | yes |
| T2s-200 | 50 | 5 / 5 | 0.0005 | 1.300 | 141.8 to 144.7 | 109.7 to 110.7 | yes |
| T2s-200 | 100 | 5 / 5 | 0.0002 | 1.293 | 243.5 to 247.2 | 188.2 to 189.8 | yes |
| T1t-200 | 50 | 5 / 5 | 0.0006 | 1.261 | 145.6 to 147.0 | 114.3 to 118.2 | yes |
| T1t-200 | 100 | 5 / 5 | 0.0004 | 1.265 | 245.0 to 248.4 | 193.2 to 199.5 | yes |

T51 verdict for sift128: **parity (5 of 6 cells at most 1.30)**

Scalar penalty, engine build and collector effect (no bar; the same arithmetic, median p50 over J-G1):

| layout | ef | N-S / J-G1 (scalar image) | N-E / J-G1 (engine-like image) | J-S / J-G1 (collector) |
|---|---|---|---|---|
| T1-200 | 50 | 2.17 | 1.31 | 1.01 |
| T1-200 | 100 | 2.14 | 1.31 | 1.04 |
| T2s-200 | 50 | 2.11 | 1.30 | 1.03 |
| T2s-200 | 100 | 2.06 | 1.30 | 1.03 |
| T1t-200 | 50 | 2.28 | 1.25 | 1.01 |
| T1t-200 | 100 | 2.21 | 1.27 | 1.03 |

## T52 p99 cells, C2: ratio loop p99 over quiet_pre p99 of the same process, status against 2.0

| cell | arm | valid | ratios (min to max) | status | median loop q p99 us | median quiet p99 us |
|---|---|---|---|---|---|---|
| c8t2000 | J-G1 | 5 | 1.91 to 2.63 | split | 2061 | 965 |
| c8t2000 | J-S | 5 | 2.07 to 2.56 | above | 2107 | 999 |
| c8t2000 | N-V | 5 | 1.13 to 1.18 | below | 1423 | 1226 |
| c8t2000 | N-S | 5 | 1.15 to 1.19 | below | 2250 | 1912 |
| c8t2000 | N-E | 5 | 1.15 to 1.18 | below | 1425 | 1223 |
| c2t500 | J-G1 | 5 | 4.44 to 11.05 | above | 1602 | 298 |
| c2t500 | J-S | 5 | 5.22 to 6.06 | above | 1715 | 313 |
| c2t500 | N-V | 5 | 1.43 to 1.48 | below | 557 | 386 |
| c2t500 | N-S | 5 | 1.50 to 1.54 | below | 1001 | 661 |
| c2t500 | N-E | 5 | 1.40 to 1.45 | below | 558 | 394 |

N-V over J-G1, loop p99 (paired by rep; median and range) and the T52 reading:

- c8t2000: N-V / J-G1 loop p99 0.68 (range 0.56 to 0.78, 5 pairs); no collector-only flag
- c2t500: N-V / J-G1 loop p99 0.35 (range 0.17 to 0.42, 5 pairs); no collector-only flag

## T53 build seconds (C1 and C2), N-V over J-G1, medians and ranges, builder threads

| cell | N-V median s | J-G1 median s | ratio | paired range | cfg_buildThreads N-V / J-G1 |
|---|---|---|---|---|---|
| T1-200 | 12.2 | 11.1 | 1.10 | 1.08 to 1.11 | 3 / 3 |
| T2s-200 | 11.9 | 11.0 | 1.09 | 1.08 to 1.11 | 3 / 3 |
| T1t-200 | 12.1 | 11.0 | 1.10 | 1.04 to 1.10 | 3 / 3 |
| c8t2000 | 8.6 | 8.3 | 1.04 | 1.03 to 1.05 | 3 / 3 |
| c2t500 | 14.7 | 13.5 | 1.09 | 1.08 to 1.10 | 3 / 3 |

## T54 memory: bytes_held_mb across arms (a difference over 5 percent is a finding) and RSS

| cell | arm | bytes_held_mb | vs J-G1 | RSS MB (after sweep or loop) | vs J-G1 |
|---|---|---|---|---|---|
| T1-200 | J-G1 | 61.8 | 1.000 | 452 | 1.00 |
| T1-200 | J-S | 61.8 | 1.000 | 437 | 0.97 |
| T1-200 | N-V | 61.8 | 1.000 | 150 | 0.33 |
| T1-200 | N-S | 61.8 | 1.000 | 150 | 0.33 |
| T1-200 | N-E | 61.8 | 1.000 | 150 | 0.33 |
| T2s-200 | J-G1 | 61.7 | 1.000 | 462 | 1.00 |
| T2s-200 | J-S | 61.7 | 1.000 | 450 | 0.98 |
| T2s-200 | N-V | 61.7 | 1.000 | 150 | 0.33 |
| T2s-200 | N-S | 61.7 | 1.000 | 150 | 0.32 |
| T2s-200 | N-E | 61.7 | 1.000 | 150 | 0.33 |
| T1t-200 | J-G1 | 62.2 | 1.000 | 458 | 1.00 |
| T1t-200 | J-S | 62.2 | 1.000 | 464 | 1.01 |
| T1t-200 | N-V | 62.2 | 1.000 | 151 | 0.33 |
| T1t-200 | N-S | 62.2 | 1.000 | 150 | 0.33 |
| T1t-200 | N-E | 62.2 | 1.000 | 151 | 0.33 |
| c8t2000 | J-G1 | 60.9 | 1.000 | 440 | 1.00 |
| c8t2000 | J-S | 60.9 | 1.000 | 562 | 1.28 |
| c8t2000 | N-V | 60.9 | 1.000 | 162 | 0.37 |
| c8t2000 | N-S | 60.9 | 1.000 | 162 | 0.37 |
| c8t2000 | N-E | 60.9 | 1.000 | 163 | 0.37 |
| c2t500 | J-G1 | 61.7 | 1.000 | 439 | 1.00 |
| c2t500 | J-S | 61.7 | 1.000 | 563 | 1.28 |
| c2t500 | N-V | 61.7 | 1.000 | 159 | 0.36 |
| c2t500 | N-S | 61.7 | 1.000 | 159 | 0.36 |
| c2t500 | N-E | 61.7 | 1.000 | 160 | 0.37 |

bytes_held_mb differing over 5 percent from J-G1: none

C3 footprint (medians of the valid full runs, MB; ratios native over J-G1 and over J-Ssmall):

| n | arm | rss_idle | rss_loaded | vmhwm | idle / J-G1 | idle / J-Ssmall | loaded / J-G1 | loaded / J-Ssmall |
|---|---|---|---|---|---|---|---|---|
| 10000 | J-G1 | 78 | 104 | 104 | 1.00 | 1.02 | 1.00 | 1.07 |
| 10000 | J-S | 77 | 97 | 97 | 0.98 | 1.00 | 0.93 | 1.00 |
| 10000 | J-Ssmall | 77 | 97 | 97 | 0.98 | 1.00 | 0.93 | 1.00 |
| 10000 | N-V | 24 | 27 | 27 | 0.31 | 0.31 | 0.26 | 0.28 |
| 10000 | N-S | 24 | 27 | 27 | 0.31 | 0.31 | 0.25 | 0.27 |
| 10000 | N-E | 24 | 27 | 27 | 0.31 | 0.32 | 0.26 | 0.28 |
| 10000 | N-Vsmall | 24 | 27 | 27 | 0.31 | 0.31 | 0.26 | 0.28 |
| 100000 | J-G1 | 142 | 156 | 156 | 1.00 | 0.98 | 1.00 | 1.03 |
| 100000 | J-S | 145 | 152 | 152 | 1.02 | 1.00 | 0.98 | 1.01 |
| 100000 | J-Ssmall | 144 | 151 | 151 | 1.02 | 1.00 | 0.97 | 1.00 |
| 100000 | N-V | 76 | 79 | 79 | 0.54 | 0.53 | 0.51 | 0.52 |
| 100000 | N-S | 76 | 79 | 79 | 0.54 | 0.53 | 0.51 | 0.52 |
| 100000 | N-E | 77 | 79 | 79 | 0.54 | 0.53 | 0.51 | 0.52 |
| 100000 | N-Vsmall | 76 | 79 | 79 | 0.54 | 0.53 | 0.51 | 0.52 |

## T55 cold start (ms from the wrapper clock; t_wrap_total from the sidecar of the exit-after-first process)

| n | arm | valid | t_main | t_open | t_first_query | t_wrap_total | first / J-G1 | first / J-Ssmall | wrap / J-G1 | wrap / J-Ssmall | first range |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10000 | J-G1 | 5 | 101.4 | 158.5 | 210.5 | 223.6 | 1.000 | 1.004 | 1.000 | 0.992 | 186.4 to 218.4 |
| 10000 | J-S | 5 | 96.0 | 155.0 | 205.0 | 218.9 | 0.974 | 0.977 | 0.979 | 0.971 | 187.8 to 244.1 |
| 10000 | J-Ssmall | 5 | 94.6 | 158.2 | 209.7 | 225.4 | 0.996 | 1.000 | 1.008 | 1.000 | 208.6 to 225.9 |
| 10000 | N-V | 5 | 11.6 | 38.6 | 39.6 | 49.6 | 0.188 | 0.189 | 0.222 | 0.220 | 36.4 to 41.9 |
| 10000 | N-S | 5 | 12.9 | 39.9 | 39.9 | 49.8 | 0.190 | 0.190 | 0.223 | 0.221 | 36.8 to 47.1 |
| 10000 | N-E | 5 | 13.3 | 40.3 | 41.3 | 51.6 | 0.196 | 0.197 | 0.231 | 0.229 | 36.2 to 45.9 |
| 10000 | N-Vsmall | 5 | 12.6 | 38.4 | 38.6 | 48.4 | 0.183 | 0.184 | 0.217 | 0.215 | 38.0 to 40.7 |
| 100000 | J-G1 | 5 | 102.1 | 211.1 | 265.3 | 285.2 | 1.000 | 1.002 | 1.000 | 0.996 | 245.2 to 268.1 |
| 100000 | J-S | 5 | 101.0 | 212.7 | 273.0 | 289.5 | 1.029 | 1.032 | 1.015 | 1.011 | 264.3 to 275.6 |
| 100000 | J-Ssmall | 5 | 98.2 | 203.6 | 264.6 | 286.5 | 0.998 | 1.000 | 1.005 | 1.000 | 260.0 to 296.3 |
| 100000 | N-V | 5 | 12.0 | 167.2 | 167.2 | 175.6 | 0.630 | 0.632 | 0.616 | 0.613 | 164.6 to 173.0 |
| 100000 | N-S | 5 | 13.4 | 171.4 | 172.4 | 179.7 | 0.650 | 0.651 | 0.630 | 0.627 | 156.8 to 173.0 |
| 100000 | N-E | 5 | 12.2 | 166.2 | 166.2 | 174.0 | 0.627 | 0.628 | 0.610 | 0.607 | 160.8 to 174.2 |
| 100000 | N-Vsmall | 5 | 11.6 | 171.2 | 172.2 | 180.1 | 0.649 | 0.651 | 0.632 | 0.629 | 162.6 to 190.4 |

## T56 the collector control: x = ln(N-V / J-G1), y = ln(J-S / J-G1); the difference is the collector's when J-S moves at least half as far in the same direction

| cell | figure | N-V / J-G1 | J-S / J-G1 | attribution |
|---|---|---|---|---|
| T1-200 | p50 ef 50 | 1.305 | 1.015 | compilation or kernels |
| T1-200 | p50 ef 100 | 1.296 | 1.045 | compilation or kernels |
| T2s-200 | p50 ef 50 | 1.300 | 1.031 | compilation or kernels |
| T2s-200 | p50 ef 100 | 1.293 | 1.030 | compilation or kernels |
| T1t-200 | p50 ef 50 | 1.261 | 1.010 | compilation or kernels |
| T1t-200 | p50 ef 100 | 1.265 | 1.032 | compilation or kernels |
| c8t2000 | loop p99 | 0.690 | 1.022 | compilation or kernels |
| c2t500 | loop p99 | 0.347 | 1.071 | compilation or kernels |

## T57 verdict lines (computed, no overall pass)

- sift128: T50 ok; T51 N-V parity (5 of 6 cells at most 1.30)
- c8t2000 T52: J-G1 split, J-S above, N-V below, N-S below, N-E below
- c2t500 T52: J-G1 above, J-S above, N-V below, N-S below, N-E below

READINGS (choices the registered text left open):

- none used in this report
