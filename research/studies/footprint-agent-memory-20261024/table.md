Median of the reps (n in parentheses = completed load runs). RSS in MiB. `runtime` is what each row printed.

### 10,000 entities, ~30,000 edges

| arm | runtime | max heap | reps ok | RSS imported | RSS opened (empty) | peak RSS load | RSS after load | RSS after reopen | peak RSS 100 queries | RSS after queries | disk after load (open) | disk after close | disk after queries+close | disk after COMPACT INDEX * | 10 rows / probe is top-1 / any check failed (of queries) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| jvm-default | OpenJDK 64-Bit Server VM 25.0.4.1+11-LTS | 4096 | 3 | 37 | 110 | 712 | 712 | 114 | 427 | 427 | 79 | 61 | 62 | 63 | 300 / 297 / 3 (of 300) |
| jvm-2g | OpenJDK 64-Bit Server VM 25.0.4.1+11-LTS | 2048 | 3 | 37 | 111 | 879 | 879 | 114 | 424 | 424 | 83 | 61 | 62 | 63 | 300 / 299 / 1 (of 300) |
| jvm-512m | OpenJDK 64-Bit Server VM 25.0.4.1+11-LTS | 512 | 3 | 37 | 111 | 456 | 456 | 114 | 416 | 416 | 89 | 61 | 62 | 63 | 300 / 295 / 5 (of 300) |
| native-default | native-isolate | - | 3 | 35 | 64 | 287 | 271 | 66 | 298 | 274 | 96 | 61 | 62 | 63 | 300 / 299 / 1 (of 300) |
| native-xms512m | native-isolate | - | 3 | 35 | 64 | 287 | 271 | 66 | 298 | 275 | 97 | 61 | 62 | 63 | 300 / 297 / 3 (of 300) |

Disk by file kind after the queries and a close (MiB, median of reps; the vector graph is first built by the first query):

| kind | jvm-default | jvm-2g | jvm-512m | native-default | native-xms512m |
|---|---:|---:|---:|---:|---:|
| dictionary, schema, stats, other | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 |
| edge records (REL bucket) | 1.1 | 1.1 | 1.1 | 1.1 | 1.1 |
| edge-list buckets (in/out) | 1.3 | 1.3 | 1.3 | 1.3 | 1.3 |
| key index (.umtidx) | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 |
| vector graph (.vecgraph*) | 1.6 | 1.6 | 1.6 | 1.6 | 1.6 |
| vector index pages (.lsmvecidx) | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 |
| vertex records (Entity bucket) | 57.9 | 57.9 | 57.9 | 57.9 | 57.9 |

Raw payload for scale: vectors alone = 39.1 MiB (n x 1024 x 4 B).

### 100,000 entities, ~300,000 edges

| arm | runtime | max heap | reps ok | RSS imported | RSS opened (empty) | peak RSS load | RSS after load | RSS after reopen | peak RSS 100 queries | RSS after queries | disk after load (open) | disk after close | disk after queries+close | disk after COMPACT INDEX * | 10 rows / probe is top-1 / any check failed (of queries) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| jvm-default | OpenJDK 64-Bit Server VM 25.0.4.1+11-LTS | 4096 | 3 | 37 | 110 | 2136 | 2136 | 142 | 2224 | 2224 | 610 | 596 | 609 | 610 | 300 / 168 / 132 (of 300) |
| jvm-2g | OpenJDK 64-Bit Server VM 25.0.4.1+11-LTS | 2048 | 3 | 37 | 111 | 1656 | 1656 | 114 | 2164 | 2164 | 648 | 596 | 609 | 610 | 300 / 182 / 118 (of 300) |
| jvm-512m **oom** | OpenJDK 64-Bit Server VM 25.0.4.1+11-LTS | 512 | 3 | 37 | 112 | 757 | 757 | 114 | - | - | 621 | 596 | - | - | 0 / 0 / 0 (of 0) |
| native-default | native-isolate | - | 3 | 35 | 64 | 1350 | 1338 | 66 | 1446 | 1446 | 632 | 596 | 609 | 610 | 300 / 168 / 132 (of 300) |
| native-xms512m | native-isolate | - | 3 | 35 | 64 | 1353 | 1339 | 66 | 1485 | 1484 | 637 | 596 | 609 | 610 | 300 / 182 / 118 (of 300) |
| ladybug | native (ladybug) | - | 3 | 44 | 102 | 1491 | 938 | 114 | 625 | 625 | 463 | 463 | 463 | - | 300 / 300 / 0 (of 300) |
| sqlite | native (sqlite) | - | 3 | 31 | 32 | 40 | 40 | 31 | 43 | 43 | 412 | 412 | 412 | - | 300 / 300 / 0 (of 300) |

