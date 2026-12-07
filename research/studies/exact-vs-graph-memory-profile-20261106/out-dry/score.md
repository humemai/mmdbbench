# exact-vs-graph-memory-profile-20261106: score (information only, NO verdict)


## jvm, 768-d, N = 1000 (raw vectors N x d x 4 = 2.9 MiB; stage `out-dry`)

`INFO cell mode query pkg jvm wheel arcadedb-jvm 26.11.1 n 1000 dim 768 arm G raw_mib 2.93 heap_max_mb 4096 cpus_seen 6 affinity [8, 9, 10, 11, 12, 13] nq 100 settle_s 3.0 file ~/.cache/uv/archive-v0/s2--lhlVZu2BaaYs/lib/python3.12/site-packages/arcadedb/__init__.py`

| cell | n | marginal RSS settled after open+warm MiB | marginal settled after queries MiB | bytes per vector | overhead over raw (x) | peak RSS in queries MiB | anon / file settled MiB | PSS peak MiB (sidecar) | q p50 ms | db dir on disk MiB (apparent / allocated, after close) |
|---|---|---|---|---|---|---|---|---|---|---|
| query G | 1 | 68.8 [68.8, 68.8] | 88.7 [88.7, 88.7] | 92963 [92963, 92963] | 30.26 [30.26, 30.26] | 179 [179, 179] | 139 [139, 139] / 47 [47, 47] | 199 [199, 199] | 0.51 [0.51, 0.51] | 4 [4, 4] / 4 [4, 4] |
| query X | 1 | 42.1 [42.1, 42.1] | 97.0 [97.0, 97.0] | 101700 [101700, 101700] | 33.11 [33.11, 33.11] | 259 [259, 259] | 148 [148, 148] / 46 [46, 46] | 273 [273, 273] | 1.48 [1.48, 1.48] | 4 [4, 4] / 4 [4, 4] |
| query Z | 1 | 59.5 [59.5, 59.5] | 114.7 [114.7, 114.7] | 120275 [120275, 120275] | 39.15 [39.15, 39.15] | 203 [203, 203] | 165 [165, 165] / 44 [44, 44] | 222 [222, 222] | 0.51 [0.51, 0.51] | 4 [4, 4] / 4 [4, 4] |

| build cell | n | load s | graph build s | peak RSS during load MiB | peak RSS during graph build MiB | marginal settled after build MiB | bytes per vector | overhead over raw (x) | disk apparent / allocated MiB (peak, sidecar) | PSS peak MiB (sidecar) |
|---|---|---|---|---|---|---|---|---|---|---|
| build G | 1 | 0.4 [0.4, 0.4] | 0.6 [0.6, 0.6] | 202 [202, 202] | 268 [268, 268] | 113.9 [113.9, 113.9] | 119398 [119398, 119398] | 38.87 [38.87, 38.87] | 8 [8, 8] | 280 [280, 280] |
| build X | 1 | 0.4 [0.4, 0.4] | - | 215 [215, 215] | - | 98.6 [98.6, 98.6] | 103342 [103342, 103342] | 33.64 [33.64, 33.64] | 7 [7, 7] | 208 [208, 208] |

Sanity: mean overlap of the graph's top-10 with the exact scan's top-10 over the timed queries, per rep: 1.0000 (recall@10, efSearch 100; not a quality claim).

## jvm, 1536-d, N = 1000 (raw vectors N x d x 4 = 5.9 MiB; stage `out-dry`)

`INFO cell mode query pkg jvm wheel arcadedb-jvm 26.11.1 n 1000 dim 1536 arm G raw_mib 5.86 heap_max_mb 4096 cpus_seen 6 affinity [8, 9, 10, 11, 12, 13] nq 100 settle_s 3.0 file ~/.cache/uv/archive-v0/s2--lhlVZu2BaaYs/lib/python3.12/site-packages/arcadedb/__init__.py`

