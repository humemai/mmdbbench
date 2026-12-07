# ab.py score: native insert_many of sparse-vector rows, main CI wheel vs PR 232 CI wheel

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster (*_load_s) or smaller (peak_rss_mib). Z rows = the A/A control (A again).

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 232) | sparse30_load_s | gating | 11 | 0.572 | [0.562, 0.576] | B better by 42 to 44 percent |
| B (PR 232) | ragged_load_s | gating | 11 | 0.598 | [0.591, 0.607] | B better by 39 to 41 percent |
| B (PR 232) | plain_load_s | control | 11 | 0.919 | [0.894, 0.955] | B better by 5 to 11 percent |
| B (PR 232) | peak_rss_mib | reported | 11 | 1.048 | [1.031, 1.088] | B worse by 3 to 9 percent |
| Z (A/A) | sparse30_load_s | gating | 11 | 0.998 | [0.986, 1.003] | no detectable difference |
| Z (A/A) | ragged_load_s | gating | 11 | 1.004 | [0.995, 1.007] | no detectable difference |
| Z (A/A) | plain_load_s | control | 11 | 0.990 | [0.987, 1.006] | no detectable difference |
| Z (A/A) | peak_rss_mib | reported | 11 | 0.977 | [0.952, 1.028] | no detectable difference |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP if every gating figure's B/A CI upper end < 0.90 and the control's B/A CI lies inside [0.97, 1.03]; DROP if any gating figure's CI lower end > 1.00; else GRAY. WEAK (not evaluable) = rerun.

| figure | role | B/A median | 95% CI | test | result |
|---|---|---|---|---|---|
| sparse30_load_s | gating | 0.572 | [0.562, 0.576] | upper < 0.90: pass; lower > 1.00: no | |
| ragged_load_s | gating | 0.598 | [0.591, 0.607] | upper < 0.90: pass; lower > 1.00: no | |
| plain_load_s | control | 0.919 | [0.894, 0.955] | inside [0.97, 1.03]: no | **GRAY** |

**Result: GRAY (every figure has >= 10 clean pairs, gating CI widths <= 0.10, the A/A controls are clean).**
