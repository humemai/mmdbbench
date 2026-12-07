# ab.py score: native append_samples binary columns, main CI wheel vs PR 234 CI wheel

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster (timed figures) or smaller (peak_rss_mib). Z rows = the A/A control (A again).

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP if every gating figure's B/A CI upper end < 0.90 and the control's B/A CI lies inside [0.97, 1.03]; DROP if any gating figure's CI lower end > 1.00; else GRAY. WEAK (not evaluable) = rerun.

| figure | role | B/A median | 95% CI | test | result |
|---|---|---|---|---|---|
| ts_ingest_wall_s | gating | - | - | upper < 0.90: no; lower > 1.00: no | |
| doc_insert_s | control | - | - | inside [0.97, 1.03]: no | **WEAK (no verdict)** |

**Result: WEAK, not reportable (B/A ts_ingest_wall_s: 0 clean pairs (need 10); A/A ts_ingest_wall_s: 0 clean pairs (need 10); B/A doc_insert_s: 0 clean pairs (need 10); A/A doc_insert_s: 0 clean pairs (need 10)).**
