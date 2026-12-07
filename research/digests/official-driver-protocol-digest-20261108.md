# Official driver protocol study, rerun v2: digest (generated)

Generated from the two ab-score.md files by `research/official-driver-protocol-digest-20261108.py`; do not edit by hand. Ratio B/A, above 1 means B is slower. X is `arcadedb-driver` 0.4.0 (sync, httpx), L the lean `http.client` client on the same HTTP protocol, O driver 0.2.0, G `arcadedb-driver-grpc` 0.4.0. 95% confidence interval of the median of the paired ratios.

## Validity (rule 4) and verdict (rule 3)

| unit | runs line | verdict line |
|---|---|---|
| native | 153 client runs, 17 rounds. INVALID: none. WEAK: none. | SLOW: gating CI lower end > 1.30 on ['sql.read1', 'cy.read1', 'sql.read100', 'sql.update1', 'sql.tx1'] |
| jvm | 117 client runs, 13 rounds. INVALID: none. WEAK: none. | SLOW: gating CI lower end > 1.30 on ['sql.read1', 'cy.read1', 'sql.read100', 'sql.update1', 'sql.tx1'] |

A/A control (X against a second copy of X, called Z), p50, all ops: native: lowest median 0.988, highest 1.013, lowest clean pairs 16; jvm: lowest median 0.983, highest 1.009, lowest clean pairs 12.

## Ratio X/L (the gating pair), p50 latency

| op | native | jvm |
|---|---|---|
| cy.bulk | 1.11 [1.08, 1.14] | 1.12 [1.12, 1.13] |
| cy.read1 | 2.12 [2.06, 2.14] | 2.36 [2.33, 2.39] |
| cy.read100 | 1.45 [1.44, 1.48] | 1.63 [1.59, 1.65] |
| ndjson.read5000 | 1.02 [1.02, 1.04] | 1.25 [1.24, 1.27] |
| ping | 2.80 [2.77, 2.83] | 3.04 [2.92, 3.06] |
| sql.bulk | 1.04 [1.00, 1.17] | 1.02 [1.01, 1.03] |
| sql.ins200 | 1.17 [1.15, 1.18] | 1.30 [1.28, 1.31] |
| sql.noop | 2.14 [2.10, 2.15] | 2.37 [2.31, 2.39] |
| sql.read1 | 2.00 [1.97, 2.06] | 2.23 [2.13, 2.28] |
| sql.read100 | 1.44 [1.43, 1.46] | 1.59 [1.47, 1.62] |
| sql.read5000 | 1.02 [1.01, 1.07] | 1.03 [1.02, 1.04] |
| sql.tx1 | 2.34 [2.31, 2.37] | 2.51 [2.49, 2.51] |
| sql.update1 | 1.63 [1.60, 1.65] | 1.57 [1.54, 1.60] |
| vec.sql | 1.27 [1.26, 1.28] | 1.37 [1.35, 1.39] |

## Ratio X/L, CPU time per call

| op | native | jvm |
|---|---|---|
| cy.bulk | 1.35 [1.33, 1.35] | 1.35 [1.34, 1.37] |
| cy.read1 | 3.03 [2.99, 3.07] | 2.99 [2.97, 3.02] |
| cy.read100 | 2.44 [2.36, 2.46] | 2.38 [2.34, 2.46] |
| ndjson.read5000 | 2.45 [2.43, 2.46] | 2.46 [2.46, 2.49] |
| ping | 3.88 [3.87, 3.91] | 3.93 [3.90, 3.97] |
| sql.bulk | 1.16 [1.16, 1.18] | 1.15 [1.15, 1.18] |
| sql.ins200 | 1.85 [1.80, 1.88] | 1.82 [1.81, 1.89] |
| sql.noop | 3.02 [2.99, 3.06] | 3.00 [2.94, 3.06] |
| sql.read1 | 3.01 [2.98, 3.04] | 2.91 [2.81, 2.96] |
| sql.read100 | 2.38 [2.31, 2.42] | 2.32 [2.30, 2.37] |
| sql.read5000 | 1.26 [1.25, 1.28] | 1.22 [1.21, 1.24] |
| sql.tx1 | 3.80 [3.76, 3.90] | 3.85 [3.83, 3.91] |
| sql.update1 | 2.71 [2.64, 2.77] | 2.54 [2.50, 2.56] |
| vec.sql | 2.15 [2.11, 2.17] | 2.05 [2.02, 2.08] |

## Ratio X/L, p99 latency

