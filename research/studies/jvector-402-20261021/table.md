
### run set: first

| quant | jvector | provider / float vector | index build s | recall@10 ef50 | ef100 | ef200 | p50 ms ef50 | ef100 | ef200 | reopen recall ef100 | open ms | sparse recall |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NONE | 4.0.1 (Panama) | PanamaVectorizationProvider / ArrayVectorFloat | 67.07 | 0.9878 | 0.9980 | 1.0000 | 0.797 | 1.082 | 1.898 | 0.9980 | 21.2 | 1.0000 |
| NONE | 4.0.2 default (Highway) | NativeVectorizationProvider / MemorySegmentVectorFloat | 97.70 | 0.9878 | 0.9980 | 1.0000 | 0.759 | 1.061 | 1.788 | 0.9980 | 30.2 | 1.0000 |
| NONE | 4.0.2 native off (Panama) | PanamaVectorizationProvider / ArrayVectorFloat | 74.28 | 0.9878 | 0.9980 | 1.0000 | 0.746 | 1.043 | 1.713 | 0.9980 | 35.0 | 1.0000 |
| INT8 | 4.0.1 (Panama) | PanamaVectorizationProvider / ArrayVectorFloat | 64.47 | 0.9832 | 0.9918 | 0.9934 | 0.756 | 1.103 | 1.674 | 0.9918 | 22.3 | - |
| INT8 | 4.0.2 default (Highway) | NativeVectorizationProvider / MemorySegmentVectorFloat | 100.71 | 0.9832 | 0.9918 | 0.9934 | 0.817 | 1.180 | 1.847 | 0.9918 | 44.1 | - |
| INT8 | 4.0.2 native off (Panama) | PanamaVectorizationProvider / ArrayVectorFloat | 72.33 | 0.9832 | 0.9918 | 0.9934 | 0.848 | 1.210 | 1.660 | 0.9918 | 16.5 | - |

### run set: rep2

| quant | jvector | provider / float vector | index build s | recall@10 ef50 | ef100 | ef200 | p50 ms ef50 | ef100 | ef200 | reopen recall ef100 | open ms | sparse recall |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NONE | 4.0.1 (Panama) | PanamaVectorizationProvider / ArrayVectorFloat | 67.44 | 0.9878 | 0.9980 | 1.0000 | 0.744 | 1.049 | 1.610 | 0.9980 | 19.5 | 1.0000 |
| NONE | 4.0.2 default (Highway) | NativeVectorizationProvider / MemorySegmentVectorFloat | 87.52 | 0.9878 | 0.9980 | 1.0000 | 0.794 | 1.084 | 1.677 | 0.9980 | 15.5 | 1.0000 |
| NONE | 4.0.2 native off (Panama) | PanamaVectorizationProvider / ArrayVectorFloat | 65.74 | 0.9878 | 0.9980 | 1.0000 | 0.698 | 0.961 | 1.538 | 0.9980 | 14.3 | 1.0000 |

### index build time ratios (indicative, 2 cpus, one sample per cell)

| run set | quant | Highway vs 4.0.1 | Highway vs 4.0.2 off | 4.0.2 off vs 4.0.1 |
|---|---|---|---|---|
| first | NONE | 1.46x | 1.32x | 1.11x |
| first | INT8 | 1.56x | 1.39x | 1.12x |
| rep2 | NONE | 1.30x | 1.33x | 0.97x |
