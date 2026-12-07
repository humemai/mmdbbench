# ab.py score: JVM garbage collectors on arcadedb-jvm

JVM max heap (MaxHeapSize) in the kept runs: [3072] MiB (bindings default, -XX:MaxRAMPercentage=50). Arms: A G1 (default), B ParallelGC, C Shenandoah generational, D ZGC, Z = A again.

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A, < 1 means the compared arm is faster (time, latency) or smaller (peak RSS). gate = which rule part the figure feeds. The Z rows are the A/A control.

| workload | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|---|
| docs | B (ParallelGC) | docs_load_s | ingest | 0 | - | - | too few clean pairs (need >= 7) |
| docs | B (ParallelGC) | docs_peak_rss_mib | rss | 0 | - | - | too few clean pairs (need >= 7) |
| docs | B (ParallelGC) | docs_insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| docs | B (ParallelGC) | proc_cpu_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| docs | C (Shenandoah gen) | docs_load_s | ingest | 0 | - | - | too few clean pairs (need >= 7) |
| docs | C (Shenandoah gen) | docs_peak_rss_mib | rss | 0 | - | - | too few clean pairs (need >= 7) |
| docs | C (Shenandoah gen) | docs_insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| docs | C (Shenandoah gen) | proc_cpu_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| docs | D (ZGC) | docs_load_s | ingest | 0 | - | - | too few clean pairs (need >= 7) |
| docs | D (ZGC) | docs_peak_rss_mib | rss | 0 | - | - | too few clean pairs (need >= 7) |
| docs | D (ZGC) | docs_insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| docs | D (ZGC) | proc_cpu_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| docs | Z (A/A) | docs_load_s | ingest | 0 | - | - | too few clean pairs (need >= 7) |
| docs | Z (A/A) | docs_peak_rss_mib | rss | 0 | - | - | too few clean pairs (need >= 7) |
| docs | Z (A/A) | docs_insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| docs | Z (A/A) | proc_cpu_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| graph | B (ParallelGC) | graph_phase_s | ingest | 0 | - | - | too few clean pairs (need >= 7) |
| graph | B (ParallelGC) | graph_peak_rss_mib | rss | 0 | - | - | too few clean pairs (need >= 7) |
| graph | B (ParallelGC) | graph_vertices_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| graph | B (ParallelGC) | graph_edges_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| graph | B (ParallelGC) | proc_cpu_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| graph | C (Shenandoah gen) | graph_phase_s | ingest | 1 | - | - | too few clean pairs (need >= 7) |
| graph | C (Shenandoah gen) | graph_peak_rss_mib | rss | 1 | - | - | too few clean pairs (need >= 7) |
| graph | C (Shenandoah gen) | graph_vertices_s |  | 1 | - | - | too few clean pairs (need >= 7) |
| graph | C (Shenandoah gen) | graph_edges_s |  | 1 | - | - | too few clean pairs (need >= 7) |
| graph | C (Shenandoah gen) | proc_cpu_s |  | 1 | - | - | too few clean pairs (need >= 7) |
| graph | D (ZGC) | graph_phase_s | ingest | 0 | - | - | too few clean pairs (need >= 7) |
| graph | D (ZGC) | graph_peak_rss_mib | rss | 0 | - | - | too few clean pairs (need >= 7) |
| graph | D (ZGC) | graph_vertices_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| graph | D (ZGC) | graph_edges_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| graph | D (ZGC) | proc_cpu_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| graph | Z (A/A) | graph_phase_s | ingest | 0 | - | - | too few clean pairs (need >= 7) |
| graph | Z (A/A) | graph_peak_rss_mib | rss | 0 | - | - | too few clean pairs (need >= 7) |
| graph | Z (A/A) | graph_vertices_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| graph | Z (A/A) | graph_edges_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| graph | Z (A/A) | proc_cpu_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| read | B (ParallelGC) | read_pt_p50_us | p50 | 0 | - | - | too few clean pairs (need >= 7) |
| read | B (ParallelGC) | read_hop_p50_us | p50 | 0 | - | - | too few clean pairs (need >= 7) |
| read | B (ParallelGC) | read_grp_p50_us | p50 | 0 | - | - | too few clean pairs (need >= 7) |
| read | B (ParallelGC) | read_vec_p50_us | p50 | 0 | - | - | too few clean pairs (need >= 7) |
| read | B (ParallelGC) | read_pt_p99_us | p99 | 0 | - | - | too few clean pairs (need >= 7) |
| read | B (ParallelGC) | read_hop_p99_us | p99 | 0 | - | - | too few clean pairs (need >= 7) |
| read | B (ParallelGC) | read_grp_p99_us | p99 | 0 | - | - | too few clean pairs (need >= 7) |
| read | B (ParallelGC) | read_vec_p99_us | p99 | 0 | - | - | too few clean pairs (need >= 7) |
| read | B (ParallelGC) | read_peak_rss_mib | rss | 0 | - | - | too few clean pairs (need >= 7) |
| read | B (ParallelGC) | read_open_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| read | B (ParallelGC) | proc_cpu_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_pt_p50_us | p50 | 1 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_hop_p50_us | p50 | 1 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_grp_p50_us | p50 | 1 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_vec_p50_us | p50 | 1 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_pt_p99_us | p99 | 1 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_hop_p99_us | p99 | 1 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_grp_p99_us | p99 | 1 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_vec_p99_us | p99 | 1 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_peak_rss_mib | rss | 1 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_open_s |  | 1 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | proc_cpu_s |  | 1 | - | - | too few clean pairs (need >= 7) |
| read | D (ZGC) | read_pt_p50_us | p50 | 0 | - | - | too few clean pairs (need >= 7) |
| read | D (ZGC) | read_hop_p50_us | p50 | 0 | - | - | too few clean pairs (need >= 7) |
| read | D (ZGC) | read_grp_p50_us | p50 | 0 | - | - | too few clean pairs (need >= 7) |
| read | D (ZGC) | read_vec_p50_us | p50 | 0 | - | - | too few clean pairs (need >= 7) |
| read | D (ZGC) | read_pt_p99_us | p99 | 0 | - | - | too few clean pairs (need >= 7) |
| read | D (ZGC) | read_hop_p99_us | p99 | 0 | - | - | too few clean pairs (need >= 7) |
| read | D (ZGC) | read_grp_p99_us | p99 | 0 | - | - | too few clean pairs (need >= 7) |
| read | D (ZGC) | read_vec_p99_us | p99 | 0 | - | - | too few clean pairs (need >= 7) |
| read | D (ZGC) | read_peak_rss_mib | rss | 0 | - | - | too few clean pairs (need >= 7) |
| read | D (ZGC) | read_open_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| read | D (ZGC) | proc_cpu_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| read | Z (A/A) | read_pt_p50_us | p50 | 0 | - | - | too few clean pairs (need >= 7) |
| read | Z (A/A) | read_hop_p50_us | p50 | 0 | - | - | too few clean pairs (need >= 7) |
| read | Z (A/A) | read_grp_p50_us | p50 | 0 | - | - | too few clean pairs (need >= 7) |
| read | Z (A/A) | read_vec_p50_us | p50 | 0 | - | - | too few clean pairs (need >= 7) |
| read | Z (A/A) | read_pt_p99_us | p99 | 0 | - | - | too few clean pairs (need >= 7) |
| read | Z (A/A) | read_hop_p99_us | p99 | 0 | - | - | too few clean pairs (need >= 7) |
| read | Z (A/A) | read_grp_p99_us | p99 | 0 | - | - | too few clean pairs (need >= 7) |
| read | Z (A/A) | read_vec_p99_us | p99 | 0 | - | - | too few clean pairs (need >= 7) |
| read | Z (A/A) | read_peak_rss_mib | rss | 0 | - | - | too few clean pairs (need >= 7) |
| read | Z (A/A) | read_open_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| read | Z (A/A) | proc_cpu_s |  | 0 | - | - | too few clean pairs (need >= 7) |

