# ab.py score: Oracle GraalVM 25.0.4 (GFTC) native images against the GraalVM CE -O3 reference (not what the arcadedb wheels ship)

ab.py --noise, ABBA, round 0 dropped. Ratio = second arm / first arm of the pair, < 1 means the second arm is faster (time figures) or smaller (peak RSS). 'speedup' = 1 / median ratio. Z/A is the A/A control (Z is a byte copy of A).

| pair | meaning | figure | role | clean pairs | median ratio | 95% CI | speedup | ab.py verdict |
|---|---|---|---|---|---|---|---|---|
| OvA | Oracle -O3 Serial vs CE reference | warm_lookup_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| OvA | Oracle -O3 Serial vs CE reference | warm_agg_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| OvA | Oracle -O3 Serial vs CE reference | warm_cypher2hop_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| OvA | Oracle -O3 Serial vs CE reference | warm_mixed_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| OvA | Oracle -O3 Serial vs CE reference | ingest_docs_insert_s | secondary | 0 | - | - | - | too few clean pairs (need >= 7) |
| OvA | Oracle -O3 Serial vs CE reference | ingest_graph_s | secondary | 0 | - | - | - | too few clean pairs (need >= 7) |
| OvA | Oracle -O3 Serial vs CE reference | warm_peak_rss_mib | RSS | 0 | - | - | - | too few clean pairs (need >= 7) |
| OvA | Oracle -O3 Serial vs CE reference | ingest_peak_rss_mib | RSS | 0 | - | - | - | too few clean pairs (need >= 7) |
| OvA | Oracle -O3 Serial vs CE reference | ingest_docs_total_s | reported | 0 | - | - | - | too few clean pairs (need >= 7) |
| OvA | Oracle -O3 Serial vs CE reference | warm_rss_end_mib | reported | 0 | - | - | - | too few clean pairs (need >= 7) |
| ZvA | A/A control | warm_lookup_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| ZvA | A/A control | warm_agg_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| ZvA | A/A control | warm_cypher2hop_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| ZvA | A/A control | warm_mixed_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| ZvA | A/A control | ingest_docs_insert_s | secondary | 0 | - | - | - | too few clean pairs (need >= 7) |
| ZvA | A/A control | ingest_graph_s | secondary | 0 | - | - | - | too few clean pairs (need >= 7) |
| ZvA | A/A control | warm_peak_rss_mib | RSS | 0 | - | - | - | too few clean pairs (need >= 7) |
| ZvA | A/A control | ingest_peak_rss_mib | RSS | 0 | - | - | - | too few clean pairs (need >= 7) |
| ZvA | A/A control | ingest_docs_total_s | reported | 0 | - | - | - | too few clean pairs (need >= 7) |
| ZvA | A/A control | warm_rss_end_mib | reported | 0 | - | - | - | too few clean pairs (need >= 7) |

## Images (read at report time from img/<arm>/info.txt and the image files; deflated = what a wheel would store, ZIP_DEFLATED default level)

| arm | raw bytes | raw MiB | deflated bytes (wheel) | deflated MiB | raw/A | deflated/A | image generation s | gen/A | GraalVM version string in the image | sha256 |
|---|---|---|---|---|---|---|---|---|---|---|
| A | 166136224 | 158.4 | 64622035 | 61.6 | 1.000 | 1.000 | 204 | 1.000 | GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references) | 1cc22d1d3522 |
| O | 185665952 | 177.1 | 75646632 | 72.1 | 1.118 | 1.171 | 256 | 1.255 | Oracle GraalVM 25.0.4+7.1 (serial gc, compressed references) | 993248dc2423 |
| Z | 166136224 | 158.4 | 64622035 | 61.6 | 1.000 | 1.000 | 204 | 1.000 | GraalVM CE 25.4.4.1.1+1.1 (serial gc, compressed references) | 1cc22d1d3522 |

## Verdicts (generated; labels by the 95% CI of the median ratio: faster = CI wholly below 1.00, slower = wholly above, else no difference; NO ship verdict: Oracle GraalVM cannot be shipped by us)

- VERDICT OvA (Oracle -O3 Serial vs CE reference): n/a (not enough data); warm geomean of the 4 primary medians n/a (primaries: warm_lookup_ms n/a, warm_agg_ms n/a, warm_cypher2hop_ms n/a, warm_mixed_ms n/a); ingest: ingest_docs_insert_s n/a, ingest_graph_s n/a; peak RSS: warm_peak_rss_mib n/a, ingest_peak_rss_mib n/a; image size vs A 1.118x; image generation time vs A 1.25x

- A/A control (Z vs A): median ratios warm_lookup_ms None, warm_agg_ms None, warm_cypher2hop_ms None, warm_mixed_ms None, ingest_docs_insert_s None, ingest_graph_s None


**Result: WEAK, not reportable (OvA warm_lookup_ms: 0 clean pairs (need 10); OvA warm_agg_ms: 0 clean pairs (need 10); OvA warm_cypher2hop_ms: 0 clean pairs (need 10); OvA warm_mixed_ms: 0 clean pairs (need 10); OvA ingest_docs_insert_s: 0 clean pairs (need 10); OvA ingest_graph_s: 0 clean pairs (need 10); A/A control (Z vs A) not clean: warm_lookup_ms: 0 clean pairs; warm_agg_ms: 0 clean pairs; warm_cypher2hop_ms: 0 clean pairs; warm_mixed_ms: 0 clean pairs; ingest_docs_insert_s: 0 clean pairs; ingest_graph_s: 0 clean pairs).**
