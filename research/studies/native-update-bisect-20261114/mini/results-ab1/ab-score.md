# ab.py score: native UPDATE through command(), the published wheels 26.11.1 (A, Z), post1 stand-in (B), post2 (C), post3 (D)

Kept runs: 65 (rounds 0..12); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. X/A below 1.00 = the arm is faster (latency per operation). Rule: README sections 3 and 4.

Wheels seen (arm:version:commit): A:26.11.1:2f28a328beb4, B:26.11.1.post1:dbe16709dd60, C:26.11.1.post2:145480900454, D:26.11.1.post3:55b427a51d2e, Z:26.11.1:2f28a328beb4

txWalFlush as the engine reported it (arm:text): A:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; B:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; C:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; D:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; Z:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl

## Verdicts (X/A median of the per-round ratios [95% CI] and clean pairs, per arm; A/A = Z/A)

| figure | role | A median us | Z median us | A/A [CI] | B median us | B/A [CI] (pairs) | B verdict | C median us | C/A [CI] (pairs) | C verdict | D median us | D/A [CI] (pairs) | D verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| n_cmd_insert_cell | control | 80.313 | 79.851 | 0.994 [0.985, 1.002] | 80.815 | 1.006 [1.001, 1.043] (12) | UNRESOLVED | 78.947 | 0.982 [0.972, 0.995] (12) | SAME | 74.551 | 0.928 [0.916, 0.945] (12) | FASTER |
| n_cmd_read_cell | control | 23.641 | 23.522 | 0.996 [0.986, 1.010] | 24.639 | 1.046 [1.027, 1.057] (12) | SLOWER | 24.693 | 1.044 [1.024, 1.062] (12) | SLOWER | 24.257 | 1.029 [1.018, 1.045] (12) | UNRESOLVED |
| n_cmd_delete_cell | control | 167.7 | 168.1 | 1.004 [0.995, 1.011] | 169.8 | 1.012 [1.010, 1.016] (12) | SAME | 178.0 | 1.066 [1.045, 1.079] (12) | SLOWER | 172.6 | 1.029 [1.018, 1.037] (12) | UNRESOLVED |
| n_cmd_update_cell | subject | 73.457 | 73.230 | 0.999 [0.988, 1.005] | 75.255 | 1.021 [1.020, 1.030] (12) | SAME | 102.3 | 1.393 [1.381, 1.407] (12) | SLOWER | 97.352 | 1.324 [1.306, 1.333] (12) | SLOWER |
| n_cmd_insert_cell_mean | info | 101.0 | 100.3 | 0.987 [0.972, 1.009] | 101.3 | 1.001 [0.982, 1.029] (12) | INFO:SAME | 96.107 | 0.953 [0.890, 0.965] (12) | INFO:FASTER | 91.644 | 0.906 [0.885, 0.926] (12) | INFO:FASTER |
| n_cmd_read_cell_mean | info | 23.841 | 23.742 | 0.997 [0.985, 1.008] | 25.137 | 1.062 [1.036, 1.085] (12) | INFO:SLOWER | 25.359 | 1.057 [1.038, 1.103] (12) | INFO:SLOWER | 24.579 | 1.028 [1.019, 1.071] (12) | INFO:UNRESOLVED |
| n_cmd_update_cell_mean | info | 76.714 | 76.777 | 0.996 [0.990, 1.007] | 78.372 | 1.015 [1.006, 1.031] (12) | INFO:UNRESOLVED | 100.9 | 1.313 [1.290, 1.326] (12) | INFO:SLOWER | 94.975 | 1.238 [1.222, 1.242] (12) | INFO:SLOWER |
| n_cmd_delete_cell_mean | info | 171.7 | 171.5 | 0.999 [0.995, 1.008] | 173.7 | 1.012 [1.007, 1.019] (12) | INFO:SAME | 181.4 | 1.060 [1.043, 1.073] (12) | INFO:SLOWER | 175.9 | 1.027 [1.010, 1.033] (12) | INFO:UNRESOLVED |
| n_cmd_neworder_cell | info | 200.5 | 200.1 | 1.000 [0.992, 1.010] | 205.3 | 1.031 [1.020, 1.036] (12) | INFO:SLOWER | 206.1 | 1.032 [1.020, 1.039] (12) | INFO:SLOWER | 202.7 | 1.009 [0.999, 1.028] (12) | INFO:SAME |
| n_cmd_neworder_cell_mean | info | 214.8 | 214.9 | 1.005 [0.993, 1.014] | 220.5 | 1.032 [1.019, 1.041] (12) | INFO:SLOWER | 223.7 | 1.038 [1.034, 1.055] (12) | INFO:SLOWER | 220.8 | 1.026 [1.012, 1.046] (12) | INFO:UNRESOLVED |
| n_cmd_payment_cell | info | 167.7 | 167.6 | 1.002 [0.990, 1.008] | 173.8 | 1.035 [1.023, 1.039] (12) | INFO:SLOWER | 176.5 | 1.054 [1.045, 1.057] (12) | INFO:SLOWER | 170.5 | 1.016 [1.012, 1.023] (12) | INFO:SAME |
| n_cmd_payment_cell_mean | info | 169.2 | 169.4 | 0.997 [0.988, 1.007] | 175.5 | 1.039 [1.027, 1.044] (12) | INFO:SLOWER | 182.2 | 1.077 [1.068, 1.082] (12) | INFO:SLOWER | 176.6 | 1.045 [1.036, 1.052] (12) | INFO:SLOWER |
| n_cell_build_s | info | 7.110 | 7.042 | 0.991 [0.970, 1.005] | 5.192 | 0.726 [0.715, 0.739] (12) | INFO:FASTER | 5.128 | 0.723 [0.696, 0.754] (12) | INFO:FASTER | 5.126 | 0.717 [0.705, 0.735] (12) | INFO:FASTER |

