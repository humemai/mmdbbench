
## sift128 n=10000 (dim 128): LanceDB and Lucene reference arms, recall@10 vs the screen's exact truth
| engine | arm | nominal code B/vec (x vs fp32) | measured code B/vec | index B/vec on disk (+raw vectors) | build s (info) | VmHWM after index MiB | VmHWM after queries MiB | recall, no re-rank | recall, 50 cand | recall, 100 cand | best over grid (knob) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| lancedb | flat | 512 (1x) | - | 514 (+514) | 0.36 | 244 | 260 | 1.000 | 1.000 | 1.000 | 1.000 (np1) |
| lancedb | rq:8 | 128 (4x) | - | 150 (+514) | 0.15 | 218 | 229 | 0.981 | 1.000 | 1.000 | 1.000 (np1 rf5) |
| lancedb | sq | 128 (4x) | - | 130 (+514) | 0.04 | 228 | 236 | 0.990 | 1.000 | 1.000 | 1.000 (np1 rf5) |
| lancedb | rq:4 | 64 (8x) | - | 86 (+514) | 0.07 | 218 | 224 | 0.933 | 1.000 | 1.000 | 1.000 (np1 rf5) |
| lancedb | pq:32 | 32 (16x) | - | 47 (+514) | 7.56 | 243 | 251 | 0.837 | 1.000 | 1.000 | 1.000 (np1 rf5) |
| lancedb | rq:2 | 32 (16x) | - | 54 (+514) | 0.06 | 220 | 230 | 0.802 | 1.000 | 1.000 | 1.000 (np1 rf5) |
| lancedb | pq:16 | 16 (32x) | - | 31 (+514) | 3.03 | 225 | 234 | 0.746 | 0.993 | 0.999 | 0.999 (np1 rf10) |
| lancedb | rq:1 | 16 (32x) | - | 30 (+514) | 0.07 | 219 | 229 | 0.616 | 0.967 | 0.996 | 0.996 (np1 rf10) |
| lancedb | pq:8 | 8 (64x) | - | 23 (+514) | 1.92 | 228 | 236 | 0.600 | 0.948 | 0.988 | 0.988 (np1 rf10) |
| lucene | FP32 | 512 (1x) | - | 32 (+512) | 1.34 | 148 | 149 | 1.000 | - | - | 1.000 (E200 R0) |
| lucene | SQ7 | 128 (4x) | 144.0 | 176 (+512) | 1.43 | 142 | 146 | 0.978 | 0.996 | 0.998 | 1.000 (E200 R5) |
| lucene | SQ8 | 128 (4x) | 144.0 | 176 (+512) | 1.45 | 142 | 169 | 0.987 | 0.996 | 0.998 | 1.000 (E200 R5) |
| lucene | SQ4 | 64 (8x) | 80.0 | 112 (+512) | 1.57 | 144 | 159 | 0.869 | 0.996 | 0.998 | 1.000 (E200 R5) |
| lucene | BBQ2 | 32 (16x) | 48.0 | 80 (+512) | 1.53 | 146 | 152 | 0.671 | 0.975 | 0.996 | 1.000 (E200 R5) |
| lucene | BBQ1 | 16 (32x) | 32.0 | 64 (+512) | 1.56 | 143 | 156 | 0.521 | 0.881 | 0.964 | 1.000 (E400 R5) |

### sift128 n=10000: recall@10 per compression bucket (jvector and ArcadeDB = the screen's stage-1 rows; LanceDB and Lucene = reference arms)
| x vs fp32 | engine | arm | recall, 50 re-ranked cand | 100 cand | no re-rank | best over grid |
|---|---|---|---|---|---|---|
| 64x | arcadedb | PQ8 | - | - | - | 1.000 |
| 64x | jvector | PQ8 | 0.934 | 0.980 | 0.559 | 1.000 |
| 64x | lancedb | pq:8 | 0.948 | 0.988 | 0.600 | 0.988 |
| 32x | arcadedb | BINARY | - | - | - | 0.441 |
| 32x | arcadedb | PQ16 | - | - | - | 1.000 |
| 32x | jvector | BQ | 0.204 | 0.274 | 0.106 | 0.466 |
| 32x | jvector | PQ16 | 0.993 | 0.999 | 0.715 | 1.000 |
| 32x | lancedb | pq:16 | 0.993 | 0.999 | 0.746 | 0.999 |
| 32x | lancedb | rq:1 | 0.967 | 0.996 | 0.616 | 0.996 |
| 32x | lucene | BBQ1 | 0.881 | 0.964 | 0.521 | 1.000 |
| 16x | arcadedb | PQ32 | - | - | - | 1.000 |
| 16x | jvector | NVQ32 | 0.994 | 0.995 | - | 0.995 |
| 16x | jvector | PQ32 | 1.000 | 1.000 | 0.836 | 1.000 |
| 16x | lancedb | pq:32 | 1.000 | 1.000 | 0.837 | 1.000 |
| 16x | lancedb | rq:2 | 1.000 | 1.000 | 0.802 | 1.000 |
| 16x | lucene | BBQ2 | 0.975 | 0.996 | 0.671 | 1.000 |
| 8x | lancedb | rq:4 | 1.000 | 1.000 | 0.933 | 1.000 |
| 8x | lucene | SQ4 | 0.996 | 0.998 | 0.869 | 1.000 |
| 4x | arcadedb | INT8 | - | - | - | 0.994 |
| 4x | lancedb | rq:8 | 1.000 | 1.000 | 0.981 | 1.000 |
| 4x | lancedb | sq | 1.000 | 1.000 | 0.990 | 1.000 |
| 4x | lucene | SQ7 | 0.996 | 0.998 | 0.978 | 1.000 |
| 4x | lucene | SQ8 | 0.996 | 0.998 | 0.987 | 1.000 |
| 1x | lancedb | flat | 1.000 | 1.000 | 1.000 | 1.000 |
| 1x | lucene | FP32 | - | - | 1.000 | 1.000 |

Gap per bucket = best reference arm minus best jvector arm of the same bucket (positive = the reference arm is ahead):
- 64x, 50 cand: jvector PQ8 0.934 vs lancedb pq:8 0.948: +0.014
- 64x, no re-rank: jvector PQ8 0.559 vs lancedb pq:8 0.600: +0.041
- 32x, 50 cand: jvector PQ16 0.993 vs lancedb pq:16 0.993: +0.000
- 32x, no re-rank: jvector PQ16 0.715 vs lancedb pq:16 0.746: +0.031
- 16x, 50 cand: jvector PQ32 1.000 vs lancedb pq:32 1.000: +0.000
- 16x, no re-rank: jvector PQ32 0.836 vs lancedb pq:32 0.837: +0.001
