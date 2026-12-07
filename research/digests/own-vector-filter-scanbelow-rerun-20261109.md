Generated 2026-11-09 04:15 KST by research/own-vector-filter-scanbelow-rerun-20261108.py (with Amendment 1 of 2026-11-09) from $BUILD_SCRATCH/own-vector-20261107/results-filter-scanbelow-981b0b753374-{sift128,dbpedia768}, queue names ownvec-sift128-filter-scanbelow2 and ownvec-dbpedia768-filter-scanbelow2. Unedited scorer output follows.

# Own-vector filter scan-below rerun: rules T58 and T59 scored mechanically (n=1 per cell)

Generated 2026-11-09 04:14 KST by own-vector-filter-scanbelow-rerun-20261108.py from `results-filter-scanbelow-981b0b753374-<ds>/filter.jsonl` (tag own-vector-20261107-fix11) and `results/filter.jsonl` (tag own-vector-20261107-fix9). Read only, nothing typed. Every cell is n=1: DESCRIPTIVE under DECISIONS #240. Rule text: `research/filter-scanbelow-rerun-SECTION-20261108.md`.

## sift128

Rows read: 446 of the pinned rerun (the registered grid has 432 rows for the 4 arms x 3 settings, plus the flat arm), 214 fix9 rows. `sources` of the rerun: tiervec@981b0b753374468b0f947a82baf9789e3456f795; pinned build `981b0b753374`.

### T26 correctness (unchanged): **FAILS** over 446 rows: ('tier', '', 'range', 0.5, 50, 0.03): exact path (fallback_any_share 1.0) but recall10 0.9984; ('tier', '', 'range', 0.1, 50, 0.03): exact path (fallback_any_share 1.0) but recall10 0.9978; ('tier', '', 'range', 0.01, 50, 0.03): exact path (fallback_any_share 1.0) but recall10 0.9908; ('tier', '', 'range', 0.5, 50, 0.1): exact path (fallback_any_share 1.0) but recall10 0.9983; ('tier', '', 'range', 0.1, 50, 0.1): exact path (fallback_any_share 1.0) but recall10 0.9976; ('tier', '', 'clustered', 0.1, 50, 0.1): exact path (fallback_any_share 1.0) but recall10 0.998; ('tier', '', 'range', 0.5, 50, 0.0): exact path (fallback_any_share 1.0) but recall10 0.9982; ('tier', '', 'range', 0.1, 50, 0.0): exact path (fallback_any_share 1.0) but recall10 0.9978

### T58 b: T28 at s = 0.01, scanBelow 0.03, p50 at most 3.0 times the unfiltered p50 of the same arm, setting and ef, WITHOUT the exact-scan clause

| arm | pattern | ef | unfiltered p50 us | p50 us at s=0.01 | ratio | scan-first share of queries | fix9 ratio | verdict |
|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 50 | 121.5 | 470.1 | 3.87 | 1.000 | 10.03 | FAILS |
| graph (live) | random | 100 | 212.9 | 493.2 | 2.32 | 1.000 | 6.75 | HOLDS |
| graph (live) | random | 200 | 382.7 | 493.8 | 1.29 | 1.000 | 6.67 | HOLDS |
| graph (live) | range | 50 | 121.5 | 475.7 | 3.91 | 1.000 | 11.14 | FAILS |
| graph (live) | range | 100 | 212.9 | 476.1 | 2.24 | 1.000 | 6.58 | HOLDS |
| graph (live) | range | 200 | 382.7 | 476.1 | 1.24 | 1.000 | 6.56 | HOLDS |
| graph (live) | clustered | 50 | 121.5 | 491.5 | 4.05 | 1.000 | 11.56 | FAILS |
| graph (live) | clustered | 100 | 212.9 | 493.1 | 2.32 | 1.000 | 6.66 | HOLDS |
| graph (live) | clustered | 200 | 382.7 | 492.5 | 1.29 | 1.000 | 6.42 | HOLDS |
| graph (sealed) | random | 50 | 98.1 | 224.8 | 2.29 | 1.000 | 9.50 | HOLDS |
| graph (sealed) | random | 100 | 183.3 | 244.7 | 1.34 | 1.000 | 5.99 | HOLDS |
| graph (sealed) | random | 200 | 329.1 | 240.6 | 0.73 | 1.000 | 6.19 | HOLDS |
| graph (sealed) | range | 50 | 98.1 | 225.7 | 2.30 | 1.000 | 9.89 | HOLDS |
| graph (sealed) | range | 100 | 183.3 | 223.9 | 1.22 | 1.000 | 5.72 | HOLDS |
| graph (sealed) | range | 200 | 329.1 | 225.1 | 0.68 | 1.000 | 6.07 | HOLDS |
| graph (sealed) | clustered | 50 | 98.1 | 239.2 | 2.44 | 1.000 | 10.36 | HOLDS |
| graph (sealed) | clustered | 100 | 183.3 | 238.3 | 1.30 | 1.000 | 5.82 | HOLDS |
| graph (sealed) | clustered | 200 | 329.1 | 238.2 | 0.72 | 1.000 | 5.96 | HOLDS |
| tier default | random | 50 | 439.9 | 254.7 | 0.58 | 1.000 | 6.15 | HOLDS |
| tier default | random | 100 | 815.9 | 256.2 | 0.31 | 1.000 | 8.41 | HOLDS |
| tier default | random | 200 | 1379.8 | 257.2 | 0.19 | 1.000 | 9.49 | HOLDS |
| tier default | range | 50 | 439.9 | 405.9 | 0.92 | 0.915 | 5.92 | HOLDS |
| tier default | range | 100 | 815.9 | 709.7 | 0.87 | 0.990 | 8.10 | HOLDS |
| tier default | range | 200 | 1379.8 | 1562.1 | 1.13 | 1.000 | 9.28 | HOLDS |
| tier default | clustered | 50 | 439.9 | 256.3 | 0.58 | 1.000 | 6.00 | HOLDS |
| tier default | clustered | 100 | 815.9 | 257.4 | 0.32 | 1.000 | 8.22 | HOLDS |
| tier default | clustered | 200 | 1379.8 | 255.9 | 0.19 | 1.000 | 9.27 | HOLDS |
| tier cap 1 | random | 50 | 102.8 | 224.7 | 2.19 | 1.000 | 9.71 | HOLDS |
| tier cap 1 | random | 100 | 186.4 | 244.0 | 1.31 | 1.000 | 6.38 | HOLDS |
| tier cap 1 | random | 200 | 336.1 | 242.2 | 0.72 | 1.000 | 6.18 | HOLDS |
| tier cap 1 | range | 50 | 102.8 | 227.4 | 2.21 | 1.000 | 10.22 | HOLDS |
| tier cap 1 | range | 100 | 186.4 | 228.2 | 1.22 | 1.000 | 5.71 | HOLDS |
| tier cap 1 | range | 200 | 336.1 | 228.5 | 0.68 | 1.000 | 6.08 | HOLDS |
| tier cap 1 | clustered | 50 | 102.8 | 242.4 | 2.36 | 1.000 | 10.57 | HOLDS |
| tier cap 1 | clustered | 100 | 186.4 | 242.0 | 1.30 | 1.000 | 5.67 | HOLDS |
| tier cap 1 | clustered | 200 | 336.1 | 241.9 | 0.72 | 1.000 | 5.97 | HOLDS |

**T58 b at scanBelow 0.03: FAILS** (33 of 36 cells hold; the registered reading is the setting 0.03).

### T58 b: T28 at s = 0.01, scanBelow 0.1, p50 at most 3.0 times the unfiltered p50 of the same arm, setting and ef, WITHOUT the exact-scan clause

