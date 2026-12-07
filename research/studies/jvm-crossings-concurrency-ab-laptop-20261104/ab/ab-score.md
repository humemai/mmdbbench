| figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] |
|---|---|---|---|---|
| cut_t2_us | gating | 10 | 0.489 [0.475, 0.499] | 0.987 [0.960, 1.006] (n 10) |
| cut_t1_us | guard | 10 | 0.510 [0.507, 0.514] | 0.988 [0.974, 1.014] (n 10) |
| d1_t2_us | control | 10 | 1.016 [0.978, 1.037] | 1.007 [0.967, 1.038] (n 10) |
| cut_t2_rd_us | info | 10 | 0.476 [0.461, 0.487] | 0.986 [0.957, 1.007] (n 10) |
| cut_t2_wr_us | info | 10 | 0.992 [0.945, 1.007] | 0.990 [0.965, 1.012] (n 10) |
| d1_t2_rd_us | info | 10 | 1.018 [0.976, 1.040] | 1.007 [0.963, 1.041] (n 10) |
| d1_t2_wr_us | info | 10 | 0.982 [0.965, 0.997] | 0.994 [0.978, 1.007] (n 10) |

A/A clean: True; gating win (upper < 0.98): True; guard not worse (lower <= 1.03): True; control median in band: True; regressions: none
VERDICT: SHIP: PR 214's read cuts lower the cost of the mixed window at 2 threads (claim allowed, with the interval)
ok
