# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 189 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1:unknown

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_l1_crud_delete | guard | GUARD | 207.1 | 199.4 | 203.5 | 0.993 [0.849, 1.160] | 17 | 1.007 [0.889, 1.145] | WEAK | CI [0.849, 1.160] wider than 0.10 x median 0.993; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_insert | guard | GUARD | 83.066 | 92.239 | 90.062 | 1.042 [0.959, 1.277] | 17 | 1.053 [0.913, 1.109] | WEAK | CI [0.959, 1.277] wider than 0.10 x median 1.042; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_read | guard | GUARD | 29.525 | 29.699 | 30.301 | 1.032 [0.960, 1.067] | 17 | 1.015 [0.959, 1.131] | WEAK | CI [0.960, 1.067] wider than 0.10 x median 1.032; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_update | guard | GUARD | 88.109 | 95.115 | 94.603 | 1.097 [0.744, 1.275] | 17 | 0.979 [0.846, 1.196] | WEAK | CI [0.744, 1.275] wider than 0.10 x median 1.097; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_li_load | guard | GUARD | 6.054 | 5.933 | 5.995 | 0.975 [0.917, 1.036] | 17 | 0.995 [0.938, 1.044] | WEAK | CI [0.917, 1.036] wider than 0.10 x median 0.975; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_new_order | guard | GUARD | 350.9 | 350.8 | 349.3 | 0.995 [0.924, 1.102] | 17 | 1.016 [0.975, 1.081] | WEAK | CI [0.924, 1.102] wider than 0.10 x median 0.995; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_part_load | guard | GUARD | 11.102 | 10.955 | 10.995 | 1.000 [0.928, 1.054] | 17 | 0.995 [0.970, 1.024] | WEAK | CI [0.928, 1.054] wider than 0.10 x median 1.000 |
| j_l1_payment | guard | GUARD | 182.3 | 194.6 | 184.6 | 1.044 [0.936, 1.115] | 17 | 0.987 [0.927, 1.100] | WEAK | CI [0.936, 1.115] wider than 0.10 x median 1.044; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_create_vertices | guard | GUARD | 22.945 | 22.709 | 23.232 | 0.985 [0.862, 1.159] | 18 | 1.020 [0.884, 1.163] | WEAK | CI [0.862, 1.159] wider than 0.10 x median 0.985; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_delete | guard | GUARD | 638.1 | 650.9 | 651.1 | 0.995 [0.941, 1.073] | 18 | 1.047 [0.959, 1.100] | WEAK | CI [0.941, 1.073] wider than 0.10 x median 0.995; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_load_total | guard | GUARD | 7.128 | 7.210 | 6.847 | 1.008 [0.946, 1.087] | 18 | 0.989 [0.899, 1.062] | WEAK | CI [0.946, 1.087] wider than 0.10 x median 1.008; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_new_edges | guard | GUARD | 2.587 | 2.544 | 2.486 | 1.019 [0.907, 1.128] | 18 | 0.976 [0.895, 1.027] | WEAK | CI [0.907, 1.128] wider than 0.10 x median 1.019; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_hop1 | guard | GUARD | 162.8 | 168.8 | 147.5 | 0.992 [0.895, 1.342] | 18 | 0.926 [0.876, 0.978] | WEAK | CI [0.895, 1.342] wider than 0.10 x median 0.992; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_point | guard | GUARD | 78.980 | 62.550 | 54.446 | 0.824 [0.629, 1.021] | 18 | 0.790 [0.650, 1.037] | WEAK | CI [0.629, 1.021] wider than 0.10 x median 0.824; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_update | guard | GUARD | 145.5 | 158.7 | 154.9 | 0.993 [0.940, 1.154] | 18 | 1.023 [0.911, 1.149] | WEAK | CI [0.940, 1.154] wider than 0.10 x median 0.993; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_write | guard | GUARD | 724.1 | 692.6 | 659.6 | 0.946 [0.854, 1.030] | 18 | 0.963 [0.874, 1.021] | WEAK | CI [0.854, 1.030] wider than 0.10 x median 0.946; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_ctl_get_100k | control | control of #395 | 5.236 | 5.241 | 5.276 | 0.996 [0.984, 1.008] | 18 | 1.002 [0.984, 1.008] | SAME |  |
| j_rid_doc_1 | target | #395 | 9.708 | 6.927 | 9.842 | 0.715 [0.707, 0.726] | 18 | 1.009 [0.984, 1.037] | IMPROVED |  |
| j_rid_doc_100 | target | #395 | 7.058 | 4.550 | 7.096 | 0.644 [0.619, 0.661] | 18 | 1.005 [0.990, 1.022] | IMPROVED |  |
| j_rid_doc_100k | target | #395 | 7.071 | 4.380 | 7.104 | 0.616 [0.610, 0.622] | 18 | 1.007 [0.979, 1.013] | IMPROVED |  |
| j_rid_docobj_100k | target | #395 | 1.567 | 2.558 | 1.597 | 1.626 [1.612, 1.667] | 18 | 1.015 [0.983, 1.033] | REGRESSION |  |
| j_rid_edge_1 | target | #395 | 11.730 | 9.049 | 11.759 | 0.785 [0.735, 0.806] | 18 | 0.998 [0.961, 1.013] | IMPROVED |  |
| j_rid_edge_100 | target | #395 | 7.121 | 4.381 | 7.126 | 0.615 [0.605, 0.623] | 18 | 1.004 [0.986, 1.012] | IMPROVED |  |
| j_rid_edge_100k | target | #395 | 7.135 | 4.412 | 7.217 | 0.620 [0.613, 0.627] | 18 | 1.014 [1.000, 1.029] | IMPROVED |  |
| j_rid_edge_get_100k | target | #395 | 6.503 | 4.751 | 6.417 | 0.734 [0.723, 0.748] | 18 | 0.981 [0.959, 0.997] | IMPROVED |  |
| j_rid_element_get_100k | target | #395 | 6.928 | 5.201 | 6.829 | 0.756 [0.743, 0.763] | 18 | 0.986 [0.979, 0.994] | IMPROVED |  |
| j_rid_vertex_1 | target | #395 | 14.041 | 12.341 | 15.745 | 0.889 [0.834, 1.040] | 18 | 1.084 [0.926, 1.298] | WEAK | CI [0.834, 1.040] wider than 0.10 x median 0.889; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_vertex_100 | target | #395 | 7.486 | 4.935 | 7.460 | 0.643 [0.628, 0.673] | 18 | 1.007 [0.971, 1.051] | IMPROVED |  |
| j_rid_vertex_100k | target | #395 | 7.051 | 4.352 | 7.025 | 0.614 [0.604, 0.624] | 18 | 0.993 [0.981, 1.004] | IMPROVED |  |
| j_rid_vertex_get_100k | target | #395 | 6.348 | 4.658 | 6.415 | 0.729 [0.722, 0.741] | 18 | 1.006 [0.991, 1.029] | IMPROVED |  |

