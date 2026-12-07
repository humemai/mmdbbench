# ab.py score: Oracle GraalVM 25.0.4 (GFTC) native images against the GraalVM CE -O3 reference (not what the arcadedb wheels ship)

ab.py --noise, ABBA, round 0 dropped. Ratio = second arm / first arm of the pair, < 1 means the second arm is faster (time figures) or smaller (peak RSS). 'speedup' = 1 / median ratio. Z/A is the A/A control (Z is a byte copy of A).

| pair | meaning | figure | role | clean pairs | median ratio | 95% CI | speedup | ab.py verdict |
|---|---|---|---|---|---|---|---|---|
| OvA | Oracle -O3 Serial vs CE reference | warm_lookup_ms | primary | 12 | 0.964 | [0.957, 0.969] | 1.037 | B better by 3 to 4 percent |
| OvA | Oracle -O3 Serial vs CE reference | warm_agg_ms | primary | 12 | 0.962 | [0.959, 0.976] | 1.040 | B better by 2 to 4 percent |
| OvA | Oracle -O3 Serial vs CE reference | warm_cypher2hop_ms | primary | 12 | 0.929 | [0.921, 0.942] | 1.076 | B better by 6 to 8 percent |
| OvA | Oracle -O3 Serial vs CE reference | warm_mixed_ms | primary | 12 | 0.972 | [0.972, 0.974] | 1.029 | B better by 3 to 3 percent |
| OvA | Oracle -O3 Serial vs CE reference | ingest_docs_insert_s | secondary | 12 | 0.982 | [0.980, 0.987] | 1.018 | B better by 1 to 2 percent |
| OvA | Oracle -O3 Serial vs CE reference | ingest_graph_s | secondary | 12 | 0.915 | [0.912, 0.924] | 1.093 | B better by 8 to 9 percent |
| OvA | Oracle -O3 Serial vs CE reference | warm_peak_rss_mib | RSS | 12 | 0.903 | [0.879, 0.972] | 1.107 | B better by 3 to 12 percent |
| OvA | Oracle -O3 Serial vs CE reference | ingest_peak_rss_mib | RSS | 12 | 1.068 | [1.041, 1.092] | 0.936 | B worse by 4 to 9 percent |
| OvA | Oracle -O3 Serial vs CE reference | ingest_docs_total_s | reported | 12 | 0.988 | [0.986, 0.991] | 1.012 | B better by 1 to 1 percent |
| OvA | Oracle -O3 Serial vs CE reference | warm_rss_end_mib | reported | 12 | 0.832 | [0.823, 0.923] | 1.202 | B better by 8 to 18 percent |
| ZvA | A/A control | warm_lookup_ms | primary | 10 | 1.005 | [0.994, 1.013] | 0.995 | no detectable difference |
| ZvA | A/A control | warm_agg_ms | primary | 10 | 1.002 | [0.993, 1.005] | 0.998 | no detectable difference |
| ZvA | A/A control | warm_cypher2hop_ms | primary | 10 | 0.994 | [0.989, 1.009] | 1.006 | no detectable difference |
| ZvA | A/A control | warm_mixed_ms | primary | 10 | 1.000 | [0.999, 1.001] | 1.000 | no detectable difference |
| ZvA | A/A control | ingest_docs_insert_s | secondary | 12 | 1.000 | [0.997, 1.002] | 1.000 | no detectable difference |
| ZvA | A/A control | ingest_graph_s | secondary | 12 | 1.000 | [0.996, 1.007] | 1.000 | no detectable difference |
| ZvA | A/A control | warm_peak_rss_mib | RSS | 10 | 0.986 | [0.952, 1.024] | 1.014 | no detectable difference |
| ZvA | A/A control | ingest_peak_rss_mib | RSS | 12 | 0.997 | [0.994, 0.999] | 1.003 | B better by 0 to 1 percent |
| ZvA | A/A control | ingest_docs_total_s | reported | 12 | 1.000 | [0.999, 1.002] | 1.000 | no detectable difference |
| ZvA | A/A control | warm_rss_end_mib | reported | 10 | 1.001 | [0.918, 1.094] | 0.999 | no detectable difference |

## Images (read at report time from img/<arm>/info.txt and the image files; deflated = what a wheel would store, ZIP_DEFLATED default level)

| arm | raw bytes | raw MiB | deflated bytes (wheel) | deflated MiB | raw/A | raw/C | deflated/A | deflated/C | image generation s | gen/A | gen/C | GraalVM version string in the image | sha256 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 166136224 | 158.4 | 64622035 | 61.6 | 1.000 | 1.618 | 1.000 | 1.671 | 204 | 1.000 | - | GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references) | 1cc22d1d3522 |
| C | 102697376 | 97.9 | 38663042 | 36.9 | 0.618 | 1.000 | 0.598 | 1.000 | - | - | - | GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references) (MISMATCH: info.txt says 'GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references)wK') | 2c5acde00d33 |
| O | 185665952 | 177.1 | 75646632 | 72.1 | 1.118 | 1.808 | 1.171 | 1.957 | 256 | 1.255 | - | Oracle GraalVM 25.0.4+7.1 (serial gc, compressed references) | 993248dc2423 |
| Z | 166136224 | 158.4 | 64622035 | 61.6 | 1.000 | 1.618 | 1.000 | 1.671 | 204 | 1.000 | - | GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references) | 1cc22d1d3522 |

## Verdicts (generated; labels by the 95% CI of the median ratio: faster = CI wholly below 1.00, slower = wholly above, else no difference; NO ship verdict: Oracle GraalVM cannot be shipped by us)

- VERDICT OvA (Oracle -O3 Serial vs CE reference): faster; warm geomean of the 4 primary medians 0.957 (primaries: warm_lookup_ms faster, warm_agg_ms faster, warm_cypher2hop_ms faster, warm_mixed_ms faster); ingest: ingest_docs_insert_s faster, ingest_graph_s faster; peak RSS: warm_peak_rss_mib lower, ingest_peak_rss_mib higher; image size vs A 1.118x; image generation time vs A 1.25x

- A/A control (Z vs A): median ratios warm_lookup_ms 1.005, warm_agg_ms 1.002, warm_cypher2hop_ms 0.994, warm_mixed_ms 1.0, ingest_docs_insert_s 1.0, ingest_graph_s 1.0


**Result: ok (every gating figure has >= 10 clean pairs, primary CI width <= 0.10, A/A clean, no COLLISION).**
