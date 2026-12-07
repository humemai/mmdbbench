# post4 figures report (generated 2026-11-16T20:49:35+09:00)

in-out.json sha256 a55d4f0e5de6; code_ref origin/post4/integration-v2

## #389 count() counts the rows in the library: arcadedb_n_count

decision: out; decided by: laptop first run (cand-389, 2026-11-16): target n_count_100k IMPROVED (B/A 0.525) and the n_count controls FASTER, but three TPC-C style guards read REGRESSION on its own wheel (n_l1_crud_insert B/A 1.279 [1.260, 1.287], n_l1_payment 1.085, n_l1_new_order 1.039, A/A clean) although the change touches only `count()`: the size matches the build draw of #404 (one build only, no replicate reading, no mini reading of that wheel); the in or out rule posted on ArcadeData/arcadedb-python#401 (a guard figure that is slower on one build only is read against the build spread of #404 and a reason is recorded; a guard slower on every build is a regression; a candidate with an unresolved guard question is not put on a release head on a hunch); out of post4 so that the release is not held for a replicate-build study; it comes back in the next release with a reading on several builds (the v5 gate does not carry it); LATER READING (mini, the stopped v4 gate, rounds 0..11): n_count_100k IMPROVED 0.579 and the guard n_l1_crud_insert reads B/A 0.835 [0.821, 0.881] (WEAK by interval, not slower), so the +28 percent of the laptop's first run did not reproduce on a second build and host; the decision to leave it out of post4 stands (it was taken to keep the release off the replicate-build study) and it is the first candidate of the next release
laptop: post4-glue-ab-laptop-20261114/cand-389/ab-score.md (sha256 fc6cd8f995da); wheels native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:31f773821090
verdicts: control/FASTER 2, guard/INVALID 1, guard/REGRESSION 3, guard/SAME 4, target/IMPROVED 1
mini: no ab-score.md yet

## #390 GraphBatch.create_vertices sends columns, RIDs in an int64 buffer

decision: in; decided by: owner's decision 2026-11-16 (the maintainer role, #401 rule: a guard slower on every build stays out unless waived by the maintainer for a documented trade-off). Targets IMPROVED on both hosts and both the per-PR and the shipping wheel: n_gb_veclist_100k laptop cand-390fix 0.135 [0.135, 0.136] IMPROVED, laptop gate-v5 0.134 [0.133, 0.135] IMPROVED, mini gate-v5 0.118 [0.118, 0.118] IMPROVED; n_gb_v_100k laptop cand-390fix 0.786 [0.765, 0.817] IMPROVED, laptop gate-v5 0.778 [0.760, 0.786] IMPROVED, mini gate-v5 0.735 [0.734, 0.736] IMPROVED; n_gb_v_1 mini gate-v5 0.885 [0.872, 0.896] IMPROVED. Parity digests equal, no CHECK failure. The control n_gb_ctl_nested reads 0.960 [0.948, 0.978] UNRESOLVED on the laptop and 0.956 [0.950, 0.967] FASTER on the mini on the shipping wheel (the 2.2 times of the per-PR wheels is not there). The guard n_l2_read_point is the one slower figure, a measured trade-off (waiver below).
laptop: post4-glue-ab-laptop-20261114/cand-390fix/ab-score.md (sha256 d268a8ad3e62); wheels native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:ae0623bef629
verdicts: control/SAME 1, control/UNRESOLVED 1, control/WEAK 3, guard/FASTER 4, guard/REGRESSION 1, guard/SAME 15, guard/UNRESOLVED 3, target/IMPROVED 2, target/SAME 1, target/WEAK 3
mini: no ab-score.md yet

## #391 GraphBatch create_vertices and new_edges as typed columns, RIDs as a long[]

