# d4 heap sweep (untimed sidecar, information only; explicit -Xmx on both wheels; d4 = 100k x 768-d vectors, LSM_VECTOR index with the SQL defaults)

| wheel | -Xmx | runs ok / runs | median first_query_s (ok runs) | median peak_rss_mib (ok runs) | first error line of a failed run |
|---|---|---|---|---|---|
| native | 512m | 1 / 1 | 0.0214 | 146 |  |
| native | 768m | 1 / 1 | 0.02 | 146 |  |
| native | 1g | 1 / 1 | 0.0205 | 146 |  |
| native | 1536m | 1 / 1 | 0.0202 | 146 |  |
| native | 2g | 1 / 1 | 0.0205 | 146 |  |
| native | 3g | 1 / 1 | 0.0197 | 146 |  |
| native | smallest heap with every run ok | 512m | | | |
| JVM | 512m | 1 / 1 | 0.268 | 224 |  |
| JVM | 768m | 1 / 1 | 0.255 | 197 |  |
| JVM | 1g | 1 / 1 | 0.245 | 226 |  |
| JVM | 1536m | 1 / 1 | 0.269 | 223 |  |
| JVM | 2g | 1 / 1 | 0.324 | 226 |  |
| JVM | 3g | 1 / 1 | 0.264 | 223 |  |
| JVM | smallest heap with every run ok | 512m | | | |
