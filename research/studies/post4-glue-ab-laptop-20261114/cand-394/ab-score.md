# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 126 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1:unknown, native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:3a341c507ccf

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_col_lf_to_arrow_100 | target | #394 | 253.7 | 241.2 | 255.9 | 0.907 [0.839, 0.976] | 20 | 0.967 [0.924, 1.010] | WEAK | CI [0.839, 0.976] wider than 0.10 x median 0.907 |
| j_col_lf_to_arrow_100k | target | #394 | 136408.6 | 97986.7 | 133298.6 | 0.717 [0.705, 0.755] | 20 | 0.990 [0.972, 1.025] | IMPROVED |  |
| j_col_lf_to_columns_100 | target | #394 | 187.3 | 169.6 | 245.6 | 0.955 [0.897, 1.189] | 20 | 1.066 [0.962, 1.505] | WEAK | CI [0.897, 1.189] wider than 0.10 x median 0.955; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_lf_to_columns_100k | target | #394 | 131006.4 | 194158.2 | 131758.6 | 1.434 [1.283, 1.628] | 20 | 1.008 [0.945, 1.031] | WEAK | CI [1.283, 1.628] wider than 0.10 x median 1.434 |
| j_col_lf_to_dataframe_100k | target | #394 | 129295.3 | 145481.6 | 128286.9 | 1.116 [1.098, 1.149] | 20 | 1.002 [0.974, 1.028] | REGRESSION |  |
| j_col_li_to_arrow_100 | target | #394 | 410.4 | 401.9 | 410.6 | 1.010 [0.932, 1.289] | 20 | 1.024 [0.927, 1.160] | WEAK | CI [0.932, 1.289] wider than 0.10 x median 1.010; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_arrow_100k | target | #394 | 165975.9 | 112197.8 | 162751.0 | 0.681 [0.621, 0.721] | 20 | 0.982 [0.943, 1.030] | WEAK | CI [0.621, 0.721] wider than 0.10 x median 0.681 |
| j_col_li_to_arrow_100k_bs10k | target | #394 | 145728.2 | 87111.0 | 144535.0 | 0.596 [0.582, 0.625] | 20 | 1.004 [0.972, 1.031] | IMPROVED |  |
| j_col_li_to_columns_100 | target | #394 | 337.9 | 393.3 | 342.7 | 1.156 [0.973, 1.395] | 20 | 1.051 [0.918, 1.115] | WEAK | CI [0.973, 1.395] wider than 0.10 x median 1.156; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_columns_100k | target | #394 | 217978.8 | 219777.5 | 199795.0 | 0.990 [0.832, 1.232] | 20 | 1.051 [0.818, 1.159] | WEAK | CI [0.832, 1.232] wider than 0.10 x median 0.990; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_li_to_columns_100k_bs10k | target | #394 | 142162.9 | 160299.5 | 141938.7 | 1.114 [1.100, 1.150] | 20 | 1.005 [0.963, 1.023] | REGRESSION |  |
| j_col_li_to_dataframe_100k | target | #394 | 141317.4 | 160267.7 | 145272.5 | 1.120 [1.077, 1.137] | 20 | 1.015 [0.978, 1.051] | REGRESSION |  |
| j_col_map_to_arrow_100 | control | #394 | 232.1 | 317.9 | 180.3 | 1.557 [1.198, 1.855] | 20 | 0.928 [0.781, 1.012] | WEAK | CI [1.198, 1.855] wider than 0.10 x median 1.557 |
| j_col_map_to_arrow_100k | control | #394 | 127240.6 | 144848.3 | 127400.7 | 1.144 [1.075, 1.164] | 20 | 1.013 [0.983, 1.042] | SLOWER | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| j_col_map_to_columns_100 | control | #394 | 195.3 | 331.0 | 192.7 | 1.643 [1.307, 2.093] | 20 | 0.935 [0.840, 1.152] | WEAK | CI [1.307, 2.093] wider than 0.10 x median 1.643 |
| j_col_map_to_columns_100k | control | #394 | 123663.7 | 191532.4 | 122741.5 | 1.545 [1.485, 1.697] | 20 | 0.995 [0.964, 1.018] | WEAK | CI [1.485, 1.697] wider than 0.10 x median 1.545 |
| j_col_rid_to_arrow_100 | target | #394 | 592.2 | 425.9 | 585.1 | 0.700 [0.648, 0.841] | 20 | 1.005 [0.899, 1.099] | WEAK | CI [0.648, 0.841] wider than 0.10 x median 0.700; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_arrow_100k | target | #394 | 231943.0 | 106535.8 | 233740.1 | 0.445 [0.435, 0.474] | 20 | 1.014 [0.979, 1.027] | IMPROVED |  |
| j_col_rid_to_columns_100 | target | #394 | 843.4 | 757.4 | 820.5 | 0.912 [0.869, 0.997] | 20 | 0.969 [0.929, 1.022] | WEAK | CI [0.869, 0.997] wider than 0.10 x median 0.912 |
| j_col_rid_to_columns_100k | target | #394 | 283454.8 | 259592.9 | 286190.7 | 0.914 [0.855, 0.963] | 20 | 0.998 [0.947, 1.071] | WEAK | CI [0.855, 0.963] wider than 0.10 x median 0.914; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_col_rid_to_dataframe_100k | target | #394 | 203014.6 | 177009.3 | 203233.4 | 0.881 [0.854, 0.903] | 20 | 0.997 [0.974, 1.028] | IMPROVED |  |
| n_col_lf_to_arrow_100 | target | #394 | 69.918 | 69.651 | 69.701 | 0.997 [0.994, 1.002] | 20 | 0.999 [0.993, 1.001] | SAME |  |
| n_col_lf_to_arrow_100k | target | #394 | 251034.1 | 183948.2 | 250985.1 | 0.731 [0.728, 0.735] | 20 | 0.999 [0.994, 1.007] | IMPROVED |  |
| n_col_lf_to_columns_100 | target | #394 | 39.633 | 39.503 | 39.647 | 0.997 [0.991, 1.001] | 20 | 0.998 [0.986, 1.006] | SAME |  |
| n_col_lf_to_columns_100k | target | #394 | 242497.8 | 247757.2 | 242185.9 | 1.020 [1.011, 1.031] | 20 | 0.999 [0.992, 1.006] | UNRESOLVED |  |
| n_col_lf_to_dataframe_100k | target | #394 | 247337.1 | 249275.8 | 247450.5 | 1.010 [1.004, 1.020] | 20 | 1.003 [0.995, 1.006] | SAME |  |
| n_col_li_to_arrow_100 | target | #394 | 77.896 | 77.690 | 77.613 | 1.000 [0.997, 1.005] | 20 | 0.997 [0.995, 1.000] | SAME |  |
| n_col_li_to_arrow_100k | target | #394 | 270617.6 | 187557.8 | 270391.9 | 0.693 [0.690, 0.697] | 20 | 1.000 [0.994, 1.005] | IMPROVED |  |
| n_col_li_to_arrow_100k_bs10k | target | #394 | 265796.3 | 189841.7 | 265381.4 | 0.717 [0.709, 0.718] | 20 | 0.998 [0.993, 1.005] | IMPROVED |  |
| n_col_li_to_columns_100 | target | #394 | 38.350 | 38.344 | 38.257 | 1.003 [0.997, 1.006] | 20 | 0.999 [0.992, 1.004] | SAME |  |
| n_col_li_to_columns_100k | target | #394 | 253297.0 | 258805.6 | 253040.4 | 1.022 [1.008, 1.032] | 20 | 0.999 [0.994, 1.013] | UNRESOLVED |  |
| n_col_li_to_columns_100k_bs10k | target | #394 | 249788.5 | 254700.3 | 248986.7 | 1.022 [1.010, 1.034] | 20 | 1.001 [0.981, 1.008] | UNRESOLVED |  |
| n_col_li_to_dataframe_100k | target | #394 | 255752.3 | 259882.4 | 256780.2 | 1.014 [1.006, 1.024] | 20 | 1.001 [0.995, 1.013] | SAME |  |
| n_col_map_to_arrow_100 | control | #394 | 68.432 | 67.855 | 68.423 | 0.994 [0.987, 0.997] | 20 | 1.000 [0.996, 1.006] | SAME | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_col_map_to_arrow_100k | control | #394 | 239455.2 | 232267.8 | 242087.1 | 0.963 [0.956, 0.982] | 20 | 1.018 [0.995, 1.038] | UNRESOLVED | CONTROL-DRIFT: B/A CI excludes 1.00 (reported, voids nothing) |
| n_col_map_to_columns_100 | control | #394 | 38.445 | 38.277 | 38.191 | 0.997 [0.991, 1.005] | 20 | 0.993 [0.991, 1.000] | SAME |  |
| n_col_map_to_columns_100k | control | #394 | 232029.7 | 231869.9 | 230637.3 | 0.985 [0.954, 1.022] | 20 | 0.988 [0.975, 1.008] | UNRESOLVED |  |
| n_col_rid_to_arrow_100 | target | #394 | 71.435 | 71.463 | 71.383 | 1.000 [0.996, 1.004] | 20 | 1.001 [0.997, 1.004] | SAME |  |
| n_col_rid_to_arrow_100k | target | #394 | 237492.2 | 169839.2 | 238846.7 | 0.718 [0.710, 0.719] | 20 | 0.999 [0.997, 1.006] | IMPROVED |  |
| n_col_rid_to_columns_100 | target | #394 | 37.973 | 38.312 | 37.998 | 1.009 [1.005, 1.013] | 20 | 1.000 [0.996, 1.004] | SAME |  |
| n_col_rid_to_columns_100k | target | #394 | 224718.2 | 204849.2 | 225455.5 | 0.912 [0.906, 0.917] | 20 | 0.999 [0.996, 1.006] | IMPROVED |  |
| n_col_rid_to_dataframe_100k | target | #394 | 252629.2 | 218959.4 | 252822.4 | 0.866 [0.860, 0.871] | 20 | 1.000 [0.994, 1.005] | IMPROVED |  |

