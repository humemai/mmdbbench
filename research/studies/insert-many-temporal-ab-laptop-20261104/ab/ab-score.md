# ab.py score: native insert_many with a datetime per row, main vs PR 218

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster (load_s, insert_s) or smaller (peak_rss_mib). Z rows = the A/A control (A again).

| build | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|---|
| native | B (PR 218) | load_s | yes | 11 | 0.973 | [0.972, 0.977] | B better by 2 to 3 percent |
| native | B (PR 218) | peak_rss_mib |  | 11 | 1.009 | [1.009, 1.010] | B worse by 1 to 1 percent |
| native | B (PR 218) | insert_s |  | 11 | 0.959 | [0.957, 0.962] | B better by 4 to 4 percent |
| native | B (PR 218) | ctl_load_s |  | 11 | 0.971 | [0.969, 0.974] | B better by 3 to 3 percent |
| native | Z (A/A) | load_s | yes | 11 | 0.997 | [0.997, 1.000] | no detectable difference |
| native | Z (A/A) | peak_rss_mib |  | 11 | 0.998 | [0.997, 1.001] | no detectable difference |
| native | Z (A/A) | insert_s |  | 11 | 0.998 | [0.996, 1.000] | no detectable difference |
| native | Z (A/A) | ctl_load_s |  | 11 | 1.001 | [0.997, 1.003] | no detectable difference |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): per wheel the PR 218 wins when (1) B/A load_s: >= 10 clean pairs and the CI upper end < 0.90; (2) B/A peak_rss_mib CI upper end <= 1.10; (3) the A/A control has >= 10 clean pairs and its CI contains 1.00; (4) no COLLISION. Weak = not evaluable: rerun.

| build | wall pairs | wall CI | 1 wall < 0.90 | RSS CI | 2 RSS <= 1.10 | A/A pairs, CI | 3 A/A | result |
|---|---|---|---|---|---|---|---|---|
| native | 11 | [0.972, 0.977] | FAIL | [1.009, 1.010] | pass | 11, [0.997, 1.000] | clean | do not ship |

- native: DO NOT SHIP (if the result line below says ok), otherwise inconclusive: rerun.

**Result: ok (every wall figure has >= 10 clean pairs and CI width <= 0.10, the A/A controls are clean).**
