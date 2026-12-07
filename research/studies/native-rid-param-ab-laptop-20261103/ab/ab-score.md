# ab.py score: B (PR 202 head 185ef1f) against A (main 317ae30)

Ratio compared-arm / A, < 1 means faster (us per call). Z = A again (the A/A control).

| pair | figure | role | clean pairs | median ratio | 95% CI | ab.py verdict |
|---|---|---|---|---|---|---|
| B/A | lookup_rid_us | headline | 12 | 1.022 | [1.019, 1.025] | B worse by 2 to 2 percent |
| B/A | out_edges_us | headline | 12 | 0.792 | [0.790, 0.794] | B better by 21 to 21 percent |
| B/A | edge_ends_us | headline | 12 | 0.792 | [0.789, 0.794] | B better by 21 to 21 percent |
| B/A | save_us | target | 12 | 0.805 | [0.801, 0.809] | B better by 19 to 20 percent |
| B/A | ctl_first_us | guard | 12 | 0.995 | [0.989, 1.002] | no detectable difference |
| B/A | ctl_count_us | guard | 12 | 0.999 | [0.988, 1.001] | no detectable difference |
| Z/A | lookup_rid_us | headline | 12 | 1.001 | [0.995, 1.009] | no detectable difference |
| Z/A | out_edges_us | headline | 12 | 1.000 | [0.997, 1.003] | no detectable difference |
| Z/A | edge_ends_us | headline | 12 | 0.998 | [0.994, 1.004] | no detectable difference |
| Z/A | save_us | target | 12 | 0.997 | [0.992, 1.001] | no detectable difference |
| Z/A | ctl_first_us | guard | 12 | 0.997 | [0.989, 1.007] | no detectable difference |
| Z/A | ctl_count_us | guard | 12 | 1.001 | [0.998, 1.004] | no detectable difference |

## Verdict by the rule (generated)

- VERDICT: DROP

**Result: ok (all 6 B/A figures have >= 10 clean pairs and CI width <= 0.08, the A/A control is clean).**