## Parity (decoded values and stored values, A and Z against B; the digest is of the text in the run files)

| figure | A and Z | B |
|---|---|---|
| j_l1_crud_delete | ok 03a9b09b35d993ff | ok 03a9b09b35d993ff |
| j_l1_crud_insert | ok 8db4ea5a5a19b716 | ok 8db4ea5a5a19b716 |
| j_l1_crud_read | ok e5b5f950ce1740d9 | ok e5b5f950ce1740d9 |
| j_l1_crud_update | ok c81e1bede7aa3878 | ok c81e1bede7aa3878 |
| j_l1_li_load | ok 9344b64b27d9540b | ok 9344b64b27d9540b |
| j_l1_new_order | ok 9c208ad8b8ae07a6 | ok 9c208ad8b8ae07a6 |
| j_l1_part_load | ok 7aed1e90f39e2e99 | ok 7aed1e90f39e2e99 |
| j_l1_payment | ok 8f2b47e5ebacb279 | ok 8f2b47e5ebacb279 |
| j_l2_create_vertices | ok 78c9d05449b3c59d | ok 78c9d05449b3c59d |
| j_l2_delete | ok 440d7f9e98bf9293 | ok 440d7f9e98bf9293 |
| j_l2_load_total | ok 2c9607d8806f1d91 | ok 2c9607d8806f1d91 |
| j_l2_new_edges | ok b136347f09ff3467 | ok b136347f09ff3467 |
| j_l2_read_hop1 | ok 5a1674acb262f56b | ok 5a1674acb262f56b |
| j_l2_read_point | ok 5a1674acb262f56b | ok 5a1674acb262f56b |
| j_l2_update | ok 8601a040e67faf9a | ok 8601a040e67faf9a |
| j_l2_write | ok 5910b0e883a62dcb | ok 5910b0e883a62dcb |
| j_rid_ctl_get_100k | ok 1dba8a6507ef706c | ok 1dba8a6507ef706c |
| j_rid_doc_1 | ok 70c5a9f41eef1c28 | ok 70c5a9f41eef1c28 |
| j_rid_doc_100 | ok c032f7595ebf746b | ok c032f7595ebf746b |
| j_rid_doc_100k | ok 86f6f7f74b23ae3f | ok 86f6f7f74b23ae3f |
| j_rid_docobj_100k | ok 0a5167b52bdee26c | ok 0a5167b52bdee26c |
| j_rid_edge_1 | ok 70c5a9f41eef1c28 | ok 70c5a9f41eef1c28 |
| j_rid_edge_100 | ok c032f7595ebf746b | ok c032f7595ebf746b |
| j_rid_edge_100k | ok 86f6f7f74b23ae3f | ok 86f6f7f74b23ae3f |
| j_rid_edge_get_100k | ok da365559d2bd409c | ok da365559d2bd409c |
| j_rid_element_get_100k | ok dbb6a175f75d1b28 | ok dbb6a175f75d1b28 |
| j_rid_vertex_1 | ok 70c5a9f41eef1c28 | ok 70c5a9f41eef1c28 |
| j_rid_vertex_100 | ok c032f7595ebf746b | ok c032f7595ebf746b |
| j_rid_vertex_100k | ok 86f6f7f74b23ae3f | ok 86f6f7f74b23ae3f |
| j_rid_vertex_get_100k | ok a8408ff1756619b4 | ok a8408ff1756619b4 |