| arm | pattern | ef | unfiltered p50 us | p50 us at s=0.01 | ratio | scan-first share of queries | fix9 ratio | verdict |
|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 50 | 122.4 | 467.5 | 3.82 | 1.000 | 10.03 | FAILS |
| graph (live) | random | 100 | 214.3 | 494.3 | 2.31 | 1.000 | 6.75 | HOLDS |
| graph (live) | random | 200 | 383.2 | 494.0 | 1.29 | 1.000 | 6.67 | HOLDS |
| graph (live) | range | 50 | 122.4 | 478.1 | 3.91 | 1.000 | 11.14 | FAILS |
| graph (live) | range | 100 | 214.3 | 478.4 | 2.23 | 1.000 | 6.58 | HOLDS |
| graph (live) | range | 200 | 383.2 | 478.5 | 1.25 | 1.000 | 6.56 | HOLDS |
| graph (live) | clustered | 50 | 122.4 | 492.7 | 4.03 | 1.000 | 11.56 | FAILS |
| graph (live) | clustered | 100 | 214.3 | 492.8 | 2.30 | 1.000 | 6.66 | HOLDS |
| graph (live) | clustered | 200 | 383.2 | 493.8 | 1.29 | 1.000 | 6.42 | HOLDS |
| graph (sealed) | random | 50 | 99.3 | 228.1 | 2.30 | 1.000 | 9.50 | HOLDS |
| graph (sealed) | random | 100 | 182.5 | 242.2 | 1.33 | 1.000 | 5.99 | HOLDS |
| graph (sealed) | random | 200 | 329.1 | 241.4 | 0.73 | 1.000 | 6.19 | HOLDS |
| graph (sealed) | range | 50 | 99.3 | 224.2 | 2.26 | 1.000 | 9.89 | HOLDS |
| graph (sealed) | range | 100 | 182.5 | 225.3 | 1.23 | 1.000 | 5.72 | HOLDS |
| graph (sealed) | range | 200 | 329.1 | 224.3 | 0.68 | 1.000 | 6.07 | HOLDS |
| graph (sealed) | clustered | 50 | 99.3 | 239.9 | 2.41 | 1.000 | 10.36 | HOLDS |
| graph (sealed) | clustered | 100 | 182.5 | 238.2 | 1.30 | 1.000 | 5.82 | HOLDS |
| graph (sealed) | clustered | 200 | 329.1 | 238.7 | 0.73 | 1.000 | 5.96 | HOLDS |
| tier default | random | 50 | 441.6 | 275.2 | 0.62 | 1.000 | 6.15 | HOLDS |
| tier default | random | 100 | 790.1 | 276.2 | 0.35 | 1.000 | 8.41 | HOLDS |
| tier default | random | 200 | 1347.0 | 277.4 | 0.21 | 1.000 | 9.49 | HOLDS |
| tier default | range | 50 | 441.6 | 251.9 | 0.57 | 1.000 | 5.92 | HOLDS |
| tier default | range | 100 | 790.1 | 251.9 | 0.32 | 1.000 | 8.10 | HOLDS |
| tier default | range | 200 | 1347.0 | 254.7 | 0.19 | 1.000 | 9.28 | HOLDS |
| tier default | clustered | 50 | 441.6 | 312.9 | 0.71 | 1.000 | 6.00 | HOLDS |
| tier default | clustered | 100 | 790.1 | 275.9 | 0.35 | 1.000 | 8.22 | HOLDS |
| tier default | clustered | 200 | 1347.0 | 314.8 | 0.23 | 1.000 | 9.27 | HOLDS |
| tier cap 1 | random | 50 | 101.5 | 224.4 | 2.21 | 1.000 | 9.71 | HOLDS |
| tier cap 1 | random | 100 | 185.7 | 341.2 | 1.84 | 1.000 | 6.38 | HOLDS |
| tier cap 1 | random | 200 | 334.7 | 342.0 | 1.02 | 1.000 | 6.18 | HOLDS |
| tier cap 1 | range | 50 | 101.5 | 238.5 | 2.35 | 1.000 | 10.22 | HOLDS |
| tier cap 1 | range | 100 | 185.7 | 229.9 | 1.24 | 1.000 | 5.71 | HOLDS |
| tier cap 1 | range | 200 | 334.7 | 230.3 | 0.69 | 1.000 | 6.08 | HOLDS |
| tier cap 1 | clustered | 50 | 101.5 | 306.7 | 3.02 | 1.000 | 10.57 | FAILS |
| tier cap 1 | clustered | 100 | 185.7 | 340.5 | 1.83 | 1.000 | 5.67 | HOLDS |
| tier cap 1 | clustered | 200 | 334.7 | 335.9 | 1.00 | 1.000 | 5.97 | HOLDS |

**T58 b at scanBelow 0.1: FAILS** (32 of 36 cells hold; the registered reading is the setting 0.03).

### T58 c: scanBelow 0.03 at s = 0.5 and 0.1 gives the answers of the walk (recall10 within 0.0005 of the same-build control and of the fix9 row, and no scan-first path); Amendment 1: a comparison is made only between rows of equal `tier_segmentSizes`

