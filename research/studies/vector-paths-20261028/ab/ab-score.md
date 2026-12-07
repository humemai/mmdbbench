# ab.py score: per-path cost of a top-10 vector query, ArcadeDB main e353330c5c, 100k SIFT128 EUCLIDEAN, cores 6,7

ab.py --noise, round 0 dropped. A pair = reference shape A and compared shape B of the same unit and round (README.md "Pairs"). Ratio B/A: < 1 means B is faster. `diff_us` = median over the clean rounds of (B - A) in microseconds, with a bootstrap 95% interval of that median (seed 1, 10000 resamples).

| unit | A -> B | figure | clean pairs | median ratio B/A | 95% CI | diff_us (95% CI) | decision |
|---|---|---|---|---|---|---|---|
| unfiltered | java-api -> java-api-z | p50_ms | 20 | 1.012 | [0.995, 1.029] | 5.8 ([-2.2, 13.7]) | A/A clean |
| unfiltered | java-api -> java-api-z | p95_ms | 20 | 1.005 | [0.989, 1.025] | 3.0 ([-6.2, 13.9]) | A/A clean |
| unfiltered | java-api -> java-api-z | p99_ms | 20 | 1.021 | [0.987, 1.045] | 13.2 ([-8.1, 26.8]) | A/A noisy |
| 50% kept | java-allow -> java-allow-z | p50_ms | 23 | 1.005 | [0.989, 1.029] | 3.8 ([-12.7, 23.2]) | A/A clean |
| 50% kept | java-allow -> java-allow-z | p95_ms | 23 | 1.000 | [0.992, 1.031] | 0.5 ([-13.8, 31.3]) | A/A noisy |
| 50% kept | java-allow -> java-allow-z | p99_ms | 23 | 0.998 | [0.990, 1.022] | -2.7 ([-11.0, 25.0]) | A/A clean |
| 10% kept | java-allow -> java-allow-z | p50_ms | 20 | 1.006 | [0.995, 1.018] | 32.5 ([-22.1, 85.3]) | A/A clean |
| 10% kept | java-allow -> java-allow-z | p95_ms | 20 | 1.012 | [0.998, 1.036] | 63.6 ([-11.3, 190.6]) | A/A noisy |
| 10% kept | java-allow -> java-allow-z | p99_ms | 20 | 1.008 | [0.979, 1.046] | 46.5 ([-129.0, 274.7]) | A/A noisy |
| 1% kept | java-allow -> java-allow-z | p50_ms | 20 | 0.998 | [0.985, 1.005] | -0.8 ([-6.1, 2.0]) | A/A clean |
| 1% kept | java-allow -> java-allow-z | p95_ms | 20 | 0.998 | [0.991, 1.007] | -1.0 ([-4.0, 3.0]) | A/A clean |
| 1% kept | java-allow -> java-allow-z | p99_ms | 20 | 0.956 | [0.904, 1.010] | -24.0 ([-55.5, -2.5]) | A/A noisy |
| 0.1% kept | java-allow -> java-allow-z | p50_ms | 22 | 0.985 | [0.949, 1.050] | -0.6 ([-2.1, 2.0]) | A/A noisy |
| 0.1% kept | java-allow -> java-allow-z | p95_ms | 22 | 1.004 | [0.934, 1.074] | 0.2 ([-3.2, 3.1]) | A/A noisy |
| 0.1% kept | java-allow -> java-allow-z | p99_ms | 22 | 1.123 | [0.776, 1.403] | 9.0 ([-21.1, 28.3]) | A/A noisy |
| unfiltered | java-api -> java-api-default | p50_ms | 21 | 0.995 | [0.989, 1.013] | -2.3 ([-5.5, 5.9]) | no difference |
| unfiltered | java-api -> java-api-default | p95_ms | 21 | 0.996 | [0.985, 1.009] | -2.4 ([-8.5, 4.9]) | no difference |
| unfiltered | java-api -> java-api-default | p99_ms | 21 | 0.991 | [0.978, 1.009] | -6.0 ([-14.0, 5.5]) | not reported (A/A noisy, CI [0.987, 1.045] overlaps) |
| unfiltered | java-api -> sql-plain | p50_ms | 21 | 1.153 | [1.129, 1.162] | 70.5 ([60.8, 76.2]) | B slower |
| unfiltered | java-api -> sql-plain | p95_ms | 21 | 1.135 | [1.123, 1.144] | 75.5 ([68.4, 82.6]) | B slower |
| unfiltered | java-api -> sql-plain | p99_ms | 21 | 1.298 | [1.145, 1.480] | 184.2 ([89.1, 308.7]) | B slower |
| unfiltered | java-api -> cypher-search | p50_ms | 21 | 1.165 | [1.147, 1.180] | 77.7 ([69.2, 82.2]) | B slower |
| unfiltered | java-api -> cypher-search | p95_ms | 21 | 1.163 | [1.145, 1.180] | 92.0 ([83.5, 103.0]) | B slower |
| unfiltered | java-api -> cypher-search | p99_ms | 21 | 1.163 | [1.132, 1.239] | 100.7 ([84.3, 139.5]) | B slower |
| unfiltered | java-api -> cypher-querynodes | p50_ms | 21 | 1.132 | [1.111, 1.151] | 61.1 ([53.3, 68.8]) | B slower |
| unfiltered | java-api -> cypher-querynodes | p95_ms | 21 | 1.127 | [1.098, 1.146] | 72.4 ([58.0, 80.6]) | B slower |
| unfiltered | java-api -> cypher-querynodes | p99_ms | 21 | 1.126 | [1.093, 1.159] | 78.1 ([59.1, 96.3]) | B slower |
| unfiltered | java-api-default -> cypher-search | p50_ms | 20 | 1.163 | [1.149, 1.178] | 75.2 ([69.2, 83.1]) | B slower |
| unfiltered | java-api-default -> cypher-search | p95_ms | 20 | 1.157 | [1.142, 1.180] | 89.7 ([79.4, 103.1]) | B slower |
| unfiltered | java-api-default -> cypher-search | p99_ms | 20 | 1.183 | [1.143, 1.273] | 114.9 ([90.1, 162.4]) | B slower |
| unfiltered | java-api-default -> cypher-querynodes | p50_ms | 20 | 1.128 | [1.104, 1.149] | 60.7 ([48.8, 69.0]) | B slower |
| unfiltered | java-api-default -> cypher-querynodes | p95_ms | 20 | 1.117 | [1.101, 1.136] | 66.8 ([58.5, 77.6]) | B slower |
| unfiltered | java-api-default -> cypher-querynodes | p99_ms | 20 | 1.135 | [1.091, 1.186] | 81.4 ([57.4, 112.2]) | B slower |
| unfiltered | sql-plain -> cypher-search | p50_ms | 21 | 1.019 | [1.014, 1.038] | 9.8 ([7.3, 20.3]) | B slower |
| unfiltered | sql-plain -> cypher-search | p95_ms | 21 | 1.034 | [1.007, 1.040] | 22.1 ([4.3, 25.2]) | B slower |
| unfiltered | sql-plain -> cypher-search | p99_ms | 21 | 0.937 | [0.791, 1.053] | -45.3 ([-192.1, 37.9]) | not reported (A/A noisy, CI [0.987, 1.045] overlaps) |
| 50% kept | java-allow -> sql-filter | p50_ms | 22 | 66.655 | [66.109, 67.310] | 53675.1 ([53033.6, 54883.7]) | B slower |
| 50% kept | java-allow -> sql-filter | p95_ms | 22 | 127.109 | [125.195, 129.658] | 128659.1 ([127177.0, 130906.2]) | B slower |
| 50% kept | java-allow -> sql-filter | p99_ms | 22 | 122.497 | [119.283, 125.306] | 134558.4 ([133258.7, 137861.7]) | B slower |
| 50% kept | java-allow -> cypher-search-where | p50_ms | 23 | 1.245 | [1.222, 1.257] | 200.4 ([184.7, 206.5]) | B slower |
| 50% kept | java-allow -> cypher-search-where | p95_ms | 23 | 1.230 | [1.213, 1.250] | 235.1 ([218.6, 253.6]) | B slower |
| 50% kept | java-allow -> cypher-search-where | p99_ms | 23 | 1.235 | [1.223, 1.249] | 265.3 ([246.5, 278.1]) | B slower |
| 50% kept | sql-filter -> cypher-search-where | p50_ms | 22 | 0.019 | [0.018, 0.019] | -53464.3 ([-54711.4, -52822.4]) | B faster |
| 50% kept | sql-filter -> cypher-search-where | p95_ms | 22 | 0.010 | [0.010, 0.010] | -128439.1 ([-130674.8, -126897.9]) | B faster |
| 50% kept | sql-filter -> cypher-search-where | p99_ms | 22 | 0.010 | [0.010, 0.010] | -134310.8 ([-137605.5, -133039.5]) | B faster |
| 10% kept | java-allow -> sql-filter | p50_ms | 22 | 3.202 | [3.157, 3.276] | 10906.9 ([10683.6, 11067.9]) | B slower |
| 10% kept | java-allow -> sql-filter | p95_ms | 22 | 3.034 | [2.979, 3.121] | 11394.0 ([11125.1, 11669.2]) | B slower |
| 10% kept | java-allow -> sql-filter | p99_ms | 22 | 2.991 | [2.960, 3.027] | 11982.5 ([11759.9, 12218.6]) | B slower |
| 10% kept | java-allow -> cypher-search-where | p50_ms | 20 | 0.710 | [0.697, 0.717] | -1423.5 ([-1490.9, -1390.4]) | B faster |
| 10% kept | java-allow -> cypher-search-where | p95_ms | 20 | 0.785 | [0.771, 0.801] | -1177.0 ([-1276.7, -1087.9]) | B faster |
| 10% kept | java-allow -> cypher-search-where | p99_ms | 20 | 0.793 | [0.779, 0.814] | -1228.4 ([-1322.1, -1141.8]) | B faster |
| 10% kept | sql-filter -> cypher-search-where | p50_ms | 22 | 0.219 | [0.217, 0.222] | -12426.0 ([-12484.1, -12219.5]) | B faster |
| 10% kept | sql-filter -> cypher-search-where | p95_ms | 22 | 0.257 | [0.252, 0.259] | -12641.1 ([-12837.3, -12411.9]) | B faster |
| 10% kept | sql-filter -> cypher-search-where | p99_ms | 22 | 0.265 | [0.260, 0.269] | -13246.6 ([-13605.3, -12946.5]) | B faster |
| 1% kept | java-allow -> sql-filter | p50_ms | 21 | 2.967 | [2.933, 3.053] | 804.2 ([792.3, 808.5]) | B slower |
| 1% kept | java-allow -> sql-filter | p95_ms | 21 | 2.979 | [2.962, 3.008] | 865.3 ([855.4, 872.6]) | B slower |
| 1% kept | java-allow -> sql-filter | p99_ms | 21 | 2.884 | [2.667, 2.950] | 909.7 ([886.1, 976.4]) | B slower |
| 1% kept | java-allow -> cypher-search-where | p50_ms | 22 | 57.299 | [56.685, 59.901] | 22891.8 ([22780.8, 23060.9]) | B slower |
| 1% kept | java-allow -> cypher-search-where | p95_ms | 22 | 61.481 | [60.807, 62.417] | 26320.9 ([26130.2, 26471.1]) | B slower |
| 1% kept | java-allow -> cypher-search-where | p99_ms | 22 | 54.731 | [46.839, 58.943] | 28546.4 ([28046.6, 28929.6]) | B slower |
| 1% kept | sql-filter -> cypher-search-where | p50_ms | 22 | 19.315 | [19.167, 19.513] | 22114.4 ([22011.8, 22223.1]) | B slower |
| 1% kept | sql-filter -> cypher-search-where | p95_ms | 22 | 20.717 | [20.444, 20.810] | 25463.8 ([25282.3, 25701.1]) | B slower |
| 1% kept | sql-filter -> cypher-search-where | p99_ms | 22 | 20.609 | [19.848, 20.760] | 27494.7 ([27217.4, 28094.7]) | B slower |
| 0.1% kept | java-allow -> sql-filter | p50_ms | 21 | 5.197 | [5.087, 5.469] | 173.4 ([167.5, 179.5]) | B slower |
| 0.1% kept | java-allow -> sql-filter | p95_ms | 21 | 7.542 | [7.159, 7.984] | 313.3 ([297.5, 353.7]) | B slower |
| 0.1% kept | java-allow -> sql-filter | p99_ms | 21 | 19.748 | [12.170, 27.998] | 1734.7 ([1047.6, 2176.6]) | B slower |
| 0.1% kept | java-allow -> cypher-search-where | p50_ms | 16 | 3909.846 | [3749.854, 4148.556] | 158290.2 ([157044.8, 160446.3]) | B slower |
| 0.1% kept | java-allow -> cypher-search-where | p95_ms | 16 | 5004.079 | [4627.932, 5541.491] | 252341.0 ([227955.5, 273451.7]) | B slower |
| 0.1% kept | java-allow -> cypher-search-where | p99_ms | 16 | 3756.573 | [2343.967, 4168.384] | 272539.8 ([250843.0, 283122.2]) | B slower |
| 0.1% kept | sql-filter -> cypher-search-where | p50_ms | 16 | 735.788 | [709.835, 768.410] | 158112.5 ([156881.3, 160238.6]) | B slower |
| 0.1% kept | sql-filter -> cypher-search-where | p95_ms | 16 | 662.317 | [577.843, 729.680] | 252030.7 ([227594.0, 273082.5]) | B slower |
| 0.1% kept | sql-filter -> cypher-search-where | p99_ms | 16 | 147.265 | [113.081, 241.297] | 271862.0 ([249112.4, 281731.9]) | B slower |

