# ab.py score: the released 26.11.1.post3 wheels (A, Z) against the post4 candidate (B), the glue figures

Kept runs: 189 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1:unknown

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_l1_crud_delete | guard | GUARD | 194.6 | 207.5 | 202.8 | 1.084 [0.870, 1.230] | 15 | 1.031 [0.889, 1.147] | WEAK | CI [0.870, 1.230] wider than 0.10 x median 1.084; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_insert | guard | GUARD | 79.072 | 88.418 | 76.255 | 1.029 [0.854, 1.302] | 15 | 0.896 [0.816, 1.179] | WEAK | CI [0.854, 1.302] wider than 0.10 x median 1.029; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_read | guard | GUARD | 29.076 | 29.882 | 29.235 | 1.020 [0.796, 1.145] | 15 | 1.002 [0.951, 1.060] | WEAK | CI [0.796, 1.145] wider than 0.10 x median 1.020; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_crud_update | guard | GUARD | 86.866 | 92.432 | 90.020 | 1.001 [0.888, 1.105] | 15 | 0.991 [0.890, 1.327] | WEAK | CI [0.888, 1.105] wider than 0.10 x median 1.001; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_li_load | guard | GUARD | 6.150 | 6.251 | 6.020 | 0.987 [0.923, 1.048] | 15 | 1.012 [0.909, 1.069] | WEAK | CI [0.923, 1.048] wider than 0.10 x median 0.987; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_new_order | guard | GUARD | 337.0 | 345.9 | 352.8 | 1.021 [0.867, 1.054] | 15 | 0.949 [0.909, 1.075] | WEAK | CI [0.867, 1.054] wider than 0.10 x median 1.021; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l1_part_load | guard | GUARD | 11.132 | 11.151 | 10.982 | 0.993 [0.976, 1.032] | 15 | 0.990 [0.954, 1.027] | UNRESOLVED |  |
| j_l1_payment | guard | GUARD | 184.0 | 185.5 | 181.4 | 0.954 [0.843, 1.007] | 15 | 1.025 [0.967, 1.146] | WEAK | CI [0.843, 1.007] wider than 0.10 x median 0.954; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_create_vertices | guard | GUARD | 22.472 | 23.785 | 21.761 | 1.065 [1.013, 1.129] | 14 | 1.008 [0.854, 1.137] | WEAK | CI [1.013, 1.129] wider than 0.10 x median 1.065; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_delete | guard | GUARD | 620.3 | 609.7 | 634.5 | 1.015 [0.937, 1.186] | 14 | 1.139 [1.028, 1.313] | WEAK | CI [0.937, 1.186] wider than 0.10 x median 1.015; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_load_total | guard | GUARD | 6.901 | 7.028 | 7.022 | 0.944 [0.880, 1.114] | 14 | 0.996 [0.955, 1.046] | WEAK | CI [0.880, 1.114] wider than 0.10 x median 0.944 |
| j_l2_new_edges | guard | GUARD | 2.687 | 2.494 | 2.541 | 0.968 [0.849, 1.013] | 14 | 0.938 [0.881, 1.034] | WEAK | CI [0.849, 1.013] wider than 0.10 x median 0.968; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_hop1 | guard | GUARD | 163.9 | 150.3 | 163.9 | 0.954 [0.719, 1.188] | 14 | 1.061 [0.771, 1.733] | WEAK | CI [0.719, 1.188] wider than 0.10 x median 0.954; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_read_point | guard | GUARD | 56.846 | 67.455 | 77.682 | 0.978 [0.781, 1.245] | 14 | 1.003 [0.767, 1.308] | WEAK | CI [0.781, 1.245] wider than 0.10 x median 0.978; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_update | guard | GUARD | 171.6 | 156.9 | 166.8 | 0.934 [0.882, 1.085] | 14 | 1.028 [0.864, 1.148] | WEAK | CI [0.882, 1.085] wider than 0.10 x median 0.934; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_l2_write | guard | GUARD | 674.0 | 648.3 | 687.1 | 1.008 [0.927, 1.051] | 14 | 1.014 [0.979, 1.099] | WEAK | CI [0.927, 1.051] wider than 0.10 x median 1.008; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_ctl_get_100k | control | control of #395 | 5.230 | 5.263 | 5.257 | 1.007 [0.992, 1.022] | 13 | 0.990 [0.981, 1.025] | SAME |  |
| j_rid_doc_1 | target | #395 | 9.769 | 7.052 | 9.682 | 0.728 [0.703, 0.747] | 13 | 1.002 [0.981, 1.022] | IMPROVED |  |
| j_rid_doc_100 | target | #395 | 7.044 | 4.441 | 7.057 | 0.617 [0.612, 0.648] | 13 | 0.993 [0.961, 1.008] | IMPROVED |  |
| j_rid_doc_100k | target | #395 | 7.079 | 4.349 | 7.067 | 0.616 [0.608, 0.626] | 13 | 1.006 [0.974, 1.024] | IMPROVED |  |
| j_rid_docobj_100k | target | #395 | 1.546 | 1.583 | 1.548 | 1.019 [1.000, 1.035] | 13 | 0.985 [0.967, 1.015] | PATH-FAIL | probe of arm B: expected j:ReaderCalls.documentRid, never called |
| j_rid_edge_1 | target | #395 | 11.641 | 9.095 | 11.654 | 0.759 [0.723, 0.803] | 13 | 1.012 [0.954, 1.068] | WEAK | CI [0.723, 0.803] wider than 0.10 x median 0.759; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_edge_100 | target | #395 | 7.108 | 4.388 | 7.083 | 0.618 [0.610, 0.626] | 13 | 1.003 [0.973, 1.016] | IMPROVED |  |
| j_rid_edge_100k | target | #395 | 7.099 | 4.433 | 7.115 | 0.615 [0.603, 0.631] | 13 | 0.989 [0.974, 1.012] | IMPROVED |  |
| j_rid_edge_get_100k | target | #395 | 6.471 | 4.741 | 6.417 | 0.730 [0.717, 0.745] | 13 | 0.992 [0.978, 1.007] | IMPROVED |  |
| j_rid_element_get_100k | target | #395 | 6.892 | 5.193 | 6.873 | 0.747 [0.735, 0.760] | 13 | 0.996 [0.973, 1.019] | IMPROVED |  |
| j_rid_vertex_1 | target | #395 | 15.370 | 12.144 | 15.497 | 0.787 [0.749, 0.869] | 13 | 0.927 [0.889, 1.081] | WEAK | CI [0.749, 0.869] wider than 0.10 x median 0.787; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_rid_vertex_100 | target | #395 | 7.257 | 4.919 | 7.269 | 0.678 [0.647, 0.696] | 13 | 1.001 [0.978, 1.058] | IMPROVED |  |
| j_rid_vertex_100k | target | #395 | 7.040 | 4.330 | 7.032 | 0.620 [0.615, 0.625] | 13 | 0.999 [0.974, 1.015] | IMPROVED |  |
| j_rid_vertex_get_100k | target | #395 | 6.353 | 4.648 | 6.329 | 0.724 [0.720, 0.735] | 13 | 0.992 [0.982, 1.004] | IMPROVED |  |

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
| #395 | j_rid_vertex_100, j_rid_vertex_100k, j_rid_edge_100, j_rid_edge_100k, j_rid_doc_1, j_rid_doc_100, j_rid_doc_100k, j_rid_vertex_get_100k, j_rid_edge_get_100k, j_rid_element_get_100k | j_rid_vertex_1 (WEAK), j_rid_edge_1 (WEAK), j_rid_docobj_100k (PATH-FAIL) |
| GUARD | - | j_l1_part_load (UNRESOLVED), j_l1_li_load (WEAK), j_l1_new_order (WEAK), j_l1_payment (WEAK), j_l1_crud_insert (WEAK), j_l1_crud_update (WEAK), j_l1_crud_delete (WEAK), j_l1_crud_read (WEAK), j_l2_create_vertices (WEAK), j_l2_new_edges (WEAK), j_l2_load_total (WEAK), j_l2_write (WEAK), j_l2_update (WEAK), j_l2_delete (WEAK), j_l2_read_point (WEAK), j_l2_read_hop1 (WEAK) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| j_l1_crud_delete | 406.8 | 392.9 | 1.003 [0.734, 1.230] | 343.1 | 342.2 | 1.004 [0.734, 1.075] | 3046.4 | 3518.5 |
| j_l1_crud_insert | 423.2 | 406.0 | 0.999 [0.670, 1.305] | 337.6 | 336.0 | 1.014 [0.901, 1.256] | 72.7 | 743.4 |
| j_l1_crud_read | 385.2 | 383.6 | 1.012 [0.913, 1.245] | 335.0 | 333.9 | 1.014 [0.901, 1.286] | 16.4 | 1.0 |
| j_l1_crud_update | 391.5 | 388.0 | 0.984 [0.909, 1.109] | 335.4 | 333.1 | 0.905 [0.844, 1.028] | 28.7 | 50.2 |
| j_l1_li_load | 466.6 | 451.1 | 0.996 [0.925, 1.170] | 406.5 | 398.6 | 0.992 [0.917, 1.191] | 213.9 | 426.9 |
| j_l1_new_order | 528.3 | 490.8 | 0.913 [0.801, 1.009] | 373.4 | 368.8 | 1.036 [0.887, 1.126] | -18146.3 | -10914.8 |
| j_l1_part_load | 406.7 | 397.1 | 0.963 [0.902, 1.141] | 353.5 | 341.7 | 0.981 [0.848, 1.409] | 1187.6 | 1116.8 |
| j_l1_payment | 495.5 | 480.7 | 1.005 [0.779, 1.087] | 447.9 | 373.2 | 0.996 [0.762, 1.098] | 134.1 | 139.3 |
| j_l2_create_vertices | 268.6 | 274.2 | 1.033 [0.947, 1.062] | 217.3 | 224.2 | 1.018 [0.931, 1.075] | 4508.5 | 3608.0 |
| j_l2_delete | 775.4 | 710.6 | 0.929 [0.788, 1.023] | 690.1 | 638.2 | 0.876 [0.705, 1.027] | 5718.0 | 9154.6 |
| j_l2_load_total | 449.6 | 457.5 | 1.037 [0.878, 1.193] | 402.0 | 410.0 | 1.098 [0.858, 1.224] | 454.9 | 582.0 |
| j_l2_new_edges | 318.6 | 340.9 | 0.959 [0.912, 1.140] | 271.1 | 293.4 | 0.952 [0.898, 1.165] | 581.9 | 964.9 |
| j_l2_read_hop1 | 556.2 | 609.4 | 0.851 [0.665, 1.531] | 387.0 | 561.9 | 0.967 [0.761, 1.753] | 950.3 | 901.1 |
| j_l2_read_point | 681.7 | 686.3 | 0.858 [0.731, 1.006] | 634.2 | 638.7 | 0.849 [0.705, 1.007] | 319.5 | 286.7 |
| j_l2_update | 656.7 | 512.2 | 0.742 [0.566, 1.244] | 473.4 | 433.1 | 0.930 [0.548, 1.274] | 1634.3 | 1011.7 |
| j_l2_write | 639.8 | 614.0 | 0.924 [0.641, 1.271] | 583.9 | 468.8 | 0.799 [0.595, 1.256] | 35371.0 | 62726.1 |
| j_rid_ctl_get_100k | 678.2 | 662.1 | 0.975 [0.919, 1.096] | 630.7 | 614.5 | 0.973 [0.914, 1.105] | 0.0 | 0.1 |
| j_rid_doc_1 | 554.1 | 573.7 | 1.000 [0.976, 1.127] | 506.6 | 526.3 | 1.000 [0.974, 1.133] | 12.3 | 10.9 |
| j_rid_doc_100 | 564.2 | 581.1 | 0.995 [0.973, 1.029] | 516.7 | 533.6 | 0.995 [0.970, 1.032] | 1.8 | 1.0 |
| j_rid_doc_100k | 568.6 | 583.3 | 0.988 [0.948, 1.033] | 521.1 | 535.8 | 0.986 [0.945, 1.036] | 0.0 | 0.1 |
| j_rid_docobj_100k | 654.4 | 663.4 | 0.975 [0.919, 1.096] | 605.6 | 614.5 | 0.973 [0.913, 1.105] | -2.7 | -2.7 |
| j_rid_edge_1 | 646.1 | 547.3 | 0.984 [0.650, 1.086] | 598.6 | 499.8 | 0.982 [0.628, 1.095] | 18.4 | 4.8 |
| j_rid_edge_100 | 549.5 | 552.7 | 0.996 [0.981, 1.059] | 501.9 | 505.0 | 0.996 [0.980, 1.065] | 2.0 | 0.1 |
| j_rid_edge_100k | 554.5 | 573.7 | 0.997 [0.976, 1.127] | 506.6 | 526.2 | 0.997 [0.974, 1.137] | 2.2 | 6.8 |
| j_rid_edge_get_100k | 657.6 | 649.6 | 0.999 [0.872, 1.097] | 607.4 | 599.4 | 0.998 [0.861, 1.107] | 18.2 | 9.8 |
| j_rid_element_get_100k | 657.6 | 666.9 | 0.974 [0.919, 1.097] | 607.4 | 616.0 | 0.972 [0.914, 1.106] | 7.0 | 7.0 |
| j_rid_vertex_1 | 798.0 | 756.0 | 0.876 [0.821, 1.076] | 750.5 | 702.9 | 0.859 [0.804, 1.082] | 4982.8 | 383.0 |
| j_rid_vertex_100 | 745.5 | 548.3 | 0.746 [0.651, 1.032] | 588.0 | 497.4 | 0.729 [0.629, 0.994] | 3.1 | 2.5 |
| j_rid_vertex_100k | 747.9 | 547.3 | 0.989 [0.651, 1.086] | 598.5 | 499.7 | 0.988 [0.629, 1.095] | 10.6 | 2.6 |
| j_rid_vertex_get_100k | 581.9 | 591.4 | 0.977 [0.929, 1.005] | 531.7 | 541.1 | 0.975 [0.926, 1.006] | 38.4 | 21.9 |