| cell | n | marginal RSS settled after open+warm MiB | marginal settled after queries MiB | bytes per vector | overhead over raw (x) | peak RSS in queries MiB | anon / file settled MiB | PSS peak MiB (sidecar) | q p50 ms | db dir on disk MiB (apparent / allocated, after close) |
|---|---|---|---|---|---|---|---|---|---|---|
| query G | 1 | 58.9 [58.9, 58.9] | 124.6 [124.6, 124.6] | 130638 [130638, 130638] | 21.26 [21.26, 21.26] | 220 [220, 220] | 175 [175, 175] / 47 [47, 47] | 235 [235, 235] | 0.63 [0.63, 0.63] | 8 [8, 8] / 8 [8, 8] |
| query X | 1 | 43.2 [43.2, 43.2] | 107.4 [107.4, 107.4] | 112660 [112660, 112660] | 18.34 [18.34, 18.34] | 308 [308, 308] | 159 [159, 159] / 46 [46, 46] | 321 [321, 321] | 1.74 [1.74, 1.74] | 7 [7, 7] / 7 [7, 7] |
| query Z | 1 | 57.0 [57.0, 57.0] | 111.9 [111.9, 111.9] | 117387 [117387, 117387] | 19.11 [19.11, 19.11] | 206 [206, 206] | 163 [163, 163] / 47 [47, 47] | 222 [222, 222] | 0.67 [0.67, 0.67] | 8 [8, 8] / 8 [8, 8] |

| build cell | n | load s | graph build s | peak RSS during load MiB | peak RSS during graph build MiB | marginal settled after build MiB | bytes per vector | overhead over raw (x) | disk apparent / allocated MiB (peak, sidecar) | PSS peak MiB (sidecar) |
|---|---|---|---|---|---|---|---|---|---|---|
| build G | 1 | 0.4 [0.4, 0.4] | 0.7 [0.7, 0.7] | 257 [257, 257] | 284 [284, 284] | 172.8 [172.8, 172.8] | 181154 [181154, 181154] | 29.48 [29.48, 29.48] | 15 [15, 15] | 282 [282, 282] |
| build X | 1 | 0.4 [0.4, 0.4] | - | 254 [254, 254] | - | 104.4 [104.4, 104.4] | 109523 [109523, 109523] | 17.83 [17.83, 17.83] | 14 [14, 14] | 225 [225, 225] |

Sanity: mean overlap of the graph's top-10 with the exact scan's top-10 over the timed queries, per rep: 0.9990 (recall@10, efSearch 100; not a quality claim).

## native, 768-d, N = 1000 (raw vectors N x d x 4 = 2.9 MiB; stage `out-dry`)

`INFO cell mode query pkg native wheel arcadedb 26.11.1 n 1000 dim 768 arm G raw_mib 2.93 heap_requested -Xmx4g (native isolate arg) cpus_seen 6 affinity [8, 9, 10, 11, 12, 13] nq 100 settle_s 3.0 file ~/.cache/uv/archive-v0/JEQgE2GSHrr_58xS/lib/python3.12/site-packages/arcadedb/__init__.py`

| cell | n | marginal RSS settled after open+warm MiB | marginal settled after queries MiB | bytes per vector | overhead over raw (x) | peak RSS in queries MiB | anon / file settled MiB | PSS peak MiB (sidecar) | q p50 ms | db dir on disk MiB (apparent / allocated, after close) |
|---|---|---|---|---|---|---|---|---|---|---|
| query G | 1 | 79.1 [79.1, 79.1] | 96.9 [96.9, 96.9] | 101634 [101634, 101634] | 33.08 [33.08, 33.08] | 132 [132, 132] | 62 [62, 62] / 71 [71, 71] | 145 [145, 145] | 0.56 [0.56, 0.56] | 4 [4, 4] / 4 [4, 4] |
| query X | 1 | 53.0 [53.0, 53.0] | 118.7 [118.7, 118.7] | 124514 [124514, 124514] | 40.53 [40.53, 40.53] | 160 [160, 160] | 87 [87, 87] / 68 [68, 68] | 167 [167, 167] | 1.40 [1.40, 1.40] | 4 [4, 4] / 4 [4, 4] |
| query Z | 1 | 79.1 [79.1, 79.1] | 97.0 [97.0, 97.0] | 101691 [101691, 101691] | 33.10 [33.10, 33.10] | 132 [132, 132] | 62 [62, 62] / 71 [71, 71] | 145 [145, 145] | 0.31 [0.31, 0.31] | 4 [4, 4] / 4 [4, 4] |

