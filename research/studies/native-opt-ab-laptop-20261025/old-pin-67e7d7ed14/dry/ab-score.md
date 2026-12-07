# ab.py score: -O3 and -march=x86-64-v3 for the native image

ab.py --noise, ABBA, round 0 dropped. Ratio = second arm / first arm of the pair, < 1 means the second arm is faster (time figures) or smaller (peak RSS). 'speedup' = 1 / median ratio. Z/A is the A/A control.

| pair | meaning | figure | role | clean pairs | median ratio | 95% CI | speedup | ab.py verdict |
|---|---|---|---|---|---|---|---|---|
| BvA | -O3 vs -O2 at compat | warm_lookup_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| BvA | -O3 vs -O2 at compat | warm_agg_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| BvA | -O3 vs -O2 at compat | warm_cypher2hop_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| BvA | -O3 vs -O2 at compat | warm_mixed_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| BvA | -O3 vs -O2 at compat | ingest_docs_insert_s | secondary | 0 | - | - | - | too few clean pairs (need >= 7) |
| BvA | -O3 vs -O2 at compat | ingest_graph_s | secondary | 0 | - | - | - | too few clean pairs (need >= 7) |
| BvA | -O3 vs -O2 at compat | warm_peak_rss_mib | RSS | 0 | - | - | - | too few clean pairs (need >= 7) |
| BvA | -O3 vs -O2 at compat | ingest_peak_rss_mib | RSS | 0 | - | - | - | too few clean pairs (need >= 7) |
| BvA | -O3 vs -O2 at compat | ingest_docs_total_s | reported | 0 | - | - | - | too few clean pairs (need >= 7) |
| BvA | -O3 vs -O2 at compat | warm_rss_end_mib | reported | 0 | - | - | - | too few clean pairs (need >= 7) |
| CvA | v3 vs compat at -O2 | warm_lookup_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| CvA | v3 vs compat at -O2 | warm_agg_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| CvA | v3 vs compat at -O2 | warm_cypher2hop_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| CvA | v3 vs compat at -O2 | warm_mixed_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| CvA | v3 vs compat at -O2 | ingest_docs_insert_s | secondary | 0 | - | - | - | too few clean pairs (need >= 7) |
| CvA | v3 vs compat at -O2 | ingest_graph_s | secondary | 0 | - | - | - | too few clean pairs (need >= 7) |
| CvA | v3 vs compat at -O2 | warm_peak_rss_mib | RSS | 0 | - | - | - | too few clean pairs (need >= 7) |
| CvA | v3 vs compat at -O2 | ingest_peak_rss_mib | RSS | 0 | - | - | - | too few clean pairs (need >= 7) |
| CvA | v3 vs compat at -O2 | ingest_docs_total_s | reported | 0 | - | - | - | too few clean pairs (need >= 7) |
| CvA | v3 vs compat at -O2 | warm_rss_end_mib | reported | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvA | -O3 + v3 vs shipped | warm_lookup_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvA | -O3 + v3 vs shipped | warm_agg_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvA | -O3 + v3 vs shipped | warm_cypher2hop_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvA | -O3 + v3 vs shipped | warm_mixed_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvA | -O3 + v3 vs shipped | ingest_docs_insert_s | secondary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvA | -O3 + v3 vs shipped | ingest_graph_s | secondary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvA | -O3 + v3 vs shipped | warm_peak_rss_mib | RSS | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvA | -O3 + v3 vs shipped | ingest_peak_rss_mib | RSS | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvA | -O3 + v3 vs shipped | ingest_docs_total_s | reported | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvA | -O3 + v3 vs shipped | warm_rss_end_mib | reported | 0 | - | - | - | too few clean pairs (need >= 7) |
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
| DvB | v3 vs compat at -O3 | warm_lookup_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvB | v3 vs compat at -O3 | warm_agg_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvB | v3 vs compat at -O3 | warm_cypher2hop_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvB | v3 vs compat at -O3 | warm_mixed_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvB | v3 vs compat at -O3 | ingest_docs_insert_s | secondary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvB | v3 vs compat at -O3 | ingest_graph_s | secondary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvB | v3 vs compat at -O3 | warm_peak_rss_mib | RSS | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvB | v3 vs compat at -O3 | ingest_peak_rss_mib | RSS | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvC | -O3 vs -O2 at v3 | warm_lookup_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvC | -O3 vs -O2 at v3 | warm_agg_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvC | -O3 vs -O2 at v3 | warm_cypher2hop_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvC | -O3 vs -O2 at v3 | warm_mixed_ms | primary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvC | -O3 vs -O2 at v3 | ingest_docs_insert_s | secondary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvC | -O3 vs -O2 at v3 | ingest_graph_s | secondary | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvC | -O3 vs -O2 at v3 | warm_peak_rss_mib | RSS | 0 | - | - | - | too few clean pairs (need >= 7) |
| DvC | -O3 vs -O2 at v3 | ingest_peak_rss_mib | RSS | 0 | - | - | - | too few clean pairs (need >= 7) |

