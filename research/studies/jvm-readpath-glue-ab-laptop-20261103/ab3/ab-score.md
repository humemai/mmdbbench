| figure | BvA clean pairs | BvA B/A median [95% CI] | wins (upper < 0.95) | ZvA A/A median [CI] |
|---|---|---|---|---|
| lookup_by_key_us | 14 | 0.778 [0.754, 0.800] | yes | 1.016 [0.985, 1.025] (n 13) |
| select_one_us | 14 | 0.883 [0.878, 0.891] | yes | 1.003 [0.995, 1.008] (n 13) |
| count_us | 14 | 0.354 [0.344, 0.377] | yes | 1.013 [0.977, 1.027] (n 13) |
| docget_us | 14 | 0.719 [0.689, 0.760] | yes | 0.977 [0.943, 1.053] (n 13) |
| tx_us | 14 | 1.017 [0.954, 1.074] | no | 1.040 [0.998, 1.071] (n 13) |
| select_first_us | 14 | 0.978 [0.966, 0.994] | no | 0.994 [0.987, 1.010] (n 13) |
| mixed_us_per_op | 14 | 0.989 [0.980, 1.009] | no | 1.007 [0.997, 1.021] (n 13) |

A/A clean: True; point-read figures all win: True; transaction figure wins: False; regressions: none
VERDICT: WEAK: rerun (a figure has < 10 clean pairs or a BvA interval wider than 0.10); never report
WEAK