| build cell | n | load s | graph build s | peak RSS during load MiB | peak RSS during graph build MiB | marginal settled after build MiB | bytes per vector | overhead over raw (x) | disk apparent / allocated MiB (peak, sidecar) | PSS peak MiB (sidecar) |
|---|---|---|---|---|---|---|---|---|---|---|
| build G | 1 | 0.1 [0.1, 0.1] | 0.3 [0.3, 0.3] | 142 [142, 142] | 165 [165, 165] | 127.4 [127.4, 127.4] | 133628 [133628, 133628] | 43.50 [43.50, 43.50] | 8 [8, 8] | 175 [175, 175] |
| build X | 1 | 0.1 [0.1, 0.1] | - | 142 [142, 142] | - | 87.9 [87.9, 87.9] | 92148 [92148, 92148] | 30.00 [30.00, 30.00] | 7 [7, 7] | 136 [136, 136] |

Sanity: mean overlap of the graph's top-10 with the exact scan's top-10 over the timed queries, per rep: 1.0000 (recall@10, efSearch 100; not a quality claim).

## native, 1536-d, N = 1000 (raw vectors N x d x 4 = 5.9 MiB; stage `out-dry`)

`INFO cell mode query pkg native wheel arcadedb 26.11.1 n 1000 dim 1536 arm G raw_mib 5.86 heap_requested -Xmx4g (native isolate arg) cpus_seen 6 affinity [8, 9, 10, 11, 12, 13] nq 100 settle_s 3.0 file ~/.cache/uv/archive-v0/JEQgE2GSHrr_58xS/lib/python3.12/site-packages/arcadedb/__init__.py`

| cell | n | marginal RSS settled after open+warm MiB | marginal settled after queries MiB | bytes per vector | overhead over raw (x) | peak RSS in queries MiB | anon / file settled MiB | PSS peak MiB (sidecar) | q p50 ms | db dir on disk MiB (apparent / allocated, after close) |
|---|---|---|---|---|---|---|---|---|---|---|
| query G | 1 | 88.1 [88.1, 88.1] | 115.7 [115.7, 115.7] | 121307 [121307, 121307] | 19.74 [19.74, 19.74] | 150 [150, 150] | 80 [80, 80] / 72 [72, 72] | 164 [164, 164] | 0.44 [0.44, 0.44] | 8 [8, 8] / 8 [8, 8] |
| query X | 1 | 53.1 [53.1, 53.1] | 165.7 [165.7, 165.7] | 173785 [173785, 173785] | 28.29 [28.29, 28.29] | 200 [200, 200] | 133 [133, 133] / 69 [69, 69] | 214 [214, 214] | 1.01 [1.01, 1.01] | 7 [7, 7] / 7 [7, 7] |
| query Z | 1 | 88.1 [88.1, 88.1] | 115.7 [115.7, 115.7] | 121336 [121336, 121336] | 19.75 [19.75, 19.75] | 150 [150, 150] | 80 [80, 80] / 72 [72, 72] | 164 [164, 164] | 0.45 [0.45, 0.45] | 8 [8, 8] / 8 [8, 8] |

| build cell | n | load s | graph build s | peak RSS during load MiB | peak RSS during graph build MiB | marginal settled after build MiB | bytes per vector | overhead over raw (x) | disk apparent / allocated MiB (peak, sidecar) | PSS peak MiB (sidecar) |
|---|---|---|---|---|---|---|---|---|---|---|
| build G | 1 | 0.2 [0.2, 0.2] | 0.4 [0.4, 0.4] | 191 [191, 191] | 185 [185, 185] | 144.4 [144.4, 144.4] | 151425 [151425, 151425] | 24.65 [24.65, 24.65] | 15 [15, 15] | 192 [192, 192] |
| build X | 1 | 0.2 [0.2, 0.2] | - | 191 [191, 191] | - | 115.0 [115.0, 115.0] | 120635 [120635, 120635] | 19.63 [19.63, 19.63] | 14 [14, 14] | 163 [163, 163] |

Sanity: mean overlap of the graph's top-10 with the exact scan's top-10 over the timed queries, per rep: 1.0000 (recall@10, efSearch 100; not a quality claim).