## Per shape (kept rounds >= 1; medians; recall is exact-truth recall@10 and must not differ between runs of one shape)

| unit | shape | efSearch it ran with | recall@10 (min..max over runs) | rows/query | p50 ms | p95 ms | p99 ms | runs |
|---|---|---|---|---|---|---|---|---|
| unfiltered | java-api | efSearch=100 explicit (findNeighbors) | 0.9979..0.9979 | 10.00 | 0.4666 | 0.5756 | 0.6188 | 24 |
| unfiltered | java-api-default | efSearch=-1 explicit (index default; what Cypher SEARCH passes) | 0.9979..0.9979 | 10.00 | 0.4672 | 0.5761 | 0.6208 | 24 |
| unfiltered | sql-plain | efSearch=100 explicit (vectorNeighbors option) | 0.9979..0.9979 | 10.00 | 0.5323 | 0.6512 | 0.7288 | 24 |
| unfiltered | cypher-search | no efSearch knob (SEARCH has no option; engine default) | 0.9979..0.9979 | 10.00 | 0.5429 | 0.6637 | 0.7244 | 24 |
| unfiltered | cypher-querynodes | no efSearch knob (queryNodes takes index, k, vector; engine default) | 0.9979..0.9979 | 10.00 | 0.5237 | 0.6406 | 0.6965 | 24 |
| unfiltered | java-api-z | efSearch=100 explicit (findNeighbors) | 0.9979..0.9979 | 10.00 | 0.4709 | 0.5792 | 0.6305 | 24 |
| 50% kept | java-allow | efSearch=100 explicit (findNeighbors with a precomputed allow-list of 49985 RIDs) | 0.9997..0.9997 | 10.00 | 0.8230 | 1.0333 | 1.1231 | 24 |
| 50% kept | sql-filter | efSearch=100 explicit (vectorNeighbors option, filter subquery) | 0.9997..0.9997 | 10.00 | 54.8957 | 129.6939 | 135.6840 | 24 |
| 50% kept | cypher-search-where | no efSearch knob (SEARCH has no option; engine default) | 0.9997..0.9997 | 10.00 | 1.0172 | 1.2657 | 1.3906 | 24 |
| 50% kept | java-allow-z | efSearch=100 explicit (findNeighbors with a precomputed allow-list of 49985 RIDs) | 0.9997..0.9997 | 10.00 | 0.8340 | 1.0474 | 1.1381 | 24 |
| 10% kept | java-allow | efSearch=100 explicit (findNeighbors with a precomputed allow-list of 9969 RIDs) | 0.9999..0.9999 | 10.00 | 4.9380 | 5.5654 | 6.0182 | 24 |
| 10% kept | sql-filter | efSearch=100 explicit (vectorNeighbors option, filter subquery) | 0.9999..0.9999 | 10.00 | 15.8808 | 17.0079 | 18.0954 | 24 |
| 10% kept | cypher-search-where | no efSearch knob (SEARCH has no option; engine default) | 0.9999..0.9999 | 10.00 | 3.4796 | 4.3529 | 4.7721 | 24 |
| 10% kept | java-allow-z | efSearch=100 explicit (findNeighbors with a precomputed allow-list of 9969 RIDs) | 0.9999..0.9999 | 10.00 | 4.9430 | 5.6520 | 6.1379 | 24 |
| 1% kept | java-allow | efSearch=100 explicit (findNeighbors with a precomputed allow-list of 997 RIDs) | 1.0000..1.0000 | 10.00 | 0.4067 | 0.4355 | 0.5308 | 24 |
| 1% kept | sql-filter | efSearch=100 explicit (vectorNeighbors option, filter subquery) | 1.0000..1.0000 | 10.00 | 1.2092 | 1.3007 | 1.4097 | 24 |
| 1% kept | cypher-search-where | no efSearch knob (SEARCH has no option; engine default) | 1.0000..1.0000 | 10.00 | 23.3285 | 26.7576 | 29.1957 | 24 |
| 1% kept | java-allow-z | efSearch=100 explicit (findNeighbors with a precomputed allow-list of 997 RIDs) | 1.0000..1.0000 | 10.00 | 0.4077 | 0.4372 | 0.5258 | 24 |
| 0.1% kept | java-allow | efSearch=100 explicit (findNeighbors with a precomputed allow-list of 119 RIDs) | 1.0000..1.0000 | 10.00 | 0.0400 | 0.0488 | 0.0756 | 24 |
| 0.1% kept | sql-filter | efSearch=100 explicit (vectorNeighbors option, filter subquery) | 1.0000..1.0000 | 10.00 | 0.2167 | 0.3585 | 1.6391 | 24 |
| 0.1% kept | cypher-search-where | no efSearch knob (SEARCH has no option; engine default) | 1.0000..1.0000 | 10.00 | 160.1442 | 241.7854 | 270.4839 | 24 |
| 0.1% kept | java-allow-z | efSearch=100 explicit (findNeighbors with a precomputed allow-list of 119 RIDs) | 1.0000..1.0000 | 10.00 | 0.0402 | 0.0476 | 0.0961 | 24 |