Disk by file kind after the queries and a close (MiB, median of reps; the vector graph is first built by the first query):

| kind | jvm-default | jvm-2g | jvm-512m | native-default | native-xms512m | ladybug | sqlite |
|---|---:|---:|---:|---:|---:|---:|---:|
| dictionary, schema, stats, other | 0.1 | 0.1 | - | 0.1 | 0.1 | 462.7 | 411.9 |
| edge records (REL bucket) | 11.1 | 11.1 | - | 11.1 | 11.1 | 0.0 | 0.0 |
| edge-list buckets (in/out) | 12.3 | 12.3 | - | 12.3 | 12.3 | 0.0 | 0.0 |
| key index (.umtidx) | 2.0 | 2.0 | - | 2.0 | 2.0 | 0.0 | 0.0 |
| vector graph (.vecgraph*) | 13.6 | 13.6 | - | 13.6 | 13.6 | 0.0 | 0.0 |
| vector index pages (.lsmvecidx) | 1.0 | 1.0 | - | 1.0 | 1.0 | 0.0 | 0.0 |
| vertex records (Entity bucket) | 569.2 | 569.2 | - | 569.2 | 569.2 | 0.0 | 0.0 |

Raw payload for scale: vectors alone = 390.6 MiB (n x 1024 x 4 B).

### 1,000,000 entities, ~3,000,000 edges

| arm | runtime | max heap | reps ok | RSS imported | RSS opened (empty) | peak RSS load | RSS after load | RSS after reopen | peak RSS 100 queries | RSS after queries | disk after load (open) | disk after close | disk after queries+close | disk after COMPACT INDEX * | 10 rows / probe is top-1 / any check failed (of queries) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| jvm-default **no-result-line** | OpenJDK 64-Bit Server VM 25.0.4.1+11-LTS | 4096 | 3 | 37 | 110 | 3735 | 3735 | - | - | - | 6036 | 5964 | - | - | 0 / 0 / 0 (of 0) |
| jvm-2g | OpenJDK 64-Bit Server VM 25.0.4.1+11-LTS | 2048 | 1 | 37 | 109 | 2078 | 2078 | - | - | - | 5981 | 5964 | - | - | 0 / 0 / 0 (of 0) |

Disk by file kind after the queries and a close (MiB, median of reps; the vector graph is first built by the first query):

| kind | jvm-default | jvm-2g |
|---|---:|---:|

Raw payload for scale: vectors alone = 3906.2 MiB (n x 1024 x 4 B).

Non-ok phases: query jvm-512m n=100000 rep=1 oom ArcadeDBError: Query failed: java.lang.OutOfMemoryError: Java heap space; compact jvm-512m n=100000 rep=1 oom ArcadeDBError: Command failed: java.lang.OutOfMemoryError: Java heap space; query jvm-512m n=100000 rep=2 oom ArcadeDBError: Query failed: java.lang.OutOfMemoryError: Java heap space; compact jvm-512m n=100000 rep=2 oom ArcadeDBError: Command failed: java.lang.OutOfMemoryError: Java heap space; query jvm-512m n=100000 rep=3 oom ArcadeDBError: Query failed: java.lang.OutOfMemoryError: Java heap space; compact jvm-512m n=100000 rep=3 oom ArcadeDBError: Command failed: java.lang.OutOfMemoryError: Java heap space; query jvm-default n=1000000 rep=1 no-result-line ; compact jvm-default n=1000000 rep=1 error ArcadeDBError: Failed to open database: com.arcadedb.exception.DatabaseOperationException: Error on creating new databas; query jvm-default n=1000000 rep=2 no-result-line ; compact jvm-default n=1000000 rep=2 error ArcadeDBError: Failed to open database: com.arcadedb.exception.DatabaseOperationException: Error on creating new databas; query jvm-default n=1000000 rep=3 no-result-line ; compact jvm-default n=1000000 rep=3 error ArcadeDBError: Failed to open database: com.arcadedb.exception.DatabaseOperationException: Error on creating new databas
