| engine | `libarcadedb.so` on disk, MiB | peak resident, MiB (median, min to max of 3) | over a bare Python process, MiB | after the work: anonymous, MiB | after the work: file-backed, MiB | first (warm-up) run, peak MiB |
|---|---:|---:|---:|---:|---:|---:|
| bare Python 3.12 |  | 12.5 (12.5 to 12.5) | 0.0 (0.0 to 0.0) | 4.0 (4.0 to 4.0) | 8.5 (8.5 to 8.5) | 12.5 |
| `arcadedb==26.11.1.post2` (native, control) | 160.5 | 92.8 (92.7 to 92.8) | 80.3 (80.2 to 80.3) | 33.2 (33.2 to 33.2) | 59.5 (59.5 to 59.6) | 92.6 |
| `arcadedb==26.11.1` (native, previous stable release) | 160.3 | 88.0 (88.0 to 88.1) | 75.6 (75.5 to 75.6) | 33.1 (33.1 to 33.1) | 54.9 (54.9 to 55.0) | 88.1 |
| `arcadedb==26.12.1.dev2` (native, dev release of 2026-11-07) | 165.6 | 90.1 (90.0 to 90.1) | 77.6 (77.6 to 77.6) | 33.8 (33.8 to 33.8) | 56.3 (56.2 to 56.3) | 90.0 |
| `arcadedb-jvm==26.11.1.post2` (JVM through JPype) |  | 178.4 (177.5 to 182.0) | 165.9 (165.0 to 169.5) | 137.0 (136.0 to 140.5) | 41.5 (41.4 to 41.5) | 173.4 |
