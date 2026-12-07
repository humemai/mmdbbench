# ab.py score: line vec of the Oracle GraalVM 25.0.4 (GFTC) evaluation, one native wheel, only libarcadedb.so differs per arm (internal evaluation, not what the arcadedb wheels ship)

Arms scored: A C R O Z; maximum heap seen: [15539] MiB. ab.py --noise, ABBA, round 0 dropped. Ratio = second / first arm of the pair, < 1 = the second arm is faster (time) / smaller (RSS) / cheaper (cost); for qps > 1 the second is faster. gate = the figure feeds the stop rule. A = CE -O3 (reference), C = CE -O2 (shipped), O = Oracle -O3, Q = Oracle -O3 + Vector API (panama), Z = A again (A/A).

## A/A control: Z against A

| unit | figure | gate | clean pairs | median Z/A | 95% CI | verdict |
|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 1 | - | - | too few pairs |
| vec128 | fn_def_p50_ms | yes | 1 | - | - | too few pairs |
| vec128 | fn_safe_p50_ms | yes | 1 | - | - | too few pairs |
| vec128 | sql_def_p50_ms | yes | 1 | - | - | too few pairs |
| vec128 | sql_safe_p50_ms | yes | 1 | - | - | too few pairs |
| vec128 | fn_def_p99_ms |  | 1 | - | - | too few pairs |
| vec128 | fn_def_qps |  | 1 | - | - | too few pairs |
| vec128 | fn_safe_p99_ms |  | 1 | - | - | too few pairs |
| vec128 | fn_safe_qps |  | 1 | - | - | too few pairs |
| vec128 | peak_rss_build_mib |  | 1 | - | - | too few pairs |
| vec128 | peak_rss_mib |  | 1 | - | - | too few pairs |
| vec128 | safe_cost_fn_p50 |  | 1 | - | - | too few pairs |
| vec128 | safe_cost_sql_p50 |  | 1 | - | - | too few pairs |
| vec128 | sql_def_p99_ms |  | 1 | - | - | too few pairs |
| vec128 | sql_def_qps |  | 1 | - | - | too few pairs |
| vec128 | sql_safe_p99_ms |  | 1 | - | - | too few pairs |
| vec128 | sql_safe_qps |  | 1 | - | - | too few pairs |
| vec128 | vec_load_s |  | 1 | - | - | too few pairs |

## OvR: Oracle -O3 Serial vs CE -O3 with run-time FfmKernels init (R) (ratio = O / R)

| unit | figure | gate | clean pairs | median | 95% CI | verdict | A/A (Z vs A) |
|---|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 0 | - | - | too few pairs | - |
| vec128 | fn_def_p50_ms | yes | 0 | - | - | too few pairs | - |
| vec128 | fn_safe_p50_ms | yes | 0 | - | - | too few pairs | - |
| vec128 | sql_def_p50_ms | yes | 0 | - | - | too few pairs | - |
| vec128 | sql_safe_p50_ms | yes | 0 | - | - | too few pairs | - |
| vec128 | fn_def_p99_ms |  | 0 | - | - | too few pairs | - |
| vec128 | fn_def_qps |  | 0 | - | - | too few pairs | - |
| vec128 | fn_safe_p99_ms |  | 0 | - | - | too few pairs | - |
| vec128 | fn_safe_qps |  | 0 | - | - | too few pairs | - |
| vec128 | peak_rss_build_mib |  | 0 | - | - | too few pairs | - |
| vec128 | peak_rss_mib |  | 0 | - | - | too few pairs | - |
| vec128 | safe_cost_fn_p50 |  | 0 | - | - | too few pairs | - |
| vec128 | safe_cost_sql_p50 |  | 0 | - | - | too few pairs | - |
| vec128 | sql_def_p99_ms |  | 0 | - | - | too few pairs | - |
| vec128 | sql_def_qps |  | 0 | - | - | too few pairs | - |
| vec128 | sql_safe_p99_ms |  | 0 | - | - | too few pairs | - |
| vec128 | sql_safe_qps |  | 0 | - | - | too few pairs | - |
| vec128 | vec_load_s |  | 0 | - | - | too few pairs | - |

## RvA: CE -O3 with run-time FfmKernels init (R) vs the shipped build-time init (A): the cost of the run-time init (ratio = R / A)

