# ab.py score: -O3 and -march=x86-64-v3 for the native image

ab.py --noise, ABBA, round 0 dropped. Ratio = second arm / first arm of the pair, < 1 means the second arm is faster (time figures) or smaller (peak RSS). 'speedup' = 1 / median ratio. Z/A is the A/A control.

| pair | meaning | figure | role | clean pairs | median ratio | 95% CI | speedup | ab.py verdict |
|---|---|---|---|---|---|---|---|---|
| BvA | -O3 vs -O2 at compat | warm_lookup_ms | primary | 12 | 0.875 | [0.868, 0.887] | 1.143 | B better by 11 to 13 percent |
| BvA | -O3 vs -O2 at compat | warm_agg_ms | primary | 12 | 0.670 | [0.667, 0.673] | 1.493 | B better by 33 to 33 percent |
| BvA | -O3 vs -O2 at compat | warm_cypher2hop_ms | primary | 12 | 0.832 | [0.825, 0.837] | 1.202 | B better by 16 to 18 percent |
| BvA | -O3 vs -O2 at compat | warm_mixed_ms | primary | 12 | 0.602 | [0.601, 0.603] | 1.661 | B better by 40 to 40 percent |
| BvA | -O3 vs -O2 at compat | ingest_docs_insert_s | secondary | 17 | 0.852 | [0.850, 0.854] | 1.174 | B better by 15 to 15 percent |
| BvA | -O3 vs -O2 at compat | ingest_graph_s | secondary | 17 | 0.884 | [0.878, 0.891] | 1.131 | B better by 11 to 12 percent |
| BvA | -O3 vs -O2 at compat | warm_peak_rss_mib | RSS | 12 | 1.003 | [0.995, 1.055] | 0.997 | no detectable difference |
| BvA | -O3 vs -O2 at compat | ingest_peak_rss_mib | RSS | 17 | 1.005 | [1.003, 1.008] | 0.995 | B worse by 0 to 1 percent |
| BvA | -O3 vs -O2 at compat | ingest_docs_total_s | reported | 17 | 0.889 | [0.888, 0.891] | 1.125 | B better by 11 to 11 percent |
| BvA | -O3 vs -O2 at compat | warm_rss_end_mib | reported | 12 | 1.125 | [1.003, 1.134] | 0.889 | B worse by 0 to 13 percent |
| CvA | v3 vs compat at -O2 | warm_lookup_ms | primary | 10 | 0.991 | [0.981, 0.999] | 1.009 | B better by 0 to 2 percent |
| CvA | v3 vs compat at -O2 | warm_agg_ms | primary | 10 | 0.995 | [0.986, 1.002] | 1.005 | no detectable difference |
| CvA | v3 vs compat at -O2 | warm_cypher2hop_ms | primary | 10 | 0.998 | [0.986, 1.018] | 1.002 | no detectable difference |
| CvA | v3 vs compat at -O2 | warm_mixed_ms | primary | 10 | 1.001 | [1.001, 1.002] | 0.999 | B worse by 0 to 0 percent |
| CvA | v3 vs compat at -O2 | ingest_docs_insert_s | secondary | 17 | 0.978 | [0.975, 0.982] | 1.022 | B better by 2 to 2 percent |
| CvA | v3 vs compat at -O2 | ingest_graph_s | secondary | 17 | 0.995 | [0.988, 1.010] | 1.005 | no detectable difference |
| CvA | v3 vs compat at -O2 | warm_peak_rss_mib | RSS | 10 | 1.001 | [0.995, 1.066] | 0.999 | no detectable difference |
| CvA | v3 vs compat at -O2 | ingest_peak_rss_mib | RSS | 17 | 0.999 | [0.997, 1.001] | 1.001 | no detectable difference |
| CvA | v3 vs compat at -O2 | ingest_docs_total_s | reported | 17 | 0.984 | [0.982, 0.986] | 1.016 | B better by 1 to 2 percent |
| CvA | v3 vs compat at -O2 | warm_rss_end_mib | reported | 10 | 0.997 | [0.946, 1.000] | 1.003 | B better by 0 to 5 percent |
| ZvA | A/A control | warm_lookup_ms | primary | 13 | 1.004 | [0.991, 1.007] | 0.996 | no detectable difference |
| ZvA | A/A control | warm_agg_ms | primary | 13 | 0.999 | [0.998, 1.003] | 1.001 | no detectable difference |
| ZvA | A/A control | warm_cypher2hop_ms | primary | 13 | 0.976 | [0.962, 0.989] | 1.025 | B better by 1 to 4 percent |
| ZvA | A/A control | warm_mixed_ms | primary | 13 | 1.002 | [1.001, 1.002] | 0.998 | B worse by 0 to 0 percent |
| ZvA | A/A control | ingest_docs_insert_s | secondary | 18 | 0.988 | [0.987, 0.989] | 1.012 | B better by 1 to 1 percent |
| ZvA | A/A control | ingest_graph_s | secondary | 18 | 1.021 | [1.003, 1.031] | 0.979 | B worse by 0 to 3 percent |
| ZvA | A/A control | warm_peak_rss_mib | RSS | 13 | 1.000 | [0.998, 1.002] | 1.000 | no detectable difference |
| ZvA | A/A control | ingest_peak_rss_mib | RSS | 18 | 0.999 | [0.997, 1.001] | 1.001 | no detectable difference |
| ZvA | A/A control | ingest_docs_total_s | reported | 18 | 0.991 | [0.990, 0.992] | 1.009 | B better by 1 to 1 percent |
| ZvA | A/A control | warm_rss_end_mib | reported | 13 | 0.994 | [0.991, 1.000] | 1.006 | no detectable difference |