## Claims by PR (an improvement may be claimed only on a figure named IMPROVED; nothing here is about the paper's cells)

| PR | IMPROVED (claim allowed) | not IMPROVED (no claim) |
|---|---|---|
| #395 | j_rid_vertex_100, j_rid_vertex_100k, j_rid_edge_1, j_rid_edge_100, j_rid_edge_100k, j_rid_doc_1, j_rid_doc_100, j_rid_doc_100k, j_rid_vertex_get_100k, j_rid_edge_get_100k, j_rid_element_get_100k | j_rid_vertex_1 (WEAK), j_rid_docobj_100k (REGRESSION) |
| GUARD | - | j_l1_part_load (WEAK), j_l1_li_load (WEAK), j_l1_new_order (WEAK), j_l1_payment (WEAK), j_l1_crud_insert (WEAK), j_l1_crud_update (WEAK), j_l1_crud_delete (WEAK), j_l1_crud_read (WEAK), j_l2_create_vertices (WEAK), j_l2_new_edges (WEAK), j_l2_load_total (WEAK), j_l2_write (WEAK), j_l2_update (WEAK), j_l2_delete (WEAK), j_l2_read_point (WEAK), j_l2_read_hop1 (WEAK) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| j_l1_crud_delete | 473.1 | 508.3 | 1.037 [0.907, 1.225] | 385.9 | 340.2 | 1.016 [0.832, 1.140] | 941.1 | 74.8 |
| j_l1_crud_insert | 495.3 | 493.4 | 1.056 [0.841, 1.114] | 337.8 | 341.8 | 1.005 [0.887, 1.125] | 55.3 | 43.0 |
| j_l1_crud_read | 387.1 | 392.1 | 1.005 [0.898, 1.114] | 340.6 | 338.5 | 0.968 [0.863, 1.100] | 5.1 | 1.0 |
| j_l1_crud_update | 458.4 | 424.2 | 0.901 [0.788, 1.124] | 339.7 | 336.9 | 0.999 [0.888, 1.136] | 33.8 | 42.0 |
| j_l1_li_load | 503.4 | 519.9 | 0.980 [0.939, 1.068] | 446.6 | 426.0 | 0.937 [0.810, 1.096] | 583.8 | 343.1 |
| j_l1_new_order | 534.9 | 560.9 | 1.027 [0.952, 1.242] | 378.2 | 429.1 | 1.165 [0.958, 1.409] | -38208.5 | -16624.6 |
| j_l1_part_load | 406.7 | 406.4 | 1.035 [0.852, 1.127] | 327.0 | 356.7 | 1.035 [0.874, 1.447] | 1067.6 | 1207.7 |
| j_l1_payment | 507.5 | 568.2 | 1.030 [0.867, 1.399] | 445.5 | 459.7 | 0.925 [0.831, 1.180] | 504.8 | 363.5 |
| j_l2_create_vertices | 269.3 | 270.1 | 1.030 [0.960, 1.067] | 220.5 | 222.9 | 1.037 [0.951, 1.081] | 3485.5 | 5257.0 |
| j_l2_delete | 696.5 | 647.1 | 0.850 [0.689, 1.049] | 624.9 | 580.4 | 0.840 [0.667, 1.215] | 46829.6 | 70514.7 |
| j_l2_load_total | 446.7 | 453.5 | 1.025 [0.976, 1.080] | 386.0 | 392.0 | 1.027 [0.916, 1.079] | 587.5 | 689.2 |
| j_l2_new_edges | 332.5 | 345.2 | 1.056 [0.938, 1.101] | 286.3 | 299.0 | 1.065 [0.928, 1.118] | 819.1 | 593.3 |
| j_l2_read_hop1 | 627.0 | 578.8 | 0.886 [0.693, 1.236] | 580.8 | 409.5 | 0.879 [0.578, 1.036] | 1052.7 | 909.3 |
| j_l2_read_point | 655.9 | 597.9 | 0.902 [0.685, 1.269] | 574.1 | 551.5 | 0.870 [0.666, 1.422] | 319.5 | 286.7 |
| j_l2_update | 606.3 | 455.4 | 0.980 [0.551, 1.251] | 364.8 | 368.4 | 0.978 [0.761, 1.248] | 526.3 | 659.5 |
| j_l2_write | 683.2 | 565.1 | 0.821 [0.673, 1.250] | 494.7 | 449.8 | 0.992 [0.643, 1.309] | 72560.6 | 23183.4 |
| j_rid_ctl_get_100k | 819.7 | 736.1 | 0.999 [0.779, 1.174] | 773.6 | 620.7 | 1.004 [0.781, 1.184] | 0.0 | 0.1 |
| j_rid_doc_1 | 558.3 | 557.9 | 1.001 [0.954, 1.025] | 512.0 | 511.5 | 1.001 [0.950, 1.028] | 8.9 | 6.1 |
| j_rid_doc_100 | 570.4 | 564.2 | 0.991 [0.964, 1.010] | 524.1 | 518.1 | 0.990 [0.960, 1.011] | 0.5 | 1.4 |
| j_rid_doc_100k | 580.2 | 567.0 | 0.986 [0.949, 1.004] | 533.6 | 520.6 | 0.985 [0.945, 1.004] | 0.4 | 0.1 |
| j_rid_docobj_100k | 784.1 | 709.0 | 1.005 [0.770, 1.233] | 737.1 | 661.6 | 1.004 [0.760, 1.248] | -2.6 | -2.4 |
| j_rid_edge_1 | 557.6 | 543.1 | 0.967 [0.774, 1.000] | 511.2 | 496.7 | 0.964 [0.759, 1.000] | 19.8 | 14.3 |
| j_rid_edge_100 | 555.3 | 552.7 | 0.973 [0.956, 0.995] | 509.2 | 506.5 | 0.971 [0.953, 0.994] | 1.4 | 0.3 |
| j_rid_edge_100k | 558.3 | 557.9 | 1.000 [0.954, 1.026] | 511.9 | 511.5 | 1.000 [0.950, 1.028] | 1.7 | 9.3 |
| j_rid_edge_get_100k | 677.5 | 656.6 | 1.075 [0.734, 1.355] | 628.7 | 607.4 | 1.082 [0.720, 1.386] | 11.8 | 10.2 |
| j_rid_element_get_100k | 773.2 | 672.5 | 1.018 [0.713, 1.323] | 724.0 | 622.6 | 1.020 [0.699, 1.348] | 7.4 | 5.9 |
| j_rid_vertex_1 | 740.7 | 703.7 | 0.900 [0.808, 1.037] | 694.3 | 657.5 | 0.848 [0.770, 0.967] | 286.7 | 636.9 |
| j_rid_vertex_100 | 561.7 | 538.3 | 0.966 [0.920, 1.020] | 510.1 | 489.9 | 0.969 [0.887, 0.999] | 2.6 | 2.0 |
| j_rid_vertex_100k | 560.3 | 542.3 | 0.969 [0.789, 0.996] | 510.5 | 495.9 | 0.966 [0.774, 0.995] | 1.3 | 6.0 |
| j_rid_vertex_get_100k | 590.4 | 597.9 | 0.997 [0.943, 1.041] | 540.7 | 543.7 | 0.998 [0.938, 1.045] | 30.3 | 54.7 |