| unit | figure | gate | clean pairs | median | 95% CI | verdict | A/A (Z vs A) |
|---|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 0 | - | - | too few pairs | - |
| vec128 | fn_def_p50_ms | yes | 0 | - | - | too few pairs | - |
| vec128 | fn_safe_p50_ms | yes | 0 | - | - | too few pairs | - |
| vec128 | sql_def_p50_ms | yes | 0 | - | - | too few pairs | - |
| vec128 | sql_safe_p50_ms | yes | 0 | - | - | too few pairs | - |
| vec128 | fn_def_p99_ms |  | 0 | - | - | too few pairs | - |
| vec128 | fn_def_qps |  | 0 | - | - | too few pairs | - |
| vec128 | fn_safe_p99_ms |  | 0 | - | - | too few pairs | - |
| vec128 | fn_safe_qps |  | 0 | - | - | too few pairs | - |
| vec128 | peak_rss_build_mib |  | 0 | - | - | too few pairs | - |
| vec128 | peak_rss_mib |  | 0 | - | - | too few pairs | - |
| vec128 | safe_cost_fn_p50 |  | 0 | - | - | too few pairs | - |
| vec128 | safe_cost_sql_p50 |  | 0 | - | - | too few pairs | - |
| vec128 | sql_def_p99_ms |  | 0 | - | - | too few pairs | - |
| vec128 | sql_def_qps |  | 0 | - | - | too few pairs | - |
| vec128 | sql_safe_p99_ms |  | 0 | - | - | too few pairs | - |
| vec128 | sql_safe_qps |  | 0 | - | - | too few pairs | - |
| vec128 | vec_load_s |  | 0 | - | - | too few pairs | - |

## OvA: Oracle -O3 Serial vs CE -O3 reference (differs from A in the run-time FfmKernels init too: reported, not gating) (ratio = O / A) (reported, not gating)

| unit | figure | gate | clean pairs | median | 95% CI | verdict | A/A (Z vs A) |
|---|---|---|---|---|---|---|---|
| vec128 | build_s |  | 0 | - | - | too few pairs | - |
| vec128 | fn_def_p50_ms |  | 0 | - | - | too few pairs | - |
| vec128 | fn_safe_p50_ms |  | 0 | - | - | too few pairs | - |
| vec128 | sql_def_p50_ms |  | 0 | - | - | too few pairs | - |
| vec128 | sql_safe_p50_ms |  | 0 | - | - | too few pairs | - |
| vec128 | fn_def_p99_ms |  | 0 | - | - | too few pairs | - |
| vec128 | fn_def_qps |  | 0 | - | - | too few pairs | - |
| vec128 | fn_safe_p99_ms |  | 0 | - | - | too few pairs | - |
| vec128 | fn_safe_qps |  | 0 | - | - | too few pairs | - |
| vec128 | peak_rss_build_mib |  | 0 | - | - | too few pairs | - |
| vec128 | peak_rss_mib |  | 0 | - | - | too few pairs | - |
| vec128 | safe_cost_fn_p50 |  | 0 | - | - | too few pairs | - |
| vec128 | safe_cost_sql_p50 |  | 0 | - | - | too few pairs | - |
| vec128 | sql_def_p99_ms |  | 0 | - | - | too few pairs | - |
| vec128 | sql_def_qps |  | 0 | - | - | too few pairs | - |
| vec128 | sql_safe_p99_ms |  | 0 | - | - | too few pairs | - |
| vec128 | sql_safe_qps |  | 0 | - | - | too few pairs | - |
| vec128 | vec_load_s |  | 0 | - | - | too few pairs | - |

## CvA: CE -O2 (shipped) vs CE -O3 reference (ratio = C / A)

| unit | figure | gate | clean pairs | median | 95% CI | verdict | A/A (Z vs A) |
|---|---|---|---|---|---|---|---|
| vec128 | build_s | yes | 0 | - | - | too few pairs | - |
| vec128 | fn_def_p50_ms | yes | 0 | - | - | too few pairs | - |
| vec128 | fn_safe_p50_ms | yes | 0 | - | - | too few pairs | - |
| vec128 | sql_def_p50_ms | yes | 0 | - | - | too few pairs | - |
| vec128 | sql_safe_p50_ms | yes | 0 | - | - | too few pairs | - |
| vec128 | fn_def_p99_ms |  | 0 | - | - | too few pairs | - |
| vec128 | fn_def_qps |  | 0 | - | - | too few pairs | - |
| vec128 | fn_safe_p99_ms |  | 0 | - | - | too few pairs | - |
| vec128 | fn_safe_qps |  | 0 | - | - | too few pairs | - |
| vec128 | peak_rss_build_mib |  | 0 | - | - | too few pairs | - |
| vec128 | peak_rss_mib |  | 0 | - | - | too few pairs | - |
| vec128 | safe_cost_fn_p50 |  | 0 | - | - | too few pairs | - |
| vec128 | safe_cost_sql_p50 |  | 0 | - | - | too few pairs | - |
| vec128 | sql_def_p99_ms |  | 0 | - | - | too few pairs | - |
| vec128 | sql_def_qps |  | 0 | - | - | too few pairs | - |
| vec128 | sql_safe_p99_ms |  | 0 | - | - | too few pairs | - |
| vec128 | sql_safe_qps |  | 0 | - | - | too few pairs | - |
| vec128 | vec_load_s |  | 0 | - | - | too few pairs | - |

## Verdicts (generated; per unit and gating pair; no SHIP verdict: Oracle GraalVM output cannot be shipped by us)

