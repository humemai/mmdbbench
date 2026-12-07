# ab.py score: index strategy of a bulk load (insert_many / graph_batch defaults), per wheel

JVM wheel max heap in every kept run: [2048] MiB (bindings default). Native wheel: explicit -Xmx = 50% of RAM (the wheel default written out). The two wheels are scored separately and never compared.

ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A (A = UNIQUE before), < 1 means the compared arm is faster (time figures) or smaller (peak RSS). gate = the figure feeds the stop rule. Z rows are the A/A control (A again).

| wheel | shape | compared arm | figure | gate | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|---|---|---|
| jvm | narrow | B (UNIQUE after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | B (UNIQUE after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | B (UNIQUE after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | B (UNIQUE after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | B (UNIQUE after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | C (UNIQUE_HASH before) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | C (UNIQUE_HASH before) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | C (UNIQUE_HASH before) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | C (UNIQUE_HASH before) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | C (UNIQUE_HASH before) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | D (UNIQUE_HASH after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | D (UNIQUE_HASH after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | D (UNIQUE_HASH after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | D (UNIQUE_HASH after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | D (UNIQUE_HASH after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | Z (A/A) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | Z (A/A) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | Z (A/A) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | Z (A/A) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | narrow | Z (A/A) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | B (UNIQUE after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | B (UNIQUE after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | B (UNIQUE after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | B (UNIQUE after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | B (UNIQUE after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | C (UNIQUE_HASH before) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | C (UNIQUE_HASH before) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | C (UNIQUE_HASH before) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | C (UNIQUE_HASH before) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | C (UNIQUE_HASH before) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | D (UNIQUE_HASH after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | D (UNIQUE_HASH after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | D (UNIQUE_HASH after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | D (UNIQUE_HASH after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | D (UNIQUE_HASH after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | Z (A/A) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | Z (A/A) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | Z (A/A) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | Z (A/A) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | shuf | Z (A/A) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | B (UNIQUE after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | B (UNIQUE after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | B (UNIQUE after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | B (UNIQUE after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | B (UNIQUE after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | C (UNIQUE_HASH before) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | C (UNIQUE_HASH before) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | C (UNIQUE_HASH before) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | C (UNIQUE_HASH before) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | C (UNIQUE_HASH before) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | D (UNIQUE_HASH after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | D (UNIQUE_HASH after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | D (UNIQUE_HASH after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | D (UNIQUE_HASH after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | D (UNIQUE_HASH after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | Z (A/A) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | Z (A/A) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | Z (A/A) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | Z (A/A) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | wide | Z (A/A) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | B (UNIQUE after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | B (UNIQUE after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | B (UNIQUE after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | B (UNIQUE after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | B (UNIQUE after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | C (UNIQUE_HASH before) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | C (UNIQUE_HASH before) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | C (UNIQUE_HASH before) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | C (UNIQUE_HASH before) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | C (UNIQUE_HASH before) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | D (UNIQUE_HASH after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | D (UNIQUE_HASH after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | D (UNIQUE_HASH after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | D (UNIQUE_HASH after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | D (UNIQUE_HASH after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | Z (A/A) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | Z (A/A) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | Z (A/A) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | Z (A/A) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | vec | Z (A/A) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | B (UNIQUE after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | B (UNIQUE after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | B (UNIQUE after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | B (UNIQUE after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | B (UNIQUE after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | C (UNIQUE_HASH before) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | C (UNIQUE_HASH before) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | C (UNIQUE_HASH before) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | C (UNIQUE_HASH before) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | C (UNIQUE_HASH before) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | D (UNIQUE_HASH after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | D (UNIQUE_HASH after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | D (UNIQUE_HASH after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | D (UNIQUE_HASH after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | D (UNIQUE_HASH after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | Z (A/A) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | Z (A/A) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | Z (A/A) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | Z (A/A) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| jvm | graph | Z (A/A) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | B (UNIQUE after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | B (UNIQUE after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | B (UNIQUE after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | B (UNIQUE after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | B (UNIQUE after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | C (UNIQUE_HASH before) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | C (UNIQUE_HASH before) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | C (UNIQUE_HASH before) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | C (UNIQUE_HASH before) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | C (UNIQUE_HASH before) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | D (UNIQUE_HASH after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | D (UNIQUE_HASH after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | D (UNIQUE_HASH after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | D (UNIQUE_HASH after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | D (UNIQUE_HASH after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | Z (A/A) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | Z (A/A) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | Z (A/A) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | Z (A/A) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | narrow | Z (A/A) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | B (UNIQUE after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | B (UNIQUE after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | B (UNIQUE after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | B (UNIQUE after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | B (UNIQUE after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | C (UNIQUE_HASH before) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | C (UNIQUE_HASH before) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | C (UNIQUE_HASH before) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | C (UNIQUE_HASH before) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | C (UNIQUE_HASH before) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | D (UNIQUE_HASH after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | D (UNIQUE_HASH after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | D (UNIQUE_HASH after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | D (UNIQUE_HASH after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | D (UNIQUE_HASH after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | Z (A/A) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | Z (A/A) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | Z (A/A) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | Z (A/A) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | shuf | Z (A/A) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | B (UNIQUE after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | B (UNIQUE after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | B (UNIQUE after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | B (UNIQUE after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | B (UNIQUE after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | C (UNIQUE_HASH before) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | C (UNIQUE_HASH before) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | C (UNIQUE_HASH before) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | C (UNIQUE_HASH before) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | C (UNIQUE_HASH before) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | D (UNIQUE_HASH after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | D (UNIQUE_HASH after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | D (UNIQUE_HASH after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | D (UNIQUE_HASH after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | D (UNIQUE_HASH after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | Z (A/A) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | Z (A/A) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | Z (A/A) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | Z (A/A) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | wide | Z (A/A) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | B (UNIQUE after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | B (UNIQUE after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | B (UNIQUE after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | B (UNIQUE after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | B (UNIQUE after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | C (UNIQUE_HASH before) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | C (UNIQUE_HASH before) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | C (UNIQUE_HASH before) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | C (UNIQUE_HASH before) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | C (UNIQUE_HASH before) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | D (UNIQUE_HASH after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | D (UNIQUE_HASH after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | D (UNIQUE_HASH after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | D (UNIQUE_HASH after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | D (UNIQUE_HASH after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | Z (A/A) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | Z (A/A) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | Z (A/A) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | Z (A/A) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | vec | Z (A/A) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | B (UNIQUE after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | B (UNIQUE after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | B (UNIQUE after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | B (UNIQUE after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | B (UNIQUE after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | C (UNIQUE_HASH before) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | C (UNIQUE_HASH before) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | C (UNIQUE_HASH before) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | C (UNIQUE_HASH before) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | C (UNIQUE_HASH before) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | D (UNIQUE_HASH after) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | D (UNIQUE_HASH after) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | D (UNIQUE_HASH after) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | D (UNIQUE_HASH after) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | D (UNIQUE_HASH after) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | Z (A/A) | total_s | yes | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | Z (A/A) | peak_rss_mib |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | Z (A/A) | load_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | Z (A/A) | index_s |  | 0 | - | - | too few clean pairs (need >= 7) |
| native | graph | Z (A/A) | insert_s |  | 0 | - | - | too few clean pairs (need >= 7) |

## File bytes of the closed database (deterministic; median of the per-round ratio compared/A [min, max])

| wheel | shape | arm | rounds | ratio | A bytes (median) |
|---|---|---|---|---|---|
| jvm | narrow | B (UNIQUE after) | 1 | 1.0758 [1.0758, 1.0758] | 8652189 |
| jvm | narrow | C (UNIQUE_HASH before) | 1 | 1.0667 [1.0667, 1.0667] | 8652189 |
| jvm | narrow | D (UNIQUE_HASH after) | 1 | 1.0667 [1.0667, 1.0667] | 8652189 |
| jvm | narrow | Z (A/A) | 1 | 1.0000 [1.0000, 1.0000] | 8652189 |
| jvm | shuf | B (UNIQUE after) | 1 | 1.0758 [1.0758, 1.0758] | 8652189 |
| jvm | shuf | C (UNIQUE_HASH before) | 1 | 1.0667 [1.0667, 1.0667] | 8652189 |
| jvm | shuf | D (UNIQUE_HASH after) | 1 | 1.0667 [1.0667, 1.0667] | 8652189 |
| jvm | shuf | Z (A/A) | 1 | 1.0000 [1.0000, 1.0000] | 8652189 |
| jvm | wide | B (UNIQUE after) | 1 | 1.0100 [1.0100, 1.0100] | 58135807 |
| jvm | wide | C (UNIQUE_HASH before) | 1 | 0.9961 [0.9961, 0.9961] | 58135807 |
| jvm | wide | D (UNIQUE_HASH after) | 1 | 0.9961 [0.9961, 0.9961] | 58135807 |
| jvm | wide | Z (A/A) | 1 | 1.0000 [1.0000, 1.0000] | 58135807 |
| jvm | vec | B (UNIQUE after) | 1 | 1.0143 [1.0143, 1.0143] | 41747919 |
| jvm | vec | C (UNIQUE_HASH before) | 1 | 1.0052 [1.0052, 1.0052] | 41747919 |
| jvm | vec | D (UNIQUE_HASH after) | 1 | 1.0052 [1.0052, 1.0052] | 41747919 |
| jvm | vec | Z (A/A) | 1 | 1.0000 [1.0000, 1.0000] | 41747919 |
| jvm | graph | B (UNIQUE after) | 1 | 1.0653 [1.0653, 1.0653] | 8914430 |
| jvm | graph | C (UNIQUE_HASH before) | 1 | 1.0041 [1.0041, 1.0041] | 8914430 |
| jvm | graph | D (UNIQUE_HASH after) | 1 | 1.0041 [1.0041, 1.0041] | 8914430 |
| jvm | graph | Z (A/A) | 1 | 1.0000 [1.0000, 1.0000] | 8914430 |
| native | narrow | B (UNIQUE after) | 1 | 1.0000 [1.0000, 1.0000] | 8652171 |
| native | narrow | C (UNIQUE_HASH before) | 1 | 1.0667 [1.0667, 1.0667] | 8652171 |
| native | narrow | D (UNIQUE_HASH after) | 1 | 1.0667 [1.0667, 1.0667] | 8652171 |
| native | narrow | Z (A/A) | 1 | 1.0000 [1.0000, 1.0000] | 8652171 |
| native | shuf | B (UNIQUE after) | 1 | 1.0000 [1.0000, 1.0000] | 8652171 |
| native | shuf | C (UNIQUE_HASH before) | 1 | 1.0667 [1.0667, 1.0667] | 8652171 |
| native | shuf | D (UNIQUE_HASH after) | 1 | 1.0667 [1.0667, 1.0667] | 8652171 |
| native | shuf | Z (A/A) | 1 | 1.0000 [1.0000, 1.0000] | 8652171 |
| native | wide | B (UNIQUE after) | 1 | 1.0000 [1.0000, 1.0000] | 58135789 |
| native | wide | C (UNIQUE_HASH before) | 1 | 0.9961 [0.9961, 0.9961] | 58135789 |
| native | wide | D (UNIQUE_HASH after) | 1 | 0.9961 [0.9961, 0.9961] | 58135789 |
| native | wide | Z (A/A) | 1 | 1.0000 [1.0000, 1.0000] | 58135789 |
| native | vec | B (UNIQUE after) | 1 | 1.0000 [1.0000, 1.0000] | 41747901 |
| native | vec | C (UNIQUE_HASH before) | 1 | 1.0052 [1.0052, 1.0052] | 41747901 |
| native | vec | D (UNIQUE_HASH after) | 1 | 1.0052 [1.0052, 1.0052] | 41747901 |
| native | vec | Z (A/A) | 1 | 1.0000 [1.0000, 1.0000] | 41747901 |
| native | graph | B (UNIQUE after) | 1 | 1.0000 [1.0000, 1.0000] | 8914412 |
| native | graph | C (UNIQUE_HASH before) | 1 | 1.0041 [1.0041, 1.0041] | 8914412 |
| native | graph | D (UNIQUE_HASH after) | 1 | 1.0041 [1.0041, 1.0041] | 8914412 |
| native | graph | Z (A/A) | 1 | 1.0000 [1.0000, 1.0000] | 8914412 |

## Verdict by the rule (generated)

Rule (README.md, written before any timed run): S in B, C, D is the recommended strategy of a (wheel, shape) if (1) total_s S/A: >= 10 clean pairs and the 95% CI upper bound < 1.00; (2) peak RSS median ratio S/A <= 1.10; (3) the A/A control has >= 10 clean pairs on total_s and its CI contains 1.00; (4) no COLLISION. Lowest median total_s ratio among the passing ones, otherwise A (UNIQUE before) stays.

| wheel | shape | strategy | total_s pairs | total_s ratio [CI] | (1) | RSS ratio | (2) | A/A pairs, CI | (3) | result |
|---|---|---|---|---|---|---|---|---|---|---|
| jvm | narrow | B (UNIQUE after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| jvm | narrow | C (UNIQUE_HASH before) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| jvm | narrow | D (UNIQUE_HASH after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| jvm | shuf | B (UNIQUE after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| jvm | shuf | C (UNIQUE_HASH before) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| jvm | shuf | D (UNIQUE_HASH after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| jvm | wide | B (UNIQUE after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| jvm | wide | C (UNIQUE_HASH before) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| jvm | wide | D (UNIQUE_HASH after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| jvm | vec | B (UNIQUE after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| jvm | vec | C (UNIQUE_HASH before) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| jvm | vec | D (UNIQUE_HASH after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| jvm | graph | B (UNIQUE after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| jvm | graph | C (UNIQUE_HASH before) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| jvm | graph | D (UNIQUE_HASH after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| native | narrow | B (UNIQUE after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| native | narrow | C (UNIQUE_HASH before) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| native | narrow | D (UNIQUE_HASH after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| native | shuf | B (UNIQUE after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| native | shuf | C (UNIQUE_HASH before) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| native | shuf | D (UNIQUE_HASH after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| native | wide | B (UNIQUE after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| native | wide | C (UNIQUE_HASH before) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| native | wide | D (UNIQUE_HASH after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| native | vec | B (UNIQUE after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| native | vec | C (UNIQUE_HASH before) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| native | vec | D (UNIQUE_HASH after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| native | graph | B (UNIQUE after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| native | graph | C (UNIQUE_HASH before) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |
| native | graph | D (UNIQUE_HASH after) | 0 | - | FAIL | - | FAIL | 0, - | NOT clean | fail |

## Recommendation table (generated; per wheel, A = UNIQUE before stays unless a strategy passed)

| wheel | shape | recommended | total_s ratio vs A [CI] | peak RSS ratio vs A |
|---|---|---|---|---|
| jvm | narrow | A (UNIQUE before, the default pattern) | - | - |
| jvm | shuf | A (UNIQUE before, the default pattern) | - | - |
| jvm | wide | A (UNIQUE before, the default pattern) | - | - |
| jvm | vec | A (UNIQUE before, the default pattern) | - | - |
| jvm | graph | A (UNIQUE before, the default pattern) | - | - |
| native | narrow | A (UNIQUE before, the default pattern) | - | - |
| native | shuf | A (UNIQUE before, the default pattern) | - | - |
| native | wide | A (UNIQUE before, the default pattern) | - | - |
| native | vec | A (UNIQUE before, the default pattern) | - | - |
| native | graph | A (UNIQUE before, the default pattern) | - | - |

WEAK: jvm-narrow A/A control: 0 clean pairs on total_s (need 10); jvm-narrow A/A peak RSS median ratio None outside [0.95, 1.05]; jvm-narrow UNIQUE after: 0 clean pairs on total_s (need 10); jvm-narrow UNIQUE_HASH before: 0 clean pairs on total_s (need 10); jvm-narrow UNIQUE_HASH after: 0 clean pairs on total_s (need 10); jvm-shuf A/A control: 0 clean pairs on total_s (need 10); jvm-shuf A/A peak RSS median ratio None outside [0.95, 1.05]; jvm-shuf UNIQUE after: 0 clean pairs on total_s (need 10); jvm-shuf UNIQUE_HASH before: 0 clean pairs on total_s (need 10); jvm-shuf UNIQUE_HASH after: 0 clean pairs on total_s (need 10); jvm-wide A/A control: 0 clean pairs on total_s (need 10); jvm-wide A/A peak RSS median ratio None outside [0.95, 1.05]; jvm-wide UNIQUE after: 0 clean pairs on total_s (need 10); jvm-wide UNIQUE_HASH before: 0 clean pairs on total_s (need 10); jvm-wide UNIQUE_HASH after: 0 clean pairs on total_s (need 10); jvm-vec A/A control: 0 clean pairs on total_s (need 10); jvm-vec A/A peak RSS median ratio None outside [0.95, 1.05]; jvm-vec UNIQUE after: 0 clean pairs on total_s (need 10); jvm-vec UNIQUE_HASH before: 0 clean pairs on total_s (need 10); jvm-vec UNIQUE_HASH after: 0 clean pairs on total_s (need 10); jvm-graph A/A control: 0 clean pairs on total_s (need 10); jvm-graph A/A peak RSS median ratio None outside [0.95, 1.05]; jvm-graph UNIQUE after: 0 clean pairs on total_s (need 10); jvm-graph UNIQUE_HASH before: 0 clean pairs on total_s (need 10); jvm-graph UNIQUE_HASH after: 0 clean pairs on total_s (need 10); native-narrow A/A control: 0 clean pairs on total_s (need 10); native-narrow A/A peak RSS median ratio None outside [0.95, 1.05]; native-narrow UNIQUE after: 0 clean pairs on total_s (need 10); native-narrow UNIQUE_HASH before: 0 clean pairs on total_s (need 10); native-narrow UNIQUE_HASH after: 0 clean pairs on total_s (need 10); native-shuf A/A control: 0 clean pairs on total_s (need 10); native-shuf A/A peak RSS median ratio None outside [0.95, 1.05]; native-shuf UNIQUE after: 0 clean pairs on total_s (need 10); native-shuf UNIQUE_HASH before: 0 clean pairs on total_s (need 10); native-shuf UNIQUE_HASH after: 0 clean pairs on total_s (need 10); native-wide A/A control: 0 clean pairs on total_s (need 10); native-wide A/A peak RSS median ratio None outside [0.95, 1.05]; native-wide UNIQUE after: 0 clean pairs on total_s (need 10); native-wide UNIQUE_HASH before: 0 clean pairs on total_s (need 10); native-wide UNIQUE_HASH after: 0 clean pairs on total_s (need 10); native-vec A/A control: 0 clean pairs on total_s (need 10); native-vec A/A peak RSS median ratio None outside [0.95, 1.05]; native-vec UNIQUE after: 0 clean pairs on total_s (need 10); native-vec UNIQUE_HASH before: 0 clean pairs on total_s (need 10); native-vec UNIQUE_HASH after: 0 clean pairs on total_s (need 10); native-graph A/A control: 0 clean pairs on total_s (need 10); native-graph A/A peak RSS median ratio None outside [0.95, 1.05]; native-graph UNIQUE after: 0 clean pairs on total_s (need 10); native-graph UNIQUE_HASH before: 0 clean pairs on total_s (need 10); native-graph UNIQUE_HASH after: 0 clean pairs on total_s (need 10)