## Summary

IMPROVED 11, FASTER 0, SAME 1, UNRESOLVED 0, REGRESSION 1, SLOWER 0, PARITY-FAIL 0, PATH-FAIL 0, BUILD-SUSPECT 0, WEAK 17, INVALID 0, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (j_l1_crud_delete, j_l1_crud_insert, j_l1_crud_read, j_l1_crud_update, j_l1_li_load, j_l1_new_order, j_l1_part_load, j_l1_payment, j_l2_create_vertices, j_l2_delete, j_l2_load_total, j_l2_new_edges, j_l2_read_hop1, j_l2_read_point, j_l2_update, j_l2_write, j_rid_docobj_100k, j_rid_vertex_1) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: no control interval excludes 1.00

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (17 item(s); first: j_l1_crud_delete: WEAK CI [0.849, 1.160] wider than 0.10 x median 0.993; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_l1_crud_insert: WEAK CI [0.959, 1.277] wider than 0.10 x median 1.042; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_l1_crud_read: WEAK CI [0.960, 1.067] wider than 0.10 x median 1.032; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_l1_crud_update: WEAK CI [0.744, 1.275] wider than 0.10 x median 1.097; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_l1_li_load: WEAK CI [0.917, 1.036] wider than 0.10 x median 0.975; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 17