## Parity (decoded values and stored values, A and Z against B; the digest is of the text in the run files)

| figure | A and Z | B |
|---|---|---|
| j_col_lf_to_arrow_100 | ok d2c8ddd01bd584f9 | ok d2c8ddd01bd584f9 |
| j_col_lf_to_arrow_100k | ok 4729e1ee296b2564 | ok 4729e1ee296b2564 |
| j_col_lf_to_columns_100 | ok ada6f75d8b820279 | ok ada6f75d8b820279 |
| j_col_lf_to_columns_100k | ok d911d5250a799880 | ok d911d5250a799880 |
| j_col_lf_to_dataframe_100k | ok 3650afb27f73ac89 | ok 3650afb27f73ac89 |
| j_col_li_to_arrow_100 | ok 79c8efacaf7cab72 | ok 79c8efacaf7cab72 |
| j_col_li_to_arrow_100k | ok 3f3b85cb5efd8e73 | ok 3f3b85cb5efd8e73 |
| j_col_li_to_arrow_100k_bs10k | ok 3f3b85cb5efd8e73 | ok 3f3b85cb5efd8e73 |
| j_col_li_to_columns_100 | ok a20a5a31299dbded | ok a20a5a31299dbded |
| j_col_li_to_columns_100k | ok bbe065d6a117535b | ok bbe065d6a117535b |
| j_col_li_to_columns_100k_bs10k | ok bbe065d6a117535b | ok bbe065d6a117535b |
| j_col_li_to_dataframe_100k | ok 5e174aefe182fdd6 | ok 5e174aefe182fdd6 |
| j_col_map_to_arrow_100 | ok b15614edc670ab32 | ok b15614edc670ab32 |
| j_col_map_to_arrow_100k | ok e84a7f9e70252938 | ok e84a7f9e70252938 |
| j_col_map_to_columns_100 | ok b68d79eba5419a03 | ok b68d79eba5419a03 |
| j_col_map_to_columns_100k | ok 6e7ac80f85c32635 | ok 6e7ac80f85c32635 |
| j_col_rid_to_arrow_100 | ok 264021bae91359e5 | ok 264021bae91359e5 |
| j_col_rid_to_arrow_100k | ok b5f51efb9a6b8ee6 | ok b5f51efb9a6b8ee6 |
| j_col_rid_to_columns_100 | ok 67f88dbeb72c45d0 | ok 67f88dbeb72c45d0 |
| j_col_rid_to_columns_100k | ok 4d2e58ac04d1ac40 | ok 4d2e58ac04d1ac40 |
| j_col_rid_to_dataframe_100k | ok 1d749b9ef33f6c52 | ok 1d749b9ef33f6c52 |
| n_col_lf_to_arrow_100 | ok d2c8ddd01bd584f9 | ok d2c8ddd01bd584f9 |
| n_col_lf_to_arrow_100k | ok 4729e1ee296b2564 | ok 4729e1ee296b2564 |
| n_col_lf_to_columns_100 | ok ada6f75d8b820279 | ok ada6f75d8b820279 |
| n_col_lf_to_columns_100k | ok d911d5250a799880 | ok d911d5250a799880 |
| n_col_lf_to_dataframe_100k | ok 3650afb27f73ac89 | ok 3650afb27f73ac89 |
| n_col_li_to_arrow_100 | ok 79c8efacaf7cab72 | ok 79c8efacaf7cab72 |
| n_col_li_to_arrow_100k | ok 3f3b85cb5efd8e73 | ok 3f3b85cb5efd8e73 |
| n_col_li_to_arrow_100k_bs10k | ok 3f3b85cb5efd8e73 | ok 3f3b85cb5efd8e73 |
| n_col_li_to_columns_100 | ok a20a5a31299dbded | ok a20a5a31299dbded |
| n_col_li_to_columns_100k | ok bbe065d6a117535b | ok bbe065d6a117535b |
| n_col_li_to_columns_100k_bs10k | ok bbe065d6a117535b | ok bbe065d6a117535b |
| n_col_li_to_dataframe_100k | ok 5e174aefe182fdd6 | ok 5e174aefe182fdd6 |
| n_col_map_to_arrow_100 | ok b15614edc670ab32 | ok b15614edc670ab32 |
| n_col_map_to_arrow_100k | ok e84a7f9e70252938 | ok e84a7f9e70252938 |
| n_col_map_to_columns_100 | ok b68d79eba5419a03 | ok b68d79eba5419a03 |
| n_col_map_to_columns_100k | ok 6e7ac80f85c32635 | ok 6e7ac80f85c32635 |
| n_col_rid_to_arrow_100 | ok 264021bae91359e5 | ok 264021bae91359e5 |
| n_col_rid_to_arrow_100k | ok b5f51efb9a6b8ee6 | ok b5f51efb9a6b8ee6 |
| n_col_rid_to_columns_100 | ok 081731e2f3b751d6 | ok 081731e2f3b751d6 |
| n_col_rid_to_columns_100k | ok 98869cfb969fe4a1 | ok 98869cfb969fe4a1 |
| n_col_rid_to_dataframe_100k | ok fd0167605dad9313 | ok fd0167605dad9313 |

