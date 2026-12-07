# ab.py score: bulk-insert commit sizes on the JVM build (arcadedb-jvm)

JVM max heap in every kept run: [15544] MiB (bindings default, -XX:MaxRAMPercentage=50). G1.

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / default-arm (A), < 1 means the compared arm is faster (time figures) or smaller (peak RSS). gate = the figure feeds the stop rule. The Z rows are the A/A control (the default again).

| workload | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|---|
| docs | B (1000) | docs_load_s | yes | 12 | 1.012 | [0.997, 1.055] | no detectable difference |
| docs | B (1000) | docs_peak_rss_mib |  | 12 | 0.871 | [0.835, 0.942] | B better by 6 to 17 percent |
| docs | B (1000) | docs_insert_s |  | 12 | 1.027 | [0.997, 1.071] | no detectable difference |
| docs | C (5000) | docs_load_s | yes | 12 | 0.997 | [0.982, 1.021] | no detectable difference |
| docs | C (5000) | docs_peak_rss_mib |  | 12 | 0.963 | [0.867, 0.999] | B better by 0 to 13 percent |
| docs | C (5000) | docs_insert_s |  | 12 | 1.018 | [0.976, 1.040] | no detectable difference |
| docs | Z (A/A) | docs_load_s | yes | 12 | 0.987 | [0.964, 1.017] | no detectable difference |
| docs | Z (A/A) | docs_peak_rss_mib |  | 12 | 1.027 | [0.932, 1.098] | no detectable difference |
| docs | Z (A/A) | docs_insert_s |  | 12 | 0.973 | [0.940, 1.026] | no detectable difference |
| graph | B (1000) | graph_phase_s | yes | 12 | 0.890 | [0.874, 0.916] | B better by 8 to 13 percent |
| graph | B (1000) | graph_peak_rss_mib |  | 12 | 0.741 | [0.696, 0.846] | B better by 15 to 30 percent |
| graph | B (1000) | graph_vertices_s |  | 12 | 0.814 | [0.778, 0.853] | B better by 15 to 22 percent |
| graph | B (1000) | graph_edges_s |  | 12 | 0.955 | [0.910, 0.986] | B better by 1 to 9 percent |
| graph | Z (A/A) | graph_phase_s | yes | 12 | 0.990 | [0.974, 1.024] | no detectable difference |
| graph | Z (A/A) | graph_peak_rss_mib |  | 12 | 0.990 | [0.964, 1.100] | no detectable difference |
| graph | Z (A/A) | graph_vertices_s |  | 12 | 0.975 | [0.958, 1.030] | no detectable difference |
| graph | Z (A/A) | graph_edges_s |  | 12 | 0.992 | [0.956, 1.023] | no detectable difference |

## GC sidecars (untimed GC-logged runs, rounds < SIDE; median [min-max] over the runs)

| workload | arm | runs | young GCs | full GCs | copied GB | GC pause s | GC share % |
|---|---|---|---|---|---|---|---|
| docs | A | 4 | 40.0 | 15.0 | 0.96 [0.91-1.01] | 0.708 | 4.3 |
| docs | B | 4 | 36.5 | 12.5 | 0.65 [0.55-0.66] | 0.3045 | 1.8 |
| docs | C | 4 | 44.5 | 14.0 | 0.78 [0.73-0.81] | 0.5125 | 2.9 |
| graph | A | 4 | 17.0 | 7.5 | 0.38 [0.32-0.50] | 0.3915 | 6.4 |
| graph | B | 4 | 21.0 | 9.5 | 0.33 [0.25-0.40] | 0.3015 | 5.1 |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): a size becomes the new default of its API if (1) wall S/A: >= 10 clean pairs and the 95% CI upper bound <= 1.00; (2) copied GB median S <= 0.75 x median A; (3) peak RSS median paired ratio S/A <= 1.00; (4) the A/A control has >= 10 clean pairs and its CI contains 1.00; (5) no COLLISION. Otherwise keep the default.

| API | size | wall pairs | wall CI | 1 wall | copied S/A | 2 copied | RSS ratio | 3 RSS | A/A pairs, CI | 4 A/A | result |
|---|---|---|---|---|---|---|---|---|---|---|---|
| insert_many | 1000 | 12 | [0.997, 1.055] | FAIL | 0.67 | pass | 0.871 | pass | 12, [0.964, 1.017] | clean | fail |
| insert_many | 5000 | 12 | [0.982, 1.021] | FAIL | 0.81 | FAIL | 0.963 | pass | 12, [0.964, 1.017] | clean | fail |
| graph_batch | 1000 | 12 | [0.874, 0.916] | pass | 0.86 | FAIL | 0.741 | pass | 12, [0.974, 1.024] | clean | fail |

- insert_many: keep the default (10000).
- graph_batch: keep the default (the default pattern).

**Result: ok (every candidate wall figure has >= 10 clean pairs and CI width <= 0.10, the A/A controls are clean, every arm has >= 3 sidecar runs).**
