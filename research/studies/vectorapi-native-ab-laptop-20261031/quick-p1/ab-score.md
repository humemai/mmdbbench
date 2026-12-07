# ab.py score: vector index build and query in the native package, Highway (H0, H1) against the Java Vector API (P1, P3); one wheel (bindings 4d012f3114, engine e353330c5c), four libarcadedb.so images

Maximum heap seen: [15539] MiB (0 = the native diag did not report one). ab.py --noise, ABBA, round 0 dropped. Every ratio is compared / reference: < 1 the compared arm is faster (time) / smaller (RSS) / cheaper (cost factor), > 1 the reference is; for qps > 1 the compared arm is faster. gate = the figure feeds the stop rule. The A/A column is Z against A (H0 against H0, the same bytes in two directories). H0 = the shipped image (GraalVM CE 25.4.4.1.1, Vector API off), P1/P3/H1 are built by GraalVM CE master e9274fd5f8 (25.6.0-dev).

QUICK variant (README "QUICK variant rule"): arms A B Z; n >= 7 clean pairs; claim levels only 'at least 2x slower', 'at least 2x faster' or 'less than 2x apart, no finer claim'; A/A must contain 1.00 or lie inside [0.90, 1.10]; no width rule.

## A/A control: H0 again (Z) against H0 (A)

| unit | figure | gate | clean pairs | median Z/A | 95% CI | verdict |
|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 8 | 1.01 | [0.999, 1.01] | less than 2x apart, no finer claim |
| vec128 | fn_def_p50_ms | yes | 8 | 1.01 | [0.98, 1.02] | less than 2x apart, no finer claim |
| vec128 | fn_safe_p50_ms | yes | 8 | 1 | [0.986, 1.01] | less than 2x apart, no finer claim |
| vec128 | sql_def_p50_ms | yes | 8 | 0.996 | [0.992, 1] | less than 2x apart, no finer claim |
| vec128 | sql_safe_p50_ms | yes | 8 | 0.999 | [0.993, 1.02] | less than 2x apart, no finer claim |
| vec128 | fn_def_p99_ms |  | 8 | 1.03 | [0.969, 1.09] | less than 2x apart, no finer claim |
| vec128 | fn_def_qps |  | 8 | 0.992 | [0.981, 1.02] | less than 2x apart, no finer claim |
| vec128 | fn_safe_p99_ms |  | 8 | 1 | [0.956, 1.02] | less than 2x apart, no finer claim |
| vec128 | fn_safe_qps |  | 8 | 0.994 | [0.977, 1.02] | less than 2x apart, no finer claim |
| vec128 | peak_rss_build_mib |  | 8 | 1 | [1, 1] | less than 2x apart, no finer claim |
| vec128 | peak_rss_mib |  | 8 | 1 | [1, 1] | less than 2x apart, no finer claim |
| vec128 | safe_cost_fn_p50 |  | 8 | 0.991 | [0.982, 1.02] | less than 2x apart, no finer claim |
| vec128 | safe_cost_sql_p50 |  | 8 | 1 | [0.993, 1.02] | less than 2x apart, no finer claim |
| vec128 | sql_def_p99_ms |  | 8 | 1.01 | [0.981, 1.03] | less than 2x apart, no finer claim |
| vec128 | sql_def_qps |  | 8 | 1 | [0.998, 1] | less than 2x apart, no finer claim |
| vec128 | sql_safe_p99_ms |  | 8 | 0.997 | [0.971, 1] | less than 2x apart, no finer claim |
| vec128 | sql_safe_qps |  | 8 | 1 | [0.979, 1] | less than 2x apart, no finer claim |
| vec128 | vec_load_s |  | 8 | 1 | [0.946, 1.09] | less than 2x apart, no finer claim |

## P1 (Vector API on, compat, Panama) against H0 (shipped, Highway): ratio = P1 / H0

