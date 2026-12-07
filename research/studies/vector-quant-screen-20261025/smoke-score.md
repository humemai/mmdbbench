
## dbpedia-openai3-1536 n=10000: recall@10 vs exact fp32 (columns = efSearch; 0 = unset, the engine's default beam)
| engine | arm | rerank | default | 20 | 50 | 100 | 200 | 400 |
|---|---|---|---|---|---|---|---|---|
| arcadedb | BINARY | - | 0.988 | 0.966 | 0.976 | 0.992 | 0.996 | 0.997 |
| arcadedb | INT8 | - | 0.933 | 0.933 | 0.981 | 0.993 | 0.996 | 0.997 |
| arcadedb | NONE | - | 0.941 | 0.941 | 0.985 | 0.996 | 1.000 | 1.000 |
| arcadedb | PQ192 | - | 0.929 | 0.929 | 0.985 | 0.996 | 1.000 | 1.000 |
| arcadedb | PQ384 | - | 0.933 | 0.933 | 0.981 | 0.995 | 1.000 | 1.000 |
| arcadedb | PQ96 | - | 0.923 | 0.923 | 0.980 | 0.994 | 0.999 | 1.000 |
| jvector | BQ | 0 | 0.667 | 0.667 | 0.679 | 0.680 | 0.681 | 0.680 |
| jvector | BQ | 5 | 0.966 | 0.966 | 0.966 | 0.992 | 0.999 | 1.000 |
| jvector | BQ | 10 | 0.992 | 0.992 | 0.992 | 0.992 | 0.999 | 1.000 |
| jvector | FP32 | 0 | 0.938 | 0.938 | 0.989 | 0.995 | 1.000 | 1.000 |
| jvector | NVQ384 | 5 | 0.982 | 0.982 | 0.982 | 0.992 | 0.998 | 0.999 |
| jvector | NVQ384 | 10 | 0.992 | 0.992 | 0.992 | 0.992 | 0.998 | 0.999 |
| jvector | PQ192 | 0 | 0.776 | 0.776 | 0.795 | 0.798 | 0.798 | 0.798 |
| jvector | PQ192 | 5 | 0.980 | 0.980 | 0.980 | 0.994 | 0.999 | 1.000 |
| jvector | PQ192 | 10 | 0.994 | 0.994 | 0.994 | 0.994 | 0.999 | 1.000 |
| jvector | PQ384 | 0 | 0.836 | 0.836 | 0.855 | 0.859 | 0.861 | 0.861 |
| jvector | PQ384 | 5 | 0.982 | 0.982 | 0.982 | 0.995 | 1.000 | 1.000 |
| jvector | PQ384 | 10 | 0.995 | 0.995 | 0.995 | 0.995 | 1.000 | 1.000 |
| jvector | PQ96 | 0 | 0.688 | 0.688 | 0.699 | 0.701 | 0.702 | 0.702 |
| jvector | PQ96 | 5 | 0.964 | 0.964 | 0.964 | 0.988 | 0.996 | 1.000 |
| jvector | PQ96 | 10 | 0.988 | 0.988 | 0.988 | 0.988 | 0.996 | 1.000 |

## dbpedia-openai3-1536 n=10000: size and memory (MiB; build seconds are information only, untimed)
| engine | arm | index/graph files | codes (jvector) | NVQ vectors | fp32 vectors | heap after GC | VmHWM | build s |
|---|---|---|---|---|---|---|---|---|
| arcadedb | BINARY | 3.6 (db total 92.9) | - | - | - | 164 | 531 | 2.77 |
| arcadedb | INT8 | 16.6 (db total 105.9) | - | - | - | 157 | 592 | 2.74 |
| arcadedb | NONE | 1.8 (db total 91.2) | - | - | - | 163 | 411 | 2.75 |
| arcadedb | PQ192 | 68.1 (db total 157.5) | - | - | - | 233 | 742 | 18.28 |
| arcadedb | PQ384 | 128.8 (db total 218.1) | - | - | - | 294 | 878 | 22.16 |
| arcadedb | PQ96 | 38.0 (db total 127.3) | - | - | - | 201 | 704 | 46.02 |
| jvector | BQ | 1.3 (db total -) | 1.8 | 0.0 | 58.6 | 3 | 465 | 2.7 |
| jvector | FP32 | 1.3 (db total -) | 0.0 | 0.0 | 58.6 | 68 | 467 | 2.7 |
| jvector | NVQ384 | 16.5 (db total -) | 5.3 | 15.2 | 58.6 | 7 | 923 | 21.8 |
| jvector | PQ192 | 1.3 (db total -) | 3.4 | 0.0 | 58.6 | 5 | 568 | 18.0 |
| jvector | PQ384 | 1.3 (db total -) | 5.3 | 0.0 | 58.6 | 7 | 752 | 19.7 |
| jvector | PQ96 | 1.3 (db total -) | 2.4 | 0.0 | 58.6 | 4 | 1646 | 43.0 |