Runs without CHECK ok: 0

## Claims this run may support (generated; only pairs that are evaluable on p50 and not weak; README.md "Claims")

- unfiltered: java-api-default against java-api at p50: ratio 0.995 (95% CI [0.989, 1.013], 21 clean pairs): no difference.
- unfiltered: sql-plain against java-api at p50: ratio 1.153 (95% CI [1.129, 1.162], 21 clean pairs): B slower.
- unfiltered: cypher-search against java-api at p50: ratio 1.165 (95% CI [1.147, 1.18], 21 clean pairs): B slower.
- unfiltered: cypher-querynodes against java-api at p50: ratio 1.132 (95% CI [1.111, 1.151], 21 clean pairs): B slower.
- unfiltered: cypher-search against java-api-default at p50: ratio 1.163 (95% CI [1.149, 1.178], 20 clean pairs): B slower.
- unfiltered: cypher-querynodes against java-api-default at p50: ratio 1.128 (95% CI [1.104, 1.149], 20 clean pairs): B slower.
- unfiltered: cypher-search against sql-plain at p50: ratio 1.019 (95% CI [1.014, 1.038], 21 clean pairs): B slower.
- 50% kept: sql-filter against java-allow at p50: ratio 66.655 (95% CI [66.109, 67.31], 22 clean pairs): B slower.
- 50% kept: cypher-search-where against java-allow at p50: ratio 1.245 (95% CI [1.222, 1.257], 23 clean pairs): B slower.
- 50% kept: cypher-search-where against sql-filter at p50: ratio 0.019 (95% CI [0.018, 0.019], 22 clean pairs): B faster.
- 10% kept: sql-filter against java-allow at p50: ratio 3.202 (95% CI [3.157, 3.276], 22 clean pairs): B slower.
- 10% kept: cypher-search-where against java-allow at p50: ratio 0.71 (95% CI [0.697, 0.717], 20 clean pairs): B faster.
- 10% kept: cypher-search-where against sql-filter at p50: ratio 0.219 (95% CI [0.217, 0.222], 22 clean pairs): B faster.
- 1% kept: sql-filter against java-allow at p50: ratio 2.967 (95% CI [2.933, 3.053], 21 clean pairs): B slower.
- 1% kept: cypher-search-where against java-allow at p50: ratio 57.299 (95% CI [56.685, 59.901], 22 clean pairs): B slower.
- 1% kept: cypher-search-where against sql-filter at p50: ratio 19.315 (95% CI [19.167, 19.513], 22 clean pairs): B slower.
- 0.1% kept: sql-filter against java-allow at p50: ratio 5.197 (95% CI [5.087, 5.469], 21 clean pairs): B slower.
- 0.1% kept: cypher-search-where against java-allow at p50: ratio 3909.846 (95% CI [3749.854, 4148.556], 16 clean pairs): B slower.
- 0.1% kept: cypher-search-where against sql-filter at p50: ratio 735.788 (95% CI [709.835, 768.41], 16 clean pairs): B slower.

**Result: evaluable: every gating figure has n >= 10, no collision and a usable A/A; read the decisions above by the README rule.**

ok
