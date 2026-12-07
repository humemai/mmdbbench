
## dbpedia-openai3-1536 n=100000: recall@10 vs exact fp32 (columns = efSearch; 0 = unset, the engine's default beam)
| engine | arm | rerank | default | 20 | 50 | 100 | 200 | 400 |
|---|---|---|---|---|---|---|---|---|
| arcadedb | BINARY | - | 0.975 | 0.947 | 0.958 | 0.979 | 0.989 | 0.993 |
| arcadedb | INT8 | - | 0.905 | 0.905 | 0.964 | 0.984 | 0.992 | 0.994 |
| arcadedb | NONE | - | 0.909 | 0.909 | 0.967 | 0.987 | 0.993 | 0.996 |
| arcadedb | PQ192 | - | 0.900 | 0.900 | 0.963 | 0.985 | 0.993 | 0.997 |
| arcadedb | PQ384 | - | 0.913 | 0.913 | 0.969 | 0.989 | 0.996 | 0.999 |
| arcadedb | PQ96 | - | 0.880 | 0.880 | 0.952 | 0.975 | 0.988 | 0.995 |
| jvector | BQ | 0 | 0.668 | 0.668 | 0.696 | 0.699 | 0.701 | 0.701 |
| jvector | BQ | 5 | 0.949 | 0.949 | 0.949 | 0.981 | 0.993 | 0.997 |
| jvector | BQ | 10 | 0.981 | 0.981 | 0.981 | 0.981 | 0.993 | 0.997 |
| jvector | FP32 | 0 | 0.906 | 0.906 | 0.968 | 0.988 | 0.994 | 0.998 |
| jvector | NVQ384 | 5 | 0.967 | 0.967 | 0.967 | 0.985 | 0.992 | 0.996 |
| jvector | NVQ384 | 10 | 0.985 | 0.985 | 0.985 | 0.985 | 0.992 | 0.996 |
| jvector | PQ192 | 0 | 0.767 | 0.767 | 0.792 | 0.800 | 0.804 | 0.805 |
| jvector | PQ192 | 5 | 0.964 | 0.964 | 0.964 | 0.984 | 0.993 | 0.997 |
| jvector | PQ192 | 10 | 0.984 | 0.984 | 0.984 | 0.984 | 0.993 | 0.997 |
| jvector | PQ384 | 0 | 0.833 | 0.833 | 0.867 | 0.875 | 0.878 | 0.879 |
| jvector | PQ384 | 5 | 0.968 | 0.968 | 0.968 | 0.986 | 0.994 | 0.997 |
| jvector | PQ384 | 10 | 0.986 | 0.986 | 0.986 | 0.986 | 0.994 | 0.997 |
| jvector | PQ96 | 0 | 0.658 | 0.658 | 0.683 | 0.688 | 0.691 | 0.693 |
| jvector | PQ96 | 5 | 0.938 | 0.938 | 0.938 | 0.972 | 0.985 | 0.993 |
| jvector | PQ96 | 10 | 0.972 | 0.972 | 0.972 | 0.972 | 0.985 | 0.993 |

## dbpedia-openai3-1536 n=100000: size and memory (MiB; build seconds are information only, untimed)
| engine | arm | index/graph files | codes (jvector) | NVQ vectors | fp32 vectors | heap after GC | VmHWM | build s |
|---|---|---|---|---|---|---|---|---|
| arcadedb | BINARY | 33.8 (db total 926.8) | - | - | - | 1503 | 2657 | 37.4 |
| arcadedb | INT8 | 162.6 (db total 1055.5) | - | - | - | 1251 | 2128 | 34.17 |
| arcadedb | NONE | 14.6 (db total 907.5) | - | - | - | 1534 | 2498 | 34.51 |
| arcadedb | PQ192 | 624.4 (db total 1517.3) | - | - | - | 1425 | 4333 | 188.76 |
| arcadedb | PQ384 | 1228.8 (db total 2121.7) | - | - | - | 1237 | 4351 | 232.78 |
| arcadedb | PQ96 | 322.2 (db total 1215.1) | - | - | - | 1381 | 4011 | 476.95 |
| jvector | BQ | 13.0 (db total -) | 18.3 | 0.0 | 585.9 | 3 | 1649 | 32.9 |
| jvector | FP32 | 13.0 (db total -) | 0.0 | 0.0 | 585.9 | 3 | 1591 | 32.9 |
| jvector | NVQ384 | 165.2 (db total -) | 38.3 | 152.2 | 585.9 | 7 | 2760 | 249.5 |
| jvector | PQ192 | 13.0 (db total -) | 19.9 | 0.0 | 585.9 | 5 | 2692 | 167.0 |
| jvector | PQ384 | 13.0 (db total -) | 38.3 | 0.0 | 585.9 | 7 | 2530 | 209.8 |
| jvector | PQ96 | 13.0 (db total -) | 10.7 | 0.0 | 585.9 | 4 | 2713 | 428.6 |

