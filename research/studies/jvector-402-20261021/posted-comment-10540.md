Measured the three jvector variants of this PR on an i9-12900HK host (mini), index build wall time, one fresh process per run, 2 pinned P-cores, ABBA rounds, round 0 dropped, scored with our ab.py (median of per-pair ratios, bootstrap 95% CI; a pair is dropped when its two arms differ by more than 5 C at start or by more than 1 point in throttled share of their own run time). Ratio > 1 means the second arm is slower.

| workload | comparison | clean pairs | median ratio [95% CI] | verdict |
|---|---|---|---|---|
| ArcadeDB LSM_VECTOR build, NONE, 100k x 128-d | 4.0.2, native off (this PR's default) vs jvector 4.0.1 | 19 | 0.988 [0.977, 1.001] | no detectable difference |
| ArcadeDB LSM_VECTOR build, NONE, 100k x 128-d | 4.0.2, native vectorization on vs 4.0.2, native off (this PR's default) | 14 | 1.256 [1.221, 1.286] | B worse by 22 to 29 percent |
| ArcadeDB LSM_VECTOR build, NONE, 100k x 128-d | 4.0.2, native vectorization on vs jvector 4.0.1 | 12 | 1.237 [1.217, 1.269] | B worse by 22 to 27 percent |
| ArcadeDB LSM_VECTOR build, INT8, 100k x 128-d | 4.0.2, native off (this PR's default) vs jvector 4.0.1 | 19 | 1.000 [0.997, 1.010] | no detectable difference |
| ArcadeDB LSM_VECTOR build, INT8, 100k x 128-d | 4.0.2, native vectorization on vs 4.0.2, native off (this PR's default) | 19 | 1.257 [1.249, 1.276] | B worse by 25 to 28 percent |
| ArcadeDB LSM_VECTOR build, INT8, 100k x 128-d | 4.0.2, native vectorization on vs jvector 4.0.1 | 15 | 1.264 [1.250, 1.272] | B worse by 25 to 27 percent |
| jvector alone (GraphIndexBuilder), 100k x 128-d | 4.0.2, native off (this PR's default) vs jvector 4.0.1 | 12 | 1.009 [0.979, 1.063] | no detectable difference |
| jvector alone (GraphIndexBuilder), 100k x 128-d | 4.0.2, native vectorization on vs 4.0.2, native off (this PR's default) | 9 | 1.245 [1.141, 1.301] | B worse by 14 to 30 percent |
| jvector alone (GraphIndexBuilder), 100k x 128-d | 4.0.2, native vectorization on vs jvector 4.0.1 | 6 | n/a | too few clean pairs (need >= 7) |
| LSM_VECTOR, 90k x 768-d | 4.0.2, native off (this PR's default) vs jvector 4.0.1 | 18 | 1.008 [0.999, 1.012] | no detectable difference |
| LSM_VECTOR, 90k x 768-d | 4.0.2, native vectorization on vs 4.0.2, native off (this PR's default) | 7 | 0.986 [0.948, 1.020] | no detectable difference |
| LSM_VECTOR, 90k x 768-d | 4.0.2, native vectorization on vs jvector 4.0.1 | 5 | n/a | too few clean pairs (need >= 7) |
| LSM_VECTOR, 50k x 1536-d | 4.0.2, native off (this PR's default) vs jvector 4.0.1 | 15 | 1.001 [0.998, 1.003] | no detectable difference |
| LSM_VECTOR, 50k x 1536-d | 4.0.2, native vectorization on vs 4.0.2, native off (this PR's default) | 6 | n/a | too few clean pairs (need >= 7) |
| LSM_VECTOR, 50k x 1536-d | 4.0.2, native vectorization on vs jvector 4.0.1 | 2 | n/a | too few clean pairs (need >= 7) |

Reading: with native vectorization on, 4.0.2 builds 22 to 29 percent slower than 4.0.1 or than 4.0.2 with it off at 128 dimensions (ArcadeDB NONE and INT8, and jvector alone 14 to 30 percent), so keeping it off unless configured is the right default. With it off, 4.0.2 is indistinguishable from 4.0.1 in every workload. At 768-d the native-on vs native-off cell has the minimum 7 clean pairs and shows no difference; the other high-dimension cells with native vectorization on kept too few clean pairs to judge: on this mobile CPU the native arm runs hotter and throttles a larger share of its run, which the pair rule drops, so those two cells stay open; we will rerun them on a setup that does not throttle.
