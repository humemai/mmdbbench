# exact-scan-microbench-20261106: score (information only, NO verdict, no claim beyond the hosts and JDKs listed)

Source: `$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/exact-scan-microbench-20261106/out-dry`. Medians over reps with [min, max]; n = number of reps in the cell. Latency = one top-10 query over N in-memory 768-d float vectors. Peak RSS = VmHWM reset at the start of the timed loop (in-process, `inproc`); settled RSS = after System.gc() at the end (`inproc`); PSS = `sidecar` peak.


## JDK 21

- runtime `OpenJDK 64-Bit Server VM 21.0.12+8-LTS vendor Eclipse Adoptium os_arch amd64`; jvector provider `io.github.jbellis.jvector.vector.PanamaVectorizationProvider`; Vector API species `Species[float, 8, S_256_BIT] lanes 8 bits 256`; name Intel(R) Core(TM) Ultra X9 388H; ISA `fma sse4_1 sse4_2 avx avx2 avx_vnni `; affinity of the first cell `4 affinity 8-11`; flags `[--add-modules=jdk.incubator.vector, --enable-native-access=ALL-UNNAMED, -XX:+UseG1GC, -Xms512m, -Xmx3g, -Dsb.maxq=60, -Dsb.warm_s=1, -Dsb.budget_s=2]`; vmflag UseAVX UseZGC false

### N = 1000 (raw vectors 2.9 MiB = N x 768 x 4 bytes)

| arm | threads | n | p50 us | p95 us | us per row (p50) | q/s | process CPU ms per query | peak RSS MiB (inproc) | settled RSS MiB | settled anon / file MiB | PSS peak MiB (sidecar) | graph build s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| scalar loop cos | 1 | 1 | 497.8 [497.8, 497.8] | 524.3 [524.3, 524.3] | 0.4978 [0.4978, 0.4978] | 1871.1 [1871.1, 1871.1] | 0.67 [0.67, 0.67] | 90 [90, 90] | 91 [91, 91] | 68 [68, 68] / 23 [23, 23] | 87 [87, 87] | - |
| scalar loop dot | 1 | 1 | 411.2 [411.2, 411.2] | 427.5 [427.5, 427.5] | 0.4112 [0.4112, 0.4112] | 2405.6 [2405.6, 2405.6] | 0.50 [0.50, 0.50] | 91 [91, 91] | 91 [91, 91] | 68 [68, 68] / 23 [23, 23] | 87 [87, 87] | - |
| jvector graph graph | 1 | 1 | 176.6 [176.6, 176.6] | 199.8 [199.8, 199.8] | 0.1766 [0.1766, 0.1766] | 5702.0 [5702.0, 5702.0] | 0.33 [0.33, 0.33] | 174 [174, 174] | 174 [174, 174] | 151 [151, 151] / 23 [23, 23] | 169 [169, 169] | 0.5 [0.5, 0.5] |
| jvector VectorUtil cos | 1 | 1 | 115.8 [115.8, 115.8] | 1027.0 [1027.0, 1027.0] | 0.1158 [0.1158, 0.1158] | 3746.7 [3746.7, 3746.7] | 0.33 [0.33, 0.33] | 116 [116, 116] | 137 [137, 137] | 114 [114, 114] / 23 [23, 23] | 134 [134, 134] | - |
| jvector VectorUtil dot | 1 | 1 | 75.5 [75.5, 75.5] | 79.6 [79.6, 79.6] | 0.0755 [0.0755, 0.0755] | 12952.0 [12952.0, 12952.0] | 0.00 [0.00, 0.00] | 137 [137, 137] | 137 [137, 137] | 114 [114, 114] / 23 [23, 23] | 134 [134, 134] | - |
| jvector VectorUtil cos | 2 | 1 | 68.2 [68.2, 68.2] | 129.9 [129.9, 129.9] | 0.0682 [0.0682, 0.0682] | 12040.2 [12040.2, 12040.2] | 0.17 [0.17, 0.17] | 137 [137, 137] | 255 [255, 255] | 231 [231, 231] / 23 [23, 23] | 249 [249, 249] | - |
| jvector VectorUtil dot | 2 | 1 | 43.5 [43.5, 43.5] | 83.4 [83.4, 83.4] | 0.0435 [0.0435, 0.0435] | 20977.4 [20977.4, 20977.4] | 0.00 [0.00, 0.00] | 255 [255, 255] | 255 [255, 255] | 231 [231, 231] / 23 [23, 23] | 249 [249, 249] | - |
| jvector VectorUtil cos | 4 | 1 | 72.9 [72.9, 72.9] | 131.9 [131.9, 131.9] | 0.0729 [0.0729, 0.0729] | 11794.6 [11794.6, 11794.6] | 0.33 [0.33, 0.33] | 144 [144, 144] | 351 [351, 351] | 328 [328, 328] / 23 [23, 23] | 344 [344, 344] | - |
| jvector VectorUtil dot | 4 | 1 | 28.4 [28.4, 28.4] | 42.4 [42.4, 42.4] | 0.0284 [0.0284, 0.0284] | 32760.8 [32760.8, 32760.8] | 0.17 [0.17, 0.17] | 351 [351, 351] | 351 [351, 351] | 328 [328, 328] / 23 [23, 23] | 344 [344, 344] | - |

