# ab.py score: native iter_json_batches at 1M rows, main vs PR 242

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is smaller (RSS) or faster. Z rows = the A/A control (A again). Gating: rss_ijb_mib (peak VmHWM of a 1M-row iter_json_batches, headline), wall_ijb_s and first_batch_ms (guards); control: to_list of 100 rows; rssd_ijb_mib (peak minus the RSS before the read) is reported.

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 242) | rss_ijb_mib | gating | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 242) | wall_ijb_s | gating | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 242) | first_batch_ms | gating | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 242) | ctl_tolist_small_us | control | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 242) | rssd_ijb_mib | reported | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | rss_ijb_mib | gating | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | wall_ijb_s | gating | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | first_batch_ms | gating | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | ctl_tolist_small_us | control | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | rssd_ijb_mib | reported | 0 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP if rss_ijb_mib CI upper end < 1.00, wall_ijb_s and first_batch_ms CI upper ends <= 1.05, and the control CI within [0.97, 1.03]; DROP if the rss CI lower end > 1.00 or a guard CI lower end > 1.05; otherwise GRAY.

| figure | role | CI | passes (upper end) | clearly worse (lower end) |
|---|---|---|---|---|
| rss_ijb_mib | gating | - | - | - |
| wall_ijb_s | gating | - | - | - |
| first_batch_ms | gating | - | - | - |
| ctl_tolist_small_us | control | - | - | - |

**Verdict: GRAY** (not reportable while WEAK)

**Result: WEAK, not reportable (A/A control: 0 clean pairs on ctl_tolist_small_us (need 10); PR 242 rss_ijb_mib: 0 clean pairs (need 10); PR 242 wall_ijb_s: 0 clean pairs (need 10); PR 242 first_batch_ms: 0 clean pairs (need 10); PR 242 ctl_tolist_small_us: 0 clean pairs (need 10)).**
