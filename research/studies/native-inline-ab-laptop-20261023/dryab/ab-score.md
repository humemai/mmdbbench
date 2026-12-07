# ab.py score: native-inline wheel (B) against the published dev1 wheel (A)

ab.py --noise, ABBA, round 0 dropped. Ratio B vs A, < 1 means native-inline is faster. gate = the figure feeds the stop rule.

| figure | gate | clean pairs | median B/A | 95% CI | verdict |
|---|---|---|---|---|---|
| q_filter_count_warm_ms | yes | 0 | - | - | too few clean pairs (need >= 7) |
| q_groupby_grp_warm_ms | yes | 0 | - | - | too few clean pairs (need >= 7) |
| q_groupby_two_orderby_sum_warm_ms | yes | 0 | - | - | too few clean pairs (need >= 7) |
| q_orderby_val_limit_warm_ms | yes | 0 | - | - | too few clean pairs (need >= 7) |
| sql_read_set_warm_ms | yes | 0 | - | - | too few clean pairs (need >= 7) |
| vec_build_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| vec_search_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| load_1M_ms |  | 0 | - | - | too few clean pairs (need >= 7) |
| peak_rss_sql_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| q_filter_count_1st_ms |  | 0 | - | - | too few clean pairs (need >= 7) |
| q_groupby_grp_1st_ms |  | 0 | - | - | too few clean pairs (need >= 7) |
| q_groupby_two_orderby_sum_1st_ms |  | 0 | - | - | too few clean pairs (need >= 7) |
| q_orderby_val_limit_1st_ms |  | 0 | - | - | too few clean pairs (need >= 7) |
| sql_read_set_1st_ms |  | 0 | - | - | too few clean pairs (need >= 7) |
| vec_load_s |  | 0 | - | - | too few clean pairs (need >= 7) |

vec DIST0 (first neighbour distance, parity of the answers): A: 12.98830509185791; B: 12.98830509185791

**Result: WEAK, not reportable (q_filter_count_warm_ms: 0 clean pairs; q_groupby_grp_warm_ms: 0 clean pairs; q_groupby_two_orderby_sum_warm_ms: 0 clean pairs; q_orderby_val_limit_warm_ms: 0 clean pairs; sql_read_set_warm_ms: 0 clean pairs; vec_build_s: 0 clean pairs; vec_search_s: 0 clean pairs).**