## sift128 n=10000: recall@10 vs exact fp32 (columns = efSearch; 0 = unset, the engine's default beam)
| engine | arm | rerank | default | 20 | 50 | 100 | 200 | 400 |
|---|---|---|---|---|---|---|---|---|
| arcadedb | BINARY | - | 0.441 | 0.440 | 0.440 | 0.441 | 0.440 | 0.440 |
| arcadedb | INT8 | - | 0.982 | 0.982 | 0.993 | 0.993 | 0.994 | 0.994 |
| arcadedb | NONE | - | 0.987 | 0.987 | 0.999 | 1.000 | 1.000 | 1.000 |
| arcadedb | PQ16 | - | 0.980 | 0.980 | 0.999 | 1.000 | 1.000 | 1.000 |
| arcadedb | PQ32 | - | 0.987 | 0.987 | 1.000 | 1.000 | 1.000 | 1.000 |
| arcadedb | PQ8 | - | 0.953 | 0.953 | 0.994 | 0.999 | 1.000 | 1.000 |
| jvector | BQ | 0 | 0.099 | 0.099 | 0.103 | 0.103 | 0.106 | 0.106 |
| jvector | BQ | 5 | 0.204 | 0.204 | 0.204 | 0.274 | 0.367 | 0.466 |
| jvector | BQ | 10 | 0.274 | 0.274 | 0.274 | 0.274 | 0.367 | 0.466 |
| jvector | FP32 | 0 | 0.989 | 0.989 | 1.000 | 1.000 | 1.000 | 1.000 |
| jvector | NVQ32 | 5 | 0.994 | 0.994 | 0.994 | 0.995 | 0.995 | 0.995 |
| jvector | NVQ32 | 10 | 0.995 | 0.995 | 0.995 | 0.995 | 0.995 | 0.995 |
| jvector | PQ16 | 0 | 0.713 | 0.713 | 0.714 | 0.715 | 0.715 | 0.715 |
| jvector | PQ16 | 5 | 0.993 | 0.993 | 0.993 | 0.999 | 1.000 | 1.000 |
| jvector | PQ16 | 10 | 0.999 | 0.999 | 0.999 | 0.999 | 1.000 | 1.000 |
| jvector | PQ32 | 0 | 0.830 | 0.830 | 0.835 | 0.836 | 0.836 | 0.836 |
| jvector | PQ32 | 5 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| jvector | PQ32 | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| jvector | PQ8 | 0 | 0.559 | 0.559 | 0.557 | 0.556 | 0.556 | 0.556 |
| jvector | PQ8 | 5 | 0.934 | 0.934 | 0.934 | 0.980 | 0.996 | 1.000 |
| jvector | PQ8 | 10 | 0.980 | 0.980 | 0.980 | 0.980 | 0.996 | 1.000 |