## sift128 n=10000: recall@10 vs exact fp32 (columns = efSearch; 0 = unset, the engine's default beam)
| engine | arm | rerank | default | 20 | 50 | 100 | 200 | 400 |
|---|---|---|---|---|---|---|---|---|
| arcadedb | BINARY | - | 0.442 | 0.443 | 0.443 | 0.442 | 0.441 | 0.440 |
| arcadedb | INT8 | - | 0.983 | 0.983 | 0.993 | 0.994 | 0.994 | 0.994 |
| arcadedb | NONE | - | 0.988 | 0.988 | 0.998 | 1.000 | 1.000 | 1.000 |
| arcadedb | PQ16 | - | 0.983 | 0.983 | 0.999 | 1.000 | 1.000 | 1.000 |
| arcadedb | PQ32 | - | 0.987 | 0.987 | 0.999 | 1.000 | 1.000 | 1.000 |
| arcadedb | PQ8 | - | 0.957 | 0.957 | 0.998 | 1.000 | 1.000 | 1.000 |
| jvector | BQ | 0 | 0.093 | 0.093 | 0.102 | 0.107 | 0.106 | 0.106 |
| jvector | BQ | 5 | 0.203 | 0.203 | 0.203 | 0.272 | 0.368 | 0.466 |
| jvector | BQ | 10 | 0.272 | 0.272 | 0.272 | 0.272 | 0.368 | 0.466 |
| jvector | FP32 | 0 | 0.984 | 0.984 | 0.998 | 1.000 | 1.000 | 1.000 |
| jvector | NVQ32 | 5 | 0.994 | 0.994 | 0.994 | 0.995 | 0.995 | 0.995 |
| jvector | NVQ32 | 10 | 0.995 | 0.995 | 0.995 | 0.995 | 0.995 | 0.995 |
| jvector | PQ16 | 0 | 0.721 | 0.721 | 0.721 | 0.722 | 0.722 | 0.722 |
| jvector | PQ16 | 5 | 0.991 | 0.991 | 0.991 | 1.000 | 1.000 | 1.000 |
| jvector | PQ16 | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| jvector | PQ32 | 0 | 0.829 | 0.829 | 0.832 | 0.832 | 0.832 | 0.832 |
| jvector | PQ32 | 5 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| jvector | PQ32 | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| jvector | PQ8 | 0 | 0.570 | 0.570 | 0.575 | 0.574 | 0.573 | 0.573 |
| jvector | PQ8 | 5 | 0.934 | 0.934 | 0.934 | 0.984 | 0.998 | 1.000 |
| jvector | PQ8 | 10 | 0.984 | 0.984 | 0.984 | 0.984 | 0.998 | 1.000 |

## sift128 n=10000: size and memory (MiB; build seconds are information only, untimed)
| engine | arm | index/graph files | codes (jvector) | NVQ vectors | fp32 vectors | heap after GC | VmHWM | build s |
|---|---|---|---|---|---|---|---|---|
| arcadedb | BINARY | 2.0 (db total 8.0) | - | - | - | 24 | 364 | 0.62 |
| arcadedb | INT8 | 3.0 (db total 9.0) | - | - | - | 25 | 230 | 0.47 |
| arcadedb | NONE | 1.8 (db total 7.8) | - | - | - | 24 | 236 | 0.49 |
| arcadedb | PQ16 | 7.2 (db total 13.2) | - | - | - | 29 | 239 | 0.79 |
| arcadedb | PQ32 | 12.3 (db total 18.3) | - | - | - | 34 | 349 | 1.07 |
| arcadedb | PQ8 | 4.6 (db total 10.6) | - | - | - | 27 | 368 | 0.57 |
| jvector | BQ | 1.3 (db total -) | 0.2 | 0.0 | 4.9 | 2 | 326 | 0.7 |
| jvector | FP32 | 1.3 (db total -) | 0.0 | 0.0 | 4.9 | 12 | 344 | 0.7 |
| jvector | NVQ32 | 3.1 (db total -) | 0.4 | 1.8 | 4.9 | 9 | 441 | 1.9 |
| jvector | PQ16 | 1.3 (db total -) | 0.3 | 0.0 | 4.9 | 3 | 412 | 1.3 |
| jvector | PQ32 | 1.3 (db total -) | 0.4 | 0.0 | 4.9 | 3 | 413 | 1.5 |
| jvector | PQ8 | 1.3 (db total -) | 0.2 | 0.0 | 4.9 | 3 | 345 | 1.1 |

## (1) harness check: ArcadeDB NONE vs standalone jvector FP32 (must agree within 0.02 at each efSearch, else the jvector rows are not comparable)
- dbpedia-openai3-1536 n=10000: max |diff| = 0.004 -> OK
- sift128 n=10000: max |diff| = 0.004 -> OK

