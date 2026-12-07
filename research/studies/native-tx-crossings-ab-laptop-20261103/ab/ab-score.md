# ab.py score: B (PR 201 head d7ba23c) against A (main 317ae30)

Ratio compared-arm / A, < 1 means faster (us per call). Z = A again (the A/A control).

| pair | figure | role | clean pairs | median ratio | 95% CI | ab.py verdict |
|---|---|---|---|---|---|---|
| B/A | rit_empty_us | headline | 29 | 0.773 | [0.770, 0.777] | B better by 22 to 23 percent |
| B/A | rit_insert1_us | headline | 29 | 0.988 | [0.982, 0.993] | B better by 1 to 2 percent |
| B/A | rit_raise_us | headline | 29 | 0.715 | [0.711, 0.717] | B better by 28 to 29 percent |
| B/A | rit_insert10_us | target | 29 | 0.993 | [0.990, 0.997] | B better by 0 to 1 percent |
| B/A | ctl_with_tx_us | guard | 29 | 1.003 | [0.994, 1.004] | no detectable difference |
| B/A | ctl_first_us | guard | 29 | 0.993 | [0.989, 1.001] | no detectable difference |
| Z/A | rit_empty_us | headline | 29 | 0.999 | [0.991, 1.003] | no detectable difference |
| Z/A | rit_insert1_us | headline | 29 | 0.999 | [0.996, 1.003] | no detectable difference |
| Z/A | rit_raise_us | headline | 29 | 0.996 | [0.994, 1.002] | no detectable difference |
| Z/A | rit_insert10_us | target | 29 | 1.000 | [0.997, 1.004] | no detectable difference |
| Z/A | ctl_with_tx_us | guard | 29 | 0.999 | [0.996, 1.005] | no detectable difference |
| Z/A | ctl_first_us | guard | 29 | 0.999 | [0.992, 1.002] | no detectable difference |

## Verdict by the rule (generated)

- VERDICT: GRAY

**Result: ok (all 6 B/A figures have >= 10 clean pairs and CI width <= 0.08, the A/A control is clean).**
