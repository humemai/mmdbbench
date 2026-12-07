# ab.py score: native graph_batch float32 vectors, main CI wheel vs PR 224 CI wheel

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster (*_load_s) or smaller (peak_rss_mib). Z rows = the A/A control (A again).

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 224) | sift_load_s | gating | 12 | 0.517 | [0.515, 0.520] | B better by 48 to 49 percent |
| B (PR 224) | deep_load_s | gating | 12 | 0.218 | [0.217, 0.219] | B better by 78 to 78 percent |
| B (PR 224) | e2_load_s | gating | 12 | 0.271 | [0.270, 0.272] | B better by 73 to 73 percent |
| B (PR 224) | ctl_load_s | control | 12 | 1.009 | [1.003, 1.012] | B worse by 0 to 1 percent |
| B (PR 224) | peak_rss_mib | reported | 12 | 1.004 | [0.999, 1.007] | no detectable difference |
| Z (A/A) | sift_load_s | gating | 12 | 1.000 | [0.999, 1.006] | no detectable difference |
| Z (A/A) | deep_load_s | gating | 12 | 1.002 | [0.997, 1.005] | no detectable difference |
| Z (A/A) | e2_load_s | gating | 12 | 0.999 | [0.998, 1.001] | no detectable difference |
| Z (A/A) | ctl_load_s | control | 12 | 0.998 | [0.994, 1.003] | no detectable difference |
| Z (A/A) | peak_rss_mib | reported | 12 | 1.000 | [0.996, 1.003] | no detectable difference |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP if every gating figure's B/A CI upper end < 1.00 and the control's B/A CI lies inside [0.97, 1.03]; DROP if any gating figure's CI lower end > 1.00; else GRAY. WEAK (not evaluable) = rerun.

| figure | role | B/A median | 95% CI | test | result |
|---|---|---|---|---|---|
| sift_load_s | gating | 0.517 | [0.515, 0.520] | upper < 1.00: pass; lower > 1.00: no | |
| deep_load_s | gating | 0.218 | [0.217, 0.219] | upper < 1.00: pass; lower > 1.00: no | |
| e2_load_s | gating | 0.271 | [0.270, 0.272] | upper < 1.00: pass; lower > 1.00: no | |
| ctl_load_s | control | 1.009 | [1.003, 1.012] | inside [0.97, 1.03]: yes | **SHIP** |

**Result: SHIP (every figure has >= 10 clean pairs, gating CI widths <= 0.10, the A/A controls are clean).**
