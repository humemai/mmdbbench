# ab.py score: B (PR 202 head 185ef1f) against A (main 317ae30), rule 1

Ratio compared-arm / A, < 1 means faster (us per call). Z = A again (the A/A control).

| pair | figure | role | clean pairs | median ratio | 95% CI | ab.py verdict |
|---|---|---|---|---|---|---|
| B/A | lookup_rid_us | headline | 1 | - | - | too few clean pairs (need >= 7) |
| B/A | out_edges_us | headline | 1 | - | - | too few clean pairs (need >= 7) |
| B/A | edge_ends_us | headline | 1 | - | - | too few clean pairs (need >= 7) |
| B/A | save_us | target | 1 | - | - | too few clean pairs (need >= 7) |
| B/A | ctl_first_us | guard | 1 | - | - | too few clean pairs (need >= 7) |
| B/A | ctl_count_us | guard | 1 | - | - | too few clean pairs (need >= 7) |
| Z/A | lookup_rid_us | headline | 1 | - | - | too few clean pairs (need >= 7) |
| Z/A | out_edges_us | headline | 1 | - | - | too few clean pairs (need >= 7) |
| Z/A | edge_ends_us | headline | 1 | - | - | too few clean pairs (need >= 7) |
| Z/A | save_us | target | 1 | - | - | too few clean pairs (need >= 7) |
| Z/A | ctl_first_us | guard | 1 | - | - | too few clean pairs (need >= 7) |
| Z/A | ctl_count_us | guard | 1 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated)

- VERDICT: none, the result is WEAK (rerun)

**Result: WEAK, not reportable (B/A lookup_rid_us: 1 clean pairs (need 10); A/A lookup_rid_us: 1 clean pairs (need 10); B/A out_edges_us: 1 clean pairs (need 10); A/A out_edges_us: 1 clean pairs (need 10); B/A edge_ends_us: 1 clean pairs (need 10); A/A edge_ends_us: 1 clean pairs (need 10); B/A save_us: 1 clean pairs (need 10); A/A save_us: 1 clean pairs (need 10); B/A ctl_first_us: 1 clean pairs (need 10); A/A ctl_first_us: 1 clean pairs (need 10); B/A ctl_count_us: 1 clean pairs (need 10); A/A ctl_count_us: 1 clean pairs (need 10)).**
