# ab.py score: native append_samples binary columns, main CI wheel vs PR 234 CI wheel

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster (timed figures) or smaller (peak_rss_mib). Z rows = the A/A control (A again).

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 234) | ts_ingest_wall_s | gating | 11 | 0.370 | [0.362, 0.390] | B better by 61 to 64 percent |
| B (PR 234) | doc_insert_s | control | 11 | 1.020 | [1.016, 1.022] | B worse by 2 to 2 percent |
| B (PR 234) | append_calls_s | reported | 11 | 0.212 | [0.207, 0.224] | B better by 78 to 79 percent |
| B (PR 234) | prep_s | reported | 11 | 1.048 | [1.013, 1.122] | B worse by 1 to 12 percent |
| B (PR 234) | wait_s | reported | 11 | 1.168 | [1.149, 1.201] | B worse by 15 to 20 percent |
| B (PR 234) | peak_rss_mib | reported | 11 | 0.990 | [0.986, 0.998] | B better by 0 to 1 percent |
| Z (A/A) | ts_ingest_wall_s | gating | 11 | 1.006 | [0.991, 1.026] | no detectable difference |
| Z (A/A) | doc_insert_s | control | 11 | 1.001 | [0.999, 1.002] | no detectable difference |
| Z (A/A) | append_calls_s | reported | 11 | 1.008 | [0.997, 1.022] | no detectable difference |
| Z (A/A) | prep_s | reported | 11 | 0.999 | [0.975, 1.068] | no detectable difference |
| Z (A/A) | wait_s | reported | 11 | 1.009 | [0.994, 1.055] | no detectable difference |
| Z (A/A) | peak_rss_mib | reported | 11 | 1.001 | [1.000, 1.002] | no detectable difference |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP if every gating figure's B/A CI upper end < 0.90 and the control's B/A CI lies inside [0.97, 1.03]; DROP if any gating figure's CI lower end > 1.00; else GRAY. WEAK (not evaluable) = rerun.

| figure | role | B/A median | 95% CI | test | result |
|---|---|---|---|---|---|
| ts_ingest_wall_s | gating | 0.37 | [0.362, 0.390] | upper < 0.90: pass; lower > 1.00: no | |
| doc_insert_s | control | 1.02 | [1.016, 1.022] | inside [0.97, 1.03]: yes | **SHIP** |

**Result: SHIP (every figure has >= 10 clean pairs, gating CI widths <= 0.10, the A/A controls are clean).**