| arm | pattern | ef | s | recall10 at 0.03 | fix9 | control (off) | max abs diff (comparable legs) | calls_p50_frac at 0.03 | verdict |
|---|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 50 | 0.5 | 0.9955 | 0.9955 | 0.9955 | 0.0000 | 0.005 | HOLDS |
| graph (live) | random | 50 | 0.1 | 0.9995 | 0.9995 | 0.9995 | 0.0000 | 0.012 | HOLDS |
| graph (live) | random | 100 | 0.5 | 0.9997 | 0.9997 | 0.9997 | 0.0000 | 0.007 | HOLDS |
| graph (live) | random | 100 | 0.1 | 0.9995 | 0.9995 | 0.9995 | 0.0000 | 0.020 | HOLDS |
| graph (live) | range | 50 | 0.5 | 0.9917 | 0.9917 | 0.9917 | 0.0000 | 0.005 | HOLDS |
| graph (live) | range | 50 | 0.1 | 0.9992 | 0.9992 | 0.9992 | 0.0000 | 0.013 | HOLDS |
| graph (live) | range | 100 | 0.5 | 0.9985 | 0.9985 | 0.9985 | 0.0000 | 0.007 | HOLDS |
| graph (live) | range | 100 | 0.1 | 0.9994 | 0.9994 | 0.9994 | 0.0000 | 0.020 | HOLDS |
| graph (live) | clustered | 50 | 0.5 | 0.9710 | 0.9710 | 0.9710 | 0.0000 | 0.012 | HOLDS |
| graph (live) | clustered | 50 | 0.1 | 0.9952 | 0.9952 | 0.9952 | 0.0000 | 1.053 | FAILS |
| graph (live) | clustered | 100 | 0.5 | 0.9902 | 0.9902 | 0.9902 | 0.0000 | 0.020 | HOLDS |
| graph (live) | clustered | 100 | 0.1 | 0.9973 | 0.9973 | 0.9973 | 0.0000 | 1.053 | FAILS |
| graph (sealed) | random | 50 | 0.5 | 0.9955 | 0.9955 | 0.9955 | 0.0000 | 0.005 | HOLDS |
| graph (sealed) | random | 50 | 0.1 | 0.9995 | 0.9995 | 0.9995 | 0.0000 | 0.012 | HOLDS |
| graph (sealed) | random | 100 | 0.5 | 0.9997 | 0.9997 | 0.9997 | 0.0000 | 0.007 | HOLDS |
| graph (sealed) | random | 100 | 0.1 | 0.9995 | 0.9995 | 0.9995 | 0.0000 | 0.020 | HOLDS |
| graph (sealed) | range | 50 | 0.5 | 0.9917 | 0.9917 | 0.9917 | 0.0000 | 0.005 | HOLDS |
| graph (sealed) | range | 50 | 0.1 | 0.9992 | 0.9992 | 0.9992 | 0.0000 | 0.013 | HOLDS |
| graph (sealed) | range | 100 | 0.5 | 0.9985 | 0.9985 | 0.9985 | 0.0000 | 0.007 | HOLDS |
| graph (sealed) | range | 100 | 0.1 | 0.9994 | 0.9994 | 0.9994 | 0.0000 | 0.020 | HOLDS |
| graph (sealed) | clustered | 50 | 0.5 | 0.9710 | 0.9710 | 0.9710 | 0.0000 | 0.012 | HOLDS |
| graph (sealed) | clustered | 50 | 0.1 | 0.9952 | 0.9952 | 0.9952 | 0.0000 | 1.053 | FAILS |
| graph (sealed) | clustered | 100 | 0.5 | 0.9902 | 0.9902 | 0.9902 | 0.0000 | 0.020 | HOLDS |
| graph (sealed) | clustered | 100 | 0.1 | 0.9973 | 0.9973 | 0.9973 | 0.0000 | 1.053 | FAILS |
| tier default | random | 50 | 0.5 | 0.9999 | 0.9999 | 0.9999 | n/a | 0.029 | not comparable (layout differs) |
| tier default | random | 50 | 0.1 | 0.9997 | 0.9997 | 0.9997 | n/a | 0.064 | not comparable (layout differs) |
| tier default | random | 100 | 0.5 | 0.9999 | 0.9999 | 0.9999 | n/a | 0.039 | not comparable (layout differs) |
| tier default | random | 100 | 0.1 | 1.0000 | 1.0000 | 1.0000 | n/a | 0.101 | not comparable (layout differs) |
| tier default | range | 50 | 0.5 | 0.9984 | 0.9982 | 0.9982 | n/a | 0.442 | not comparable (layout differs) |
| tier default | range | 50 | 0.1 | 0.9978 | 0.9978 | 0.9978 | n/a | 0.620 | not comparable (layout differs) |
| tier default | range | 100 | 0.5 | 0.9999 | 0.9999 | 0.9999 | n/a | 0.447 | not comparable (layout differs) |
| tier default | range | 100 | 0.1 | 0.9999 | 0.9999 | 0.9999 | n/a | 0.639 | not comparable (layout differs) |
| tier default | clustered | 50 | 0.5 | 0.9945 | 0.9946 | 0.9944 | n/a | 0.068 | not comparable (layout differs) |
| tier default | clustered | 50 | 0.1 | 0.9978 | 0.9978 | 0.9978 | n/a | 1.165 | not comparable (layout differs) |
| tier default | clustered | 100 | 0.5 | 0.9983 | 0.9982 | 0.9983 | n/a | 0.121 | not comparable (layout differs) |
| tier default | clustered | 100 | 0.1 | 0.9995 | 0.9995 | 0.9995 | n/a | 1.236 | not comparable (layout differs) |
| tier cap 1 | random | 50 | 0.5 | 0.9944 | 0.9945 | 0.9946 | 0.0002 | 0.005 | HOLDS |
| tier cap 1 | random | 50 | 0.1 | 0.9998 | 0.9998 | 0.9998 | 0.0000 | 0.012 | HOLDS |
| tier cap 1 | random | 100 | 0.5 | 0.9995 | 0.9996 | 0.9996 | 0.0001 | 0.007 | HOLDS |
| tier cap 1 | random | 100 | 0.1 | 0.9998 | 0.9998 | 0.9998 | 0.0000 | 0.020 | HOLDS |
| tier cap 1 | range | 50 | 0.5 | 0.9928 | 0.9927 | 0.9928 | 0.0001 | 0.005 | HOLDS |
| tier cap 1 | range | 50 | 0.1 | 0.9998 | 0.9998 | 0.9997 | 0.0001 | 0.011 | HOLDS |
| tier cap 1 | range | 100 | 0.5 | 0.9987 | 0.9989 | 0.9989 | 0.0002 | 0.007 | HOLDS |
| tier cap 1 | range | 100 | 0.1 | 0.9998 | 0.9998 | 0.9998 | 0.0000 | 0.018 | HOLDS |
| tier cap 1 | clustered | 50 | 0.5 | 0.9724 | 0.9719 | 0.9723 | 0.0005 | 0.012 | FAILS |
| tier cap 1 | clustered | 50 | 0.1 | 0.9953 | 0.9953 | 0.9954 | 0.0001 | 1.053 | FAILS |
| tier cap 1 | clustered | 100 | 0.5 | 0.9902 | 0.9906 | 0.9906 | 0.0004 | 0.019 | HOLDS |
| tier cap 1 | clustered | 100 | 0.1 | 0.9975 | 0.9975 | 0.9976 | 0.0001 | 1.053 | FAILS |

| arm | cells | comparable | not comparable (layout differs) | hold | fail | fix9 leg dropped (fix9 layout differs) | verdict for the arm |
|---|---|---|---|---|---|---|---|
| graph (live) | 12 | 12 | 0 | 10 | 2 | 0 | FAILS |
| graph (sealed) | 12 | 12 | 0 | 10 | 2 | 0 | FAILS |
| tier default | 12 | 0 | 12 | 0 | 0 | 0 | not decidable from this run |
| tier cap 1 | 12 | 12 | 0 | 9 | 3 | 0 | FAILS |

**T58 c: FAILS for graph (live), graph (sealed), tier cap 1** (29 cells hold, 7 fail, 12 of 48 not comparable (layout differs); largest abs diff against fix9 0.0005, against the same-build control 0.0004, over comparable legs only). Equality of recall10 is the check the rows allow: they hold no answers. The walk-path check (calls_p50_frac below 0.5) needs no second row and is applied to every cell: 10 violations: graph (live) clustered ef=50 s=0.1 calls_p50_frac 1.0526; graph (live) clustered ef=100 s=0.1 calls_p50_frac 1.0526; graph (sealed) clustered ef=50 s=0.1 calls_p50_frac 1.0526; graph (sealed) clustered ef=100 s=0.1 calls_p50_frac 1.0526; tier default range ef=50 s=0.1 calls_p50_frac 0.6198.

### T59 a: the cost of the 256-call sample at s = 0.5, ef 100, scanBelow 0.03: p50 at most 1.05 times the fix9 row (the same-build control beside it)

| arm | pattern | p50 us at scanBelow | fix9 p50 us | ratio to fix9 | control p50 us | ratio to control | control/fix9 | verdict (against fix9) |
|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 379.8 | 379.1 | 1.002 | 377.7 | 1.006 | 0.996 | HOLDS |
| graph (live) | range | 365.0 | 361.8 | 1.009 | 365.6 | 0.998 | 1.011 | HOLDS |
| graph (live) | clustered | 772.9 | 764.5 | 1.011 | 773.7 | 0.999 | 1.012 | HOLDS |
| graph (sealed) | random | 324.3 | 319.4 | 1.015 | 319.1 | 1.016 | 0.999 | HOLDS |
| graph (sealed) | range | 310.9 | 307.1 | 1.012 | 308.1 | 1.009 | 1.003 | HOLDS |
| graph (sealed) | clustered | 653.6 | 652.8 | 1.001 | 656.8 | 0.995 | 1.006 | HOLDS |
| tier default | random | 1373.0 | 1311.8 | 1.047 | 1303.7 | 1.053 | 0.994 | HOLDS |
| tier default | range | 680.5 | 1683.4 | 0.404 | 1661.6 | 0.410 | 0.987 | HOLDS |
| tier default | clustered | 3967.6 | 3870.2 | 1.025 | 3842.9 | 1.032 | 0.993 | HOLDS |
| tier cap 1 | random | 333.9 | 335.0 | 0.997 | 329.9 | 1.012 | 0.985 | HOLDS |
| tier cap 1 | range | 316.7 | 315.3 | 1.004 | 312.4 | 1.014 | 0.991 | HOLDS |
| tier cap 1 | clustered | 681.7 | 672.5 | 1.014 | 667.4 | 1.021 | 0.992 | HOLDS |

