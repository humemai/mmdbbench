# ab.py score: bulk-insert commit sizes on the JVM build (arcadedb-jvm)

JVM max heap in every kept run: [3072] MiB (bindings default, -XX:MaxRAMPercentage=50). G1.

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / default-arm (A), < 1 means the compared arm is faster (time figures) or smaller (peak RSS). gate = the figure feeds the stop rule. The Z rows are the A/A control (the default again).

| workload | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|---|
| docs | B (1000) | docs_load_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| docs | B (1000) | docs_peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| docs | B (1000) | docs_insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| docs | C (5000) | docs_load_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| docs | C (5000) | docs_peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| docs | C (5000) | docs_insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| docs | Z (A/A) | docs_load_s | yes | 1 | - | - | too few clean pairs (need >= 7) |
| docs | Z (A/A) | docs_peak_rss_mib |  | 1 | - | - | too few clean pairs (need >= 7) |
| docs | Z (A/A) | docs_insert_s |  | 1 | - | - | too few clean pairs (need >= 7) |
| graph | B (1000) | graph_phase_s | yes | 1 | - | - | too few clean pairs (need >= 7) |
| graph | B (1000) | graph_peak_rss_mib |  | 1 | - | - | too few clean pairs (need >= 7) |
| graph | B (1000) | graph_vertices_s |  | 1 | - | - | too few clean pairs (need >= 7) |
| graph | B (1000) | graph_edges_s |  | 1 | - | - | too few clean pairs (need >= 7) |
| graph | Z (A/A) | graph_phase_s | yes | 1 | - | - | too few clean pairs (need >= 7) |
| graph | Z (A/A) | graph_peak_rss_mib |  | 1 | - | - | too few clean pairs (need >= 7) |
| graph | Z (A/A) | graph_vertices_s |  | 1 | - | - | too few clean pairs (need >= 7) |
| graph | Z (A/A) | graph_edges_s |  | 1 | - | - | too few clean pairs (need >= 7) |

## GC sidecars (untimed GC-logged runs, rounds < SIDE; median [min-max] over the runs)

| workload | arm | runs | young GCs | full GCs | copied GB | GC pause s | GC share % |
|---|---|---|---|---|---|---|---|
| docs | A | 1 | 25 | 9 | 0.27 [0.27-0.27] | 0.353 | 5.9 |
| docs | B | 1 | 27 | 14 | 0.14 [0.14-0.14] | 0.29 | 4.2 |
| docs | C | 1 | 31 | 11 | 0.24 [0.24-0.24] | 0.429 | 6.2 |
| graph | A | 1 | 18 | 8 | 0.11 [0.11-0.11] | 0.242 | 7.0 |
| graph | B | 1 | 18 | 6 | 0.07 [0.07-0.07] | 0.144 | 4.4 |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): a size becomes the new default of its API if (1) wall S/A: >= 10 clean pairs and the 95% CI upper bound <= 1.00; (2) copied GB median S <= 0.75 x median A; (3) peak RSS median paired ratio S/A <= 1.00; (4) the A/A control has >= 10 clean pairs and its CI contains 1.00; (5) no COLLISION. Otherwise keep the default.

| API | size | wall pairs | wall CI | 1 wall | copied S/A | 2 copied | RSS ratio | 3 RSS | A/A pairs, CI | 4 A/A | result |
|---|---|---|---|---|---|---|---|---|---|---|---|
| insert_many | 1000 | 0 | - | FAIL | 0.52 | pass | - | FAIL | 1, - | NOT clean | fail |
| insert_many | 5000 | 0 | - | FAIL | 0.87 | FAIL | - | FAIL | 1, - | NOT clean | fail |
| graph_batch | 1000 | 1 | - | FAIL | 0.70 | pass | - | FAIL | 1, - | NOT clean | fail |

- insert_many: keep the default (10000).
- graph_batch: keep the default (the default pattern).

**Result: WEAK, not reportable (docs A: 1 sidecar run(s) with a copied figure (need 3); docs B: 1 sidecar run(s) with a copied figure (need 3); docs C: 1 sidecar run(s) with a copied figure (need 3); graph A: 1 sidecar run(s) with a copied figure (need 3); graph B: 1 sidecar run(s) with a copied figure (need 3); docs A/A control: 1 clean pairs (need 10); docs 1000: 0 clean pairs on the wall figure (need 10); docs 5000: 0 clean pairs on the wall figure (need 10); graph A/A control: 1 clean pairs (need 10); graph 1000: 1 clean pairs on the wall figure (need 10)).**
