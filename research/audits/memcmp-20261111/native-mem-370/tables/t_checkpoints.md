| checkpoint (native `26.11.1.post2`, median of 3) | resident total, MiB | anonymous, MiB | file-backed, MiB | of which `libarcadedb.so` pages, MiB |
|---|---:|---:|---:|---:|
| interpreter started | 13.2 | 4.6 | 8.6 | 0.0 |
| after `import arcadedb` | 23.9 | 12.9 | 11.0 | 0.0 |
| after the library and isolate load | 32.3 | 13.2 | 19.0 | 7.5 |
| after `create_database` | 60.9 | 15.5 | 45.4 | 33.8 |
| after the workload | 93.8 | 34.1 | 59.6 | 48.2 |