**T59 a at scanBelow 0.03: HOLDS** (12 of 12). The column control/fix9 is the build and run-to-run spread with the option off: a ratio to fix9 inside that spread is not the sampling.

### T59 a: the cost of the 256-call sample at s = 0.5, ef 100, scanBelow 0.1: p50 at most 1.05 times the fix9 row (the same-build control beside it)

| arm | pattern | p50 us at scanBelow | fix9 p50 us | ratio to fix9 | control p50 us | ratio to control | control/fix9 | verdict (against fix9) |
|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 387.7 | 379.1 | 1.023 | 377.7 | 1.027 | 0.996 | HOLDS |
| graph (live) | range | 369.8 | 361.8 | 1.022 | 365.6 | 1.012 | 1.011 | HOLDS |
| graph (live) | clustered | 778.9 | 764.5 | 1.019 | 773.7 | 1.007 | 1.012 | HOLDS |
| graph (sealed) | random | 323.3 | 319.4 | 1.012 | 319.1 | 1.013 | 0.999 | HOLDS |
| graph (sealed) | range | 311.4 | 307.1 | 1.014 | 308.1 | 1.011 | 1.003 | HOLDS |
| graph (sealed) | clustered | 662.3 | 652.8 | 1.015 | 656.8 | 1.008 | 1.006 | HOLDS |
| tier default | random | 1328.7 | 1311.8 | 1.013 | 1303.7 | 1.019 | 0.994 | HOLDS |
| tier default | range | 661.4 | 1683.4 | 0.393 | 1661.6 | 0.398 | 0.987 | HOLDS |
| tier default | clustered | 3853.0 | 3870.2 | 0.996 | 3842.9 | 1.003 | 0.993 | HOLDS |
| tier cap 1 | random | 333.9 | 335.0 | 0.997 | 329.9 | 1.012 | 0.985 | HOLDS |
| tier cap 1 | range | 314.5 | 315.3 | 0.997 | 312.4 | 1.007 | 0.991 | HOLDS |
| tier cap 1 | clustered | 672.7 | 672.5 | 1.000 | 667.4 | 1.008 | 0.992 | HOLDS |

**T59 a at scanBelow 0.1: HOLDS** (12 of 12). The column control/fix9 is the build and run-to-run spread with the option off: a ratio to fix9 inside that spread is not the sampling.

### T59 b (descriptive, no bar): the clustered gap of T27 at s = 0.1, and what scanBelow 0.1 does to it

| arm | pattern | ef | unfiltered recall10 (control) | recall10 off | recall10 at 0.03 | recall10 at 0.1 | path at 0.1 (scan-first share) | p50 us off | p50 us at 0.1 | ratio 0.1 / off |
|---|---|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 50 | 0.9828 | 0.9995 | 0.9995 | 0.9995 | 0.000 | 723.0 | 725.6 | 1.00 |
| graph (live) | random | 100 | 0.9967 | 0.9995 | 0.9995 | 0.9995 | 0.000 | 835.6 | 840.4 | 1.01 |
| graph (live) | range | 50 | 0.9828 | 0.9992 | 0.9992 | 1.0000 | 1.000 | 710.7 | 660.7 | 0.93 |
| graph (live) | range | 100 | 0.9967 | 0.9994 | 0.9994 | 1.0000 | 1.000 | 839.8 | 661.0 | 0.79 |
| graph (live) | clustered | 50 | 0.9828 | 0.9952 | 0.9952 | 1.0000 | 1.000 | 1835.4 | 925.2 | 0.50 |
| graph (live) | clustered | 100 | 0.9967 | 0.9973 | 0.9973 | 1.0000 | 1.000 | 1844.9 | 926.4 | 0.50 |
| graph (sealed) | random | 50 | 0.9828 | 0.9995 | 0.9995 | 0.9995 | 0.000 | 609.0 | 614.1 | 1.01 |
| graph (sealed) | random | 100 | 0.9967 | 0.9995 | 0.9995 | 0.9995 | 0.000 | 707.2 | 710.6 | 1.00 |
| graph (sealed) | range | 50 | 0.9828 | 0.9992 | 0.9992 | 1.0000 | 1.000 | 595.9 | 421.1 | 0.71 |
| graph (sealed) | range | 100 | 0.9967 | 0.9994 | 0.9994 | 1.0000 | 1.000 | 708.9 | 421.1 | 0.59 |
| graph (sealed) | clustered | 50 | 0.9828 | 0.9952 | 0.9952 | 1.0000 | 1.000 | 1465.5 | 664.1 | 0.45 |
| graph (sealed) | clustered | 100 | 0.9967 | 0.9973 | 0.9973 | 1.0000 | 1.000 | 1476.8 | 666.4 | 0.45 |
| tier default | random | 50 | 0.9975 | 0.9997 | 0.9997 | 0.9997 | 0.000 | 1951.7 | 1183.2 | 0.61 |
| tier default | random | 100 | 0.9995 | 1.0000 | 1.0000 | 1.0000 | 0.000 | 3534.1 | 2192.4 | 0.62 |
| tier default | range | 50 | 0.9975 | 0.9978 | 0.9978 | 0.9976 | 1.000 | 2157.0 | 311.8 | 0.14 |
| tier default | range | 100 | 0.9995 | 0.9999 | 0.9999 | 0.9999 | 1.000 | 4636.0 | 344.2 | 0.07 |
| tier default | clustered | 50 | 0.9975 | 0.9978 | 0.9978 | 0.9980 | 0.435 | 3469.0 | 1406.9 | 0.41 |
| tier default | clustered | 100 | 0.9995 | 0.9995 | 0.9995 | 0.9996 | 0.430 | 7569.4 | 2600.1 | 0.34 |
| tier cap 1 | random | 50 | 0.9830 | 0.9998 | 0.9998 | 0.9998 | 0.000 | 628.5 | 632.7 | 1.01 |
| tier cap 1 | random | 100 | 0.9957 | 0.9998 | 0.9998 | 0.9998 | 0.000 | 731.1 | 733.6 | 1.00 |
| tier cap 1 | range | 50 | 0.9830 | 0.9997 | 0.9998 | 0.9998 | 0.000 | 612.9 | 617.6 | 1.01 |
| tier cap 1 | range | 100 | 0.9957 | 0.9998 | 0.9998 | 0.9998 | 0.000 | 723.5 | 730.8 | 1.01 |
| tier cap 1 | clustered | 50 | 0.9830 | 0.9954 | 0.9953 | 1.0000 | 1.000 | 1563.0 | 767.8 | 0.49 |
| tier cap 1 | clustered | 100 | 0.9957 | 0.9976 | 0.9975 | 1.0000 | 1.000 | 1584.2 | 767.7 | 0.48 |

The T27 bar (recall10 at s = 0.5 and 0.1 at least the unfiltered recall10 minus 0.02) is restated per cell by the old scorer; this table only shows the rerun beside the control and the p50 cost of the scan at scanBelow 0.1. The path column counts a query as scan-first when its call count is at least half of n (calls_p50_frac at least 0.5) and not above the scan-first bound.

