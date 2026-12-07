# ab.py score: native insert_many of sparse-vector rows, main CI wheel vs PR 232 CI wheel

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster (*_load_s) or smaller (peak_rss_mib). Z rows = the A/A control (A again).

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 232) | sparse30_load_s | gating | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 232) | ragged_load_s | gating | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 232) | plain_load_s | control | 0 | - | - | too few clean pairs (need >= 7) |
| B (PR 232) | peak_rss_mib | reported | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | sparse30_load_s | gating | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | ragged_load_s | gating | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | plain_load_s | control | 0 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | peak_rss_mib | reported | 0 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP if every gating figure's B/A CI upper end < 0.90 and the control's B/A CI lies inside [0.97, 1.03]; DROP if any gating figure's CI lower end > 1.00; else GRAY. WEAK (not evaluable) = rerun.

| figure | role | B/A median | 95% CI | test | result |
|---|---|---|---|---|---|
| sparse30_load_s | gating | - | - | upper < 0.90: no; lower > 1.00: no | |
| ragged_load_s | gating | - | - | upper < 0.90: no; lower > 1.00: no | |
| plain_load_s | control | - | - | inside [0.97, 1.03]: no | **WEAK (no verdict)** |

**Result: WEAK, not reportable (B/A sparse30_load_s: 0 clean pairs (need 10); A/A sparse30_load_s: 0 clean pairs (need 10); B/A ragged_load_s: 0 clean pairs (need 10); A/A ragged_load_s: 0 clean pairs (need 10); B/A plain_load_s: 0 clean pairs (need 10); A/A plain_load_s: 0 clean pairs (need 10)).**
