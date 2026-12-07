# ab.py score: native point operations (lookup_by_key, edge ends, steps), main vs PR 230

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster. Z rows = the A/A control (A again). Gating: pg_lookup_key_us, pg_edge_ends_us, pg_out_edges_us, pg_in_edges_us (median microseconds per call); control: ctl_select_point_us (a positional SELECT by id, .first(), which the PR does not change); pg_lookup_rid_us and pg_both_edges_us are reported, never decide.

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 230) | pg_lookup_key_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 230) | pg_edge_ends_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 230) | pg_out_edges_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 230) | pg_in_edges_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 230) | ctl_select_point_us | control | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 230) | pg_lookup_rid_us | reported | 1 | - | - | too few clean pairs (need >= 7) |
| B (PR 230) | pg_both_edges_us | reported | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | pg_lookup_key_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | pg_edge_ends_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | pg_out_edges_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | pg_in_edges_us | gating | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | ctl_select_point_us | control | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | pg_lookup_rid_us | reported | 1 | - | - | too few clean pairs (need >= 7) |
| Z (A/A) | pg_both_edges_us | reported | 1 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP if every gating figure's 95% CI upper end < 1.00 and the control CI within [0.97, 1.03]; DROP if any gating figure's CI lower end > 1.00; otherwise GRAY.

| figure | role | CI | < 1.00 (upper) | > 1.00 (lower) |
|---|---|---|---|---|
| pg_lookup_key_us | gating | - | no | no |
| pg_edge_ends_us | gating | - | no | no |
| pg_out_edges_us | gating | - | no | no |
| pg_in_edges_us | gating | - | no | no |
| ctl_select_point_us | control | - | no | no |

**Verdict: GRAY** (not reportable while WEAK)

**Result: WEAK, not reportable (A/A control: 1 clean pairs on ctl_select_point_us (need 10); PR 230 pg_lookup_key_us: 1 clean pairs (need 10); PR 230 pg_edge_ends_us: 1 clean pairs (need 10); PR 230 pg_out_edges_us: 1 clean pairs (need 10); PR 230 pg_in_edges_us: 1 clean pairs (need 10); PR 230 ctl_select_point_us: 1 clean pairs (need 10)).**