## Claims by PR (an improvement may be claimed only on a figure named IMPROVED; nothing here is about the paper's cells)

| PR | IMPROVED (claim allowed) | not IMPROVED (no claim) |
|---|---|---|
| #394 | n_col_rid_to_columns_100k, n_col_rid_to_arrow_100k, n_col_li_to_arrow_100k, n_col_lf_to_arrow_100k, n_col_rid_to_dataframe_100k, n_col_li_to_arrow_100k_bs10k, j_col_rid_to_arrow_100k, j_col_lf_to_arrow_100k, j_col_rid_to_dataframe_100k, j_col_li_to_arrow_100k_bs10k | n_col_rid_to_columns_100 (SAME), n_col_rid_to_arrow_100 (SAME), n_col_li_to_columns_100 (SAME), n_col_li_to_arrow_100 (SAME), n_col_li_to_columns_100k (UNRESOLVED), n_col_lf_to_columns_100 (SAME), n_col_lf_to_arrow_100 (SAME), n_col_lf_to_columns_100k (UNRESOLVED), n_col_li_to_dataframe_100k (SAME), n_col_lf_to_dataframe_100k (SAME), n_col_li_to_columns_100k_bs10k (UNRESOLVED), j_col_rid_to_columns_100 (WEAK), j_col_rid_to_arrow_100 (WEAK), j_col_rid_to_columns_100k (WEAK), j_col_li_to_columns_100 (WEAK), j_col_li_to_arrow_100 (WEAK), j_col_li_to_columns_100k (WEAK), j_col_li_to_arrow_100k (WEAK), j_col_lf_to_columns_100 (WEAK), j_col_lf_to_arrow_100 (WEAK), j_col_lf_to_columns_100k (WEAK), j_col_li_to_dataframe_100k (REGRESSION), j_col_lf_to_dataframe_100k (REGRESSION), j_col_li_to_columns_100k_bs10k (REGRESSION) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| j_col_lf_to_arrow_100 | 732.8 | 611.1 | 0.881 [0.799, 0.908] | 646.5 | 530.2 | 0.866 [0.774, 0.951] | 143.4 | 20.5 |
| j_col_lf_to_arrow_100k | 755.2 | 672.6 | 0.888 [0.826, 0.927] | 674.3 | 591.7 | 0.875 [0.805, 0.919] | 899754.7 | 28016640.0 |
| j_col_lf_to_columns_100 | 721.0 | 598.3 | 0.872 [0.764, 0.959] | 638.7 | 517.5 | 0.858 [0.737, 0.955] | -3338.2 | 6.8 |
| j_col_lf_to_columns_100k | 767.4 | 628.1 | 0.862 [0.808, 0.911] | 673.4 | 532.6 | 0.784 [0.666, 0.877] | 3925333.3 | 21807786.7 |
| j_col_lf_to_dataframe_100k | 961.8 | 825.8 | 0.858 [0.848, 0.902] | 867.9 | 736.0 | 0.849 [0.834, 0.893] | 1204224.0 | 4356096.0 |
| j_col_li_to_arrow_100 | 596.0 | 588.5 | 0.962 [0.883, 1.003] | 461.8 | 392.9 | 0.838 [0.770, 0.975] | 157.0 | -312982.2 |
| j_col_li_to_arrow_100k | 715.3 | 635.9 | 0.915 [0.851, 1.014] | 634.4 | 505.5 | 0.850 [0.714, 0.976] | 32116053.3 | 14430208.0 |
| j_col_li_to_arrow_100k_bs10k | 956.8 | 831.7 | 0.873 [0.845, 0.909] | 873.8 | 749.5 | 0.862 [0.831, 0.901] | 917504.0 | 0.0 |
| j_col_li_to_columns_100 | 594.7 | 585.2 | 0.969 [0.894, 0.996] | 513.6 | 504.7 | 0.964 [0.881, 0.996] | 27.3 | 170.7 |
| j_col_li_to_columns_100k | 636.4 | 621.3 | 0.973 [0.881, 1.007] | 529.7 | 524.8 | 1.006 [0.903, 1.055] | 17851733.3 | 64623274.7 |
| j_col_li_to_columns_100k_bs10k | 979.5 | 865.0 | 0.888 [0.857, 0.922] | 880.6 | 776.5 | 0.885 [0.854, 0.926] | 4587520.0 | 9256960.0 |
| j_col_li_to_dataframe_100k | 965.0 | 811.7 | 0.834 [0.813, 0.885] | 860.1 | 712.7 | 0.821 [0.798, 0.877] | 5671594.7 | 7148202.7 |
| j_col_map_to_arrow_100 | 766.5 | 688.9 | 0.888 [0.830, 0.935] | 685.3 | 562.8 | 0.791 [0.510, 0.864] | 150.2 | 41.0 |
| j_col_map_to_arrow_100k | 850.4 | 734.8 | 0.875 [0.834, 0.886] | 769.0 | 653.8 | 0.861 [0.817, 0.874] | 173397.3 | 45732522.7 |
| j_col_map_to_columns_100 | 755.8 | 676.8 | 0.893 [0.830, 0.928] | 674.9 | 592.3 | 0.882 [0.804, 0.922] | 68.3 | 0.0 |
| j_col_map_to_columns_100k | 843.1 | 654.4 | 0.789 [0.737, 0.861] | 746.8 | 522.2 | 0.680 [0.638, 0.709] | 4873557.3 | -11670186.7 |
| j_col_rid_to_arrow_100 | 353.0 | 345.2 | 0.991 [0.958, 1.009] | 268.9 | 264.8 | 0.993 [0.958, 1.013] | 23313.1 | 8949.8 |
| j_col_rid_to_arrow_100k | 591.8 | 580.9 | 0.971 [0.919, 1.008] | 511.2 | 500.3 | 0.966 [0.907, 1.009] | 3422208.0 | 23377920.0 |
| j_col_rid_to_columns_100 | 372.7 | 350.5 | 0.993 [0.795, 1.122] | 296.7 | 245.7 | 0.985 [0.851, 1.094] | 120756.9 | 35177.8 |
| j_col_rid_to_columns_100k | 550.0 | 468.1 | 0.953 [0.868, 1.000] | 468.9 | 332.9 | 0.914 [0.782, 0.928] | 57248426.7 | 12706474.7 |
| j_col_rid_to_dataframe_100k | 854.7 | 757.1 | 0.854 [0.831, 0.897] | 773.3 | 675.7 | 0.839 [0.815, 0.886] | 0.0 | 5461.3 |
| n_col_lf_to_arrow_100 | 253.4 | 255.3 | 1.008 [1.004, 1.011] | 147.3 | 148.9 | 1.011 [1.008, 1.019] | 54.6 | 157.0 |
| n_col_lf_to_arrow_100k | 273.7 | 268.1 | 0.978 [0.976, 0.982] | 165.6 | 159.5 | 0.961 [0.955, 0.968] | 1353045.3 | -301056.0 |
| n_col_lf_to_columns_100 | 259.7 | 258.1 | 1.002 [0.991, 1.008] | 148.2 | 150.0 | 1.014 [1.007, 1.020] | -22582.6 | -1966.1 |
| n_col_lf_to_columns_100k | 287.0 | 288.6 | 1.007 [1.002, 1.008] | 169.5 | 174.5 | 1.031 [1.019, 1.066] | 3500032.0 | 6241621.3 |
| n_col_lf_to_dataframe_100k | 295.3 | 300.6 | 1.016 [1.006, 1.029] | 174.2 | 182.6 | 1.044 [1.029, 1.073] | 2714965.3 | 5074944.0 |
| n_col_li_to_arrow_100 | 265.9 | 266.6 | 0.996 [0.994, 1.012] | 159.1 | 160.5 | 0.999 [0.995, 1.025] | -3454.3 | -5188.3 |
| n_col_li_to_arrow_100k | 268.9 | 268.9 | 1.000 [0.990, 1.003] | 162.3 | 157.8 | 0.982 [0.958, 0.990] | 623274.7 | 1054037.3 |
| n_col_li_to_arrow_100k_bs10k | 278.7 | 287.9 | 1.031 [1.025, 1.045] | 169.6 | 178.1 | 1.051 [1.034, 1.080] | 957781.3 | 1353045.3 |
| n_col_li_to_columns_100 | 268.1 | 273.9 | 1.015 [1.004, 1.033] | 159.8 | 162.0 | 1.006 [1.000, 1.029] | -5884.6 | -27989.3 |
| n_col_li_to_columns_100k | 304.5 | 308.0 | 1.013 [1.005, 1.018] | 182.6 | 189.7 | 1.042 [1.032, 1.063] | 7305898.7 | 10332842.7 |
| n_col_li_to_columns_100k_bs10k | 313.4 | 315.1 | 1.005 [0.998, 1.017] | 191.5 | 200.2 | 1.047 [1.038, 1.069] | 6043648.0 | 10554709.3 |
| n_col_li_to_dataframe_100k | 314.2 | 318.6 | 1.012 [1.000, 1.026] | 188.8 | 200.9 | 1.058 [1.045, 1.083] | 6819157.3 | 8800938.7 |
| n_col_map_to_arrow_100 | 258.2 | 262.5 | 1.014 [1.008, 1.018] | 152.7 | 155.9 | 1.018 [1.007, 1.027] | 1891.0 | 47.8 |
| n_col_map_to_arrow_100k | 280.5 | 287.0 | 1.021 [1.012, 1.039] | 168.4 | 173.3 | 1.027 [1.006, 1.054] | 83968.0 | -123562.7 |
| n_col_map_to_columns_100 | 265.6 | 266.8 | 1.006 [1.001, 1.017] | 153.2 | 157.3 | 1.027 [1.011, 1.035] | -29184.0 | -12103.7 |
| n_col_map_to_columns_100k | 302.6 | 307.6 | 1.015 [1.004, 1.032] | 177.5 | 186.5 | 1.045 [1.012, 1.061] | 5402624.0 | 7936682.7 |
| n_col_rid_to_arrow_100 | 270.8 | 271.1 | 1.001 [1.001, 1.001] | 159.9 | 159.9 | 1.000 [1.000, 1.000] | -24357.5 | -24343.9 |
| n_col_rid_to_arrow_100k | 283.3 | 283.9 | 1.001 [0.993, 1.004] | 164.2 | 169.9 | 1.027 [1.017, 1.037] | -5839530.7 | -3122517.3 |
| n_col_rid_to_columns_100 | 178.6 | 180.8 | 1.006 [1.000, 1.013] | 104.4 | 106.3 | 1.006 [0.997, 1.018] | -3427.0 | -3427.0 |
| n_col_rid_to_columns_100k | 279.1 | 284.4 | 1.019 [1.017, 1.021] | 168.6 | 172.1 | 1.020 [1.014, 1.026] | 2016597.3 | 2640554.7 |
| n_col_rid_to_dataframe_100k | 289.9 | 297.6 | 1.025 [1.014, 1.037] | 178.6 | 183.6 | 1.028 [1.018, 1.057] | 995328.0 | 1096362.7 |

