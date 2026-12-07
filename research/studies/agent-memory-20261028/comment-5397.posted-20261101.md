Engine-only numbers for the rebuild window, to separate the engine from our bindings. Same workload as the bindings runs on engine commit `e353330c5c` (26.11.1.dev0): 768-d COSINE, 10,000 vectors at the start, then per turn one insert in its own transaction and four `vectorNeighbors` queries (k = 10, efSearch 100), 3,000 turns, default rebuild settings, on two pinned efficiency cores. The `java-default` arm calls the engine API directly (`DatabaseFactory`, `db.command`, `db.query`) in a JDK 25 container with a 4 GB heap, with no Python and no bindings, and each run of it is paired in time with a run of the Python `default` arm through the JVM wheel (14 pairs) or the native wheel (12 pairs). The `explicit` arm (automatic rebuild off, `build_graph_now()` every 1,000 turns) exists only through the bindings and is shown for the JVM wheel: at this pin the native wheel's `build_graph_now()` did not rebuild (ArcadeData/arcadedb-python#162).

| arm | q p99 ms | rb q p99 ms | rebuilds | rebuild s | rebuild cores | loop wall s |
|---|---|---|---|---|---|---|
| `java-default` (engine API, JVM, no bindings) | 4.71 | 5.26 | 1.0 | 14.1 | 2.00 | 21 |
| `default` through the JVM wheel (same run) | 4.91 | 5.46 | 1.0 | 14.3 | 2.00 | 22 |
| `default` through the native wheel (same run as its Java pair) | 2.52 | 2.65 | 1.0 | 16.7 | 1.98 | 25 |
| `explicit` through the JVM wheel | 1.82 | none | n/a | 0.0 | n/a | 37 |

Medians over kept runs; `rb q p99 ms` is the p99 of the queries issued while a rebuild was in progress; every insert was found by the next query and no query came back short in any arm.

Reading: the engine alone ran one full rebuild of 14.1 s on 2.00 cores, which is both cores, and the queries issued during it had a p99 of 5.26 ms against 4.71 ms over the whole run. The bindings are not the source: the Java run against the JVM wheel's Python run has a p99 ratio of 0.942 (95% CI 0.884 to 0.989) and an in-rebuild p99 ratio of 0.965 (95% CI 0.937 to 0.996) (below 1 means Java is lower), so the bindings are a small share of the tail and the window is in the engine; against the native wheel the p99 ratio is 1.948 (95% CI 1.873 to 2.002), Java higher.

The `java-default` arm has no explicit variant, so the effect of building at idle is read from the JVM wheel against its own `default`: a p99 ratio of 0.361 (95% CI 0.339 to 0.394), with no rebuild window during queries. The cost is the seconds the agent waits inside the build call: the loop took 37 s against 22 s. Incremental insertion as proposed here would remove the rebuild window itself, so the tail would not depend on when the build is scheduled.
