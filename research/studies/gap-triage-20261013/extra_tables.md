### Cold first statement in a fresh JVM (hunt/Cold.java, 10k vertices, cores 10-11, one 1 GiB container per JVM; relative figures only)

| JDK | first statement | JVMs | open ms | first statement ms | second ms | 20th ms | classes loaded by the 20 statements | then the other language, first call ms |
|---|---|---|---|---|---|---|---|---|
| 25 | cypher | 8 | 198.8 | 384 | 1.16 | 0.16 | 2237 | 154.5 |
| 25 | sql | 8 | 195.3 | 373 | 0.46 | 0.205 | 2083 | 185.1 |