## Parity (the table after each phase, a scan of ckey, pkey, qty, against the generator; digest of the text in the run files)

| figure | A and Z | B | C | D |
|---|---|---|---|---|
| n_cell_load | ok 20f6456845156d39 | ok 20f6456845156d39 | ok 20f6456845156d39 | ok 20f6456845156d39 |
| n_cell_orders_new | ok 0771820f10df6573 | ok 0771820f10df6573 | ok 0771820f10df6573 | ok 0771820f10df6573 |
| n_cell_orders_paid | ok 97b637ba347e70cc | ok 97b637ba347e70cc | ok 97b637ba347e70cc | ok 97b637ba347e70cc |
| n_cell_payments | ok f391ccffbae5665f | ok f391ccffbae5665f | ok f391ccffbae5665f | ok f391ccffbae5665f |
| n_cell_stock | ok 23bdd320d96f93d7 | ok 23bdd320d96f93d7 | ok 23bdd320d96f93d7 | ok 23bdd320d96f93d7 |
| n_cmd_delete_cell | ok ce36b375ef669f0b | ok ce36b375ef669f0b | ok ce36b375ef669f0b | ok ce36b375ef669f0b |
| n_cmd_insert_cell | ok 3b07f80211a20d0b | ok 3b07f80211a20d0b | ok 3b07f80211a20d0b | ok 3b07f80211a20d0b |
| n_cmd_read_cell | ok 3b07f80211a20d0b | ok 3b07f80211a20d0b | ok 3b07f80211a20d0b | ok 3b07f80211a20d0b |
| n_cmd_update_cell | ok 99e848d920605489 | ok 99e848d920605489 | ok 99e848d920605489 | ok 99e848d920605489 |
| warmup_state | ok ce36b375ef669f0b | ok ce36b375ef669f0b | ok ce36b375ef669f0b | ok ce36b375ef669f0b |

## BISECT (the rule of the README: onset = the first arm whose update is SLOWER while no control moved)