## Images (start_stage1.sh / prep.sh)

| arm | flags | build s | size MiB | sha256 | opt level | target |
|---|---|---|---|---|---|---|
| A | -O2 -march=compatibility (CI build, shipped in 26.10.2.dev1) | - | 94.4 | 783a2e5db077 | 2 | compatibility |

## Verdict by the rule (generated; thresholds = README PRE-REGISTERED RULES)

**-O3 at the shipped -march=compatibility (B vs A)**

- not enough data

- **-O3 decision: undecided (weak)**

**-march=x86-64-v3 at the winning -O level (CvA)**

- not enough data

- **-march decision: undecided (weak)**


**Result: WEAK, not reportable (BvA warm_lookup_ms: 0 clean pairs (need 10); BvA warm_agg_ms: 0 clean pairs (need 10); BvA warm_cypher2hop_ms: 0 clean pairs (need 10); BvA warm_mixed_ms: 0 clean pairs (need 10); BvA ingest_docs_insert_s: 0 clean pairs (need 10); BvA ingest_graph_s: 0 clean pairs (need 10); CvA warm_lookup_ms: 0 clean pairs (need 10); CvA warm_agg_ms: 0 clean pairs (need 10); CvA warm_cypher2hop_ms: 0 clean pairs (need 10); CvA warm_mixed_ms: 0 clean pairs (need 10); CvA ingest_docs_insert_s: 0 clean pairs (need 10); CvA ingest_graph_s: 0 clean pairs (need 10); DvB warm_lookup_ms: 0 clean pairs (need 10); DvB warm_agg_ms: 0 clean pairs (need 10); DvB warm_cypher2hop_ms: 0 clean pairs (need 10); DvB warm_mixed_ms: 0 clean pairs (need 10); DvB ingest_docs_insert_s: 0 clean pairs (need 10); DvB ingest_graph_s: 0 clean pairs (need 10); DvC warm_lookup_ms: 0 clean pairs (need 10); DvC warm_agg_ms: 0 clean pairs (need 10); DvC warm_cypher2hop_ms: 0 clean pairs (need 10); DvC warm_mixed_ms: 0 clean pairs (need 10); DvC ingest_docs_insert_s: 0 clean pairs (need 10); DvC ingest_graph_s: 0 clean pairs (need 10); A/A control (Z vs A) not clean: warm_lookup_ms: 0 clean pairs; warm_agg_ms: 0 clean pairs; warm_cypher2hop_ms: 0 clean pairs; warm_mixed_ms: 0 clean pairs; ingest_docs_insert_s: 0 clean pairs; ingest_graph_s: 0 clean pairs (if Z is a different binary than A, rerun with A_FROM=Z in a new OUT: the build host differs)).**
