# ab.py score: PR #521 float32 tail for the batches after the first (arcadedb_n_next_bin)

One image, arms differ only by ARCADEDB_NATIVE_NEXT_BIN: A = 0 (text path), B = unset (float32 tail), Z = 0 again (A/A control). ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (time figures) or smaller (peak RSS).

| role | figure | pair | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| primary | wide10k_ms | B/A: float32 tail vs text | 10 | 0.431 | [0.430, 0.433] | B better by 57 to 57 percent |
| primary | wide10k_ms | Z/A: A/A control | 11 | 1.001 | [0.999, 1.003] | no detectable difference |
| primary | wide100k_ms | B/A: float32 tail vs text | 10 | 0.456 | [0.454, 0.458] | B better by 54 to 55 percent |
| primary | wide100k_ms | Z/A: A/A control | 11 | 1.002 | [0.999, 1.005] | no detectable difference |
| guard | pt_sql_us | B/A: float32 tail vs text | 10 | 1.005 | [0.995, 1.010] | no detectable difference |
| guard | pt_sql_us | Z/A: A/A control | 11 | 0.995 | [0.990, 1.004] | no detectable difference |
| guard | pt_cypher_us | B/A: float32 tail vs text | 10 | 1.002 | [0.998, 1.009] | no detectable difference |
| guard | pt_cypher_us | Z/A: A/A control | 11 | 0.993 | [0.992, 1.000] | B better by 0 to 1 percent |
| guard | hop2_us | B/A: float32 tail vs text | 10 | 0.994 | [0.991, 0.995] | B better by 1 to 1 percent |
| guard | hop2_us | Z/A: A/A control | 11 | 1.001 | [0.997, 1.003] | no detectable difference |
| guard | agg_ms | B/A: float32 tail vs text | 10 | 1.001 | [0.999, 1.003] | no detectable difference |
| guard | agg_ms | Z/A: A/A control | 11 | 1.000 | [0.998, 1.004] | no detectable difference |
| guard | smallvec_us | B/A: float32 tail vs text | 10 | 0.998 | [0.990, 1.001] | no detectable difference |
| guard | smallvec_us | Z/A: A/A control | 11 | 1.000 | [0.994, 1.007] | no detectable difference |
| reported | peak_rss_mib | B/A: float32 tail vs text | 10 | 1.005 | [0.994, 1.008] | no detectable difference |
| reported | peak_rss_mib | Z/A: A/A control | 11 | 1.000 | [0.997, 1.001] | no detectable difference |

## Decoded-row digests

All runs agree: yes (agg 9f156eaa49721477127b, hop2 43f975ac402e6fb95c63, pt_cypher 04b140d6acac4d11ae72, pt_sql 7690c1dd1c52c47e6b3f, smallvec 39f441941bd97fde2856, wide100k 0348ae9cfb02e72506e6, wide10k 6249a587eca4b42557f6)

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): merge #521 when both primary figures have a B/A 95% CI upper bound < 1.00 and no guard figure has a B/A CI lower bound > 1.03. Valid only with >= 10 clean pairs per figure (B/A and Z/A), no COLLISION, every Z/A CI containing 1.00, equal digests.

| role | figure | B/A median | B/A 95% CI | Z/A 95% CI | test | result |
|---|---|---|---|---|---|---|
| primary | wide10k_ms | 0.431 | [0.43, 0.433] | [0.999, 1.003] | upper < 1.00 | pass |
| primary | wide100k_ms | 0.456 | [0.454, 0.458] | [0.999, 1.005] | upper < 1.00 | pass |
| guard | pt_sql_us | 1.005 | [0.995, 1.01] | [0.99, 1.004] | lower <= 1.03 | pass |
| guard | pt_cypher_us | 1.002 | [0.998, 1.009] | [0.992, 1.0] | lower <= 1.03 | pass |
| guard | hop2_us | 0.994 | [0.991, 0.995] | [0.997, 1.003] | lower <= 1.03 | pass |
| guard | agg_ms | 1.001 | [0.999, 1.003] | [0.998, 1.004] | lower <= 1.03 | pass |
| guard | smallvec_us | 0.998 | [0.99, 1.001] | [0.994, 1.007] | lower <= 1.03 | pass |

- MERGE #521: both primary figures are faster with confidence and no guard figure regressed by more than 3% with confidence.

**Result: ok (valid: every primary and guard figure has >= 10 clean pairs for B/A and Z/A, no COLLISION, every A/A control contains 1.00, equal digests).**