## Summary

IMPROVED 10, FASTER 0, SAME 1, UNRESOLVED 1, REGRESSION 0, SLOWER 0, PARITY-FAIL 0, PATH-FAIL 1, BUILD-SUSPECT 0, WEAK 17, INVALID 0, ERR 0, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (j_l1_crud_delete, j_l1_crud_insert, j_l1_crud_read, j_l1_crud_update, j_l1_li_load, j_l1_new_order, j_l1_payment, j_l2_create_vertices, j_l2_delete, j_l2_load_total, j_l2_new_edges, j_l2_read_hop1, j_l2_read_point, j_l2_update, j_l2_write, j_rid_docobj_100k, j_rid_edge_1, j_rid_vertex_1) (target and guard figures; PATH-FAIL = the candidate did not exercise the path the figure's row claims; not a speed claim)

CONTROL: no control interval excludes 1.00

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (17 item(s); first: j_l1_crud_delete: WEAK CI [0.870, 1.230] wider than 0.10 x median 1.084; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_l1_crud_insert: WEAK CI [0.854, 1.302] wider than 0.10 x median 1.029; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_l1_crud_read: WEAK CI [0.796, 1.145] wider than 0.10 x median 1.020; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_l1_crud_update: WEAK CI [0.888, 1.105] wider than 0.10 x median 1.001; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_l1_li_load: WEAK CI [0.923, 1.048] wider than 0.10 x median 0.987; A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 17