## GC sidecars (untimed GC-logged runs, rounds < SIDE; median over the runs; pauses = every GC safepoint from -Xlog:safepoint)

| workload | arm | runs | GC pauses | pause total s | pause p50 ms | pause p99 ms | pause max ms | System.gc() cycles | pause share of wall % |
|---|---|---|---|---|---|---|---|---|---|
| docs | A | 1 | 66 | 0.833 | 8.170 | 41.98 | 41.98 | 13 | 10.8 |
| docs | B | 1 | 20 | 0.507 | 22.551 | 46.61 | 46.61 | 9 | 6.3 |
| docs | C | 1 | 16 | 0.002 | 0.072 | 0.60 | 0.60 | 4 | 0.0 |
| docs | D | 1 | 74 | 0.019 | 0.014 | 11.96 | 11.96 | 8 | 0.2 |
| graph | A | 1 | 29 | 0.523 | 8.709 | 122.01 | 122.01 | 7 | 7.6 |
| graph | B | 1 | 11 | 0.318 | 25.035 | 75.53 | 75.53 | 3 | 4.9 |
| graph | C | 1 | 20 | 0.003 | 0.086 | 0.97 | 0.97 | 5 | 0.0 |
| graph | D | 1 | 45 | 0.006 | 0.016 | 4.29 | 4.29 | 5 | 0.1 |
| read | A | 1 | 33 | 0.332 | 6.813 | 45.19 | 45.19 | 9 | 4.1 |
| read | B | 1 | 12 | 0.142 | 11.237 | 31.23 | 31.23 | 4 | 2.1 |
| read | C | 1 | 16 | 0.003 | 0.092 | 1.05 | 1.05 | 4 | 0.1 |
| read | D | 1 | 42 | 0.026 | 0.011 | 6.94 | 6.94 | 4 | 0.7 |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): X is RECOMMENDED as the default only if versus A (i) docs_load_s and graph_phase_s have >= 10 clean pairs and CI upper < 1.00; (ii) no read p50 figure has CI lower > 1.03 and no read p99 figure has CI lower > 1.05; (iii) median peak RSS ratio <= 1.10 (docs, graph, read); A/A clean; no COLLISION. A collector that wins p99 but loses throughput is DOCUMENTED as a latency option. Otherwise G1 stays.

