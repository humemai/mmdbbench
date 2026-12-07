# ab.py score: -march=compatibility (B) against x86-64-v3 (A)

Untimed-run notes do not apply here: ab.py --noise, ABBA, round 0 dropped. Ratio B vs A, >1 means compatibility is slower.


## A/B: v3 (A) vs compatibility (B)

| figure | clean pairs | median B/A | 95% CI | verdict |
|---|---|---|---|---|
| oltp_insert_100k_s | 16 | 1.054 | [1.044, 1.069] | B worse by 4 to 7 percent |
| oltp_lookup_10k_s | 16 | 0.970 | [0.964, 0.985] | B better by 1 to 4 percent |
| oltp_update_10k_s | 16 | 1.009 | [1.005, 1.013] | B worse by 0 to 1 percent |
| sql_filter_count_s | 12 | 1.013 | [0.983, 1.033] | no detectable difference |
| sql_groupby_grp_s | 12 | 1.052 | [0.979, 1.180] | no detectable difference |
| sql_groupby_two_orderby_sum_s | 12 | 1.060 | [0.988, 1.127] | no detectable difference |
| sql_load_1M_s | 12 | 1.033 | [0.914, 1.056] | no detectable difference |
| sql_orderby_val_limit_s | 12 | 1.000 | [0.994, 1.016] | no detectable difference |
| sql_query_total_s | 12 | 1.033 | [0.999, 1.087] | no detectable difference |
| vec_build_s | 16 | 1.001 | [0.974, 1.016] | no detectable difference |
| vec_load_s | 16 | 1.047 | [1.034, 1.070] | B worse by 3 to 7 percent |
| vec_search_s | 16 | 1.017 | [0.834, 1.268] | no detectable difference |

## A/A control: compatibility vs compatibility

| figure | clean pairs | median B/A | 95% CI | verdict |
|---|---|---|---|---|
| oltp_insert_100k_s | 12 | 1.002 | [0.995, 1.014] | no detectable difference |
| oltp_lookup_10k_s | 12 | 0.995 | [0.991, 1.005] | no detectable difference |
| oltp_update_10k_s | 12 | 0.997 | [0.993, 1.000] | no detectable difference |
| sql_filter_count_s | 10 | 1.000 | [0.988, 1.020] | no detectable difference |
| sql_groupby_grp_s | 10 | 1.002 | [0.993, 1.013] | no detectable difference |
| sql_groupby_two_orderby_sum_s | 10 | 1.000 | [0.994, 1.013] | no detectable difference |
| sql_load_1M_s | 10 | 1.006 | [0.999, 1.009] | no detectable difference |
| sql_orderby_val_limit_s | 10 | 1.000 | [0.997, 1.007] | no detectable difference |
| sql_query_total_s | 10 | 1.000 | [0.892, 1.004] | no detectable difference |
| vec_build_s | 10 | 1.001 | [0.992, 1.006] | no detectable difference |
| vec_load_s | 10 | 1.000 | [0.992, 1.004] | no detectable difference |
| vec_search_s | 10 | 0.997 | [0.988, 1.018] | no detectable difference |

**Result: WEAK, not reportable (sql_groupby_grp_s: CI wider than 0.10; sql_groupby_two_orderby_sum_s: CI wider than 0.10; sql_load_1M_s: CI wider than 0.10; vec_search_s: CI wider than 0.10); rerun at night.**