## Summary

IMPROVED 10, FASTER 0, SAME 10, UNRESOLVED 5, REGRESSION 3, SLOWER 1, PARITY-FAIL 0, PATH-FAIL 0, BUILD-SUSPECT 0, WEAK 13, INVALID 0, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (j_col_lf_to_arrow_100, j_col_lf_to_columns_100, j_col_lf_to_columns_100k, j_col_lf_to_dataframe_100k, j_col_li_to_arrow_100, j_col_li_to_arrow_100k, j_col_li_to_columns_100, j_col_li_to_columns_100k, j_col_li_to_columns_100k_bs10k, j_col_li_to_dataframe_100k, j_col_rid_to_arrow_100, j_col_rid_to_columns_100, j_col_rid_to_columns_100k) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: drift reported on j_col_map_to_arrow_100k, n_col_map_to_arrow_100, n_col_map_to_arrow_100k (voids nothing)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (10 item(s); first: j_col_lf_to_arrow_100: WEAK CI [0.839, 0.976] wider than 0.10 x median 0.907; j_col_lf_to_columns_100: WEAK CI [0.897, 1.189] wider than 0.10 x median 0.955; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_lf_to_columns_100k: WEAK CI [1.283, 1.628] wider than 0.10 x median 1.434; j_col_li_to_arrow_100: WEAK CI [0.932, 1.289] wider than 0.10 x median 1.010; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_col_li_to_arrow_100k: WEAK CI [0.621, 0.721] wider than 0.10 x median 0.681), not reportable until rerun.**
WEAK 10