## Images (start_stage1.sh / prep.sh)

| arm | flags | build s | size MiB | sha256 | opt level | target |
|---|---|---|---|---|---|---|
| A | -O2 -march=compatibility (CI build, shipped in 26.10.2.dev1) | - | 94.4 | 783a2e5db077 | 2 | compatibility |
| B | -O3 -march=compatibility | 201 | 153.1 | eabcefe413d7 | 3 | compatibility |
| C | -O2 -march=x86-64-v3 | 142 | 94.9 | 41d1f57637ec | 2 | x86-64-v3 |
| D | -O3 -march=x86-64-v3 | 200 | 155.4 | 460c7f505f22 | 3 | x86-64-v3 |
| Z | -O2 -march=compatibility | 141 | 94.4 | f4112b50d0ea | 2 | compatibility |

## Verdict by the rule (generated; thresholds = README PRE-REGISTERED RULES)

**-O3 at the shipped -march=compatibility (B vs A)**

- pass: no primary regresses (median <= 1.00, CI upper <= 1.03)
- pass: >= 2 primaries with CI upper < 1.00
- pass: geomean of the 4 primary medians <= 0.98 (is 0.736)
- pass: ingest CI upper <= 1.05
- pass: peak RSS CI lower <= 1.02

- FAIL: image size B/Z <= 1.15 (is 1.621)
- pass: build time B/Z <= 2.0 (is 1.43)

- side by side (B vs A): speed geomean of the 4 primary medians 0.736 (< 1 = -O3 faster), image size B/Z 1.621, build time B/Z 1.43

- **-O3 decision: O6 size limit exceeded: user decision (B passes O1 to O5, i.e. it is faster by the rule's speed criteria; the image is 1.62x the -O2 image against the limit of 1.15; adopting needs the user's override of O6)**

**-march=x86-64-v3 at the winning -O level (CvA)**

- pass: no primary regresses (CI upper <= 1.02)
- FAIL: >= 3 primaries with CI upper < 1.00
- FAIL: geomean of the 4 primary medians <= 0.90 (is 0.996)
- pass: ingest CI upper <= 1.05
- pass: peak RSS CI lower <= 1.02

- **-march decision: no effect worth the complexity: keep -march=compatibility**


**Result: ok (every gating figure has >= 10 clean pairs, primary CI width <= 0.10, A/A clean, no COLLISION).**