| unit | figure | gate | clean pairs | median P1/H0 | 95% CI | verdict | A/A (Z vs A) |
|---|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 8 | 478 | [477, 479] | P1 slower by at least 2x | clean |
| vec128 | fn_def_p50_ms | yes | 8 | 149 | [148, 152] | P1 slower by at least 2x | clean |
| vec128 | fn_safe_p50_ms | yes | 8 | 146 | [144, 148] | P1 slower by at least 2x | clean |
| vec128 | sql_def_p50_ms | yes | 8 | 210 | [209, 211] | P1 slower by at least 2x | clean |
| vec128 | sql_safe_p50_ms | yes | 8 | 211 | [210, 212] | P1 slower by at least 2x | clean |
| vec128 | fn_def_p99_ms |  | 8 | 113 | [107, 117] | P1 slower by at least 2x | clean |
| vec128 | fn_def_qps |  | 8 | 0.008 | [0.007, 0.008] | P1 slower by at least 2x | clean |
| vec128 | fn_safe_p99_ms |  | 8 | 145 | [139, 148] | P1 slower by at least 2x | clean |
| vec128 | fn_safe_qps |  | 8 | 0.007 | [0.007, 0.007] | P1 slower by at least 2x | clean |
| vec128 | peak_rss_build_mib |  | 8 | 0.994 | [0.985, 0.997] | less than 2x apart, no finer claim | clean |
| vec128 | peak_rss_mib |  | 8 | 0.996 | [0.995, 1] | less than 2x apart, no finer claim | clean |
| vec128 | safe_cost_fn_p50 |  | 8 | 0.975 | [0.954, 1] | less than 2x apart, no finer claim | clean |
| vec128 | safe_cost_sql_p50 |  | 8 | 1 | [0.995, 1.01] | less than 2x apart, no finer claim | clean |
| vec128 | sql_def_p99_ms |  | 8 | 211 | [209, 213] | P1 slower by at least 2x | clean |
| vec128 | sql_def_qps |  | 8 | 0.005 | [0.005, 0.005] | P1 slower by at least 2x | clean |
| vec128 | sql_safe_p99_ms |  | 8 | 212 | [203, 216] | P1 slower by at least 2x | clean |
| vec128 | sql_safe_qps |  | 8 | 0.005 | [0.005, 0.005] | P1 slower by at least 2x | clean |
| vec128 | vec_load_s |  | 8 | 1.05 | [0.878, 1.18] | less than 2x apart, no finer claim | clean |

## What each arm actually ran (kept runs; INFO provider and INFO lib lines)

| arm | role | runs | provider class | libarcadedb.so sha256 | lib_ok | jdk.incubator.vector in the image |
|---|---|---|---|---|---|---|
| A | H0 shipped image, Highway | 9 | `io.github.jbellis.jvector.vector.NativeVectorizationProvider` | `2c5acde00d331cad...` | True | True |
| B | P1 master, Vector API on, compat, Panama | 9 | `io.github.jbellis.jvector.vector.PanamaVectorizationProvider` | `4d6cb59491d029ef...` | True | True |
| Z | H0 again (A/A) | 9 | `io.github.jbellis.jvector.vector.NativeVectorizationProvider` | `2c5acde00d331cad...` | True | True |

## Absolute figures per arm (kept runs, rounds >= 1; H0 = A and Z pooled; median [bootstrap 95% CI of the median], n)