decision: out; decided by: laptop first run (cand-391): all 7 target figures WEAK; mini long-cap run (cap 40 rounds): 15 figures WEAK, 3 INVALID, j_gb_v_1 REGRESSION, j_gb_v_100 IMPROVED; the in or out rule posted on ArcadeData/arcadedb-python#401 (a candidate with no IMPROVED figure has no evidence of a benefit); the regression persists with no fix, so it stays out of post4
laptop: post4-glue-ab-laptop-20261114/cand-391/ab-score.md (sha256 7ac1955d72a4); wheels jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1:unknown
verdicts: control/WEAK 3, guard/SAME 1, guard/UNRESOLVED 1, guard/WEAK 13, target/WEAK 7
mini: ab-score.md (sha256 5b416d2668b8); figures on both hosts 25, same verdict word on 16
  differs j_e2_create_vertices: laptop 0.891 [0.852, 0.913] WEAK; mini 0.919 [0.872, 0.931] FASTER
  differs j_e2_hybrid_op: laptop 0.956 [0.929, 1.089] WEAK; mini 1.063 [1.026, 1.087] INVALID
  differs j_gb_ctl_count: laptop 1.056 [0.941, 1.092] WEAK; mini 1.026 [0.990, 1.038] UNRESOLVED
  differs j_gb_v_1: laptop 1.093 [1.003, 1.169] WEAK; mini 1.111 [1.091, 1.138] REGRESSION
  differs j_gb_v_100: laptop 0.886 [0.825, 0.916] WEAK; mini 0.847 [0.814, 0.893] IMPROVED
  differs j_l2_delete: laptop 0.954 [0.892, 1.154] WEAK; mini 0.985 [0.925, 1.011] UNRESOLVED
  differs j_l2_write: laptop 0.976 [0.968, 1.016] WEAK; mini 1.029 [0.986, 1.068] INVALID
  differs j_l3_create_vertices: laptop 0.935 [0.900, 0.975] UNRESOLVED; mini 0.920 [0.897, 0.942] FASTER
  differs j_l3_delete: laptop 1.179 [1.047, 1.238] WEAK; mini 0.986 [0.879, 1.067] INVALID

## #392 insert_many: homogeneous chunks as typed columns

decision: out; decided by: laptop first run (cand-392): all 9 target figures WEAK; the in or out rule posted on ArcadeData/arcadedb-python#401 (a candidate with no IMPROVED figure has no evidence of a benefit); out for post4, it comes back in a later release if the mini's longer-cap run turns a figure IMPROVED (not run before the tag)
laptop: post4-glue-ab-laptop-20261114/cand-392/ab-score.md (sha256 d85a4b066683); wheels jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1:unknown
verdicts: control/WEAK 1, guard/FASTER 1, guard/WEAK 7, target/WEAK 9
mini: no ab-score.md yet

## #393 async create_record in columnar frames with per-record callbacks

decision: in; decided by: laptop fix re-run (cand-393fix at the fix head b77f887d44, DONE 2026-11-16 05:46 KST, rounds 0..16, 10 clean pairs per figure, no CHECK failure, parity digests equal): 5 of 6 targets IMPROVED with CIs inside 0.03 of the median (n_async_nar_100k B/A 0.161; n_async_wide_100k B/A 0.207; n_async_nar_1k B/A 0.337; n_async_nar_cb_1k B/A 0.676; n_async_nar_cb_100k B/A 0.709); the sixth target n_async_nar_100 (executors of 100 records) reads 1.062 [1.045, 1.069] REGRESSION (10 pairs), the small-executor cost of the per-record counter that the direct phase needs, and the mini's stopped v4 gate read it too (1.071 [1.046, 1.080] REGRESSION (11 pairs)); that one figure is waived below by the rule of ArcadeData/arcadedb-python#401 (a recorded waiver for a documented trade-off); the v5 gate on the exact shipping wheel adds readings of the guards
laptop: post4-glue-ab-laptop-20261114/cand-393fix/ab-score.md (sha256 ce62b66e8c94); wheels native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:b77f887d4452
verdicts: control/WEAK 2, guard/SAME 8, target/IMPROVED 5, target/REGRESSION 1
mini: no ab-score.md yet

