# ab.py score: native insert_many of sparse-vector rows, main CI wheel vs PR 232 CI wheel

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster (*_load_s) or smaller (peak_rss_mib). Z rows = the A/A control (A again).

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 232) | sparse30_load_s | gating | 12 | 0.571 | [0.563, 0.579] | B better by 42 to 44 percent |
| B (PR 232) | ragged_load_s | gating | 12 | 0.601 | [0.594, 0.607] | B better by 39 to 41 percent |
| B (PR 232) | plain_load_s | control | 12 | 0.903 | [0.847, 0.978] | B better by 2 to 15 percent |
| B (PR 232) | peak_rss_mib | reported | 12 | 1.075 | [1.060, 1.099] | B worse by 6 to 10 percent |
| Z (A/A) | sparse30_load_s | gating | 12 | 1.005 | [0.997, 1.010] | no detectable difference |
| Z (A/A) | ragged_load_s | gating | 12 | 0.994 | [0.991, 1.004] | no detectable difference |
| Z (A/A) | plain_load_s | control | 12 | 0.996 | [0.988, 1.004] | no detectable difference |
| Z (A/A) | peak_rss_mib | reported | 12 | 1.000 | [0.976, 1.047] | no detectable difference |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP if every gating figure's B/A CI upper end < 0.90 and the control's B/A CI lies inside [0.97, 1.03]; DROP if any gating figure's CI lower end > 1.00; else GRAY. WEAK (not evaluable) = rerun.

| figure | role | B/A median | 95% CI | test | result |
|---|---|---|---|---|---|
| sparse30_load_s | gating | 0.571 | [0.563, 0.579] | upper < 0.90: pass; lower > 1.00: no | |
| ragged_load_s | gating | 0.601 | [0.594, 0.607] | upper < 0.90: pass; lower > 1.00: no | |
| plain_load_s | control | 0.903 | [0.847, 0.978] | inside [0.97, 1.03]: no | **GRAY** |

**Result: GRAY (every figure has >= 10 clean pairs, gating CI widths <= 0.10, the A/A controls are clean).**