## sift128 n=10000: size and memory (MiB; build seconds are information only, untimed)
| engine | arm | index/graph files | codes (jvector) | NVQ vectors | fp32 vectors | heap after GC | VmHWM | build s |
|---|---|---|---|---|---|---|---|---|
| arcadedb | BINARY | 2.0 (db total 8.0) | - | - | - | 24 | 254 | 0.55 |
| arcadedb | INT8 | 3.0 (db total 9.0) | - | - | - | 25 | 252 | 0.42 |
| arcadedb | NONE | 1.8 (db total 7.8) | - | - | - | 24 | 235 | 0.45 |
| arcadedb | PQ16 | 7.2 (db total 13.2) | - | - | - | 29 | 250 | 0.66 |
| arcadedb | PQ32 | 12.3 (db total 18.3) | - | - | - | 35 | 280 | 0.89 |
| arcadedb | PQ8 | 4.6 (db total 10.6) | - | - | - | 27 | 260 | 0.72 |
| jvector | BQ | 1.3 (db total -) | 0.2 | 0.0 | 4.9 | 2 | 212 | 0.8 |
| jvector | FP32 | 1.3 (db total -) | 0.0 | 0.0 | 4.9 | 12 | 217 | 0.8 |
| jvector | NVQ32 | 3.1 (db total -) | 0.4 | 1.8 | 4.9 | 3 | 287 | 1.9 |
| jvector | PQ16 | 1.3 (db total -) | 0.3 | 0.0 | 4.9 | 3 | 223 | 1.2 |
| jvector | PQ32 | 1.3 (db total -) | 0.4 | 0.0 | 4.9 | 3 | 228 | 1.4 |
| jvector | PQ8 | 1.3 (db total -) | 0.2 | 0.0 | 4.9 | 3 | 230 | 1.2 |

## sift128 n=100000: recall@10 vs exact fp32 (columns = efSearch; 0 = unset, the engine's default beam)
| engine | arm | rerank | default | 20 | 50 | 100 | 200 | 400 |
|---|---|---|---|---|---|---|---|---|
| arcadedb | BINARY | - | 0.250 | 0.249 | 0.250 | 0.249 | 0.248 | 0.248 |
| arcadedb | INT8 | - | 0.942 | 0.942 | 0.984 | 0.992 | 0.994 | 0.994 |
| arcadedb | NONE | - | 0.944 | 0.944 | 0.991 | 0.998 | 1.000 | 1.000 |
| arcadedb | PQ16 | - | 0.922 | 0.922 | 0.982 | 0.996 | 0.999 | 1.000 |
| arcadedb | PQ32 | - | 0.934 | 0.934 | 0.991 | 0.998 | 1.000 | 1.000 |
| arcadedb | PQ8 | - | 0.831 | 0.831 | 0.946 | 0.985 | 0.996 | 0.999 |
| jvector | BQ | 0 | 0.031 | 0.031 | 0.036 | 0.038 | 0.040 | 0.040 |
| jvector | BQ | 5 | 0.084 | 0.084 | 0.084 | 0.119 | 0.166 | 0.217 |
| jvector | BQ | 10 | 0.119 | 0.119 | 0.119 | 0.119 | 0.166 | 0.217 |
| jvector | FP32 | 0 | 0.940 | 0.940 | 0.989 | 0.998 | 1.000 | 1.000 |
| jvector | NVQ32 | 5 | 0.981 | 0.981 | 0.981 | 0.991 | 0.993 | 0.993 |
| jvector | NVQ32 | 10 | 0.991 | 0.991 | 0.991 | 0.991 | 0.993 | 0.993 |
| jvector | PQ16 | 0 | 0.612 | 0.612 | 0.622 | 0.622 | 0.621 | 0.621 |
| jvector | PQ16 | 5 | 0.950 | 0.950 | 0.950 | 0.988 | 0.998 | 0.999 |
| jvector | PQ16 | 10 | 0.988 | 0.988 | 0.988 | 0.988 | 0.998 | 0.999 |
| jvector | PQ32 | 0 | 0.751 | 0.751 | 0.766 | 0.769 | 0.770 | 0.770 |
| jvector | PQ32 | 5 | 0.985 | 0.985 | 0.985 | 0.997 | 0.999 | 1.000 |
| jvector | PQ32 | 10 | 0.997 | 0.997 | 0.997 | 0.997 | 0.999 | 1.000 |
| jvector | PQ8 | 0 | 0.417 | 0.417 | 0.419 | 0.418 | 0.417 | 0.416 |
| jvector | PQ8 | 5 | 0.790 | 0.790 | 0.790 | 0.897 | 0.961 | 0.988 |
| jvector | PQ8 | 10 | 0.897 | 0.897 | 0.897 | 0.897 | 0.961 | 0.988 |