## #394 column frames: rid and list-of-number kinds

decision: out; decided by: laptop first run (cand-394, 2026-11-16): 10 target figures IMPROVED (j_col_lf_to_arrow_100k B/A 0.717), but three JVM 100k conversion figures read REGRESSION (j_col_lf_to_dataframe_100k 1.116, j_col_li_to_columns_100k_bs10k 1.114, j_col_li_to_dataframe_100k 1.120, A/A clean) next to an unchanged control that drifted the same way (j_col_map_to_arrow_100k 1.144, CONTROL-DRIFT): either the candidate or the machine, not separable from one run; the in or out rule posted on ArcadeData/arcadedb-python#401 (a guard figure that is slower on one build only is read against the build spread of #404 and a reason is recorded; a guard slower on every build is a regression; a candidate with an unresolved guard question is not put on a release head on a hunch); out of post4 so that the release is not held for a second reading on the mini and another host state; it comes back in the next release with that reading (the v5 gate does not carry it); LATER READING (mini, the stopped v4 gate on the all-ten integration wheels, rounds 0..11, 2026-11-16): the same three JVM conversion figures read REGRESSION on the mini too (j_col_lf_to_dataframe_100k B/A 1.124 [1.055, 1.143], j_col_li_to_columns_100k_bs10k 1.058, j_col_li_to_dataframe_100k 1.098, A/A clean), so the first reading was not the laptop alone; out stands
laptop: post4-glue-ab-laptop-20261114/cand-394/ab-score.md (sha256 644049446bf6); wheels jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1:unknown, native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:3a341c507ccf
verdicts: control/SAME 2, control/SLOWER 1, control/UNRESOLVED 2, control/WEAK 3, target/IMPROVED 10, target/REGRESSION 3, target/SAME 8, target/UNRESOLVED 3, target/WEAK 10
mini: no ab-score.md yet

## #395 get_rid, get_vertex, get_edge, get_element cross once each

decision: in; decided by: first laptop run (cand-395, 2026-11-15): 11 target figures IMPROVED, one target REGRESSION (j_rid_docobj_100k, B/A 1.626) that the fix head 44552d4a14 removes (Document.get_rid back on the plain path); FINAL fix re-run (cand-395fix, 189 kept runs, rounds 0..20, 13 clean pairs per target, DONE 2026-11-16 03:49 KST): 10 target and control-path figures IMPROVED (j_rid_doc_1 0.728, j_rid_doc_100 0.617, j_rid_doc_100k 0.616, j_rid_edge_100 0.618, j_rid_edge_100k 0.615, j_rid_edge_get_100k 0.730, j_rid_element_get_100k 0.747, j_rid_vertex_100 0.678, j_rid_vertex_100k 0.620, j_rid_vertex_get_100k 0.724, each with a CI inside 0.03 of its median), two figures WEAK on interval width (j_rid_edge_1, j_rid_vertex_1, B/A 0.76 and 0.79, no claim), j_rid_docobj_100k B/A 1.019 [1.000, 1.035] with the expected PATH-FAIL (the fix path is the plain one: README amendment 8, not a speed claim), no REGRESSION and no SLOWER, no PARITY-FAIL, the guards WEAK; the rule posted on ArcadeData/arcadedb-python#401 (at least one IMPROVED target, nothing slower after the fix, parity) is met; the mini's 395fix run and the v5 gate add readings
laptop: post4-glue-ab-laptop-20261114/cand-395fix/ab-score.md (sha256 cbfffae1196f); wheels jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1:unknown
verdicts: control/SAME 1, guard/UNRESOLVED 1, guard/WEAK 15, target/IMPROVED 10, target/PATH-FAIL 1, target/WEAK 2
mini: no ab-score.md yet

## #396 Vertex.new_edge in one crossing

