# ab.py score: B (PR 202 head 3256b013e5) against A (main 317ae30), rule 2

Ratio compared-arm / A, < 1 means faster (us per call). Z = A again (the A/A control).

| pair | figure | role | clean pairs | median ratio | 95% CI | ab.py verdict |
|---|---|---|---|---|---|---|
| B/A | lookup_rid_us | guard | 12 | 1.015 | [1.010, 1.027] | B worse by 1 to 3 percent |
| B/A | out_edges_us | headline | 12 | 0.785 | [0.780, 0.790] | B better by 21 to 22 percent |
| B/A | edge_ends_us | headline | 12 | 0.790 | [0.787, 0.795] | B better by 20 to 21 percent |
| B/A | save_us | headline | 12 | 0.857 | [0.853, 0.864] | B better by 14 to 15 percent |
| B/A | ctl_first_us | guard | 12 | 1.002 | [0.995, 1.006] | no detectable difference |
| B/A | ctl_count_us | guard | 12 | 0.993 | [0.983, 1.002] | no detectable difference |
| Z/A | lookup_rid_us | guard | 12 | 1.002 | [0.989, 1.005] | no detectable difference |
| Z/A | out_edges_us | headline | 12 | 0.999 | [0.996, 1.003] | no detectable difference |
| Z/A | edge_ends_us | headline | 12 | 0.998 | [0.994, 1.005] | no detectable difference |
| Z/A | save_us | headline | 12 | 0.998 | [0.995, 1.002] | no detectable difference |
| Z/A | ctl_first_us | guard | 12 | 1.001 | [0.991, 1.003] | no detectable difference |
| Z/A | ctl_count_us | guard | 12 | 1.007 | [0.986, 1.013] | no detectable difference |

## Verdict by the rule (generated)

- VERDICT: SHIP

**Result: ok (all 6 B/A figures have >= 10 clean pairs and CI width <= 0.08, the A/A control is clean).**