## sift128 n=100000: size and memory (MiB; build seconds are information only, untimed)
| engine | arm | index/graph files | codes (jvector) | NVQ vectors | fp32 vectors | heap after GC | VmHWM | build s |
|---|---|---|---|---|---|---|---|---|
| arcadedb | BINARY | 16.7 (db total 75.5) | - | - | - | 145 | 448 | 9.28 |
| arcadedb | INT8 | 27.7 (db total 86.5) | - | - | - | 156 | 714 | 6.56 |
| arcadedb | NONE | 14.5 (db total 73.2) | - | - | - | 142 | 464 | 6.37 |
| arcadedb | PQ16 | 65.0 (db total 123.8) | - | - | - | 194 | 550 | 6.27 |
| arcadedb | PQ32 | 115.3 (db total 174.1) | - | - | - | 245 | 653 | 8.64 |
| arcadedb | PQ8 | 39.8 (db total 98.5) | - | - | - | 168 | 545 | 5.08 |
| jvector | BQ | 13.0 (db total -) | 1.5 | 0.0 | 48.8 | 3 | 411 | 6.9 |
| jvector | FP32 | 13.0 (db total -) | 0.0 | 0.0 | 48.8 | 2 | 409 | 7.2 |
| jvector | NVQ32 | 30.9 (db total -) | 3.2 | 17.9 | 48.8 | 3 | 484 | 12.3 |
| jvector | PQ16 | 13.0 (db total -) | 1.7 | 0.0 | 48.8 | 3 | 490 | 7.8 |
| jvector | PQ32 | 13.0 (db total -) | 3.2 | 0.0 | 48.8 | 3 | 460 | 9.5 |
| jvector | PQ8 | 13.0 (db total -) | 0.9 | 0.0 | 48.8 | 3 | 485 | 7.2 |

## (1) harness check: ArcadeDB NONE vs standalone jvector FP32 (must agree within 0.02 at each efSearch, else the jvector rows are not comparable)
- dbpedia-openai3-1536 n=100000: max |diff| = 0.003 -> OK
- sift128 n=10000: max |diff| = 0.002 -> OK
- sift128 n=100000: max |diff| = 0.004 -> OK