decision: out; decided by: laptop first run (cand-396): all 6 target figures WEAK; the in or out rule posted on ArcadeData/arcadedb-python#401 (a candidate with no IMPROVED figure has no evidence of a benefit); out for post4, it comes back in a later release if the mini's longer-cap run turns a figure IMPROVED (not run before the tag)
laptop: post4-glue-ab-laptop-20261114/cand-396/ab-score.md (sha256 fb8fc5f7feee); wheels jvm:A:26.11.1.post3:unknown, jvm:B:26.11.1:unknown
verdicts: control/WEAK 1, guard/WEAK 8, target/WEAK 6
mini: no ab-score.md yet

## #397 reply read with no tail peek, unused arcadedb_command removed

decision: out; decided by: laptop first run (cand-397): all 7 target figures WEAK; the in or out rule posted on ArcadeData/arcadedb-python#401 (a candidate with no IMPROVED figure has no evidence of a benefit); out for post4, it comes back in a later release if the mini's longer-cap run turns a figure IMPROVED (not run before the tag)
laptop: post4-glue-ab-laptop-20261114/cand-397/ab-score.md (sha256 f41d814267f5); wheels native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:3a75de4aa96d
verdicts: control/SAME 1, control/UNRESOLVED 1, guard/INVALID 1, guard/SAME 21, target/SAME 5, target/UNRESOLVED 2
mini: no ab-score.md yet

## #398 find_nearest_approximate by pointer

decision: out; decided by: laptop first run (cand-398, 14 rounds, 2026-11-16): no IMPROVED figure: 8 target and control figures WEAK, 1 UNRESOLVED, the four guards SAME; the rule posted on ArcadeData/arcadedb-python#401 (a candidate with no IMPROVED figure has no evidence of a benefit); out for post4, it comes back in a later release if the mini's longer-cap run turns a figure IMPROVED (not run before the tag)
laptop: post4-glue-ab-laptop-20261114/cand-398/ab-score.md (sha256 148682ae1e37); wheels native:A:26.11.1.post3:55b427a51d2e, native:B:26.12.1.dev0:03e9b88bc667
verdicts: control/WEAK 1, guard/SAME 4, target/UNRESOLVED 1, target/WEAK 7
mini: no ab-score.md yet

## Left out of the tables

cand 390 n_gb_v_100: verdict WEAK on the laptop, left out of the table
cand 390 n_gb_v_1: verdict WEAK on the laptop, left out of the table
cand 390 n_gb_vec_100: verdict WEAK on the laptop, left out of the table
cand 395 j_rid_edge_1: verdict WEAK on the laptop, left out of the table
cand 395 j_rid_vertex_1: verdict WEAK on the laptop, left out of the table

## Dropped sentences and blocks

DROPPED how-to/async-executor.adoc block 393 needs: {{nofigure:393}}
DROPPED how-to/bulk-loads.adoc block 390 needs: {{nofigure:390}}
DROPPED how-to/databases-and-queries.adoc block 395 needs: {{nofigure:395}}
how-to/async-executor.adoc: block 393 left out (a need is not resolved)
how-to/bulk-loads.adoc: block 390 left out (a need is not resolved)
how-to/bulk-loads.adoc: block 391 left out (decision: out)
how-to/bulk-loads.adoc: block 392 left out (decision: out)
how-to/databases-and-queries.adoc: block 389 left out (decision: out)
how-to/databases-and-queries.adoc: block 395 left out (a need is not resolved)
how-to/databases-and-queries.adoc: block 396 left out (decision: out)
how-to/databases-and-queries.adoc: block 397 left out (decision: out)
how-to/dataframes-and-columns.adoc: block 394 left out (decision: out)
how-to/dataframes-and-columns.adoc: no block left, page not written
how-to/vectors.adoc: block 398 left out (decision: out)
how-to/vectors.adoc: no block left, page not written

## INCOMPLETE

(nothing)
