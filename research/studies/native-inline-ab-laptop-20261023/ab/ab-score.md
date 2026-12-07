# ab.py score: native-inline wheel (B) against the published dev1 wheel (A)

ab.py --noise, ABBA, round 0 dropped. Ratio B vs A, < 1 means native-inline is faster. gate = the figure feeds the stop rule.

| figure | gate | clean pairs | median B/A | 95% CI | verdict |
|---|---|---|---|---|---|
| q_filter_count_warm_ms | yes | 12 | 1.007 | [0.969, 1.052] | no detectable difference |
| q_groupby_grp_warm_ms | yes | 12 | 1.014 | [0.981, 1.034] | no detectable difference |
| q_groupby_two_orderby_sum_warm_ms | yes | 12 | 1.009 | [0.974, 1.038] | no detectable difference |
| q_orderby_val_limit_warm_ms | yes | 12 | 0.999 | [0.982, 1.046] | no detectable difference |
| sql_read_set_warm_ms | yes | 12 | 1.010 | [0.992, 1.024] | no detectable difference |
| vec_build_s | yes | 11 | 0.860 | [0.852, 0.872] | B better by 13 to 15 percent |
| vec_search_s | yes | 11 | 0.995 | [0.968, 1.023] | no detectable difference |
| load_1M_ms |  | 12 | 1.019 | [1.012, 1.025] | B worse by 1 to 2 percent |
| peak_rss_sql_mib |  | 12 | 0.990 | [0.984, 0.997] | B better by 0 to 2 percent |
| q_filter_count_1st_ms |  | 12 | 0.993 | [0.982, 1.022] | no detectable difference |
| q_groupby_grp_1st_ms |  | 12 | 0.999 | [0.966, 1.015] | no detectable difference |
| q_groupby_two_orderby_sum_1st_ms |  | 12 | 0.998 | [0.973, 1.023] | no detectable difference |
| q_orderby_val_limit_1st_ms |  | 12 | 1.008 | [0.984, 1.024] | no detectable difference |
| sql_read_set_1st_ms |  | 12 | 0.998 | [0.984, 1.007] | no detectable difference |
| vec_load_s |  | 11 | 1.000 | [0.988, 1.008] | no detectable difference |

vec DIST0 (first neighbour distance, parity of the answers): A: 12.98830509185791; B: 12.98830509185791

**Result: ok (every gating figure has >= 10 clean pairs and CI width <= 0.10).**