- graph T1 graph: mean overlap of top-10 with the scalar cosine arm over the first 50 queries, per rep: 1.0000 (recall@10 of the graph, efSearch 100)
- vec T1 cos: mean overlap of top-10 with the scalar cosine arm over the first 50 queries, per rep: 1.0000 (an exact arm should read 1.0 up to float32 ties; dot equals cosine only for unit-norm vectors)
- vec T2 cos: mean overlap of top-10 with the scalar cosine arm over the first 50 queries, per rep: 1.0000 (an exact arm should read 1.0 up to float32 ties; dot equals cosine only for unit-norm vectors)
- vec T4 cos: mean overlap of top-10 with the scalar cosine arm over the first 50 queries, per rep: 1.0000 (an exact arm should read 1.0 up to float32 ties; dot equals cosine only for unit-norm vectors)
- arm d (SQL function scan): no probe at this N; the probe figures are per row (0.58 to 0.87 us at 10k to 100k), so N x that per row would be a derived number: not printed as a measurement.

## JDK 25

- runtime `OpenJDK 64-Bit Server VM 25.0.5+8-LTS vendor Eclipse Adoptium os_arch amd64`; jvector provider `io.github.jbellis.jvector.vector.NativeVectorizationProvider`; Vector API species `Species[float, 8, S_256_BIT] lanes 8 bits 256`; name Intel(R) Core(TM) Ultra X9 388H; ISA `fma sse4_1 sse4_2 avx avx2 avx_vnni `; affinity of the first cell `4 affinity 8-11`; flags `[--add-modules=jdk.incubator.vector, --enable-native-access=ALL-UNNAMED, -XX:+UseG1GC, -Xms512m, -Xmx3g, -Dsb.maxq=60, -Dsb.warm_s=1, -Dsb.budget_s=2]`; vmflag UseAVX UseZGC false

### N = 1000 (raw vectors 2.9 MiB = N x 768 x 4 bytes)

