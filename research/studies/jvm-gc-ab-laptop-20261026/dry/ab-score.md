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
| graph | C (Shenandoah gen) | graph_phase_s | ingest | 0 | - | - | too few clean pairs (need >= 7) |
| graph | C (Shenandoah gen) | graph_peak_rss_mib | rss | 0 | - | - | too few clean pairs (need >= 7) |
| graph | C (Shenandoah gen) | graph_vertices_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| graph | C (Shenandoah gen) | graph_edges_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| graph | C (Shenandoah gen) | proc_cpu_s |  | 0 | - | - | too few clean pairs (need >= 7) |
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
| read | C (Shenandoah gen) | read_pt_p50_us | p50 | 0 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_hop_p50_us | p50 | 0 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_grp_p50_us | p50 | 0 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_vec_p50_us | p50 | 0 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_pt_p99_us | p99 | 0 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_hop_p99_us | p99 | 0 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_grp_p99_us | p99 | 0 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_vec_p99_us | p99 | 0 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_peak_rss_mib | rss | 0 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | read_open_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| read | C (Shenandoah gen) | proc_cpu_s |  | 0 | - | - | too few clean pairs (need >= 7) |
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
| docs | A | 1 | 70 | 0.824 | 11.572 | 37.58 | 37.58 | 15 | 10.7 |
| docs | B | 1 | 22 | 0.429 | 16.811 | 48.41 | 48.41 | 12 | 5.9 |
| docs | C | 1 | 44 | 0.005 | 0.123 | 0.21 | 0.21 | 11 | 0.1 |
| docs | D | 1 | 74 | 0.002 | 0.020 | 0.35 | 0.35 | 8 | 0.0 |
| graph | A | 1 | 29 | 0.478 | 11.734 | 65.99 | 65.99 | 9 | 9.8 |
| graph | B | 1 | 11 | 0.249 | 19.678 | 52.50 | 52.50 | 3 | 5.8 |
| graph | C | 1 | 8 | 0.001 | 0.105 | 0.72 | 0.72 | 2 | 0.0 |
| graph | D | 1 | 29 | 0.001 | 0.017 | 0.49 | 0.49 | 3 | 0.0 |
| read | A | 1 | 28 | 0.164 | 3.717 | 24.60 | 24.60 | 5 | 3.0 |
| read | B | 1 | 16 | 0.231 | 9.930 | 49.00 | 49.00 | 7 | 3.6 |
| read | C | 1 | 26 | 0.007 | 0.122 | 3.85 | 3.85 | 7 | 0.1 |
| read | D | 1 | 34 | 0.031 | 0.022 | 10.38 | 10.38 | 3 | 0.5 |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): X is RECOMMENDED as the default only if versus A (i) docs_load_s and graph_phase_s have >= 10 clean pairs and CI upper < 1.00; (ii) no read p50 figure has CI lower > 1.03 and no read p99 figure has CI lower > 1.05; (iii) median peak RSS ratio <= 1.10 (docs, graph, read); A/A clean; no COLLISION. A collector that wins p99 but loses throughput is DOCUMENTED as a latency option. Otherwise G1 stays.

| collector | (i) ingest CI upper docs / graph | i | (ii) worst p50 CI lower | p50 | worst p99 CI lower, best p99 CI upper | p99 | (iii) RSS median docs / graph / read | iii | A/A | result |
|---|---|---|---|---|---|---|---|---|---|---|
| ParallelGC | - / - | FAIL | - | FAIL | -, - | FAIL | - / - / - | FAIL | NOT clean | no change |
| Shenandoah gen | - / - | FAIL | - | FAIL | -, - | FAIL | - / - / - | FAIL | NOT clean | no change |
| ZGC | - / - | FAIL | - | FAIL | -, - | FAIL | - / - / - | FAIL | NOT clean | no change |

- Default: stays G1 (no collector passed the whole rule).

**Result: WEAK, not reportable (docs A: 1 sidecar run(s) (need 3); docs B: 1 sidecar run(s) (need 3); docs C: 1 sidecar run(s) (need 3); docs D: 1 sidecar run(s) (need 3); graph A: 1 sidecar run(s) (need 3); graph B: 1 sidecar run(s) (need 3); graph C: 1 sidecar run(s) (need 3); graph D: 1 sidecar run(s) (need 3); read A: 1 sidecar run(s) (need 3); read B: 1 sidecar run(s) (need 3); read C: 1 sidecar run(s) (need 3); read D: 1 sidecar run(s) (need 3); docs A/A control docs_load_s: 0 clean pairs (need 10); graph A/A control graph_phase_s: 0 clean pairs (need 10); read A/A control read_pt_p50_us: 0 clean pairs (need 10); docs ParallelGC docs_load_s: 0 clean pairs (need 10); graph ParallelGC graph_phase_s: 0 clean pairs (need 10); read ParallelGC read_pt_p50_us: 0 clean pairs (need 10); read ParallelGC read_hop_p50_us: 0 clean pairs (need 10); read ParallelGC read_grp_p50_us: 0 clean pairs (need 10); read ParallelGC read_vec_p50_us: 0 clean pairs (need 10); read ParallelGC read_pt_p99_us: 0 clean pairs (need 10); read ParallelGC read_hop_p99_us: 0 clean pairs (need 10); read ParallelGC read_grp_p99_us: 0 clean pairs (need 10); read ParallelGC read_vec_p99_us: 0 clean pairs (need 10); docs ParallelGC docs_peak_rss_mib: 0 clean pairs (need 10); graph ParallelGC graph_peak_rss_mib: 0 clean pairs (need 10); read ParallelGC read_peak_rss_mib: 0 clean pairs (need 10); docs Shenandoah gen docs_load_s: 0 clean pairs (need 10); graph Shenandoah gen graph_phase_s: 0 clean pairs (need 10); read Shenandoah gen read_pt_p50_us: 0 clean pairs (need 10); read Shenandoah gen read_hop_p50_us: 0 clean pairs (need 10); read Shenandoah gen read_grp_p50_us: 0 clean pairs (need 10); read Shenandoah gen read_vec_p50_us: 0 clean pairs (need 10); read Shenandoah gen read_pt_p99_us: 0 clean pairs (need 10); read Shenandoah gen read_hop_p99_us: 0 clean pairs (need 10); read Shenandoah gen read_grp_p99_us: 0 clean pairs (need 10); read Shenandoah gen read_vec_p99_us: 0 clean pairs (need 10); docs Shenandoah gen docs_peak_rss_mib: 0 clean pairs (need 10); graph Shenandoah gen graph_peak_rss_mib: 0 clean pairs (need 10); read Shenandoah gen read_peak_rss_mib: 0 clean pairs (need 10); docs ZGC docs_load_s: 0 clean pairs (need 10); graph ZGC graph_phase_s: 0 clean pairs (need 10); read ZGC read_pt_p50_us: 0 clean pairs (need 10); read ZGC read_hop_p50_us: 0 clean pairs (need 10); read ZGC read_grp_p50_us: 0 clean pairs (need 10); read ZGC read_vec_p50_us: 0 clean pairs (need 10); read ZGC read_pt_p99_us: 0 clean pairs (need 10); read ZGC read_hop_p99_us: 0 clean pairs (need 10); read ZGC read_grp_p99_us: 0 clean pairs (need 10); read ZGC read_vec_p99_us: 0 clean pairs (need 10); docs ZGC docs_peak_rss_mib: 0 clean pairs (need 10); graph ZGC graph_peak_rss_mib: 0 clean pairs (need 10); read ZGC read_peak_rss_mib: 0 clean pairs (need 10)).**
