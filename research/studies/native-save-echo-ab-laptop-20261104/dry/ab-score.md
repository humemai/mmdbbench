# ab.py score: native save() merges the changed values only (PR 246) vs main + PR 194

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster. Z rows = the A/A control (A again). Roles: gating = save_us (the #202 figure) and save_medium_us (the #194 workload: 20 properties and a 768-float vector, one property changed); controls = the insert saves (the insert reply is untouched) and a point read; info = save_vec_us (the changed property is the vector itself).

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 246) | save_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 246) | save_medium_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 246) | insert_save_us | control | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 246) | insert_save_medium_us | control | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 246) | ctl_first_us | control | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 246) | save_vec_us | info | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | save_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | save_medium_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | insert_save_us | control | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | insert_save_medium_us | control | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | ctl_first_us | control | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | save_vec_us | info | 1 | - | - | too few clean pairs (need >= 7) |

## Raw medians per arm in us per call (rounds >= 1; min-max in brackets)

| arm | runs | save_us | save_medium_us | insert_save_us | insert_save_medium_us | ctl_first_us | save_vec_us |
|---|---|---|---|---|---|---|---|
| A | 1 | 86.1 [86.1-86.1] | 400.3 [400.3-400.3] | 45.6 [45.6-45.6] | 225.0 [225.0-225.0] | 23.5 [23.5-23.5] | 421.1 [421.1-421.1] |
| B | 1 | 86.8 [86.8-86.8] | 315.9 [315.9-315.9] | 46.8 [46.8-46.8] | 218.1 [218.1-218.1] | 23.3 [23.3-23.3] | 410.4 [410.4-410.4] |
| Z | 1 | 87.2 [87.2-87.2] | 405.6 [405.6-405.6] | 46.0 [46.0-46.0] | 224.3 [224.3-224.3] | 22.6 [22.6-22.6] | 422.9 [422.9-422.9] |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP only if the CI upper end of B/A is < 1.00 on BOTH gating figures (save_us, save_medium_us) and every control (insert_save_us, insert_save_medium_us, ctl_first_us) has its CI inside [0.97, 1.03]; DROP if a gating CI lower end is > 1.00; otherwise GRAY (final, no rerun). INVALID or WEAK: nothing is reported.

| gate | figure | role | CI | result |
|---|---|---|---|---|
| 1 | save_us | gating | - (1 pairs) | FAIL |
| 1 | save_medium_us | gating | - (1 pairs) | FAIL |
| 2 | insert_save_us | control | - (1 pairs) | FAIL |
| 2 | insert_save_medium_us | control | - (1 pairs) | FAIL |
| 2 | ctl_first_us | control | - (1 pairs) | FAIL |
| A/A | Z/A | check | save_us -; save_medium_us -; insert_save_us -; insert_save_medium_us -; ctl_first_us - | clean |

**Verdict: GRAY**; action: do not ship: speed is the only motive (DECISIONS #239), the code stays as #194 has it, close PR 246 with the measurements; GRAY is final (not reportable while WEAK)

**Result: WEAK, not reportable (A/A control (save_us): 1 clean pairs (need 10); A/A control (save_medium_us): 1 clean pairs (need 10); A/A control (insert_save_us): 1 clean pairs (need 10); A/A control (insert_save_medium_us): 1 clean pairs (need 10); A/A control (ctl_first_us): 1 clean pairs (need 10); PR 246 save_us: 1 clean pairs (need 10); PR 246 save_medium_us: 1 clean pairs (need 10); PR 246 insert_save_us: 1 clean pairs (need 10); PR 246 insert_save_medium_us: 1 clean pairs (need 10); PR 246 ctl_first_us: 1 clean pairs (need 10)).**