| op | native | jvm |
|---|---|---|
| cy.bulk | 1.15 [1.05, 1.35] | 1.11 [1.03, 1.18] |
| cy.read1 | 2.23 [2.05, 2.39] | 2.80 [2.65, 3.17] |
| cy.read100 | 1.59 [1.49, 1.70] | 1.74 [1.68, 1.91] |
| ndjson.read5000 | 1.20 [0.98, 1.28] | 1.59 [1.56, 1.64] |
| ping | 4.05 [3.84, 4.64] | 4.29 [4.17, 5.03] |
| sql.bulk | 1.00 [0.95, 1.18] | 1.34 [1.31, 1.36] |
| sql.ins200 | 1.07 [0.85, 1.52] | 1.64 [1.54, 2.13] |
| sql.noop | 2.47 [2.35, 2.71] | 3.12 [2.83, 3.36] |
| sql.read1 | 1.95 [1.94, 2.01] | 2.24 [2.15, 2.39] |
| sql.read100 | 1.57 [1.51, 1.60] | 1.65 [1.63, 1.76] |
| sql.read5000 | 1.04 [0.98, 1.07] | 0.97 [0.91, 1.09] |
| sql.tx1 | 2.33 [2.16, 2.46] | 2.75 [2.57, 2.81] |
| sql.update1 | 2.06 [2.00, 2.12] | 2.29 [2.15, 2.42] |
| vec.sql | 1.37 [1.29, 1.44] | 1.56 [1.48, 1.59] |

## Ratio X/O, p50 (O is driver 0.2.0, the old pin; below 1 means 0.4.0 is FASTER than 0.2.0)

| op | native | jvm |
|---|---|---|
| cy.bulk | 1.00 [0.95, 1.05] | 1.01 [1.01, 1.02] |
| cy.read1 | 0.83 [0.82, 0.83] | 0.82 [0.81, 0.82] |
| cy.read100 | 0.86 [0.85, 0.87] | 0.85 [0.84, 0.86] |
| ndjson.read5000 | 1.00 [0.97, 1.00] | 1.03 [0.98, 1.03] |
| ping | 1.00 [0.99, 1.01] | 1.00 [0.97, 1.01] |
| sql.bulk | 0.89 [0.76, 1.02] | 0.87 [0.87, 0.88] |
| sql.ins200 | 0.90 [0.88, 0.91] | 0.87 [0.85, 0.89] |
| sql.noop | 0.81 [0.81, 0.81] | 0.80 [0.79, 0.80] |
| sql.read1 | 0.84 [0.84, 0.85] | 0.85 [0.83, 0.88] |
| sql.read100 | 0.86 [0.85, 0.87] | 0.85 [0.77, 0.87] |
| sql.read5000 | 0.92 [0.91, 0.93] | 0.86 [0.86, 0.87] |
| sql.tx1 | 1.04 [1.03, 1.05] | 1.04 [1.04, 1.05] |
| sql.update1 | 0.86 [0.85, 0.86] | 0.77 [0.75, 0.79] |
| vec.sql | 0.93 [0.92, 0.93] | 0.90 [0.89, 0.91] |

## Ratio G/L, p50 (G is the gRPC driver; above 1 means gRPC is SLOWER than the lean HTTP client: does gRPC pay for any call kind)

| op | native | jvm |
|---|---|---|
| cy.bulk | 0.90 [0.84, 0.97] | 0.85 [0.84, 0.86] |
| cy.read1 | 1.97 [1.91, 2.03] | 1.75 [1.73, 1.80] |
| cy.read100 | 2.02 [2.00, 2.07] | 2.33 [2.31, 2.34] |
| ndjson.read5000 | 1.02 [1.01, 1.05] | 0.90 [0.89, 0.91] |
| ping | 1.61 [1.58, 1.62] | 1.43 [1.41, 1.46] |
| sql.bulk | 0.67 [0.57, 0.83] | 0.92 [0.90, 0.92] |
| sql.noop | 1.94 [1.89, 1.97] | 1.69 [1.67, 1.76] |
| sql.read1 | 1.75 [1.71, 1.77] | 1.56 [1.53, 1.63] |
| sql.read100 | 1.92 [1.91, 1.97] | 2.12 [2.09, 2.14] |
| sql.read5000 | 1.76 [1.67, 1.77] | 2.08 [2.08, 2.10] |
| sql.tx1 | 1.72 [1.67, 1.75] | 1.65 [1.64, 1.65] |
| sql.update1 | 1.16 [1.13, 1.17] | 0.98 [0.97, 1.00] |
| vec.sql | 1.15 [1.14, 1.16] | 1.20 [1.20, 1.21] |
