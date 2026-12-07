# ab.py score: native to_json_list on the paper result shapes, main vs PR 223

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster. Z rows = the A/A control (A again). Gating: the five jl_* figures (statement + to_json_list); control: to_list on scan4_r100; the *_conv_us figures are the to_json_list part alone (reported).

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 223) | jl_point_us | gating | 12 | 0.958 | [0.942, 0.964] | B better by 4 to 6 percent |
| B (PR 223) | jl_top10_3col_us | gating | 12 | 0.987 | [0.970, 0.999] | B better by 0 to 3 percent |
| B (PR 223) | jl_hist100_us | gating | 12 | 0.976 | [0.971, 0.980] | B better by 2 to 3 percent |
| B (PR 223) | jl_scan4_r100_us | gating | 12 | 0.953 | [0.946, 0.959] | B better by 4 to 5 percent |
| B (PR 223) | jl_sparse10_us | gating | 12 | 0.984 | [0.979, 0.987] | B better by 1 to 2 percent |
| B (PR 223) | ctl_tolist_scan4_r100_us | control | 12 | 0.993 | [0.990, 1.001] | no detectable difference |
| B (PR 223) | point_conv_us | reported | 12 | 0.518 | [0.509, 0.528] | B better by 47 to 49 percent |
| B (PR 223) | hist100_conv_us | reported | 12 | 0.085 | [0.084, 0.086] | B better by 91 to 92 percent |
| B (PR 223) | scan4_r100_conv_us | reported | 12 | 0.067 | [0.066, 0.068] | B better by 93 to 93 percent |
| Z (A/A) | jl_point_us | gating | 12 | 0.998 | [0.986, 1.008] | no detectable difference |
| Z (A/A) | jl_top10_3col_us | gating | 12 | 1.013 | [0.993, 1.029] | no detectable difference |
| Z (A/A) | jl_hist100_us | gating | 12 | 1.001 | [0.995, 1.003] | no detectable difference |
| Z (A/A) | jl_scan4_r100_us | gating | 12 | 0.999 | [0.991, 1.012] | no detectable difference |
| Z (A/A) | jl_sparse10_us | gating | 12 | 1.004 | [0.999, 1.010] | no detectable difference |
| Z (A/A) | ctl_tolist_scan4_r100_us | control | 12 | 0.998 | [0.990, 1.014] | no detectable difference |
| Z (A/A) | point_conv_us | reported | 12 | 1.000 | [0.985, 1.016] | no detectable difference |
| Z (A/A) | hist100_conv_us | reported | 12 | 0.990 | [0.985, 1.017] | no detectable difference |
| Z (A/A) | scan4_r100_conv_us | reported | 12 | 1.001 | [0.994, 1.012] | no detectable difference |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP if every gating figure's 95% CI upper end < 1.00 and the control CI within [0.97, 1.03]; DROP if any gating figure's CI lower end > 1.00; otherwise GRAY.

| figure | role | CI | < 1.00 (upper) | > 1.00 (lower) |
|---|---|---|---|---|
| jl_point_us | gating | [0.942, 0.964] | yes | no |
| jl_top10_3col_us | gating | [0.970, 0.999] | yes | no |
| jl_hist100_us | gating | [0.971, 0.980] | yes | no |
| jl_scan4_r100_us | gating | [0.946, 0.959] | yes | no |
| jl_sparse10_us | gating | [0.979, 0.987] | yes | no |
| ctl_tolist_scan4_r100_us | control | [0.990, 1.001] | no | no |

**Verdict: SHIP**

**Result: ok (every gating and control figure has >= 10 clean pairs and CI width <= 0.10, the A/A control is clean).**