- VERDICT OvR vec128 (Oracle -O3 Serial vs CE -O3 with run-time FfmKernels init (R)): n/a (not enough data); geomean of the 5 gating time medians n/a (build_s too few pairs, fn_def_p50_ms too few pairs, fn_safe_p50_ms too few pairs, sql_def_p50_ms too few pairs, sql_safe_p50_ms too few pairs)
- VERDICT RvA vec128 (CE -O3 with run-time FfmKernels init (R) vs the shipped build-time init (A): the cost of the run-time init): n/a (not enough data); geomean of the 5 gating time medians n/a (build_s too few pairs, fn_def_p50_ms too few pairs, fn_safe_p50_ms too few pairs, sql_def_p50_ms too few pairs, sql_safe_p50_ms too few pairs)
- VERDICT OvA vec128 (Oracle -O3 Serial vs CE -O3 reference (differs from A in the run-time FfmKernels init too: reported, not gating), reported, not gating): n/a (not enough data); geomean of the 5 gating time medians n/a (build_s too few pairs, fn_def_p50_ms too few pairs, fn_safe_p50_ms too few pairs, sql_def_p50_ms too few pairs, sql_safe_p50_ms too few pairs)
- VERDICT CvA vec128 (CE -O2 (shipped) vs CE -O3 reference): n/a (not enough data); geomean of the 5 gating time medians n/a (build_s too few pairs, fn_def_p50_ms too few pairs, fn_safe_p50_ms too few pairs, sql_def_p50_ms too few pairs, sql_safe_p50_ms too few pairs)

## recall10 (not a ratio): per arm median [min, max] over the kept runs

| unit | figure | A | C | R | O | Z | note |
|---|---|---|---|---|---|---|---|
| vec128 | recall10_fn_def | 0.9950 [0.9950, 0.9950] | 0.9950 [0.9950, 0.9950] | 0.9950 [0.9950, 0.9950] | 0.9950 [0.9950, 0.9950] | 0.9950 [0.9950, 0.9950] |  |
| vec128 | recall10_fn_safe | 0.9950 [0.9950, 0.9950] | 0.9950 [0.9950, 0.9950] | 0.9950 [0.9950, 0.9950] | 0.9950 [0.9950, 0.9950] | 0.9950 [0.9950, 0.9950] |  |
| vec128 | recall10_sql_def | 0.9950 [0.9950, 0.9950] | 0.9950 [0.9950, 0.9950] | 0.9950 [0.9950, 0.9950] | 0.9950 [0.9950, 0.9950] | 0.9950 [0.9950, 0.9950] |  |
| vec128 | recall10_sql_safe | 0.9950 [0.9950, 0.9950] | 0.9950 [0.9950, 0.9950] | 0.9950 [0.9950, 0.9950] | 0.9950 [0.9950, 0.9950] | 0.9950 [0.9950, 0.9950] |  |

## Images (read at report time from img/<arm>/info.txt and the image files; deflated = what a wheel would store, ZIP_DEFLATED default level)

| arm | raw bytes | raw MiB | deflated bytes (wheel) | deflated MiB | raw/A | raw/C | deflated/A | deflated/C | image generation s | gen/A | gen/C | GraalVM version string in the image | sha256 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 166136224 | 158.4 | 64622035 | 61.6 | 1.000 | 1.618 | 1.000 | 1.671 | 204 | 1.000 | - | GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references) | 1cc22d1d3522 |
| C | 102697376 | 97.9 | 38663042 | 36.9 | 0.618 | 1.000 | 0.598 | 1.000 | - | - | - | GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references) (MISMATCH: info.txt says 'GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references)wK') | 2c5acde00d33 |
| R | 166201760 | 158.5 | 64654124 | 61.7 | 1.000 | 1.618 | 1.000 | 1.672 | 202 | 0.990 | - | GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references) | 584de6050c54 |
| O | 185665952 | 177.1 | 75646632 | 72.1 | 1.118 | 1.808 | 1.171 | 1.957 | 256 | 1.255 | - | Oracle GraalVM 25.0.4+7.1 (serial gc, compressed references) | 993248dc2423 |
| Q | 175180192 | 167.1 | 71926065 | 68.6 | 1.054 | 1.706 | 1.113 | 1.860 | 229 | 1.123 | - | Oracle GraalVM 25.0.4+7.1 (serial gc, compressed references) | be50e2dd2c8c |
| Z | 166136224 | 158.4 | 64622035 | 61.6 | 1.000 | 1.618 | 1.000 | 1.671 | 204 | 1.000 | - | GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references) | 1cc22d1d3522 |

**Result: WEAK, not reportable (20 items).**

WEAK: vec128 build_s A/A: 1 clean pairs (need 10); vec128 fn_def_p50_ms A/A: 1 clean pairs (need 10); vec128 fn_safe_p50_ms A/A: 1 clean pairs (need 10); vec128 sql_def_p50_ms A/A: 1 clean pairs (need 10); vec128 sql_safe_p50_ms A/A: 1 clean pairs (need 10); OvR vec128 build_s: 0 clean pairs (need 10); ... (20 items in weak.txt)