| unit | figure | H0 | P1 | P3 | H1 |
|---|---|---|---|---|---|
| vec128 | build_s | 1.35 [1.34, 1.35] n=16 | 643 [642, 644] n=8 | - | - |
| vec128 | vec_load_s | 0.0256 [0.0251, 0.0265] n=16 | 0.0272 [0.0229, 0.0275] n=8 | - | - |
| vec128 | peak_rss_build_mib | 170 [170, 170] n=16 | 169 [168, 170] n=8 | - | - |
| vec128 | peak_rss_mib | 170 [170, 170] n=16 | 170 [169, 170] n=8 | - | - |
| vec128 | fn_def_p50_ms | 0.354 [0.352, 0.358] n=16 | 52.9 [52.9, 53.1] n=8 | - | - |
| vec128 | fn_def_p99_ms | 0.563 [0.551, 0.576] n=16 | 62.4 [62.2, 62.6] n=8 | - | - |
| vec128 | fn_def_qps | 2.55e+03 [2.52e+03, 2.57e+03] n=16 | 19.3 [19.3, 19.3] n=8 | - | - |
| vec128 | fn_safe_p50_ms | 0.361 [0.358, 0.365] n=16 | 52.8 [52.7, 53] n=8 | - | - |
| vec128 | fn_safe_p99_ms | 0.434 [0.424, 0.439] n=16 | 62.5 [62.2, 62.8] n=8 | - | - |
| vec128 | fn_safe_qps | 2.78e+03 [2.75e+03, 2.8e+03] n=16 | 19.3 [19.3, 19.3] n=8 | - | - |
| vec128 | sql_def_p50_ms | 0.249 [0.248, 0.25] n=16 | 52.5 [52.4, 52.6] n=8 | - | - |
| vec128 | sql_def_p99_ms | 0.296 [0.292, 0.298] n=16 | 62.2 [62, 62.5] n=8 | - | - |
| vec128 | sql_def_qps | 4.04e+03 [4.03e+03, 4.05e+03] n=16 | 19.4 [19.4, 19.4] n=8 | - | - |
| vec128 | sql_safe_p50_ms | 0.248 [0.248, 0.249] n=16 | 52.5 [52.4, 52.6] n=8 | - | - |
| vec128 | sql_safe_p99_ms | 0.29 [0.289, 0.297] n=16 | 62.2 [61.9, 62.6] n=8 | - | - |
| vec128 | sql_safe_qps | 4.06e+03 [4.05e+03, 4.07e+03] n=16 | 19.4 [19.4, 19.4] n=8 | - | - |

## recall@10 on 300 queries per arm (reported, not timed; median [min, max] over the kept runs)

| unit | arm | fn default | fn safe | sql default | sql safe |
|---|---|---|---|---|---|
| vec128 | H0 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] |
| vec128 | P1 | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] | 0.995 [0.995, 0.995] |

## Headline (QUICK rule): the Vector API image against the shipped Highway default, per unit

| unit | P1 (compat) vs H0 |
|---|---|
| vec128 | Highway is at least 2x faster |

## Rows for the native default-provider decision (generated; ratio compared / reference, 95% CI, verdict)

- **P1 (Vector API on, compat, Panama) against H0 (shipped, Highway)**
  - Index build: 128-d SIFT, 100k build_s: 478 [477, 479] n=8, **P1 slower by at least 2x**
  - p50 default beam: 128-d SIFT, 100k fn_def_p50_ms: 149 [148, 152] n=8, **P1 slower by at least 2x**
  - p50 default beam: 128-d SIFT, 100k sql_def_p50_ms: 210 [209, 211] n=8, **P1 slower by at least 2x**
  - p50 safe beam: 128-d SIFT, 100k fn_safe_p50_ms: 146 [144, 148] n=8, **P1 slower by at least 2x**
  - p50 safe beam: 128-d SIFT, 100k sql_safe_p50_ms: 211 [210, 212] n=8, **P1 slower by at least 2x**
  - p99 (reported): 128-d SIFT, 100k fn_def_p99_ms: 113 [107, 117] n=8, **P1 slower by at least 2x**
  - p99 (reported): 128-d SIFT, 100k fn_safe_p99_ms: 145 [139, 148] n=8, **P1 slower by at least 2x**
  - p99 (reported): 128-d SIFT, 100k sql_def_p99_ms: 211 [209, 213] n=8, **P1 slower by at least 2x**
  - p99 (reported): 128-d SIFT, 100k sql_safe_p99_ms: 212 [203, 216] n=8, **P1 slower by at least 2x**
  - serial qps (reported): 128-d SIFT, 100k fn_def_qps: 0.008 [0.007, 0.008] n=8, **P1 slower by at least 2x**
  - serial qps (reported): 128-d SIFT, 100k fn_safe_qps: 0.007 [0.007, 0.007] n=8, **P1 slower by at least 2x**
  - serial qps (reported): 128-d SIFT, 100k sql_def_qps: 0.005 [0.005, 0.005] n=8, **P1 slower by at least 2x**
  - serial qps (reported): 128-d SIFT, 100k sql_safe_qps: 0.005 [0.005, 0.005] n=8, **P1 slower by at least 2x**

ok
