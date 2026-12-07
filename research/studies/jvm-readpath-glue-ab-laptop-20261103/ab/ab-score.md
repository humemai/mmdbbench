| figure | BvA clean pairs | BvA B/A median [95% CI] | wins (upper < 0.95) | ZvA A/A median [CI] |
|---|---|---|---|---|
| lookup_by_key_us | 18 | 0.751 [0.725, 0.757] | yes | 0.983 [0.963, 1.004] (n 17) |
| select_one_us | 18 | 0.890 [0.862, 0.902] | yes | 0.982 [0.965, 1.006] (n 17) |
| count_us | 18 | 0.357 [0.334, 0.377] | yes | 0.997 [0.965, 1.013] (n 17) |
| docget_us | 18 | 0.719 [0.711, 0.733] | yes | 0.979 [0.947, 0.999] (n 17) |
| tx_us | 18 | 1.063 [1.012, 1.108] | no | 1.020 [0.971, 1.124] (n 17) |
| select_first_us | 18 | 0.989 [0.980, 1.009] | no | 0.997 [0.968, 1.013] (n 17) |
| mixed_us_per_op | 18 | 1.000 [0.978, 1.009] | no | 1.011 [0.993, 1.028] (n 17) |

A/A clean: False; point-read figures all win: True; transaction figure wins: False; regressions: none
VERDICT: INCONCLUSIVE: the A/A control is not clean; rerun, report nothing
ok
