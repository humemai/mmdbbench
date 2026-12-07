# ab.py score: native save() merges the changed values only (PR 246) vs main + PR 194

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster. Z rows = the A/A control (A again). Roles: gating = save_us (the #202 figure) and save_medium_us (the #194 workload: 20 properties and a 768-float vector, one property changed); controls = the insert saves (the insert reply is untouched) and a point read; info = save_vec_us (the changed property is the vector itself).

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 246) | save_us | gating | 11 | 1.002 | [0.991, 1.007] | no detectable difference |
| B (PR 246) | save_medium_us | gating | 11 | 0.797 | [0.792, 0.802] | B better by 20 to 21 percent |
| B (PR 246) | insert_save_us | control | 11 | 1.014 | [0.995, 1.017] | no detectable difference |
| B (PR 246) | insert_save_medium_us | control | 11 | 0.995 | [0.990, 1.002] | no detectable difference |
| B (PR 246) | ctl_first_us | control | 11 | 1.011 | [1.003, 1.013] | B worse by 0 to 1 percent |
| B (PR 246) | save_vec_us | info | 11 | 0.988 | [0.980, 0.992] | B better by 1 to 2 percent |
| Z (A/A) | save_us | gating | 11 | 1.002 | [0.991, 1.004] | no detectable difference |
| Z (A/A) | save_medium_us | gating | 11 | 1.001 | [0.991, 1.007] | no detectable difference |
| Z (A/A) | insert_save_us | control | 11 | 0.998 | [0.987, 1.010] | no detectable difference |
| Z (A/A) | insert_save_medium_us | control | 11 | 0.998 | [0.992, 1.006] | no detectable difference |
| Z (A/A) | ctl_first_us | control | 11 | 1.001 | [0.993, 1.008] | no detectable difference |
| Z (A/A) | save_vec_us | info | 11 | 0.998 | [0.988, 1.000] | no detectable difference |

## Raw medians per arm in us per call (rounds >= 1; min-max in brackets)

| arm | runs | save_us | save_medium_us | insert_save_us | insert_save_medium_us | ctl_first_us | save_vec_us |
|---|---|---|---|---|---|---|---|
| A | 12 | 86.3 [85.4-87.3] | 349.3 [348.2-354.2] | 41.2 [40.9-41.9] | 198.5 [197.1-201.2] | 16.7 [16.6-17.0] | 367.3 [363.5-374.1] |
| B | 12 | 86.2 [85.6-87.2] | 279.0 [276.8-281.2] | 41.5 [40.8-44.0] | 197.9 [195.2-200.8] | 16.9 [16.7-17.1] | 362.2 [357.8-367.5] |
| Z | 12 | 86.3 [85.7-86.9] | 350.1 [346.3-352.8] | 41.1 [40.9-41.8] | 197.9 [196.4-200.6] | 16.8 [16.5-16.9] | 366.4 [363.6-371.1] |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP only if the CI upper end of B/A is < 1.00 on BOTH gating figures (save_us, save_medium_us) and every control (insert_save_us, insert_save_medium_us, ctl_first_us) has its CI inside [0.97, 1.03]; DROP if a gating CI lower end is > 1.00; otherwise GRAY (final, no rerun). INVALID or WEAK: nothing is reported.

| gate | figure | role | CI | result |
|---|---|---|---|---|
| 1 | save_us | gating | [0.991, 1.007] (11 pairs) | FAIL |
| 1 | save_medium_us | gating | [0.792, 0.802] (11 pairs) | pass |
| 2 | insert_save_us | control | [0.995, 1.017] (11 pairs) | pass |
| 2 | insert_save_medium_us | control | [0.990, 1.002] (11 pairs) | pass |
| 2 | ctl_first_us | control | [1.003, 1.013] (11 pairs) | pass |
| A/A | Z/A | check | save_us [0.991, 1.004]; save_medium_us [0.991, 1.007]; insert_save_us [0.987, 1.010]; insert_save_medium_us [0.992, 1.006]; ctl_first_us [0.993, 1.008] | clean |

**Verdict: GRAY**; action: do not ship: speed is the only motive (DECISIONS #239), the code stays as #194 has it, close PR 246 with the measurements; GRAY is final

**Result: ok (every gating and control figure has >= 10 clean pairs, the widths are within the rule, the A/A control is clean).**
