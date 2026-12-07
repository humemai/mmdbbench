# d4 heap sweep (untimed sidecar, information only; explicit -Xmx on both wheels; d4 = 100k x 768-d vectors, LSM_VECTOR index with the SQL defaults)

| wheel | -Xmx | runs ok / runs | median first_query_s (ok runs) | median peak_rss_mib (ok runs) | first error line of a failed run |
|---|---|---|---|---|---|
| native | 512m | 1 / 1 | 0.0196 | 157 |  |
| native | 768m | 1 / 1 | 0.0199 | 157 |  |
| native | 1g | 1 / 1 | 0.0199 | 157 |  |
| native | 1536m | 1 / 1 | 0.0197 | 157 |  |
| native | 2g | 1 / 1 | 0.0201 | 157 |  |
| native | 3g | 1 / 1 | 0.0205 | 157 |  |
| native | smallest heap with every run ok | 512m | | | |
| JVM | 512m | 1 / 1 | 0.254 | 222 |  |
| JVM | 768m | 1 / 1 | 0.267 | 218 |  |
| JVM | 1g | 1 / 1 | 0.278 | 213 |  |
| JVM | 1536m | 1 / 1 | 0.285 | 223 |  |
| JVM | 2g | 1 / 1 | 0.256 | 217 |  |
| JVM | 3g | 1 / 1 | 0.265 | 213 |  |
| JVM | smallest heap with every run ok | 512m | | | |
