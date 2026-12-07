# ab.py score: bulk-insert commit sizes on the native wheel

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / default-arm (A), < 1 means the compared arm is faster (time figures) or smaller (peak RSS). gate = the figure feeds the stop rule. The Z rows are the A/A control (the default again).

| workload | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|---|
| docs | B (1000) | docs_load_s | yes | 12 | 0.829 | [0.822, 0.831] | B better by 17 to 18 percent |
| docs | B (1000) | docs_peak_rss_mib |  | 12 | 0.955 | [0.942, 0.961] | B better by 4 to 6 percent |
| docs | B (1000) | docs_insert_s |  | 12 | 0.793 | [0.785, 0.797] | B better by 20 to 21 percent |
| docs | C (5000) | docs_load_s | yes | 12 | 0.911 | [0.903, 0.914] | B better by 9 to 10 percent |
| docs | C (5000) | docs_peak_rss_mib |  | 12 | 0.971 | [0.964, 0.984] | B better by 2 to 4 percent |
| docs | C (5000) | docs_insert_s |  | 12 | 0.893 | [0.884, 0.896] | B better by 10 to 12 percent |
| docs | Z (A/A) | docs_load_s | yes | 12 | 1.002 | [0.994, 1.008] | no detectable difference |
| docs | Z (A/A) | docs_peak_rss_mib |  | 12 | 0.992 | [0.986, 1.009] | no detectable difference |
| docs | Z (A/A) | docs_insert_s |  | 12 | 1.004 | [0.993, 1.009] | no detectable difference |
| graph | B (1000) | graph_phase_s | yes | 12 | 0.862 | [0.853, 0.864] | B better by 14 to 15 percent |
| graph | B (1000) | graph_peak_rss_mib |  | 12 | 0.718 | [0.716, 0.729] | B better by 27 to 28 percent |
| graph | B (1000) | graph_vertices_s |  | 12 | 0.858 | [0.848, 0.864] | B better by 14 to 15 percent |
| graph | B (1000) | graph_edges_s |  | 12 | 0.859 | [0.854, 0.868] | B better by 13 to 15 percent |
| graph | Z (A/A) | graph_phase_s | yes | 12 | 0.996 | [0.990, 1.003] | no detectable difference |
| graph | Z (A/A) | graph_peak_rss_mib |  | 12 | 0.999 | [0.985, 1.013] | no detectable difference |
| graph | Z (A/A) | graph_vertices_s |  | 12 | 0.996 | [0.990, 1.000] | no detectable difference |
| graph | Z (A/A) | graph_edges_s |  | 12 | 0.995 | [0.984, 1.001] | no detectable difference |

## GC sidecars (untimed GC-logged runs, rounds < SIDE; median [min-max] over the runs)

| workload | arm | runs | young GCs | full GCs | copied GB | GC pause s | GC share % |
|---|---|---|---|---|---|---|---|
| docs | A | 4 | 168.5 | 14.5 | 4.11 [4.02-4.14] | 4.276 | 21.3 |
| docs | B | 4 | 192.0 | 15.0 | 2.26 [2.20-2.28] | 0.9005000000000001 | 5.4 |
| docs | C | 4 | 184.0 | 16.0 | 3.03 [2.98-3.05] | 2.5495 | 13.9 |
| graph | A | 4 | 47.5 | 3.0 | 1.39 [1.38-1.45] | 1.701 | 23.6 |
| graph | B | 4 | 50.0 | 3.0 | 0.88 [0.88-0.88] | 0.7484999999999999 | 12.0 |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): a size becomes the new default of its API if (1) wall S/A: >= 10 clean pairs and the 95% CI upper bound <= 1.00; (2) copied GB median S <= 0.75 x median A; (3) peak RSS median paired ratio S/A <= 1.00; (4) the A/A control has >= 10 clean pairs and its CI contains 1.00; (5) no COLLISION. Otherwise keep the default.

| API | size | wall pairs | wall CI | 1 wall | copied S/A | 2 copied | RSS ratio | 3 RSS | A/A pairs, CI | 4 A/A | result |
|---|---|---|---|---|---|---|---|---|---|---|---|
| insert_many | 1000 | 12 | [0.822, 0.831] | pass | 0.55 | pass | 0.955 | pass | 12, [0.994, 1.008] | clean | **PASS** |
| insert_many | 5000 | 12 | [0.903, 0.914] | pass | 0.74 | pass | 0.971 | pass | 12, [0.994, 1.008] | clean | **PASS** |
| graph_batch | 1000 | 12 | [0.853, 0.864] | pass | 0.63 | pass | 0.718 | pass | 12, [0.990, 1.003] | clean | **PASS** |

- insert_many: sizes 1000, 5000 passed; the lower median wall ratio: new default 1000.
- graph_batch: new default 1000 (rule passed).

**Result: ok (every candidate wall figure has >= 10 clean pairs and CI width <= 0.10, the A/A controls are clean, every arm has >= 3 sidecar runs).**
