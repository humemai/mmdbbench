# ab.py score: native transaction shapes, main vs PR 226

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster. Z rows = the A/A control (A again). Gating: tx_empty_us, tx_begin_commit_us, tx_insert10_us; control: ctl_query_us (a non-transactional point query); the other figures are reported.

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 226) | tx_empty_us | gating | 12 | 0.738 | [0.735, 0.739] | B better by 26 to 27 percent |
| B (PR 226) | tx_begin_commit_us | gating | 12 | 0.576 | [0.570, 0.579] | B better by 42 to 43 percent |
| B (PR 226) | tx_insert10_us | gating | 12 | 0.986 | [0.983, 0.990] | B better by 1 to 2 percent |
| B (PR 226) | ctl_query_us | control | 12 | 1.000 | [0.995, 1.007] | no detectable difference |
| B (PR 226) | tx_rollback_us | reported | 12 | 0.554 | [0.548, 0.561] | B better by 44 to 45 percent |
| B (PR 226) | tx_is_active_us | reported | 12 | 0.569 | [0.566, 0.578] | B better by 42 to 43 percent |
| B (PR 226) | tx_insert1_us | reported | 12 | 0.929 | [0.926, 0.933] | B better by 7 to 7 percent |
| Z (A/A) | tx_empty_us | gating | 12 | 0.999 | [0.994, 1.008] | no detectable difference |
| Z (A/A) | tx_begin_commit_us | gating | 12 | 1.001 | [0.990, 1.010] | no detectable difference |
| Z (A/A) | tx_insert10_us | gating | 12 | 1.000 | [0.997, 1.006] | no detectable difference |
| Z (A/A) | ctl_query_us | control | 12 | 1.006 | [0.993, 1.015] | no detectable difference |
| Z (A/A) | tx_rollback_us | reported | 12 | 1.003 | [0.996, 1.011] | no detectable difference |
| Z (A/A) | tx_is_active_us | reported | 12 | 1.007 | [0.997, 1.011] | no detectable difference |
| Z (A/A) | tx_insert1_us | reported | 12 | 1.001 | [0.999, 1.002] | no detectable difference |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP if tx_empty_us and tx_begin_commit_us have a 95% CI upper end < 0.90, tx_insert10_us < 1.03 and the control CI is within [0.97, 1.03]; DROP if tx_empty_us or tx_begin_commit_us has a CI lower end > 1.00 or tx_insert10_us > 1.03; otherwise GRAY.

| figure | role | CI | upper < SHIP bar | lower > DROP bar |
|---|---|---|---|---|
| tx_empty_us | gating | [0.735, 0.739] | yes (< 0.9) | no (> 1.0) |
| tx_begin_commit_us | gating | [0.570, 0.579] | yes (< 0.9) | no (> 1.0) |
| tx_insert10_us | gating | [0.983, 0.990] | yes (< 1.03) | no (> 1.03) |
| ctl_query_us | control | [0.995, 1.007] | control: within [0.97, 1.03] yes | - |

**Verdict: SHIP**

**Result: ok (every gating and control figure has >= 10 clean pairs and CI width <= 0.10, the A/A control is clean).**