## (2) candidates for the timed stage (rule fixed in README.md before any run)
rule: recall@10 >= 0.95 at some tested efSearch (<= 400) at the option's rerank setting (PRODUCT: rerank 10 = engine default; rerank 0 listed but never a candidate) in the LARGEST sift128 cell run,
AND memory below fp32: ArcadeDB arms heap_used_gc_mb < 0.95 x NONE's in that cell; jvector arms codes_bytes < fp32_bytes. 'dimension-sensitive' = passes sift128 but not the largest dbpedia-openai3-1536 cell.
| engine | arm | rerank | dbpedia-openai3-1536 n=10000 best recall / mem<fp32 | sift128 n=10000 best recall / mem<fp32 | verdict |
|---|---|---|---|---|---|
| arcadedb | BINARY | - | 0.997 / no | 0.443 / no | no: recall < 0.95 |
| arcadedb | INT8 | - | 0.997 / no | 0.994 / no | no: memory not below fp32 |
| arcadedb | PQ16 | - | - | 1.000 / no | no: memory not below fp32 |
| arcadedb | PQ192 | - | 1.000 / no | - | no sift128 data |
| arcadedb | PQ32 | - | - | 1.000 / no | no: memory not below fp32 |
| arcadedb | PQ384 | - | 1.000 / no | - | no sift128 data |
| arcadedb | PQ8 | - | - | 1.000 / no | no: memory not below fp32 |
| arcadedb | PQ96 | - | 1.000 / no | - | no sift128 data |
| jvector | BQ | 0 | 0.681 / yes | 0.107 / yes | scores-alone, never a candidate |
| jvector | BQ | 5 | 1.000 / yes | 0.466 / yes | no: recall < 0.95 |
| jvector | BQ | 10 | 1.000 / yes | 0.466 / yes | no: recall < 0.95 |
| jvector | NVQ32 | 5 | - | 0.995 / yes | CANDIDATE |
| jvector | NVQ32 | 10 | - | 0.995 / yes | CANDIDATE |
| jvector | NVQ384 | 5 | 0.999 / yes | - | no sift128 data |
| jvector | NVQ384 | 10 | 0.999 / yes | - | no sift128 data |
| jvector | PQ16 | 0 | - | 0.722 / yes | scores-alone, never a candidate |
| jvector | PQ16 | 5 | - | 1.000 / yes | CANDIDATE |
| jvector | PQ16 | 10 | - | 1.000 / yes | CANDIDATE |
| jvector | PQ192 | 0 | 0.798 / yes | - | no sift128 data |
| jvector | PQ192 | 5 | 1.000 / yes | - | no sift128 data |
| jvector | PQ192 | 10 | 1.000 / yes | - | no sift128 data |
| jvector | PQ32 | 0 | - | 0.832 / yes | scores-alone, never a candidate |
| jvector | PQ32 | 5 | - | 1.000 / yes | CANDIDATE |
| jvector | PQ32 | 10 | - | 1.000 / yes | CANDIDATE |
| jvector | PQ384 | 0 | 0.861 / yes | - | no sift128 data |
| jvector | PQ384 | 5 | 1.000 / yes | - | no sift128 data |
| jvector | PQ384 | 10 | 1.000 / yes | - | no sift128 data |
| jvector | PQ8 | 0 | - | 0.575 / yes | scores-alone, never a candidate |
| jvector | PQ8 | 5 | - | 1.000 / yes | CANDIDATE |
| jvector | PQ8 | 10 | - | 1.000 / yes | CANDIDATE |
| jvector | PQ96 | 0 | 0.702 / yes | - | no sift128 data |
| jvector | PQ96 | 5 | 1.000 / yes | - | no sift128 data |
| jvector | PQ96 | 10 | 1.000 / yes | - | no sift128 data |

## (3) ArcadeDB PRODUCT (pinned wheel: rerank not settable) vs standalone jvector PQ at rerank 0 / 5 / 10 (same subspaces): max |recall diff| over efSearch; <= 0.02 = same behaviour
- dbpedia-openai3-1536 n=10000 PQ192: R=0: 0.202, R=5: 0.051, R=10: 0.065 -> closest R=5 (DIFFERENT)
- dbpedia-openai3-1536 n=10000 PQ384: R=0: 0.139, R=5: 0.048, R=10: 0.062 -> closest R=5 (DIFFERENT)
- dbpedia-openai3-1536 n=10000 PQ96: R=0: 0.298, R=5: 0.041, R=10: 0.065 -> closest R=5 (DIFFERENT)
- sift128 n=10000 PQ16: R=0: 0.278, R=5: 0.008, R=10: 0.017 -> closest R=5 (match)
- sift128 n=10000 PQ32: R=0: 0.168, R=5: 0.013, R=10: 0.013 -> closest R=5 (match)
- sift128 n=10000 PQ8: R=0: 0.427, R=5: 0.064, R=10: 0.027 -> closest R=10 (DIFFERENT)
