# ab.py score: the released 26.11.1.post2 wheels (A, Z) against the post3 candidate (B), the glue figures

Kept runs: 48 (rounds 0..1); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. B/A below 1.00 = the candidate is faster (per-operation time). Rule: README sections 3 and 4.

Wheels seen (backend:arm:version:commit; arm A also covers Z): jvm:A:26.11.1.post2:unknown, jvm:B:26.11.1.post2:unknown, native:A:26.11.1.post2:145480900454, native:B:26.11.1.post2:145480900454

## Verdicts (B/A median of the per-round ratios [95% CI], clean pairs, A/A = Z/A)

| figure | role | PR | A median us | B median us | Z median us | B/A [CI] | pairs | A/A [CI] | verdict | note |
|---|---|---|---|---|---|---|---|---|---|---|
| j_ctl_point | control | control | 229.2 | 167.4 | 183.9 | - | - | - | WEAK | 1 clean pairs (< 10) |
| j_ins_arrow | target | #383 | 20.763 | 10.491 | 11.473 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ins_columns | target | #383 | 16.522 | 24.038 | 13.674 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ins_dataframe | target | #383 | 11.674 | 32.112 | 13.131 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_ins_np64 | info | #383 | - | - | - | - | - | - | ERR | A: TypeError: column 'evt_ts' has dtype datetime64[ms], which does not cross natively; convert it to Python values or use insert_many; B: TypeError: column 'evt_ts' has dtype datetime64[ms], which does not cross natively; convert it to Python values or use insert_many |
| j_iter_1 | target | #382 | 113.1 | 159.1 | 103.8 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_iter_100 | target | #382 | 18.702 | 17.638 | 20.984 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_iter_100k | target | #382 | 20.788 | 24.102 | 15.492 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_list_1 | target | #382 | 117.3 | 115.1 | 167.6 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_list_100 | target | #382 | 48.149 | 40.502 | 31.901 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_list_100k | target | #382 | 9.964 | 11.204 | 9.041 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_titer_1 | guard | #382 | 107.2 | 135.8 | 115.2 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_titer_100 | guard | #382 | 19.664 | 21.141 | 19.986 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_titer_100k | guard | #382 | 18.213 | 19.337 | 21.918 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_tlist_1 | guard | #382 | 115.4 | 653.6 | 167.5 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_tlist_100 | guard | #382 | 66.472 | 50.202 | 52.055 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| j_tlist_100k | guard | #382 | 9.070 | 11.166 | 9.632 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_ctl_point | control | control | 26.497 | 26.423 | 25.060 | - | - | - | WEAK | 1 clean pairs (< 10) |
| n_tx_empty | target | native-tx | 9.807 | 9.485 | 9.432 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_tx_insert | target | native-tx | 112.2 | 111.7 | 107.1 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_update_one | target | native-update | 79.812 | 81.732 | 75.875 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vec_chunks | target | native-vec | 11.116 | 11.286 | 11.362 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_vec_onecall | info | native-vec | 7.790 | 8.035 | 7.599 | - | - | - | WEAK | 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |

## Parity (decoded values and stored values, A and Z against B; the digest is of the text in the run files)

| figure | A and Z | B |
|---|---|---|
| j_ctl_point | ok 43e2d8f87e66345e | ok 43e2d8f87e66345e |
| j_ins_arrow | ok 41e567263c602896 | ok 41e567263c602896 |
| j_ins_columns | ok 41e567263c602896 | ok 41e567263c602896 |
| j_ins_dataframe | ok 41e567263c602896 | ok 41e567263c602896 |
| j_iter_1 | ok 2ce06b0ed90c7cc8 | ok 2ce06b0ed90c7cc8 |
| j_iter_100 | ok f2e5a4aa7da5e686 | ok f2e5a4aa7da5e686 |
| j_iter_100k | ok 4699395073baf7bc | ok 4699395073baf7bc |
| j_list_1 | ok 2ce06b0ed90c7cc8 | ok 2ce06b0ed90c7cc8 |
| j_list_100 | ok f2e5a4aa7da5e686 | ok f2e5a4aa7da5e686 |
| j_list_100k | ok 4699395073baf7bc | ok 4699395073baf7bc |
| j_titer_1 | ok def5f9175a382144 | ok def5f9175a382144 |
| j_titer_100 | ok f799c25d1a06a5b4 | ok f799c25d1a06a5b4 |
| j_titer_100k | ok 60b5de50a6af20ed | ok 60b5de50a6af20ed |
| j_tlist_1 | ok def5f9175a382144 | ok def5f9175a382144 |
| j_tlist_100 | ok f799c25d1a06a5b4 | ok f799c25d1a06a5b4 |
| j_tlist_100k | ok 60b5de50a6af20ed | ok 60b5de50a6af20ed |
| n_ctl_point | ok 43e2d8f87e66345e | ok 43e2d8f87e66345e |
| n_tx_empty | ok d7af0b741ac81043 | ok d7af0b741ac81043 |
| n_tx_insert | ok c41ccef72c904b51 | ok c41ccef72c904b51 |
| n_update_one | ok e4d695f15c4da7a2 | ok e4d695f15c4da7a2 |
| n_vec_chunks | ok 3a614d72456782fc | ok 3a614d72456782fc |
| n_vec_onecall | ok 3a614d72456782fc | ok 3a614d72456782fc |

