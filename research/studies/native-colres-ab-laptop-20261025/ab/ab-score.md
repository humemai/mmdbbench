# ab.py score: PR #526 native columnar result frames (arcadedb_n_exec_col / arcadedb_n_next_col)

One image, arms differ only by ARCADEDB_NATIVE_COLRES: A = 0 (JSON text with #521's float32 tail), B = unset (frames, minimum 16 rows), Z = 0 again (A/A control). ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (time figures) or smaller (peak RSS).

| role | figure | pair | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| wide | wide10k_proj_ms | B/A: columnar frames (default) vs JSON text | 28 | 0.731 | [0.729, 0.734] | B better by 27 to 27 percent |
| wide | wide10k_proj_ms | Z/A: A/A control | 26 | 1.001 | [0.998, 1.004] | no detectable difference |
| wide | wide10k_star_ms | B/A: columnar frames (default) vs JSON text | 28 | 0.728 | [0.724, 0.730] | B better by 27 to 28 percent |
| wide | wide10k_star_ms | Z/A: A/A control | 26 | 0.999 | [0.996, 1.001] | no detectable difference |
| wide | wide100k_proj_ms | B/A: columnar frames (default) vs JSON text | 28 | 0.735 | [0.733, 0.739] | B better by 26 to 27 percent |
| wide | wide100k_proj_ms | Z/A: A/A control | 26 | 1.002 | [0.996, 1.007] | no detectable difference |
| point | pt_sql_rec_us | B/A: columnar frames (default) vs JSON text | 28 | 1.016 | [1.013, 1.021] | B worse by 1 to 2 percent |
| point | pt_sql_rec_us | Z/A: A/A control | 26 | 0.999 | [0.996, 1.006] | no detectable difference |
| point | pt_sql_scalar_us | B/A: columnar frames (default) vs JSON text | 28 | 1.017 | [1.015, 1.021] | B worse by 2 to 2 percent |
| point | pt_sql_scalar_us | Z/A: A/A control | 26 | 0.992 | [0.990, 0.998] | B better by 0 to 1 percent |
| point | pt_cypher_us | B/A: columnar frames (default) vs JSON text | 28 | 1.018 | [1.016, 1.020] | B worse by 2 to 2 percent |
| point | pt_cypher_us | Z/A: A/A control | 26 | 0.997 | [0.993, 0.999] | B better by 0 to 1 percent |
| guard | hop2_us | B/A: columnar frames (default) vs JSON text | 28 | 0.913 | [0.912, 0.916] | B better by 8 to 9 percent |
| guard | hop2_us | Z/A: A/A control | 26 | 1.002 | [1.000, 1.003] | no detectable difference |
| guard | agg_ms | B/A: columnar frames (default) vs JSON text | 28 | 0.996 | [0.995, 0.998] | B better by 0 to 0 percent |
| guard | agg_ms | Z/A: A/A control | 26 | 1.000 | [0.999, 1.001] | no detectable difference |
| reported | peak_rss_mib | B/A: columnar frames (default) vs JSON text | 28 | 1.007 | [1.004, 1.007] | B worse by 0 to 1 percent |
| reported | peak_rss_mib | Z/A: A/A control | 26 | 0.998 | [0.996, 1.000] | no detectable difference |

## Decoded-row digests

All runs agree: yes (agg 9920b76547882fe6ad59, hop2 1fbaf2a66ec278c2c5ea, pt_cypher 4f0771390e781b8d1663, pt_sql_rec c0555065c73554134ada, pt_sql_scalar ce2fd77b1b33eb6e5971, rids_pt a406ad4345f3dec4338b, rids_star 92730c7ad695fb5d2002, wide100k_proj a114b5dd0194ea7bef5b, wide10k_proj 359a077486333c1c57a1, wide10k_star 359a077486333c1c57a1)

## Verdict by the rule (generated)

Rule (README.md, copied from the design note before any run): wide SELECTs: median B/A <= 0.85 and CI upper < 1.0 on wide10k_proj, wide10k_star and wide100k_proj, equal digests, peak RSS (wide100k_proj) <= +10% -> columns become the default (0.85-0.95: rerun with 20 pairs; still above 0.85: opt-in); point lookups at the default: CI upper <= 1.02 (amendment 1), else the buffer reuse is reverted to call_bin below the minimum; guards hop2 / agg: CI upper <= 1.03. Valid only with >= 10 clean pairs per figure (B/A and Z/A), no COLLISION, every Z/A CI containing 1.00, equal digests.

| role | figure | B/A median | B/A 95% CI | Z/A 95% CI | test | result |
|---|---|---|---|---|---|---|
| wide | wide10k_proj_ms | 0.731 | [0.729, 0.734] | [0.998, 1.004] | median <= 0.85, upper < 1.0 | pass |
| wide | wide10k_star_ms | 0.728 | [0.724, 0.73] | [0.996, 1.001] | median <= 0.85, upper < 1.0 | pass |
| wide | wide100k_proj_ms | 0.735 | [0.733, 0.739] | [0.996, 1.007] | median <= 0.85, upper < 1.0 | pass |
| point | pt_sql_rec_us | 1.016 | [1.013, 1.021] | [0.996, 1.006] | upper <= 1.02 | **FAIL** |
| point | pt_sql_scalar_us | 1.017 | [1.015, 1.021] | [0.99, 0.998] | upper <= 1.02 | **FAIL** |
| point | pt_cypher_us | 1.018 | [1.016, 1.02] | [0.993, 0.999] | upper <= 1.02 | pass |
| guard | hop2_us | 0.913 | [0.912, 0.916] | [1.0, 1.003] | upper <= 1.03 | pass |
| guard | agg_ms | 0.996 | [0.995, 0.998] | [0.999, 1.001] | upper <= 1.03 | pass |
| reported | peak_rss_mib | 1.007 | [1.004, 1.007] | [0.996, 1.0] | median <= 1.10 (peak RSS, wide100k_proj) | pass |

- No decision: the study is WEAK (see the result line); rerun, do not read the table above as an answer.

**Result: WEAK, not reportable, rerun (A/A pt_sql_scalar_us: CI [0.99, 0.998] excludes 1.00 (position of the arm or the machine biases the ratio); A/A pt_cypher_us: CI [0.993, 0.999] excludes 1.00 (position of the arm or the machine biases the ratio)).**
