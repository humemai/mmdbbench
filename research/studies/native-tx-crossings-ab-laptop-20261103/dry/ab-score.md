# ab.py score: B (PR 201 head d7ba23c) against A (main 317ae30)

Ratio compared-arm / A, < 1 means faster (us per call). Z = A again (the A/A control).

| pair | figure | role | clean pairs | median ratio | 95% CI | ab.py verdict |
|---|---|---|---|---|---|---|
| B/A | rit_empty_us | headline | 1 | - | - | too few clean pairs (need >= 7) |
| B/A | rit_insert1_us | headline | 1 | - | - | too few clean pairs (need >= 7) |
| B/A | rit_raise_us | headline | 1 | - | - | too few clean pairs (need >= 7) |
| B/A | rit_insert10_us | target | 1 | - | - | too few clean pairs (need >= 7) |
| B/A | ctl_with_tx_us | guard | 1 | - | - | too few clean pairs (need >= 7) |
| B/A | ctl_first_us | guard | 1 | - | - | too few clean pairs (need >= 7) |
| Z/A | rit_empty_us | headline | 1 | - | - | too few clean pairs (need >= 7) |
| Z/A | rit_insert1_us | headline | 1 | - | - | too few clean pairs (need >= 7) |
| Z/A | rit_raise_us | headline | 1 | - | - | too few clean pairs (need >= 7) |
| Z/A | rit_insert10_us | target | 1 | - | - | too few clean pairs (need >= 7) |
| Z/A | ctl_with_tx_us | guard | 1 | - | - | too few clean pairs (need >= 7) |
| Z/A | ctl_first_us | guard | 1 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated)

- VERDICT: none, the result is WEAK (rerun)

**Result: WEAK, not reportable (B/A rit_empty_us: 1 clean pairs (need 10); A/A rit_empty_us: 1 clean pairs (need 10); B/A rit_insert1_us: 1 clean pairs (need 10); A/A rit_insert1_us: 1 clean pairs (need 10); B/A rit_raise_us: 1 clean pairs (need 10); A/A rit_raise_us: 1 clean pairs (need 10); B/A rit_insert10_us: 1 clean pairs (need 10); A/A rit_insert10_us: 1 clean pairs (need 10); B/A ctl_with_tx_us: 1 clean pairs (need 10); A/A ctl_with_tx_us: 1 clean pairs (need 10); B/A ctl_first_us: 1 clean pairs (need 10); A/A ctl_first_us: 1 clean pairs (need 10)).**
