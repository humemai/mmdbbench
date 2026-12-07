# ab.py score: native point operations (lookup_by_key, edge ends, steps), main vs PR 230

ab.py --noise, ABBA, round 0 dropped. Ratio compared arm / shipped arm (A): < 1 means the compared arm is faster. Z rows = the A/A control (A again). Gating: pg_lookup_key_us, pg_edge_ends_us, pg_out_edges_us, pg_in_edges_us (median microseconds per call); control: ctl_select_point_us (a positional SELECT by id, .first(), which the PR does not change); pg_lookup_rid_us and pg_both_edges_us are reported, never decide.

| compared arm | figure | role | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|
| B (PR 230) | pg_lookup_key_us | gating | 12 | 0.777 | [0.772, 0.784] | B better by 22 to 23 percent |
| B (PR 230) | pg_edge_ends_us | gating | 12 | 0.893 | [0.887, 0.897] | B better by 10 to 11 percent |
| B (PR 230) | pg_out_edges_us | gating | 12 | 0.843 | [0.836, 0.849] | B better by 15 to 16 percent |
| B (PR 230) | pg_in_edges_us | gating | 12 | 0.842 | [0.837, 0.845] | B better by 15 to 16 percent |
| B (PR 230) | ctl_select_point_us | control | 12 | 0.998 | [0.996, 1.002] | no detectable difference |
| B (PR 230) | pg_lookup_rid_us | reported | 12 | 0.991 | [0.988, 1.000] | B better by 0 to 1 percent |
| B (PR 230) | pg_both_edges_us | reported | 12 | 0.848 | [0.843, 0.849] | B better by 15 to 16 percent |
| Z (A/A) | pg_lookup_key_us | gating | 12 | 1.001 | [0.995, 1.007] | no detectable difference |
| Z (A/A) | pg_edge_ends_us | gating | 12 | 0.999 | [0.995, 1.005] | no detectable difference |
| Z (A/A) | pg_out_edges_us | gating | 12 | 1.001 | [0.996, 1.007] | no detectable difference |
| Z (A/A) | pg_in_edges_us | gating | 12 | 1.001 | [0.994, 1.014] | no detectable difference |
| Z (A/A) | ctl_select_point_us | control | 12 | 0.999 | [0.992, 1.006] | no detectable difference |
| Z (A/A) | pg_lookup_rid_us | reported | 12 | 1.006 | [0.994, 1.007] | no detectable difference |
| Z (A/A) | pg_both_edges_us | reported | 12 | 1.005 | [0.993, 1.009] | no detectable difference |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): SHIP if every gating figure's 95% CI upper end < 1.00 and the control CI within [0.97, 1.03]; DROP if any gating figure's CI lower end > 1.00; otherwise GRAY.

| figure | role | CI | < 1.00 (upper) | > 1.00 (lower) |
|---|---|---|---|---|
| pg_lookup_key_us | gating | [0.772, 0.784] | yes | no |
| pg_edge_ends_us | gating | [0.887, 0.897] | yes | no |
| pg_out_edges_us | gating | [0.836, 0.849] | yes | no |
| pg_in_edges_us | gating | [0.837, 0.845] | yes | no |
| ctl_select_point_us | control | [0.996, 1.002] | no | no |

**Verdict: SHIP**

**Result: ok (every gating and control figure has >= 10 clean pairs and CI width <= 0.10, the A/A control is clean).**