## Claims by PR (an improvement may be claimed only on a figure named IMPROVED; nothing here is about the paper's cells)

| PR | IMPROVED (claim allowed) | not IMPROVED (no claim) |
|---|---|---|
| #382 | - | j_list_1 (WEAK), j_iter_1 (WEAK), j_tlist_1 (WEAK), j_titer_1 (WEAK), j_list_100 (WEAK), j_iter_100 (WEAK), j_tlist_100 (WEAK), j_titer_100 (WEAK), j_list_100k (WEAK), j_iter_100k (WEAK), j_tlist_100k (WEAK), j_titer_100k (WEAK) |
| #383 | - | j_ins_columns (WEAK), j_ins_arrow (WEAK), j_ins_dataframe (WEAK) |
| native-tx | - | n_tx_empty (WEAK), n_tx_insert (WEAK) |
| native-update | - | n_update_one (WEAK) |
| native-vec | - | n_vec_chunks (WEAK) |

## Resource profile (INFO, never gating): process readings between windows; B/A of the peak RSS and of RssAnon at the end, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | A peak MiB | B peak MiB | peak B/A [CI] | A anon MiB | B anon MiB | anon B/A [CI] | A anon B/op | B anon B/op |
|---|---|---|---|---|---|---|---|---|
| j_ctl_point | 171.1 | 172.1 | - | 123.6 | 124.5 | - | 10577.9 | 9963.5 |
| j_ins_arrow | 269.7 | 262.1 | - | 186.8 | 179.3 | - | 1106.9 | 7.2 |
| j_ins_columns | 246.9 | 243.4 | - | 167.3 | 163.9 | - | 59.4 | 203.8 |
| j_ins_dataframe | 281.0 | 263.9 | - | 197.0 | 179.9 | - | 1119.2 | 123.9 |
| j_ins_np64 | - | - | - | - | - | - | - | - |
| j_iter_1 | 174.0 | 177.9 | - | 126.3 | 130.2 | - | 512.0 | 921.6 |
| j_iter_100 | 174.0 | 178.0 | - | 126.3 | 130.3 | - | 24.6 | 41.0 |
| j_iter_100k | 174.1 | 178.0 | - | 126.3 | 130.3 | - | 8.2 | 10.2 |
| j_list_1 | 169.9 | 176.4 | - | 122.2 | 128.8 | - | 4710.4 | 10752.0 |
| j_list_100 | 171.1 | 177.4 | - | 123.4 | 129.7 | - | 415.1 | 341.3 |
| j_list_100k | 172.8 | 177.8 | - | 125.1 | 130.1 | - | 388.1 | 9.2 |
| j_titer_1 | 179.3 | 187.9 | - | 131.4 | 139.9 | - | 2048.0 | 1638.4 |
| j_titer_100 | 179.4 | 187.9 | - | 131.4 | 139.9 | - | 41.0 | 65.5 |
| j_titer_100k | 179.5 | 188.0 | - | 131.5 | 140.0 | - | 6.1 | 8.2 |
| j_tlist_1 | 171.0 | 178.9 | - | 123.0 | 130.9 | - | 12083.2 | 79769.6 |
| j_tlist_100 | 177.8 | 185.8 | - | 129.9 | 137.8 | - | 1673.9 | 314.0 |
| j_tlist_100k | 178.5 | 187.6 | - | 130.6 | 139.6 | - | 25.6 | 374.8 |
| n_ctl_point | 113.5 | 113.5 | - | 45.2 | 45.2 | - | 13895.7 | 13895.7 |
| n_tx_empty | 92.0 | 91.9 | - | 30.4 | 30.4 | - | 969.4 | 969.4 |
| n_tx_insert | 125.3 | 125.2 | - | 61.6 | 61.6 | - | 91258.9 | 91258.9 |
| n_update_one | 114.8 | 114.9 | - | 49.7 | 49.7 | - | 25108.5 | 25108.5 |
| n_vec_chunks | 94.3 | 94.3 | - | 31.8 | 31.8 | - | 2146.3 | 2138.1 |
| n_vec_onecall | 109.1 | 109.1 | - | 42.8 | 42.8 | - | 1392.6 | 1409.0 |

## Summary

IMPROVED 0, FASTER 0, SAME 0, UNRESOLVED 0, REGRESSION 0, SLOWER 0, PARITY-FAIL 0, WEAK 22, INVALID 0, ERR 1, MISSING 0, INFO 0.

NO-REGRESSION: FAIL (j_ins_arrow, j_ins_columns, j_ins_dataframe, j_iter_1, j_iter_100, j_iter_100k, j_list_1, j_list_100, j_list_100k, j_titer_1, j_titer_100, j_titer_100k, j_tlist_1, j_tlist_100, j_tlist_100k, n_tx_empty, n_tx_insert, n_update_one, n_vec_chunks) (target and guard figures; not a speed claim)

CONTROL: no control interval excludes 1.00

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (19 item(s); first: j_ins_arrow: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_ins_columns: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_ins_dataframe: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_iter_1: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; j_iter_100: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 19
