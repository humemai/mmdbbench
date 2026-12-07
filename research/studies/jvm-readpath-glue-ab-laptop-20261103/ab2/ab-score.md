| figure | BvA clean pairs | BvA B/A median [95% CI] | wins (upper < 0.95) | ZvA A/A median [CI] |
|---|---|---|---|---|
| lookup_by_key_us | 18 | 0.753 [0.741, 0.766] | yes | 0.990 [0.980, 1.003] (n 18) |
| select_one_us | 18 | 0.884 [0.858, 0.913] | yes | 1.000 [0.977, 1.012] (n 18) |
| count_us | 18 | 0.350 [0.330, 0.389] | yes | 1.009 [1.002, 1.024] (n 18) |
| docget_us | 18 | 0.729 [0.714, 0.750] | yes | 0.998 [0.986, 1.011] (n 18) |
| tx_us | 18 | 1.052 [0.980, 1.109] | no | 0.994 [0.921, 1.044] (n 18) |
| select_first_us | 18 | 0.979 [0.934, 1.019] | no | 1.002 [0.964, 1.027] (n 18) |
| mixed_us_per_op | 18 | 1.003 [0.990, 1.022] | no | 1.008 [0.999, 1.015] (n 18) |

A/A clean: False; point-read figures all win: True; transaction figure wins: False; regressions: none
VERDICT: WEAK: rerun (a figure has < 10 clean pairs or a BvA interval wider than 0.10); never report
WEAK