**n_crudcell** (1,000, after the cell's load and OLTP warm-up operations per figure)

| arm | wheel | n_cmd_update_cell X/A [CI] | classification |
|---|---|---|---|
| B | 26.11.1.post1 (CI build of the tag) | 1.021 [1.020, 1.030] | SAME (controls moved: n_cmd_read_cell) |
| C | 26.11.1.post2 | 1.393 [1.381, 1.407] | GLOBAL SHIFT (update SLOWER, controls moved: n_cmd_read_cell, n_cmd_delete_cell) |
| D | 26.11.1.post3 | 1.324 [1.306, 1.333] | GLOBAL SHIFT (update SLOWER, controls moved: n_cmd_insert_cell) |

ONSET: none (no arm is UPDATE-ONLY SLOWER: B SAME (controls moved: n_cmd_read_cell); C GLOBAL SHIFT (update SLOWER, controls moved: n_cmd_read_cell, n_cmd_delete_cell); D GLOBAL SHIFT (update SLOWER, controls moved: n_cmd_insert_cell))

Adjacent arms (the per-round ratio of the later to the earlier arm, update figure; DIFFER = the interval excludes 1.00 and the median is beyond 3 percent):

| pair | later/earlier [CI] (pairs) | |
|---|---|---|
| B (26.11.1.post1 (CI build of the tag)) vs A (26.11.1) | 1.021 [1.020, 1.030] (12) | SAME |
| C (26.11.1.post2) vs B (26.11.1.post1 (CI build of the tag)) | 1.361 [1.353, 1.368] (12) | DIFFER |
| D (26.11.1.post3) vs C (26.11.1.post2) | 0.950 [0.944, 0.955] (12) | DIFFER |

PRs between the adjacent arms (listed by `prs_between.sh` from the git history of the bindings, first-parent merges; file prs-between.txt; read the section of the range the onset or a DIFFER line names):

```
## 26.11.1 (2f28a328beb496426a4a23081fa960d83b438648) .. 26.11.1.post1 (dbe16709dd60cf1b5452e0a4b7667e2cfd180e80): 16 first-parent commits
e37dd65 2026-11-09 integration: merge release/26.11.1.post1-prep (#326: #320 JVM to_json_list float parity, #321 native columnar read assembly) | PRs/issues named: #320 #321 #326
34b64c6 2026-11-09 integration: merge perf/323-native-reply-owner (#327: native reply read from its address, one copy, freed once) | PRs/issues named: #327
9c1772a 2026-11-09 integration: merge perf/317-native-one-row-crossings (#329: a created or updated record reads its row in the statement's crossing) | PRs/issues named: #329
80a8cf1 2026-11-09 integration: merge perf/318-single-pass-validation (#330: rows checked in the one json.dumps pass, whole input decided before chunk | PRs/issues named: #330
916262a 2026-11-09 integration: merge perf/337-vector-vertex-loads (#339: Java float[] and float32 arrays cross as one matrix per property) | PRs/issues named: #339
ca17013 2026-11-09 integration: merge perf/319-vertex-loads-columnar (#335, with its stack #328 and #333) | PRs/issues named: #328 #333 #335
0ec5399 2026-11-09 integration: merge perf/312-native-columnar-frames (#331: native column frames for the columnar readers) | PRs/issues named: #331
cbebd91 2026-11-09 integration: merge perf/324-jvm-string-blob (#334: JVM insert_columns, a str column crosses as one UTF-8 blob plus offsets) | PRs/issues named: #334
ced57d5 2026-11-09 integration: merge perf/313-jvm-cds-archive (#332: JVM wheel ships a class-data-sharing archive for the bundled JRE) | PRs/issues named: #332
ca5a0a1 2026-11-09 integration: merge test/336-ingest-integrity (#338: ingest integrity tests, count, digest and reopen checks after every ingest path | PRs/issues named: #338
98d0bab 2026-11-09 integration: consistency fixes | PRs/issues named: none
4108773 2026-11-09 integration: merge perf/312-native-columnar-frames again (#331 ea6dd0c: null vector rows of the to_columns matrix) | PRs/issues named: #331
e773cb0 2026-11-10 integration: merge perf/337-vector-vertex-loads again (#339 4cc08cf: column screen for create_vertices, vector blocks) | PRs/issues named: #339
dbb826f 2026-11-10 integration: merge perf/319-vertex-loads-columnar again (#335 447a950: Arrow vector columns stay Arrow on native, batches dropped a | PRs/issues named: #335
5bae44d 2026-11-10 integration: merge perf/337-vector-vertex-loads again (#339 cf945e3: tests only, the emoji row of the reworked test) | PRs/issues named: #339
dbe1670 2026-11-10 integration: merge perf/312-native-columnar-frames again (#331 c6c3999: tests only, 300 unread cursors stream instead of holding 30 | PRs/issues named: #331

## 26.11.1.post1 (dbe16709dd60cf1b5452e0a4b7667e2cfd180e80) .. 26.11.1.post2 (14548090045494d8ce1d1595aea813e84ee7fa67): 8 first-parent commits
34bde23 2026-11-10 integration: merge ci/post2-windows-crash-retry (aa223d0: Windows-only crash retry with rc and faulthandler trace, FLAKY-CRASH in t | PRs/issues named: #295 #347
7f71847 2026-11-10 integration: merge fix/340-to-dataframe-int64-exact (4d2db17: to_dataframe keeps an integer beyond 2**53 next to a float exact; ref | PRs/issues named: #340 #347
30ebf9b 2026-11-10 integration: merge ci/post2-windows-crash-retry again (fc7b5e2: DIRTY-EXIT event, correct log name in the #295 table, stale-XML gua | PRs/issues named: #295
ece871a 2026-11-10 integration: merge ci/post2-windows-crash-retry again (d82067d: nosec on the made-up token, portable signal numbers, black layout;  | PRs/issues named: none
56569a0 2026-11-10 integration: merge perf/jvm-arrow-vector-conversion (9914e93: float32 vector columns of an Arrow vertex load cross to Java as one m | PRs/issues named: #335 #347
f6b4044 2026-11-10 Tests: black 26.10.1 layout for test_arrow_vector_column_jvm.py (the pre-commit hook the CI runs; found by running the static gates | PRs/issues named: none
1fa8c5c 2026-11-10 Tests: the nosec B608 markers sit on the line bandit reports (black had moved them onto the closing line of a wrapped call; the CI  | PRs/issues named: none
1454809 2026-11-10 Test: the vector column heap test no longer uses tracemalloc (it crashed Python 3.11 in CI: SIGSEGV in a JVM thread after tracemall | PRs/issues named: none

## 26.11.1.post2 (14548090045494d8ce1d1595aea813e84ee7fa67) .. 26.11.1.post3 (55b427a51d2e0b7a6c8c4a95c97c06ded38fb10d): 9 first-parent commits
c1a7838 2026-11-14 Test: a TypedRows batch with no tagged value is decoded without an object_hook and without reading its side array (refs #315) | PRs/issues named: #315
650c3ee 2026-11-14 JVM to_list and iter_dicts: parse a TypedRows batch with no tag in its text without an object_hook and without reading its side arr | PRs/issues named: #315
04fd969 2026-11-14 Tests first: timestamp and date columns of insert_arrow and insert_dataframe on the JVM wheel (refs #315) | PRs/issues named: #315
ef38280 2026-11-14 JVM insert_arrow, insert_dataframe, insert_columns: a timestamp or date column crosses as one long[] of epoch ticks, not one JPype  | PRs/issues named: #315
a17daae 2026-11-14 Tests: a native transaction crossing is one foreign call, with no reply text, no free and no JSON decode (refs #315) | PRs/issues named: #315
452e93c 2026-11-14 Native transactions: arcadedb_n_tx returns the state as one integer, not a JSON text (refs #315) | PRs/issues named: #315
3db17be 2026-11-14 Test: save() of a saved record with auto-transaction on spends two crossings, not three (refs #317) | PRs/issues named: #317
e8e0c45 2026-11-14 Native: save() of a saved record does not ask for the transaction state when auto-transaction is on (refs #317) | PRs/issues named: #317
55b427a 2026-11-14 Tests: the nesting depth the native mark reports is the engine's, and no failed assert leaves a transaction open (refs #315) | PRs/issues named: #315

```

## Resource profile (INFO, never gating): process readings between phases; X/A of the peak RSS and of RssAnon at the end of the phase, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | arm | A peak MiB | X peak MiB | peak X/A [CI] | A anon MiB | X anon MiB | anon X/A [CI] | X anon B/op |
|---|---|---|---|---|---|---|---|---|
| n_cmd_insert_cell | B | 261.7 | 260.7 | 1.000 [0.993, 1.005] | 134.8 | 130.0 | 0.966 [0.956, 0.980] | -25094.1 |
| n_cmd_insert_cell | C | 261.7 | 255.9 | 0.977 [0.975, 0.984] | 134.8 | 130.5 | 0.962 [0.961, 0.979] | -24846.3 |
| n_cmd_insert_cell | D | 261.7 | 259.8 | 0.995 [0.991, 0.998] | 134.8 | 130.9 | 0.970 [0.959, 0.980] | -25024.5 |
| n_cmd_read_cell | B | 236.8 | 236.3 | 0.999 [0.993, 1.005] | 134.8 | 130.4 | 0.970 [0.960, 0.978] | 0.0 |
| n_cmd_read_cell | C | 236.8 | 231.1 | 0.974 [0.972, 0.984] | 134.8 | 130.6 | 0.967 [0.961, 0.984] | 0.0 |
| n_cmd_read_cell | D | 236.8 | 235.7 | 0.994 [0.991, 1.001] | 134.8 | 130.9 | 0.970 [0.963, 0.980] | 0.0 |
| n_cmd_delete_cell | B | 236.9 | 236.2 | 1.000 [0.994, 1.004] | 133.6 | 129.5 | 0.972 [0.961, 0.984] | -882.7 |
| n_cmd_delete_cell | C | 236.9 | 231.1 | 0.975 [0.972, 0.984] | 133.6 | 129.6 | 0.969 [0.962, 0.986] | -845.8 |
| n_cmd_delete_cell | D | 236.9 | 235.8 | 0.995 [0.992, 1.001] | 133.6 | 130.2 | 0.975 [0.968, 0.981] | -796.7 |
| n_cmd_update_cell | B | 237.0 | 236.6 | 1.000 [0.994, 1.005] | 134.8 | 130.3 | 0.970 [0.960, 0.979] | -22.5 |
| n_cmd_update_cell | C | 237.0 | 231.3 | 0.975 [0.972, 0.984] | 134.8 | 130.5 | 0.968 [0.960, 0.983] | -86.0 |
| n_cmd_update_cell | D | 237.0 | 236.0 | 0.995 [0.992, 1.001] | 134.8 | 130.8 | 0.970 [0.964, 0.979] | -73.7 |

## Summary

Gating cells (subject and controls, arms B, C, D): SLOWER 5, FASTER 1, SAME 3, UNRESOLVED 3, PARITY-FAIL 0, WEAK 0, INVALID 0, ERR 0.

GATE: complete (no gating cell is WEAK, INVALID, PARITY-FAIL, ERR or MISSING)

n_crudcell: ONSET: none (no arm is UPDATE-ONLY SLOWER: B SAME (controls moved: n_cmd_read_cell); C GLOBAL SHIFT (update SLOWER, controls moved: n_cmd_read_cell, n_cmd_delete_cell); D GLOBAL SHIFT (update SLOWER, controls moved: n_cmd_insert_cell))

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: ok (every gating cell has a verdict that is not WEAK or INVALID).**
ok
