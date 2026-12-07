# ab.py score: native iter_json_batches at 1M rows, main vs PR 242

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is smaller (RSS) or faster. Z rows = the A/A control (A again). Gating: rss_ijb_mib (peak VmHWM of a 1M-row iter_json_batches, headline), wall_ijb_s and first_batch_ms (guards); control: to_list of 100 rows; rssd_ijb_mib (peak minus the RSS before the read) is reported.

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 242) | rss_ijb_mib | gating | 10 | 0.286 | [0.284, 0.289] | B better by 71 to 72 percent |
| B (PR 242) | wall_ijb_s | gating | 10 | 0.958 | [0.952, 0.966] | B better by 3 to 5 percent |
| B (PR 242) | first_batch_ms | gating | 10 | 0.010 | [0.009, 0.010] | B better by 99 to 99 percent |
| B (PR 242) | ctl_tolist_small_us | control | 10 | 0.992 | [0.987, 0.997] | B better by 0 to 1 percent |
| B (PR 242) | rssd_ijb_mib | reported | 10 | 0.178 | [0.177, 0.180] | B better by 82 to 82 percent |
| Z (A/A) | rss_ijb_mib | gating | 10 | 0.999 | [0.998, 1.001] | no detectable difference |
| Z (A/A) | wall_ijb_s | gating | 10 | 1.001 | [0.990, 1.007] | no detectable difference |
| Z (A/A) | first_batch_ms | gating | 10 | 1.006 | [0.994, 1.013] | no detectable difference |
| Z (A/A) | ctl_tolist_small_us | control | 10 | 1.002 | [0.994, 1.004] | no detectable difference |
| Z (A/A) | rssd_ijb_mib | reported | 10 | 0.999 | [0.997, 1.000] | no detectable difference |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP if rss_ijb_mib CI upper end < 1.00, wall_ijb_s and first_batch_ms CI upper ends <= 1.05, and the control CI within [0.97, 1.03]; DROP if the rss CI lower end > 1.00 or a guard CI lower end > 1.05; otherwise GRAY.

| figure | role | CI | passes (upper end) | clearly worse (lower end) |
|---|---|---|---|---|
| rss_ijb_mib | gating | [0.284, 0.289] | yes | no |
| wall_ijb_s | gating | [0.952, 0.966] | yes | no |
| first_batch_ms | gating | [0.009, 0.010] | yes | no |
| ctl_tolist_small_us | control | [0.987, 0.997] | n/a | n/a |

**Verdict: SHIP**

**Result: ok (every gating and control figure has >= 10 clean pairs and CI width <= 0.10, the A/A control is clean).**