## (2) candidates for the timed stage (rule fixed in README.md before any run)
rule: recall@10 >= 0.95 at some tested efSearch (<= 400) at the option's rerank setting (PRODUCT: rerank 10 = engine default; rerank 0 listed but never a candidate) in the LARGEST sift128 cell run,
AND memory below fp32: ArcadeDB arms heap_used_gc_mb < 0.95 x NONE's in that cell; jvector arms codes_bytes < fp32_bytes. 'dimension-sensitive' = passes sift128 but not the largest dbpedia-openai3-1536 cell.
Added 2026-10-26 (README 'Added dimensions'): the dbpedia-openai3-768 and -256 100k cells are EXTRA evidence only. The column 'added cells' says whether the option also passes there (recall >= 0.95 AND memory below fp32); it does not change the verdict.
| engine | arm | rerank | dbpedia-openai3-1536 n=100000 best recall / mem<fp32 | sift128 n=100000 best recall / mem<fp32 | verdict | added cells (extra evidence) |
|---|---|---|---|---|---|---|
| arcadedb | BINARY | - | 0.993 / no | 0.250 / no | no: recall < 0.95 | - |
| arcadedb | INT8 | - | 0.994 / yes | 0.994 / no | no: memory not below fp32 | - |
| arcadedb | PQ16 | - | - | 1.000 / no | no: memory not below fp32 | - |
| arcadedb | PQ192 | - | 0.997 / yes | - | no sift128 data | - |
| arcadedb | PQ32 | - | - | 1.000 / no | no: memory not below fp32 | - |
| arcadedb | PQ384 | - | 0.999 / yes | - | no sift128 data | - |
| arcadedb | PQ8 | - | - | 0.999 / no | no: memory not below fp32 | - |
| arcadedb | PQ96 | - | 0.995 / yes | - | no sift128 data | - |
| jvector | BQ | 0 | 0.701 / yes | 0.040 / yes | scores-alone, never a candidate | - |
| jvector | BQ | 5 | 0.997 / yes | 0.217 / yes | no: recall < 0.95 | - |
| jvector | BQ | 10 | 0.997 / yes | 0.217 / yes | no: recall < 0.95 | - |
| jvector | NVQ32 | 5 | - | 0.993 / yes | CANDIDATE | - |
| jvector | NVQ32 | 10 | - | 0.993 / yes | CANDIDATE | - |
| jvector | NVQ384 | 5 | 0.996 / yes | - | no sift128 data | - |
| jvector | NVQ384 | 10 | 0.996 / yes | - | no sift128 data | - |
| jvector | PQ16 | 0 | - | 0.622 / yes | scores-alone, never a candidate | - |
| jvector | PQ16 | 5 | - | 0.999 / yes | CANDIDATE | - |
| jvector | PQ16 | 10 | - | 0.999 / yes | CANDIDATE | - |
| jvector | PQ192 | 0 | 0.805 / yes | - | no sift128 data | - |
| jvector | PQ192 | 5 | 0.997 / yes | - | no sift128 data | - |
| jvector | PQ192 | 10 | 0.997 / yes | - | no sift128 data | - |
| jvector | PQ32 | 0 | - | 0.770 / yes | scores-alone, never a candidate | - |
| jvector | PQ32 | 5 | - | 1.000 / yes | CANDIDATE | - |
| jvector | PQ32 | 10 | - | 1.000 / yes | CANDIDATE | - |
| jvector | PQ384 | 0 | 0.879 / yes | - | no sift128 data | - |
| jvector | PQ384 | 5 | 0.997 / yes | - | no sift128 data | - |
| jvector | PQ384 | 10 | 0.997 / yes | - | no sift128 data | - |
| jvector | PQ8 | 0 | - | 0.419 / yes | scores-alone, never a candidate | - |
| jvector | PQ8 | 5 | - | 0.988 / yes | CANDIDATE | - |
| jvector | PQ8 | 10 | - | 0.988 / yes | CANDIDATE | - |
| jvector | PQ96 | 0 | 0.693 / yes | - | no sift128 data | - |
| jvector | PQ96 | 5 | 0.993 / yes | - | no sift128 data | - |
| jvector | PQ96 | 10 | 0.993 / yes | - | no sift128 data | - |

## (3) ArcadeDB PRODUCT (pinned wheel: rerank not settable) vs standalone jvector PQ at rerank 0 / 5 / 10 (same subspaces): max |recall diff| over efSearch; <= 0.02 = same behaviour
- dbpedia-openai3-1536 n=100000 PQ192: R=0: 0.193, R=5: 0.063, R=10: 0.083 -> closest R=5 (DIFFERENT)
- dbpedia-openai3-1536 n=100000 PQ384: R=0: 0.119, R=5: 0.055, R=10: 0.073 -> closest R=5 (DIFFERENT)
- dbpedia-openai3-1536 n=100000 PQ96: R=0: 0.302, R=5: 0.058, R=10: 0.092 -> closest R=5 (DIFFERENT)
- sift128 n=10000 PQ16: R=0: 0.285, R=5: 0.013, R=10: 0.019 -> closest R=5 (match)
- sift128 n=10000 PQ32: R=0: 0.165, R=5: 0.013, R=10: 0.013 -> closest R=5 (match)
- sift128 n=10000 PQ8: R=0: 0.444, R=5: 0.059, R=10: 0.027 -> closest R=10 (DIFFERENT)
- sift128 n=100000 PQ16: R=0: 0.378, R=5: 0.032, R=10: 0.067 -> closest R=5 (DIFFERENT)
- sift128 n=100000 PQ32: R=0: 0.230, R=5: 0.051, R=10: 0.062 -> closest R=5 (DIFFERENT)
- sift128 n=100000 PQ8: R=0: 0.583, R=5: 0.156, R=10: 0.088 -> closest R=10 (DIFFERENT)