Repetition (n = 1 per cell, one JVM per arm and setting): any claim of 1.3x or more between two settings needs 5 or more JVMs per arm (DECISIONS #240). Cells where scanBelow 0.03 and the control are within 1.3x: 44 of 96 (not a finding either way).

## dbpedia768

Rows read: 446 of the pinned rerun (the registered grid has 432 rows for the 4 arms x 3 settings, plus the flat arm), 214 fix9 rows. `sources` of the rerun: tiervec@981b0b753374468b0f947a82baf9789e3456f795; pinned build `981b0b753374`.

### T26 correctness (unchanged): **FAILS** over 446 rows: ('tier', '', 'range', 0.5, 50, 0.03): exact path (fallback_any_share 1.0) but recall10 0.9925; ('tier', '', 'range', 0.1, 50, 0.03): exact path (fallback_any_share 1.0) but recall10 0.9865; ('tier', '', 'range', 0.01, 50, 0.03): exact path (fallback_any_share 1.0) but recall10 0.938; ('tier', '', 'range', 0.5, 100, 0.03): exact path (fallback_any_share 1.0) but recall10 0.9982; ('tier', '', 'range', 0.1, 100, 0.03): exact path (fallback_any_share 1.0) but recall10 0.9969; ('tier', '', 'range', 0.01, 100, 0.03): exact path (fallback_any_share 1.0) but recall10 0.987; ('tier', '', 'range', 0.01, 200, 0.03): exact path (fallback_any_share 1.0) but recall10 0.9991; ('tier', '', 'range', 0.5, 50, 0.1): exact path (fallback_any_share 1.0) but recall10 0.9925

### T58 b: T28 at s = 0.01, scanBelow 0.03, p50 at most 3.0 times the unfiltered p50 of the same arm, setting and ef, WITHOUT the exact-scan clause

| arm | pattern | ef | unfiltered p50 us | p50 us at s=0.01 | ratio | scan-first share of queries | fix9 ratio | verdict |
|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 50 | 433.0 | 625.5 | 1.44 | 1.000 | 5.49 | HOLDS |
| graph (live) | random | 100 | 758.7 | 602.2 | 0.79 | 1.000 | 3.84 | HOLDS |
| graph (live) | random | 200 | 1365.2 | 601.5 | 0.44 | 1.000 | 3.89 | HOLDS |
| graph (live) | range | 50 | 433.0 | 566.9 | 1.31 | 1.000 | 6.64 | HOLDS |
| graph (live) | range | 100 | 758.7 | 567.3 | 0.75 | 1.000 | 3.77 | HOLDS |
| graph (live) | range | 200 | 1365.2 | 567.2 | 0.42 | 1.000 | 3.82 | HOLDS |
| graph (live) | clustered | 50 | 433.0 | 600.8 | 1.39 | 1.000 | 6.92 | HOLDS |
| graph (live) | clustered | 100 | 758.7 | 600.6 | 0.79 | 1.000 | 3.87 | HOLDS |
| graph (live) | clustered | 200 | 1365.2 | 600.5 | 0.44 | 1.000 | 3.91 | HOLDS |
| graph (sealed) | random | 50 | 404.0 | 380.3 | 0.94 | 1.000 | 5.51 | HOLDS |
| graph (sealed) | random | 100 | 715.7 | 421.0 | 0.59 | 1.000 | 3.60 | HOLDS |
| graph (sealed) | random | 200 | 1284.6 | 422.9 | 0.33 | 1.000 | 3.76 | HOLDS |
| graph (sealed) | range | 50 | 404.0 | 365.3 | 0.90 | 1.000 | 6.10 | HOLDS |
| graph (sealed) | range | 100 | 715.7 | 365.5 | 0.51 | 1.000 | 3.50 | HOLDS |
| graph (sealed) | range | 200 | 1284.6 | 372.2 | 0.29 | 1.000 | 3.66 | HOLDS |
| graph (sealed) | clustered | 50 | 404.0 | 404.2 | 1.00 | 1.000 | 6.42 | HOLDS |
| graph (sealed) | clustered | 100 | 715.7 | 401.8 | 0.56 | 1.000 | 3.63 | HOLDS |
| graph (sealed) | clustered | 200 | 1284.6 | 414.6 | 0.32 | 1.000 | 3.76 | HOLDS |
| tier default | random | 50 | 2150.7 | 476.3 | 0.22 | 1.000 | 3.17 | HOLDS |
| tier default | random | 100 | 3674.8 | 435.7 | 0.12 | 1.000 | 3.73 | HOLDS |
| tier default | random | 200 | 6295.6 | 434.7 | 0.07 | 1.000 | 4.38 | HOLDS |
| tier default | range | 50 | 2150.7 | 1238.7 | 0.58 | 1.000 | 2.97 | HOLDS |
| tier default | range | 100 | 3674.8 | 2239.8 | 0.61 | 1.000 | 3.59 | HOLDS |
| tier default | range | 200 | 6295.6 | 4342.2 | 0.69 | 1.000 | 4.32 | HOLDS |
| tier default | clustered | 50 | 2150.7 | 433.1 | 0.20 | 1.000 | 3.18 | HOLDS |
| tier default | clustered | 100 | 3674.8 | 433.7 | 0.12 | 1.000 | 3.71 | HOLDS |
| tier default | clustered | 200 | 6295.6 | 433.8 | 0.07 | 1.000 | 4.35 | HOLDS |
| tier cap 1 | random | 50 | 407.5 | 327.7 | 0.80 | 1.000 | 5.41 | HOLDS |
| tier cap 1 | random | 100 | 719.0 | 384.9 | 0.54 | 1.000 | 3.61 | HOLDS |
| tier cap 1 | random | 200 | 1282.8 | 386.3 | 0.30 | 1.000 | 3.79 | HOLDS |
| tier cap 1 | range | 50 | 407.5 | 368.3 | 0.90 | 1.000 | 6.25 | HOLDS |
| tier cap 1 | range | 100 | 719.0 | 368.4 | 0.51 | 1.000 | 3.58 | HOLDS |
| tier cap 1 | range | 200 | 1282.8 | 368.4 | 0.29 | 1.000 | 3.76 | HOLDS |
| tier cap 1 | clustered | 50 | 407.5 | 385.2 | 0.95 | 1.000 | 6.38 | HOLDS |
| tier cap 1 | clustered | 100 | 719.0 | 384.9 | 0.54 | 1.000 | 3.65 | HOLDS |
| tier cap 1 | clustered | 200 | 1282.8 | 385.3 | 0.30 | 1.000 | 3.81 | HOLDS |

**T58 b at scanBelow 0.03: HOLDS** (36 of 36 cells hold; the registered reading is the setting 0.03).

### T58 b: T28 at s = 0.01, scanBelow 0.1, p50 at most 3.0 times the unfiltered p50 of the same arm, setting and ef, WITHOUT the exact-scan clause

| arm | pattern | ef | unfiltered p50 us | p50 us at s=0.01 | ratio | scan-first share of queries | fix9 ratio | verdict |
|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 50 | 433.4 | 622.1 | 1.44 | 1.000 | 5.49 | HOLDS |
| graph (live) | random | 100 | 764.6 | 599.5 | 0.78 | 1.000 | 3.84 | HOLDS |
| graph (live) | random | 200 | 1380.4 | 598.4 | 0.43 | 1.000 | 3.89 | HOLDS |
| graph (live) | range | 50 | 433.4 | 559.0 | 1.29 | 1.000 | 6.64 | HOLDS |
| graph (live) | range | 100 | 764.6 | 560.0 | 0.73 | 1.000 | 3.77 | HOLDS |
| graph (live) | range | 200 | 1380.4 | 558.4 | 0.40 | 1.000 | 3.82 | HOLDS |
| graph (live) | clustered | 50 | 433.4 | 597.1 | 1.38 | 1.000 | 6.92 | HOLDS |
| graph (live) | clustered | 100 | 764.6 | 597.3 | 0.78 | 1.000 | 3.87 | HOLDS |
| graph (live) | clustered | 200 | 1380.4 | 596.8 | 0.43 | 1.000 | 3.91 | HOLDS |
| graph (sealed) | random | 50 | 404.4 | 381.7 | 0.94 | 1.000 | 5.51 | HOLDS |
| graph (sealed) | random | 100 | 718.1 | 400.8 | 0.56 | 1.000 | 3.60 | HOLDS |
| graph (sealed) | random | 200 | 1281.1 | 417.1 | 0.33 | 1.000 | 3.76 | HOLDS |
| graph (sealed) | range | 50 | 404.4 | 369.5 | 0.91 | 1.000 | 6.10 | HOLDS |
| graph (sealed) | range | 100 | 718.1 | 376.5 | 0.52 | 1.000 | 3.50 | HOLDS |
| graph (sealed) | range | 200 | 1281.1 | 366.8 | 0.29 | 1.000 | 3.66 | HOLDS |
| graph (sealed) | clustered | 50 | 404.4 | 410.9 | 1.02 | 1.000 | 6.42 | HOLDS |
| graph (sealed) | clustered | 100 | 718.1 | 417.4 | 0.58 | 1.000 | 3.63 | HOLDS |
| graph (sealed) | clustered | 200 | 1281.1 | 401.1 | 0.31 | 1.000 | 3.76 | HOLDS |
| tier default | random | 50 | 2153.0 | 494.0 | 0.23 | 1.000 | 3.17 | HOLDS |
| tier default | random | 100 | 3693.6 | 495.4 | 0.13 | 1.000 | 3.73 | HOLDS |
| tier default | random | 200 | 6258.7 | 487.7 | 0.08 | 1.000 | 4.38 | HOLDS |
| tier default | range | 50 | 2153.0 | 458.3 | 0.21 | 1.000 | 2.97 | HOLDS |
| tier default | range | 100 | 3693.6 | 456.4 | 0.12 | 1.000 | 3.59 | HOLDS |
| tier default | range | 200 | 6258.7 | 452.7 | 0.07 | 1.000 | 4.32 | HOLDS |
| tier default | clustered | 50 | 2153.0 | 490.6 | 0.23 | 1.000 | 3.18 | HOLDS |
| tier default | clustered | 100 | 3693.6 | 488.2 | 0.13 | 1.000 | 3.71 | HOLDS |
| tier default | clustered | 200 | 6258.7 | 490.4 | 0.08 | 1.000 | 4.35 | HOLDS |
| tier cap 1 | random | 50 | 405.5 | 398.3 | 0.98 | 1.000 | 5.41 | HOLDS |
| tier cap 1 | random | 100 | 714.8 | 396.0 | 0.55 | 1.000 | 3.61 | HOLDS |
| tier cap 1 | random | 200 | 1283.0 | 397.0 | 0.31 | 1.000 | 3.79 | HOLDS |
| tier cap 1 | range | 50 | 405.5 | 377.4 | 0.93 | 1.000 | 6.25 | HOLDS |
| tier cap 1 | range | 100 | 714.8 | 377.1 | 0.53 | 1.000 | 3.58 | HOLDS |
| tier cap 1 | range | 200 | 1283.0 | 378.4 | 0.29 | 1.000 | 3.76 | HOLDS |
| tier cap 1 | clustered | 50 | 405.5 | 396.2 | 0.98 | 1.000 | 6.38 | HOLDS |
| tier cap 1 | clustered | 100 | 714.8 | 397.5 | 0.56 | 1.000 | 3.65 | HOLDS |
| tier cap 1 | clustered | 200 | 1283.0 | 397.7 | 0.31 | 1.000 | 3.81 | HOLDS |

**T58 b at scanBelow 0.1: HOLDS** (36 of 36 cells hold; the registered reading is the setting 0.03).

### T58 c: scanBelow 0.03 at s = 0.5 and 0.1 gives the answers of the walk (recall10 within 0.0005 of the same-build control and of the fix9 row, and no scan-first path); Amendment 1: a comparison is made only between rows of equal `tier_segmentSizes`

| arm | pattern | ef | s | recall10 at 0.03 | fix9 | control (off) | max abs diff (comparable legs) | calls_p50_frac at 0.03 | verdict |
|---|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 50 | 0.5 | 0.9797 | 0.9797 | 0.9797 | 0.0000 | 0.005 | HOLDS |
| graph (live) | random | 50 | 0.1 | 0.9867 | 0.9867 | 0.9867 | 0.0000 | 0.014 | HOLDS |
| graph (live) | random | 100 | 0.5 | 0.9935 | 0.9935 | 0.9935 | 0.0000 | 0.008 | HOLDS |
| graph (live) | random | 100 | 0.1 | 0.9867 | 0.9867 | 0.9867 | 0.0000 | 0.023 | HOLDS |
| graph (live) | range | 50 | 0.5 | 0.9747 | 0.9747 | 0.9747 | 0.0000 | 0.006 | HOLDS |
| graph (live) | range | 50 | 0.1 | 0.9813 | 0.9813 | 0.9813 | 0.0000 | 0.015 | HOLDS |
| graph (live) | range | 100 | 0.5 | 0.9906 | 0.9906 | 0.9906 | 0.0000 | 0.008 | HOLDS |
| graph (live) | range | 100 | 0.1 | 0.9813 | 0.9813 | 0.9813 | 0.0000 | 0.024 | HOLDS |
| graph (live) | clustered | 50 | 0.5 | 0.9800 | 0.9800 | 0.9800 | 0.0000 | 0.005 | HOLDS |
| graph (live) | clustered | 50 | 0.1 | 0.9273 | 0.9273 | 0.9273 | 0.0000 | 0.018 | HOLDS |
| graph (live) | clustered | 100 | 0.5 | 0.9899 | 0.9899 | 0.9899 | 0.0000 | 0.007 | HOLDS |
| graph (live) | clustered | 100 | 0.1 | 0.9445 | 0.9445 | 0.9445 | 0.0000 | 0.027 | HOLDS |
| graph (sealed) | random | 50 | 0.5 | 0.9797 | 0.9797 | 0.9797 | 0.0000 | 0.005 | HOLDS |
| graph (sealed) | random | 50 | 0.1 | 0.9867 | 0.9867 | 0.9867 | 0.0000 | 0.014 | HOLDS |
| graph (sealed) | random | 100 | 0.5 | 0.9935 | 0.9935 | 0.9935 | 0.0000 | 0.008 | HOLDS |
| graph (sealed) | random | 100 | 0.1 | 0.9867 | 0.9867 | 0.9867 | 0.0000 | 0.023 | HOLDS |
| graph (sealed) | range | 50 | 0.5 | 0.9747 | 0.9747 | 0.9747 | 0.0000 | 0.006 | HOLDS |
| graph (sealed) | range | 50 | 0.1 | 0.9813 | 0.9813 | 0.9813 | 0.0000 | 0.015 | HOLDS |
| graph (sealed) | range | 100 | 0.5 | 0.9906 | 0.9906 | 0.9906 | 0.0000 | 0.008 | HOLDS |
| graph (sealed) | range | 100 | 0.1 | 0.9813 | 0.9813 | 0.9813 | 0.0000 | 0.024 | HOLDS |
| graph (sealed) | clustered | 50 | 0.5 | 0.9800 | 0.9800 | 0.9800 | 0.0000 | 0.005 | HOLDS |
| graph (sealed) | clustered | 50 | 0.1 | 0.9273 | 0.9273 | 0.9273 | 0.0000 | 0.018 | HOLDS |
| graph (sealed) | clustered | 100 | 0.5 | 0.9899 | 0.9899 | 0.9899 | 0.0000 | 0.007 | HOLDS |
| graph (sealed) | clustered | 100 | 0.1 | 0.9445 | 0.9445 | 0.9445 | 0.0000 | 0.027 | HOLDS |
| tier default | random | 50 | 0.5 | 0.9940 | 0.9937 | 0.9936 | n/a | 0.031 | not comparable (layout differs) |
| tier default | random | 50 | 0.1 | 0.9911 | 0.9912 | 0.9908 | n/a | 0.075 | not comparable (layout differs) |
| tier default | random | 100 | 0.5 | 0.9987 | 0.9984 | 0.9986 | n/a | 0.044 | not comparable (layout differs) |
| tier default | random | 100 | 0.1 | 0.9982 | 0.9983 | 0.9982 | n/a | 0.128 | not comparable (layout differs) |
| tier default | range | 50 | 0.5 | 0.9925 | 0.9927 | 0.9924 | n/a | 0.444 | not comparable (layout differs) |
| tier default | range | 50 | 0.1 | 0.9865 | 0.9864 | 0.9853 | n/a | 0.625 | not comparable (layout differs) |
| tier default | range | 100 | 0.5 | 0.9982 | 0.9979 | 0.9980 | n/a | 0.450 | not comparable (layout differs) |
| tier default | range | 100 | 0.1 | 0.9969 | 0.9973 | 0.9969 | n/a | 0.652 | not comparable (layout differs) |
| tier default | clustered | 50 | 0.5 | 0.9919 | 0.9915 | 0.9917 | n/a | 0.030 | not comparable (layout differs) |
| tier default | clustered | 50 | 0.1 | 0.9625 | 0.9630 | 0.9621 | n/a | 0.083 | not comparable (layout differs) |
| tier default | clustered | 100 | 0.5 | 0.9973 | 0.9972 | 0.9972 | n/a | 0.043 | not comparable (layout differs) |
| tier default | clustered | 100 | 0.1 | 0.9887 | 0.9886 | 0.9888 | n/a | 0.138 | not comparable (layout differs) |
| tier cap 1 | random | 50 | 0.5 | 0.9787 | 0.9782 | 0.9780 | 0.0007 | 0.005 | FAILS |
| tier cap 1 | random | 50 | 0.1 | 0.9830 | 0.9835 | 0.9830 | 0.0005 | 0.014 | FAILS |
| tier cap 1 | random | 100 | 0.5 | 0.9922 | 0.9920 | 0.9921 | 0.0002 | 0.008 | HOLDS |
| tier cap 1 | random | 100 | 0.1 | 0.9830 | 0.9835 | 0.9830 | 0.0005 | 0.023 | FAILS |
| tier cap 1 | range | 50 | 0.5 | 0.9783 | 0.9778 | 0.9777 | 0.0006 | 0.005 | FAILS |
| tier cap 1 | range | 50 | 0.1 | 0.9873 | 0.9868 | 0.9868 | 0.0005 | 0.013 | HOLDS |
| tier cap 1 | range | 100 | 0.5 | 0.9905 | 0.9905 | 0.9905 | 0.0000 | 0.008 | HOLDS |
| tier cap 1 | range | 100 | 0.1 | 0.9874 | 0.9869 | 0.9869 | 0.0005 | 0.021 | FAILS |
| tier cap 1 | clustered | 50 | 0.5 | 0.9767 | 0.9766 | 0.9773 | 0.0006 | 0.005 | FAILS |
| tier cap 1 | clustered | 50 | 0.1 | 0.9247 | 0.9245 | 0.9250 | 0.0003 | 0.018 | HOLDS |
| tier cap 1 | clustered | 100 | 0.5 | 0.9885 | 0.9886 | 0.9885 | 0.0001 | 0.007 | HOLDS |
| tier cap 1 | clustered | 100 | 0.1 | 0.9439 | 0.9432 | 0.9441 | 0.0007 | 0.028 | FAILS |

| arm | cells | comparable | not comparable (layout differs) | hold | fail | fix9 leg dropped (fix9 layout differs) | verdict for the arm |
|---|---|---|---|---|---|---|---|
| graph (live) | 12 | 12 | 0 | 12 | 0 | 0 | HOLDS |
| graph (sealed) | 12 | 12 | 0 | 12 | 0 | 0 | HOLDS |
| tier default | 12 | 0 | 12 | 0 | 0 | 0 | not decidable from this run |
| tier cap 1 | 12 | 12 | 0 | 5 | 7 | 0 | FAILS |

**T58 c: FAILS for tier cap 1** (29 cells hold, 7 fail, 12 of 48 not comparable (layout differs); largest abs diff against fix9 0.0007, against the same-build control 0.0007, over comparable legs only). Equality of recall10 is the check the rows allow: they hold no answers. The walk-path check (calls_p50_frac below 0.5) needs no second row and is applied to every cell: 2 violations: tier default range ef=50 s=0.1 calls_p50_frac 0.6245; tier default range ef=100 s=0.1 calls_p50_frac 0.652.

### T59 a: the cost of the 256-call sample at s = 0.5, ef 100, scanBelow 0.03: p50 at most 1.05 times the fix9 row (the same-build control beside it)

| arm | pattern | p50 us at scanBelow | fix9 p50 us | ratio to fix9 | control p50 us | ratio to control | control/fix9 | verdict (against fix9) |
|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 1349.6 | 1348.3 | 1.001 | 1348.0 | 1.001 | 1.000 | HOLDS |
| graph (live) | range | 1370.8 | 1366.0 | 1.004 | 1364.6 | 1.005 | 0.999 | HOLDS |
| graph (live) | clustered | 1279.6 | 1280.0 | 1.000 | 1282.4 | 0.998 | 1.002 | HOLDS |
| graph (sealed) | random | 1268.3 | 1265.5 | 1.002 | 1267.8 | 1.000 | 1.002 | HOLDS |
| graph (sealed) | range | 1282.9 | 1277.2 | 1.004 | 1282.9 | 1.000 | 1.004 | HOLDS |
| graph (sealed) | clustered | 1205.3 | 1199.2 | 1.005 | 1201.9 | 1.003 | 1.002 | HOLDS |
| tier default | random | 6244.5 | 6224.1 | 1.003 | 6202.5 | 1.007 | 0.997 | HOLDS |
| tier default | range | 3329.9 | 5461.3 | 0.610 | 5442.2 | 0.612 | 0.997 | HOLDS |
| tier default | clustered | 6444.2 | 6403.6 | 1.006 | 6405.3 | 1.006 | 1.000 | HOLDS |
| tier cap 1 | random | 1265.3 | 1270.9 | 0.996 | 1259.2 | 1.005 | 0.991 | HOLDS |
| tier cap 1 | range | 1273.7 | 1270.7 | 1.002 | 1269.2 | 1.004 | 0.999 | HOLDS |
| tier cap 1 | clustered | 1208.7 | 1200.1 | 1.007 | 1199.2 | 1.008 | 0.999 | HOLDS |

**T59 a at scanBelow 0.03: HOLDS** (12 of 12). The column control/fix9 is the build and run-to-run spread with the option off: a ratio to fix9 inside that spread is not the sampling.

### T59 a: the cost of the 256-call sample at s = 0.5, ef 100, scanBelow 0.1: p50 at most 1.05 times the fix9 row (the same-build control beside it)

| arm | pattern | p50 us at scanBelow | fix9 p50 us | ratio to fix9 | control p50 us | ratio to control | control/fix9 | verdict (against fix9) |
|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 1360.8 | 1348.3 | 1.009 | 1348.0 | 1.010 | 1.000 | HOLDS |
| graph (live) | range | 1376.4 | 1366.0 | 1.008 | 1364.6 | 1.009 | 0.999 | HOLDS |
| graph (live) | clustered | 1289.1 | 1280.0 | 1.007 | 1282.4 | 1.005 | 1.002 | HOLDS |
| graph (sealed) | random | 1268.8 | 1265.5 | 1.003 | 1267.8 | 1.001 | 1.002 | HOLDS |
| graph (sealed) | range | 1283.6 | 1277.2 | 1.005 | 1282.9 | 1.001 | 1.004 | HOLDS |
| graph (sealed) | clustered | 1207.0 | 1199.2 | 1.006 | 1201.9 | 1.004 | 1.002 | HOLDS |
| tier default | random | 6250.5 | 6224.1 | 1.004 | 6202.5 | 1.008 | 0.997 | HOLDS |
| tier default | range | 3342.1 | 5461.3 | 0.612 | 5442.2 | 0.614 | 0.997 | HOLDS |
| tier default | clustered | 6430.9 | 6403.6 | 1.004 | 6405.3 | 1.004 | 1.000 | HOLDS |
| tier cap 1 | random | 1268.4 | 1270.9 | 0.998 | 1259.2 | 1.007 | 0.991 | HOLDS |
| tier cap 1 | range | 1276.8 | 1270.7 | 1.005 | 1269.2 | 1.006 | 0.999 | HOLDS |
| tier cap 1 | clustered | 1203.8 | 1200.1 | 1.003 | 1199.2 | 1.004 | 0.999 | HOLDS |

**T59 a at scanBelow 0.1: HOLDS** (12 of 12). The column control/fix9 is the build and run-to-run spread with the option off: a ratio to fix9 inside that spread is not the sampling.

### T59 b (descriptive, no bar): the clustered gap of T27 at s = 0.1, and what scanBelow 0.1 does to it

| arm | pattern | ef | unfiltered recall10 (control) | recall10 off | recall10 at 0.03 | recall10 at 0.1 | path at 0.1 (scan-first share) | p50 us off | p50 us at 0.1 | ratio 0.1 / off |
|---|---|---|---|---|---|---|---|---|---|---|
| graph (live) | random | 50 | 0.9598 | 0.9867 | 0.9867 | 0.9867 | 0.000 | 2152.6 | 2177.9 | 1.01 |
| graph (live) | random | 100 | 0.9841 | 0.9867 | 0.9867 | 0.9867 | 0.000 | 2203.7 | 2218.6 | 1.01 |
| graph (live) | range | 50 | 0.9598 | 0.9813 | 0.9813 | 1.0000 | 1.000 | 2159.1 | 2409.0 | 1.12 |
| graph (live) | range | 100 | 0.9841 | 0.9813 | 0.9813 | 1.0000 | 1.000 | 2206.9 | 2414.2 | 1.09 |
| graph (live) | clustered | 50 | 0.9598 | 0.9273 | 0.9273 | 0.9273 | 0.000 | 2180.9 | 2198.5 | 1.01 |
| graph (live) | clustered | 100 | 0.9841 | 0.9445 | 0.9445 | 0.9445 | 0.000 | 2223.3 | 2253.3 | 1.01 |
| graph (sealed) | random | 50 | 0.9598 | 0.9867 | 0.9867 | 0.9867 | 0.000 | 2028.0 | 2025.7 | 1.00 |
| graph (sealed) | random | 100 | 0.9841 | 0.9867 | 0.9867 | 0.9867 | 0.000 | 2074.7 | 2078.6 | 1.00 |
| graph (sealed) | range | 50 | 0.9598 | 0.9813 | 0.9813 | 1.0000 | 1.000 | 2031.9 | 2053.6 | 1.01 |
| graph (sealed) | range | 100 | 0.9841 | 0.9813 | 0.9813 | 1.0000 | 1.000 | 2075.5 | 2057.4 | 0.99 |
| graph (sealed) | clustered | 50 | 0.9598 | 0.9273 | 0.9273 | 0.9273 | 0.000 | 2046.8 | 2049.8 | 1.00 |
| graph (sealed) | clustered | 100 | 0.9841 | 0.9445 | 0.9445 | 0.9445 | 0.000 | 2094.9 | 2085.4 | 1.00 |
| tier default | random | 50 | 0.9865 | 0.9908 | 0.9911 | 0.9906 | 0.000 | 6079.6 | 5383.1 | 0.89 |
| tier default | random | 100 | 0.9954 | 0.9982 | 0.9982 | 0.9983 | 0.000 | 12691.3 | 10924.7 | 0.86 |
| tier default | range | 50 | 0.9865 | 0.9853 | 0.9865 | 0.9864 | 1.000 | 5601.2 | 957.8 | 0.17 |
| tier default | range | 100 | 0.9954 | 0.9969 | 0.9969 | 0.9972 | 1.000 | 11504.8 | 1183.9 | 0.10 |
| tier default | clustered | 50 | 0.9865 | 0.9621 | 0.9625 | 0.9756 | 0.000 | 6101.1 | 4702.8 | 0.77 |
| tier default | clustered | 100 | 0.9954 | 0.9888 | 0.9887 | 0.9912 | 0.000 | 12674.9 | 7896.2 | 0.62 |
| tier cap 1 | random | 50 | 0.9609 | 0.9830 | 0.9830 | 1.0000 | 1.000 | 2021.1 | 3587.9 | 1.78 |
| tier cap 1 | random | 100 | 0.9838 | 0.9830 | 0.9830 | 1.0000 | 1.000 | 2061.0 | 3593.3 | 1.74 |
| tier cap 1 | range | 50 | 0.9609 | 0.9868 | 0.9873 | 0.9873 | 0.000 | 2023.3 | 2028.1 | 1.00 |
| tier cap 1 | range | 100 | 0.9838 | 0.9869 | 0.9874 | 0.9874 | 0.000 | 2060.8 | 2074.7 | 1.01 |
| tier cap 1 | clustered | 50 | 0.9609 | 0.9250 | 0.9247 | 0.9255 | 0.000 | 2040.9 | 2047.7 | 1.00 |
| tier cap 1 | clustered | 100 | 0.9838 | 0.9441 | 0.9439 | 0.9442 | 0.000 | 2083.9 | 2095.8 | 1.01 |

The T27 bar (recall10 at s = 0.5 and 0.1 at least the unfiltered recall10 minus 0.02) is restated per cell by the old scorer; this table only shows the rerun beside the control and the p50 cost of the scan at scanBelow 0.1. The path column counts a query as scan-first when its call count is at least half of n (calls_p50_frac at least 0.5) and not above the scan-first bound.

Repetition (n = 1 per cell, one JVM per arm and setting): any claim of 1.3x or more between two settings needs 5 or more JVMs per arm (DECISIONS #240). Cells where scanBelow 0.03 and the control are within 1.3x: 44 of 96 (not a finding either way).

## Validity

- every (arm, setting, cell) row present, cpus 4, one `sources` value starting `tiervec@`, `scan_below` read back equal to the setting, tier_failures 0: all hold
