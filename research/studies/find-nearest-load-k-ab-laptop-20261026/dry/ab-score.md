# ab.py score: find_nearest, main at the merge-base vs #51 head

ab.py --noise, ABBA, round 0 dropped. Ratio B / A (A = merge-base, B = #51 head): < 1 means #51 is faster (latency) or smaller (RSS). Z rows are the A/A control (A again against A).

| cell | compared arm | figure | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| sift128 | B (#51) | D1_fn_k10_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | B (#51) | D1_fn_k10_p99_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | B (#51) | D1_fn_k100_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | B (#51) | D1_fn_k100_p99_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | B (#51) | D1_sql_k10_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | B (#51) | D4_fn_k10_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | B (#51) | D4_fn_k10_p99_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | B (#51) | D4_fn_k100_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | B (#51) | D4_fn_k100_p99_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | B (#51) | D4_sql_k10_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | B (#51) | DD_fn_k10_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | B (#51) | DD_fn_k10_p99_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | B (#51) | DD_fn_k100_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | B (#51) | DD_fn_k100_p99_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | B (#51) | DD_sql_k10_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | B (#51) | peak_rss_mib | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | Z (A/A) | D1_fn_k10_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | Z (A/A) | D1_fn_k10_p99_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | Z (A/A) | D1_fn_k100_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | Z (A/A) | D1_fn_k100_p99_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | Z (A/A) | D1_sql_k10_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | Z (A/A) | D4_fn_k10_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | Z (A/A) | D4_fn_k10_p99_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | Z (A/A) | D4_fn_k100_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | Z (A/A) | D4_fn_k100_p99_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | Z (A/A) | D4_sql_k10_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | Z (A/A) | DD_fn_k10_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | Z (A/A) | DD_fn_k10_p99_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | Z (A/A) | DD_fn_k100_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | Z (A/A) | DD_fn_k100_p99_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | Z (A/A) | DD_sql_k10_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| sift128 | Z (A/A) | peak_rss_mib | 0 | - | - | too few clean pairs (need >= 7) |
| dbp1536 | B (#51) | DD_fn_k10_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| dbp1536 | B (#51) | DD_fn_k10_p99_ms | 0 | - | - | too few clean pairs (need >= 7) |
| dbp1536 | B (#51) | DD_fn_k100_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| dbp1536 | B (#51) | DD_fn_k100_p99_ms | 0 | - | - | too few clean pairs (need >= 7) |
| dbp1536 | B (#51) | DD_sql_k10_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| dbp1536 | B (#51) | peak_rss_mib | 0 | - | - | too few clean pairs (need >= 7) |
| dbp1536 | Z (A/A) | DD_fn_k10_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| dbp1536 | Z (A/A) | DD_fn_k10_p99_ms | 0 | - | - | too few clean pairs (need >= 7) |
| dbp1536 | Z (A/A) | DD_fn_k100_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| dbp1536 | Z (A/A) | DD_fn_k100_p99_ms | 0 | - | - | too few clean pairs (need >= 7) |
| dbp1536 | Z (A/A) | DD_sql_k10_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| dbp1536 | Z (A/A) | peak_rss_mib | 0 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated; README.md "Rule")

| cell | headline pairs | headline B/A CI | 2 B wins (upper < 1.00) | A/A pairs, CI | SQL control pairs, CI |
|---|---|---|---|---|---|
| sift128 | 0 | - | FAIL | 0, - | 0, - |
| dbp1536 | 0 | - | FAIL | 0, - | 0, - |

Correctness: 0 run(s) without CHECK ok (0 with a MISMATCH against the old algorithm, 0 with wrong wrap counts); cross-build comparison: 16 (round, type, k) answers where A and Z agree, 0 where B differs.

Absolute medians of the find_nearest p50 (ms) over kept rounds >= 1 (context, not a figure of the rule):

| cell | figure | A | Z | B |
|---|---|---|---|---|
| sift128 | D1_fn_k10_p50_ms | 0.840 | 0.830 | 0.797 |
| sift128 | D1_fn_k100_p50_ms | 1.005 | 1.462 | 1.309 |
| sift128 | D4_fn_k10_p50_ms | 1.336 | 1.189 | 1.438 |
| sift128 | D4_fn_k100_p50_ms | 2.631 | 2.535 | 1.545 |
| sift128 | DD_fn_k10_p50_ms | 0.442 | 0.448 | 0.358 |
| sift128 | DD_fn_k100_p50_ms | 1.004 | 0.805 | 0.724 |
| dbp1536 | DD_fn_k10_p50_ms | 2.389 | 2.001 | 2.150 |
| dbp1536 | DD_fn_k100_p50_ms | 4.056 | 3.768 | 3.261 |

**Result: WEAK, not reportable: rerun on mini or a later night (sift128 headline DD_fn_k10_p50_ms: 0 clean pairs (need 10); sift128 A/A control: 0 clean pairs (need 10); sift128 SQL control DD_sql_k10_p50_ms: 0 clean pairs (need 10); sift128 guard D1_fn_k10_p50_ms: 0 clean pairs (need 10); sift128 guard D1_fn_k100_p50_ms: 0 clean pairs (need 10); sift128 guard D4_fn_k10_p50_ms: 0 clean pairs (need 10); sift128 guard D4_fn_k100_p50_ms: 0 clean pairs (need 10); sift128 guard DD_fn_k10_p50_ms: 0 clean pairs (need 10); sift128 guard DD_fn_k100_p50_ms: 0 clean pairs (need 10); sift128 guard peak_rss_mib: 0 clean pairs (need 10); dbp1536 headline DD_fn_k10_p50_ms: 0 clean pairs (need 10); dbp1536 A/A control: 0 clean pairs (need 10); dbp1536 SQL control DD_sql_k10_p50_ms: 0 clean pairs (need 10); dbp1536 guard DD_fn_k10_p50_ms: 0 clean pairs (need 10); dbp1536 guard DD_fn_k100_p50_ms: 0 clean pairs (need 10); dbp1536 guard peak_rss_mib: 0 clean pairs (need 10)).**

WEAK: sift128 headline DD_fn_k10_p50_ms: 0 clean pairs (need 10); sift128 A/A control: 0 clean pairs (need 10); sift128 SQL control DD_sql_k10_p50_ms: 0 clean pairs (need 10); sift128 guard D1_fn_k10_p50_ms: 0 clean pairs (need 10); sift128 guard D1_fn_k100_p50_ms: 0 clean pairs (need 10); sift128 guard D4_fn_k10_p50_ms: 0 clean pairs (need 10); sift128 guard D4_fn_k100_p50_ms: 0 clean pairs (need 10); sift128 guard DD_fn_k10_p50_ms: 0 clean pairs (need 10); sift128 guard DD_fn_k100_p50_ms: 0 clean pairs (need 10); sift128 guard peak_rss_mib: 0 clean pairs (need 10); dbp1536 headline DD_fn_k10_p50_ms: 0 clean pairs (need 10); dbp1536 A/A control: 0 clean pairs (need 10); dbp1536 SQL control DD_sql_k10_p50_ms: 0 clean pairs (need 10); dbp1536 guard DD_fn_k10_p50_ms: 0 clean pairs (need 10); dbp1536 guard DD_fn_k100_p50_ms: 0 clean pairs (need 10); dbp1536 guard peak_rss_mib: 0 clean pairs (need 10)
