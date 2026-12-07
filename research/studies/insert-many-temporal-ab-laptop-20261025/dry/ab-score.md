# ab.py score: insert_many with a datetime per row, shipped vs prototype

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster (load_s, insert_s) or smaller (peak_rss_mib). Z rows = the A/A control (A again).

| wheel | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|---|
| jvm | B (prototype) | load_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | B (prototype) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | B (prototype) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | Z (A/A) | load_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | Z (A/A) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | Z (A/A) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | B (prototype) | load_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | B (prototype) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | B (prototype) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | Z (A/A) | load_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | Z (A/A) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | Z (A/A) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): per wheel the prototype wins when (1) B/A load_s: >= 10 clean pairs and the CI upper end < 0.90; (2) B/A peak_rss_mib CI upper end <= 1.10; (3) the A/A control has >= 10 clean pairs and its CI contains 1.00; (4) no COLLISION. Weak = not evaluable: rerun.

| wheel | wall pairs | wall CI | 1 wall < 0.90 | RSS CI | 2 RSS <= 1.10 | A/A pairs, CI | 3 A/A | result |
|---|---|---|---|---|---|---|---|---|
| jvm | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | do not ship |
| native | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | do not ship |

- jvm: DO NOT SHIP (if the result line below says ok), otherwise inconclusive: rerun.
- native: DO NOT SHIP (if the result line below says ok), otherwise inconclusive: rerun.

**Result: WEAK, not reportable (jvm A/A control: 0 clean pairs (need 10); jvm prototype: 0 clean pairs on load_s (need 10); jvm prototype: 0 clean pairs on peak_rss_mib (need 10); native A/A control: 0 clean pairs (need 10); native prototype: 0 clean pairs on load_s (need 10); native prototype: 0 clean pairs on peak_rss_mib (need 10)).**
