# ab.py score: -march=compatibility (B) against x86-64-v3 (A)

ab.py --noise, ABBA, round 0 dropped. Ratio B vs A, >1 means compatibility is slower.


## A/B: v3 (A) vs compatibility (B)

| figure | clean pairs | median B/A | 95% CI | verdict |
|---|---|---|---|---|
| oltp_insert_100k_s | 12 | 1.046 | [1.043, 1.049] | B worse by 4 to 5 percent |
| oltp_lookup_10k_s | 12 | 0.965 | [0.963, 0.972] | B better by 3 to 4 percent |
| oltp_update_10k_s | 12 | 1.005 | [1.005, 1.009] | B worse by 1 to 1 percent |
| sql_filter_count_s | 10 | 0.984 | [0.965, 0.992] | B better by 1 to 4 percent |
| sql_groupby_grp_s | 10 | 0.987 | [0.977, 1.000] | no detectable difference |
| sql_groupby_two_orderby_sum_s | 10 | 0.990 | [0.979, 0.997] | B better by 0 to 2 percent |
| sql_load_1M_s | 10 | 1.035 | [1.031, 1.038] | B worse by 3 to 4 percent |
| sql_orderby_val_limit_s | 10 | 0.993 | [0.988, 0.997] | B better by 0 to 1 percent |
| sql_query_total_s | 10 | 0.988 | [0.982, 0.994] | B better by 1 to 2 percent |
| vec_build_s | 12 | 0.990 | [0.989, 0.997] | B better by 0 to 1 percent |
| vec_load_s | 12 | 1.051 | [1.047, 1.056] | B worse by 5 to 6 percent |
| vec_search_s | 12 | 1.005 | [0.995, 1.011] | no detectable difference |

## A/A control: compatibility vs compatibility

| figure | clean pairs | median B/A | 95% CI | verdict |
|---|---|---|---|---|
| oltp_insert_100k_s | 16 | 1.001 | [0.998, 1.003] | no detectable difference |
| oltp_lookup_10k_s | 16 | 1.000 | [0.991, 1.005] | no detectable difference |
| oltp_update_10k_s | 16 | 1.000 | [0.999, 1.003] | no detectable difference |
| sql_filter_count_s | 14 | 1.000 | [0.994, 1.004] | no detectable difference |
| sql_groupby_grp_s | 14 | 0.996 | [0.996, 1.000] | no detectable difference |
| sql_groupby_two_orderby_sum_s | 14 | 1.000 | [0.997, 1.003] | no detectable difference |
| sql_load_1M_s | 14 | 0.999 | [0.997, 1.000] | no detectable difference |
| sql_orderby_val_limit_s | 14 | 1.000 | [0.997, 1.000] | no detectable difference |
| sql_query_total_s | 14 | 0.999 | [0.998, 1.002] | no detectable difference |
| vec_build_s | 13 | 0.995 | [0.991, 1.009] | no detectable difference |
| vec_load_s | 13 | 1.000 | [0.996, 1.004] | no detectable difference |
| vec_search_s | 13 | 0.989 | [0.984, 1.008] | no detectable difference |

**Result: ok (every figure has >= 10 clean pairs, CI width <= 0.10, A/A clean).**