| arm | threads | n | p50 us | p95 us | us per row (p50) | q/s | process CPU ms per query | peak RSS MiB (inproc) | settled RSS MiB | settled anon / file MiB | PSS peak MiB (sidecar) | graph build s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| scalar loop cos | 1 | 1 | 498.1 [498.1, 498.1] | 515.6 [515.6, 515.6] | 0.4981 [0.4981, 0.4981] | 1987.6 [1987.6, 1987.6] | 0.50 [0.50, 0.50] | 101 [101, 101] | 102 [102, 102] | 75 [75, 75] / 27 [27, 27] | 98 [98, 98] | - |
| scalar loop dot | 1 | 1 | 404.7 [404.7, 404.7] | 418.4 [418.4, 418.4] | 0.4047 [0.4047, 0.4047] | 2416.1 [2416.1, 2416.1] | 0.33 [0.33, 0.33] | 102 [102, 102] | 102 [102, 102] | 75 [75, 75] / 27 [27, 27] | 98 [98, 98] | - |
| jvector graph graph | 1 | 1 | 190.8 [190.8, 190.8] | 212.1 [212.1, 212.1] | 0.1908 [0.1908, 0.1908] | 5328.5 [5328.5, 5328.5] | 0.50 [0.50, 0.50] | 134 [134, 134] | 134 [134, 134] | 107 [107, 107] / 27 [27, 27] | 121 [121, 121] | 0.4 [0.4, 0.4] |
| jvector VectorUtil cos | 1 | 1 | 135.4 [135.4, 135.4] | 147.3 [147.3, 147.3] | 0.1354 [0.1354, 0.1354] | 7290.4 [7290.4, 7290.4] | 0.00 [0.00, 0.00] | 103 [103, 103] | 103 [103, 103] | 76 [76, 76] / 27 [27, 27] | 99 [99, 99] | - |
| jvector VectorUtil dot | 1 | 1 | 65.5 [65.5, 65.5] | 69.7 [69.7, 69.7] | 0.0655 [0.0655, 0.0655] | 15375.8 [15375.8, 15375.8] | 0.00 [0.00, 0.00] | 103 [103, 103] | 103 [103, 103] | 76 [76, 76] / 27 [27, 27] | 99 [99, 99] | - |
| jvector VectorUtil cos | 2 | 1 | 79.4 [79.4, 79.4] | 193.7 [193.7, 193.7] | 0.0794 [0.0794, 0.0794] | 9524.5 [9524.5, 9524.5] | 0.17 [0.17, 0.17] | 104 [104, 104] | 117 [117, 117] | 89 [89, 89] / 27 [27, 27] | 110 [110, 110] | - |
| jvector VectorUtil dot | 2 | 1 | 41.7 [41.7, 41.7] | 73.1 [73.1, 73.1] | 0.0417 [0.0417, 0.0417] | 22223.4 [22223.4, 22223.4] | 0.17 [0.17, 0.17] | 117 [117, 117] | 117 [117, 117] | 89 [89, 89] / 27 [27, 27] | 110 [110, 110] | - |
| jvector VectorUtil cos | 4 | 1 | 76.2 [76.2, 76.2] | 87.1 [87.1, 87.1] | 0.0762 [0.0762, 0.0762] | 12645.0 [12645.0, 12645.0] | 0.17 [0.17, 0.17] | 115 [115, 115] | 129 [129, 129] | 102 [102, 102] / 27 [27, 27] | 125 [125, 125] | - |
| jvector VectorUtil dot | 4 | 1 | 45.3 [45.3, 45.3] | 80.5 [80.5, 80.5] | 0.0453 [0.0453, 0.0453] | 11052.2 [11052.2, 11052.2] | 0.00 [0.00, 0.00] | 129 [129, 129] | 129 [129, 129] | 102 [102, 102] / 27 [27, 27] | 125 [125, 125] | - |

- graph T1 graph: mean overlap of top-10 with the scalar cosine arm over the first 50 queries, per rep: 1.0000 (recall@10 of the graph, efSearch 100)
- vec T1 cos: mean overlap of top-10 with the scalar cosine arm over the first 50 queries, per rep: 1.0000 (an exact arm should read 1.0 up to float32 ties; dot equals cosine only for unit-norm vectors)
- vec T2 cos: mean overlap of top-10 with the scalar cosine arm over the first 50 queries, per rep: 1.0000 (an exact arm should read 1.0 up to float32 ties; dot equals cosine only for unit-norm vectors)
- vec T4 cos: mean overlap of top-10 with the scalar cosine arm over the first 50 queries, per rep: 1.0000 (an exact arm should read 1.0 up to float32 ties; dot equals cosine only for unit-norm vectors)
- arm d (SQL function scan): no probe at this N; the probe figures are per row (0.58 to 0.87 us at 10k to 100k), so N x that per row would be a derived number: not printed as a measurement.