| collector | (i) ingest CI upper docs / graph | i | (ii) worst p50 CI lower | p50 | worst p99 CI lower, best p99 CI upper | p99 | (iii) RSS median docs / graph / read | iii | A/A | result |
|---|---|---|---|---|---|---|---|---|---|---|
| ParallelGC | - / - | FAIL | - | FAIL | -, - | FAIL | - / - / - | FAIL | NOT clean | no change |
| Shenandoah gen | - / - | FAIL | - | FAIL | -, - | FAIL | - / - / - | FAIL | NOT clean | no change |
| ZGC | - / - | FAIL | - | FAIL | -, - | FAIL | - / - / - | FAIL | NOT clean | no change |

- Default: stays G1 (no collector passed the whole rule).

**Result: WEAK, not reportable (docs A: 1 sidecar run(s) (need 3); docs B: 1 sidecar run(s) (need 3); docs C: 1 sidecar run(s) (need 3); docs D: 1 sidecar run(s) (need 3); graph A: 1 sidecar run(s) (need 3); graph B: 1 sidecar run(s) (need 3); graph C: 1 sidecar run(s) (need 3); graph D: 1 sidecar run(s) (need 3); read A: 1 sidecar run(s) (need 3); read B: 1 sidecar run(s) (need 3); read C: 1 sidecar run(s) (need 3); read D: 1 sidecar run(s) (need 3); docs A/A control docs_load_s: 0 clean pairs (need 10); graph A/A control graph_phase_s: 0 clean pairs (need 10); read A/A control read_pt_p50_us: 0 clean pairs (need 10); docs ParallelGC docs_load_s: 0 clean pairs (need 10); graph ParallelGC graph_phase_s: 0 clean pairs (need 10); read ParallelGC read_pt_p50_us: 0 clean pairs (need 10); read ParallelGC read_hop_p50_us: 0 clean pairs (need 10); read ParallelGC read_grp_p50_us: 0 clean pairs (need 10); read ParallelGC read_vec_p50_us: 0 clean pairs (need 10); read ParallelGC read_pt_p99_us: 0 clean pairs (need 10); read ParallelGC read_hop_p99_us: 0 clean pairs (need 10); read ParallelGC read_grp_p99_us: 0 clean pairs (need 10); read ParallelGC read_vec_p99_us: 0 clean pairs (need 10); docs ParallelGC docs_peak_rss_mib: 0 clean pairs (need 10); graph ParallelGC graph_peak_rss_mib: 0 clean pairs (need 10); read ParallelGC read_peak_rss_mib: 0 clean pairs (need 10); docs Shenandoah gen docs_load_s: 0 clean pairs (need 10); graph Shenandoah gen graph_phase_s: 1 clean pairs (need 10); read Shenandoah gen read_pt_p50_us: 1 clean pairs (need 10); read Shenandoah gen read_hop_p50_us: 1 clean pairs (need 10); read Shenandoah gen read_grp_p50_us: 1 clean pairs (need 10); read Shenandoah gen read_vec_p50_us: 1 clean pairs (need 10); read Shenandoah gen read_pt_p99_us: 1 clean pairs (need 10); read Shenandoah gen read_hop_p99_us: 1 clean pairs (need 10); read Shenandoah gen read_grp_p99_us: 1 clean pairs (need 10); read Shenandoah gen read_vec_p99_us: 1 clean pairs (need 10); docs Shenandoah gen docs_peak_rss_mib: 0 clean pairs (need 10); graph Shenandoah gen graph_peak_rss_mib: 1 clean pairs (need 10); read Shenandoah gen read_peak_rss_mib: 1 clean pairs (need 10); docs ZGC docs_load_s: 0 clean pairs (need 10); graph ZGC graph_phase_s: 0 clean pairs (need 10); read ZGC read_pt_p50_us: 0 clean pairs (need 10); read ZGC read_hop_p50_us: 0 clean pairs (need 10); read ZGC read_grp_p50_us: 0 clean pairs (need 10); read ZGC read_vec_p50_us: 0 clean pairs (need 10); read ZGC read_pt_p99_us: 0 clean pairs (need 10); read ZGC read_hop_p99_us: 0 clean pairs (need 10); read ZGC read_grp_p99_us: 0 clean pairs (need 10); read ZGC read_vec_p99_us: 0 clean pairs (need 10); docs ZGC docs_peak_rss_mib: 0 clean pairs (need 10); graph ZGC graph_peak_rss_mib: 0 clean pairs (need 10); read ZGC read_peak_rss_mib: 0 clean pairs (need 10)).**
