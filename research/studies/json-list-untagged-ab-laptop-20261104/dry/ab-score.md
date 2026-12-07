# ab.py score: native to_json_list on the paper result shapes, main vs PR 223

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster. Z rows = the A/A control (A again). Gating: the five jl_* figures (statement + to_json_list); control: to_list on scan4_r100; the *_conv_us figures are the to_json_list part alone (reported).

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 223) | jl_point_us | gating | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 223) | jl_top10_3col_us | gating | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 223) | jl_hist100_us | gating | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 223) | jl_scan4_r100_us | gating | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 223) | jl_sparse10_us | gating | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 223) | ctl_tolist_scan4_r100_us | control | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 223) | point_conv_us | reported | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 223) | hist100_conv_us | reported | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 223) | scan4_r100_conv_us | reported | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | jl_point_us | gating | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | jl_top10_3col_us | gating | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | jl_hist100_us | gating | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | jl_scan4_r100_us | gating | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | jl_sparse10_us | gating | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | ctl_tolist_scan4_r100_us | control | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | point_conv_us | reported | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | hist100_conv_us | reported | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | scan4_r100_conv_us | reported | 0 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP if every gating figure's 95% CI upper end < 1.00 and the control CI within [0.97, 1.03]; DROP if any gating figure's CI lower end > 1.00; otherwise GRAY.

| figure | role | CI | < 1.00 (upper) | > 1.00 (lower) |
|---|---|---|---|---|
| jl_point_us | gating | - | no | no |
| jl_top10_3col_us | gating | - | no | no |
| jl_hist100_us | gating | - | no | no |
| jl_scan4_r100_us | gating | - | no | no |
| jl_sparse10_us | gating | - | no | no |
| ctl_tolist_scan4_r100_us | control | - | no | no |

**Verdict: GRAY** (not reportable while WEAK)

**Result: WEAK, not reportable (A/A control: 0 clean pairs on ctl_tolist_scan4_r100_us (need 10); PR 223 jl_point_us: 0 clean pairs (need 10); PR 223 jl_top10_3col_us: 0 clean pairs (need 10); PR 223 jl_hist100_us: 0 clean pairs (need 10); PR 223 jl_scan4_r100_us: 0 clean pairs (need 10); PR 223 jl_sparse10_us: 0 clean pairs (need 10); PR 223 ctl_tolist_scan4_r100_us: 0 clean pairs (need 10)).**
