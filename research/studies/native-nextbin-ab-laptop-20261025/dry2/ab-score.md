# ab.py score: PR #521 float32 tail for the batches after the first (arcadedb_n_next_bin)

One image, arms differ only by ARCADEDB_NATIVE_NEXT_BIN: A = 0 (text path), B = unset (float32 tail), Z = 0 again (A/A control). ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (time figures) or smaller (peak RSS).

| role | figure | pair | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| primary | wide10k_ms | B/A: float32 tail vs text | 0 | - | - | too few clean pairs (need >= 7) |
| primary | wide10k_ms | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |
| primary | wide100k_ms | B/A: float32 tail vs text | 0 | - | - | too few clean pairs (need >= 7) |
| primary | wide100k_ms | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |
| guard | pt_sql_us | B/A: float32 tail vs text | 0 | - | - | too few clean pairs (need >= 7) |
| guard | pt_sql_us | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |
| guard | pt_cypher_us | B/A: float32 tail vs text | 0 | - | - | too few clean pairs (need >= 7) |
| guard | pt_cypher_us | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |
| guard | hop2_us | B/A: float32 tail vs text | 0 | - | - | too few clean pairs (need >= 7) |
| guard | hop2_us | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |
| guard | agg_ms | B/A: float32 tail vs text | 0 | - | - | too few clean pairs (need >= 7) |
| guard | agg_ms | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |
| guard | smallvec_us | B/A: float32 tail vs text | 0 | - | - | too few clean pairs (need >= 7) |
| guard | smallvec_us | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |
| reported | peak_rss_mib | B/A: float32 tail vs text | 0 | - | - | too few clean pairs (need >= 7) |
| reported | peak_rss_mib | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |

## Decoded-row digests

All runs agree: yes (agg 9f156eaa49721477127b, hop2 43f975ac402e6fb95c63, pt_cypher 04b140d6acac4d11ae72, pt_sql 7690c1dd1c52c47e6b3f, smallvec 39f441941bd97fde2856, wide100k 0348ae9cfb02e72506e6, wide10k 6249a587eca4b42557f6)

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): merge #521 when both primary figures have a B/A 95% CI upper bound < 1.00 and no guard figure has a B/A CI lower bound > 1.03. Valid only with >= 10 clean pairs per figure (B/A and Z/A), no COLLISION, every Z/A CI containing 1.00, equal digests.

| role | figure | B/A median | B/A 95% CI | Z/A 95% CI | test | result |
|---|---|---|---|---|---|---|
| primary | wide10k_ms | - | - | - | - | no data |
| primary | wide100k_ms | - | - | - | - | no data |
| guard | pt_sql_us | - | - | - | - | no data |
| guard | pt_cypher_us | - | - | - | - | no data |
| guard | hop2_us | - | - | - | - | no data |
| guard | agg_ms | - | - | - | - | no data |
| guard | smallvec_us | - | - | - | - | no data |

- No decision: the study is WEAK (see the result line); rerun, do not read the table above as an answer.

**Result: WEAK, not reportable, rerun (B/A: float32 tail vs text wide10k_ms: 0 clean pairs (need 10); Z/A: A/A control wide10k_ms: 0 clean pairs (need 10); B/A: float32 tail vs text wide100k_ms: 0 clean pairs (need 10); Z/A: A/A control wide100k_ms: 0 clean pairs (need 10); B/A: float32 tail vs text pt_sql_us: 0 clean pairs (need 10); Z/A: A/A control pt_sql_us: 0 clean pairs (need 10); B/A: float32 tail vs text pt_cypher_us: 0 clean pairs (need 10); Z/A: A/A control pt_cypher_us: 0 clean pairs (need 10); B/A: float32 tail vs text hop2_us: 0 clean pairs (need 10); Z/A: A/A control hop2_us: 0 clean pairs (need 10); B/A: float32 tail vs text agg_ms: 0 clean pairs (need 10); Z/A: A/A control agg_ms: 0 clean pairs (need 10); B/A: float32 tail vs text smallvec_us: 0 clean pairs (need 10); Z/A: A/A control smallvec_us: 0 clean pairs (need 10)).**
