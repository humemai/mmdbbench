# ab.py score: native transaction shapes, main vs PR 226

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster. Z rows = the A/A control (A again). Gating: tx_empty_us, tx_begin_commit_us, tx_insert10_us; control: ctl_query_us (a non-transactional point query); the other figures are reported.

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 226) | tx_empty_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 226) | tx_begin_commit_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 226) | tx_insert10_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 226) | ctl_query_us | control | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 226) | tx_rollback_us | reported | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 226) | tx_is_active_us | reported | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 226) | tx_insert1_us | reported | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | tx_empty_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | tx_begin_commit_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | tx_insert10_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | ctl_query_us | control | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | tx_rollback_us | reported | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | tx_is_active_us | reported | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | tx_insert1_us | reported | 1 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP if tx_empty_us and tx_begin_commit_us have a 95% CI upper end < 0.90, tx_insert10_us < 1.03 and the control CI is within [0.97, 1.03]; DROP if tx_empty_us or tx_begin_commit_us has a CI lower end > 1.00 or tx_insert10_us > 1.03; otherwise GRAY.

| figure | role | CI | upper < SHIP bar | lower > DROP bar |
|---|---|---|---|---|
| tx_empty_us | gating | - | no (< 0.9) | no (> 1.0) |
| tx_begin_commit_us | gating | - | no (< 0.9) | no (> 1.0) |
| tx_insert10_us | gating | - | no (< 1.03) | no (> 1.03) |
| ctl_query_us | control | - | control: within [0.97, 1.03] no | - |

**Verdict: GRAY** (not reportable while WEAK)

**Result: WEAK, not reportable (A/A control tx_empty_us: 1 clean pairs (need 10); A/A control tx_begin_commit_us: 1 clean pairs (need 10); A/A control tx_insert10_us: 1 clean pairs (need 10); A/A control ctl_query_us: 1 clean pairs (need 10); PR 226 tx_empty_us: 1 clean pairs (need 10); PR 226 tx_begin_commit_us: 1 clean pairs (need 10); PR 226 tx_insert10_us: 1 clean pairs (need 10); PR 226 ctl_query_us: 1 clean pairs (need 10)).**
