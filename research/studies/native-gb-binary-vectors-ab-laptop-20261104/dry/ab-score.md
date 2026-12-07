# ab.py score: native graph_batch float32 vectors, main CI wheel vs PR 224 CI wheel

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster (*_load_s) or smaller (peak_rss_mib). Z rows = the A/A control (A again).

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 224) | sift_load_s | gating | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 224) | deep_load_s | gating | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 224) | e2_load_s | gating | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 224) | ctl_load_s | control | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 224) | peak_rss_mib | reported | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | sift_load_s | gating | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | deep_load_s | gating | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | e2_load_s | gating | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | ctl_load_s | control | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | peak_rss_mib | reported | 1 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP if every gating figure's B/A CI upper end < 1.00 and the control's B/A CI lies inside [0.97, 1.03]; DROP if any gating figure's CI lower end > 1.00; else GRAY. WEAK (not evaluable) = rerun.

| figure | role | B/A median | 95% CI | test | result |
|---|---|---|---|---|---|
| sift_load_s | gating | - | - | upper < 1.00: no; lower > 1.00: no | |
| deep_load_s | gating | - | - | upper < 1.00: no; lower > 1.00: no | |
| e2_load_s | gating | - | - | upper < 1.00: no; lower > 1.00: no | |
| ctl_load_s | control | - | - | inside [0.97, 1.03]: no | **WEAK (no verdict)** |

**Result: WEAK, not reportable (B/A sift_load_s: 1 clean pairs (need 10); A/A sift_load_s: 1 clean pairs (need 10); B/A deep_load_s: 1 clean pairs (need 10); A/A deep_load_s: 1 clean pairs (need 10); B/A e2_load_s: 1 clean pairs (need 10); A/A e2_load_s: 1 clean pairs (need 10); B/A ctl_load_s: 1 clean pairs (need 10); A/A ctl_load_s: 1 clean pairs (need 10)).**
