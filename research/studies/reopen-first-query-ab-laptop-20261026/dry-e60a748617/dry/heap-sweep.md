# d4 heap sweep (untimed sidecar, information only; explicit -Xmx on both wheels; d4 = 100k x 768-d vectors, LSM_VECTOR index with the SQL defaults)

| wheel | -Xmx | runs ok / runs | median first_query_s (ok runs) | median peak_rss_mib (ok runs) | first error line of a failed run |
|---|---|---|---|---|---|
| native | 512m | 1 / 1 | 0.0454 | 169 |  |
| native | 768m | 1 / 1 | 0.0453 | 169 |  |
| native | 1g | 1 / 1 | 0.0441 | 170 |  |
| native | 1536m | 1 / 1 | 0.0461 | 170 |  |
| native | 2g | 1 / 1 | 0.0449 | 169 |  |
| native | 3g | 1 / 1 | 0.045 | 169 |  |
| native | smallest heap with every run ok | 512m | | | |
| JVM | 512m | 1 / 1 | 0.345 | 205 |  |
| JVM | 768m | 1 / 1 | 0.264 | 202 |  |
| JVM | 1g | 1 / 1 | 0.55 | 218 |  |
| JVM | 1536m | 1 / 1 | 0.482 | 211 |  |
| JVM | 2g | 1 / 1 | 0.455 | 209 |  |
| JVM | 3g | 1 / 1 | 0.641 | 224 |  |
| JVM | smallest heap with every run ok | 512m | | | |
