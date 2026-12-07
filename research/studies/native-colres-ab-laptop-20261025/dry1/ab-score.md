# ab.py score: PR #526 native columnar result frames (arcadedb_n_exec_col / arcadedb_n_next_col)

One image, arms differ only by ARCADEDB_NATIVE_COLRES: A = 0 (JSON text with #521's float32 tail), B = unset (frames, minimum 16 rows), Z = 0 again (A/A control). ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (time figures) or smaller (peak RSS).

| role | figure | pair | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| wide | wide10k_proj_ms | B/A: columnar frames (default) vs JSON text | 0 | - | - | too few clean pairs (need >= 7) |
| wide | wide10k_proj_ms | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |
| wide | wide10k_star_ms | B/A: columnar frames (default) vs JSON text | 0 | - | - | too few clean pairs (need >= 7) |
| wide | wide10k_star_ms | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |
| wide | wide100k_proj_ms | B/A: columnar frames (default) vs JSON text | 0 | - | - | too few clean pairs (need >= 7) |
| wide | wide100k_proj_ms | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |
| point | pt_sql_rec_us | B/A: columnar frames (default) vs JSON text | 0 | - | - | too few clean pairs (need >= 7) |
| point | pt_sql_rec_us | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |
| point | pt_sql_scalar_us | B/A: columnar frames (default) vs JSON text | 0 | - | - | too few clean pairs (need >= 7) |
| point | pt_sql_scalar_us | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |
| point | pt_cypher_us | B/A: columnar frames (default) vs JSON text | 0 | - | - | too few clean pairs (need >= 7) |
| point | pt_cypher_us | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |
| guard | hop2_us | B/A: columnar frames (default) vs JSON text | 0 | - | - | too few clean pairs (need >= 7) |
| guard | hop2_us | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |
| guard | agg_ms | B/A: columnar frames (default) vs JSON text | 0 | - | - | too few clean pairs (need >= 7) |
| guard | agg_ms | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |
| reported | peak_rss_mib | B/A: columnar frames (default) vs JSON text | 0 | - | - | too few clean pairs (need >= 7) |
| reported | peak_rss_mib | Z/A: A/A control | 0 | - | - | too few clean pairs (need >= 7) |

## Decoded-row digests

All runs agree: yes (agg 9920b76547882fe6ad59, hop2 1fbaf2a66ec278c2c5ea, pt_cypher 4f0771390e781b8d1663, pt_sql_rec c0555065c73554134ada, pt_sql_scalar ce2fd77b1b33eb6e5971, rids_pt a406ad4345f3dec4338b, rids_star 92730c7ad695fb5d2002, wide100k_proj a114b5dd0194ea7bef5b, wide10k_proj 359a077486333c1c57a1, wide10k_star 359a077486333c1c57a1)

## Verdict by the rule (generated)

Rule (README.md, copied from the design note before any run): wide SELECTs: median B/A <= 0.85 and CI upper < 1.0 on wide10k_proj, wide10k_star and wide100k_proj, equal digests, peak RSS (wide100k_proj) <= +10% -> columns become the default (0.85-0.95: rerun with 20 pairs; still above 0.85: opt-in); point lookups at the default: median <= 1.00 and CI upper <= 1.02, else the buffer reuse is reverted to call_bin below the minimum; guards hop2 / agg: CI upper <= 1.03. Valid only with >= 10 clean pairs per figure (B/A and Z/A), no COLLISION, every Z/A CI containing 1.00, equal digests.

| role | figure | B/A median | B/A 95% CI | Z/A 95% CI | test | result |
|---|---|---|---|---|---|---|
| wide | wide10k_proj_ms | - | - | - | median <= 0.85, upper < 1.0 | no data |
| wide | wide10k_star_ms | - | - | - | median <= 0.85, upper < 1.0 | no data |
| wide | wide100k_proj_ms | - | - | - | median <= 0.85, upper < 1.0 | no data |
| point | pt_sql_rec_us | - | - | - | median <= 1.00, upper <= 1.02 | no data |
| point | pt_sql_scalar_us | - | - | - | median <= 1.00, upper <= 1.02 | no data |
| point | pt_cypher_us | - | - | - | median <= 1.00, upper <= 1.02 | no data |
| guard | hop2_us | - | - | - | upper <= 1.03 | no data |
| guard | agg_ms | - | - | - | upper <= 1.03 | no data |
| reported | peak_rss_mib | - | - | - | median <= 1.10 (peak RSS, wide100k_proj) | no data |

- No decision: the study is WEAK (see the result line); rerun, do not read the table above as an answer.

**Result: WEAK, not reportable, rerun (B/A: columnar frames (default) vs JSON text wide10k_proj_ms: 0 clean pairs (need 10); Z/A: A/A control wide10k_proj_ms: 0 clean pairs (need 10); B/A: columnar frames (default) vs JSON text wide10k_star_ms: 0 clean pairs (need 10); Z/A: A/A control wide10k_star_ms: 0 clean pairs (need 10); B/A: columnar frames (default) vs JSON text wide100k_proj_ms: 0 clean pairs (need 10); Z/A: A/A control wide100k_proj_ms: 0 clean pairs (need 10); B/A: columnar frames (default) vs JSON text pt_sql_rec_us: 0 clean pairs (need 10); Z/A: A/A control pt_sql_rec_us: 0 clean pairs (need 10); B/A: columnar frames (default) vs JSON text pt_sql_scalar_us: 0 clean pairs (need 10); Z/A: A/A control pt_sql_scalar_us: 0 clean pairs (need 10); B/A: columnar frames (default) vs JSON text pt_cypher_us: 0 clean pairs (need 10); Z/A: A/A control pt_cypher_us: 0 clean pairs (need 10); B/A: columnar frames (default) vs JSON text hop2_us: 0 clean pairs (need 10); Z/A: A/A control hop2_us: 0 clean pairs (need 10); B/A: columnar frames (default) vs JSON text agg_ms: 0 clean pairs (need 10); Z/A: A/A control agg_ms: 0 clean pairs (need 10); B/A peak_rss_mib: 0 clean pairs (need 10)).**
