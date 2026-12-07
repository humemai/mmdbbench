# ab.py score: native UPDATE through command(), the published wheels 26.11.1 (A, Z), post1 stand-in (B), post2 (C), post3 (D)

Kept runs: 65 (rounds 0..12); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. X/A below 1.00 = the arm is faster (latency per operation). Rule: README sections 3 and 4.

Wheels seen (arm:version:commit): A:26.11.1:2f28a328beb4, B:26.11.1.post1:dbe16709dd60, C:26.11.1.post2:145480900454, D:26.11.1.post3:55b427a51d2e, Z:26.11.1:2f28a328beb4

txWalFlush as the engine reported it (arm:text): A:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; B:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; C:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; D:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; Z:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl

## Verdicts (X/A median of the per-round ratios [95% CI] and clean pairs, per arm; A/A = Z/A)

| figure | role | A median us | Z median us | A/A [CI] | B median us | B/A [CI] (pairs) | B verdict | C median us | C/A [CI] (pairs) | C verdict | D median us | D/A [CI] (pairs) | D verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| n_cmd_insert_cell | control | 67.211 | 67.029 | 0.996 [0.995, 1.000] | 67.229 | 0.999 [0.995, 1.005] (12) | SAME | 67.552 | 1.004 [1.002, 1.009] (12) | SAME | 63.660 | 0.947 [0.944, 0.951] (12) | FASTER |
| n_cmd_read_cell | control | 20.435 | 20.398 | 0.993 [0.990, 1.009] | 21.186 | 1.035 [1.023, 1.048] (12) | SLOWER | 20.890 | 1.022 [1.013, 1.039] (12) | UNRESOLVED | 20.740 | 1.012 [1.009, 1.024] (12) | SAME |
| n_cmd_delete_cell | control | 127.4 | 128.1 | 1.003 [0.991, 1.008] | 128.0 | 1.008 [0.992, 1.013] (12) | SAME | 128.1 | 0.999 [0.997, 1.017] (12) | SAME | 124.1 | 0.974 [0.968, 0.980] (12) | UNRESOLVED |
| n_cmd_update_cell | subject | 65.898 | 65.416 | 0.996 [0.985, 1.001] | 64.908 | 0.987 [0.978, 0.994] (12) | SAME | 64.999 | 0.991 [0.984, 0.997] (12) | SAME | 60.809 | 0.921 [0.917, 0.940] (12) | FASTER |
| n_cmd_insert_cell_mean | info | 80.261 | 80.379 | 0.999 [0.996, 1.006] | 79.852 | 0.999 [0.897, 1.003] (12) | WEAK CI [0.897, 1.003] wider than 0.10 x median 0.999 | 79.953 | 0.995 [0.973, 1.001] (12) | INFO:SAME | 76.306 | 0.951 [0.938, 0.957] (12) | INFO:FASTER |
| n_cmd_read_cell_mean | info | 20.659 | 20.674 | 0.994 [0.989, 1.009] | 21.409 | 1.046 [1.022, 1.253] (12) | WEAK CI [1.022, 1.253] wider than 0.10 x median 1.046 | 21.415 | 1.040 [1.022, 1.063] (12) | INFO:SLOWER | 21.525 | 1.045 [1.005, 1.067] (12) | INFO:SLOWER |
| n_cmd_update_cell_mean | info | 68.658 | 68.181 | 0.991 [0.983, 1.003] | 67.520 | 0.986 [0.977, 0.994] (12) | INFO:SAME | 67.447 | 0.984 [0.976, 0.992] (12) | INFO:SAME | 63.489 | 0.924 [0.915, 0.934] (12) | INFO:FASTER |
| n_cmd_delete_cell_mean | info | 130.7 | 131.0 | 1.005 [0.996, 1.006] | 130.9 | 1.000 [0.994, 1.004] (12) | INFO:SAME | 131.1 | 1.001 [0.990, 1.008] (12) | INFO:SAME | 127.0 | 0.974 [0.963, 0.981] (12) | INFO:UNRESOLVED |
| n_cmd_neworder_cell | info | 155.6 | 155.7 | 1.002 [0.992, 1.005] | 157.1 | 1.008 [1.001, 1.011] (12) | INFO:SAME | 158.4 | 1.017 [1.015, 1.019] (12) | INFO:SAME | 153.2 | 0.982 [0.978, 0.989] (12) | INFO:SAME |
| n_cmd_neworder_cell_mean | info | 166.6 | 167.1 | 1.000 [0.996, 1.009] | 170.2 | 1.017 [1.010, 1.024] (12) | INFO:SAME | 170.5 | 1.021 [1.013, 1.027] (12) | INFO:SAME | 164.8 | 0.987 [0.980, 0.995] (12) | INFO:SAME |
| n_cmd_payment_cell | info | 130.3 | 130.6 | 1.002 [0.990, 1.006] | 131.6 | 1.010 [1.006, 1.014] (12) | INFO:SAME | 132.6 | 1.017 [1.015, 1.020] (12) | INFO:SAME | 128.6 | 0.987 [0.979, 0.993] (12) | INFO:SAME |
| n_cmd_payment_cell_mean | info | 133.3 | 133.8 | 0.998 [0.991, 1.009] | 135.7 | 1.015 [1.005, 1.023] (12) | INFO:SAME | 136.8 | 1.028 [1.014, 1.031] (12) | INFO:UNRESOLVED | 132.2 | 0.987 [0.982, 0.997] (12) | INFO:SAME |
| n_cell_build_s | info | 5.021 | 5.022 | 1.003 [0.996, 1.006] | 3.688 | 0.735 [0.732, 0.742] (12) | INFO:FASTER | 3.709 | 0.740 [0.733, 0.744] (12) | INFO:FASTER | 3.672 | 0.732 [0.729, 0.737] (12) | INFO:FASTER |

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
| B | 26.11.1.post1 (CI build of the tag) | 0.987 [0.978, 0.994] | SAME (controls moved: n_cmd_read_cell) |
| C | 26.11.1.post2 | 0.991 [0.984, 0.997] | SAME |
| D | 26.11.1.post3 | 0.921 [0.917, 0.940] | FASTER (controls moved: n_cmd_insert_cell) |

ONSET: none (no arm is UPDATE-ONLY SLOWER: B SAME (controls moved: n_cmd_read_cell); C SAME; D FASTER (controls moved: n_cmd_insert_cell))

Adjacent arms (the per-round ratio of the later to the earlier arm, update figure; DIFFER = the interval excludes 1.00 and the median is beyond 3 percent):

| pair | later/earlier [CI] (pairs) | |
|---|---|---|
| B (26.11.1.post1 (CI build of the tag)) vs A (26.11.1) | 0.987 [0.978, 0.994] (12) | SAME |
| C (26.11.1.post2) vs B (26.11.1.post1 (CI build of the tag)) | 1.001 [0.998, 1.009] (12) | SAME |
| D (26.11.1.post3) vs C (26.11.1.post2) | 0.936 [0.929, 0.947] (12) | DIFFER |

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
| n_cmd_insert_cell | B | 255.8 | 256.1 | 1.002 [0.987, 1.007] | 134.1 | 131.0 | 0.982 [0.970, 1.128] | -24201.2 |
| n_cmd_insert_cell | C | 255.8 | 250.1 | 0.977 [0.963, 0.984] | 134.1 | 130.4 | 0.975 [0.958, 0.987] | -24377.3 |
| n_cmd_insert_cell | D | 255.8 | 254.9 | 0.996 [0.984, 1.000] | 134.1 | 129.9 | 0.976 [0.960, 0.980] | -24997.9 |
| n_cmd_read_cell | B | 231.2 | 232.0 | 1.006 [0.999, 1.092] | 134.1 | 131.0 | 0.980 [0.972, 0.988] | 0.0 |
| n_cmd_read_cell | C | 231.2 | 226.1 | 0.979 [0.971, 0.984] | 134.1 | 130.5 | 0.976 [0.962, 0.986] | 0.0 |
| n_cmd_read_cell | D | 231.2 | 230.8 | 1.001 [0.989, 1.004] | 134.1 | 130.9 | 0.980 [0.961, 0.984] | 483.3 |
| n_cmd_delete_cell | B | 231.2 | 232.1 | 1.004 [1.003, 1.010] | 132.9 | 130.3 | 0.981 [0.974, 0.991] | -854.0 |
| n_cmd_delete_cell | C | 231.2 | 226.1 | 0.980 [0.971, 0.985] | 132.9 | 129.4 | 0.978 [0.960, 0.990] | -1089.5 |
| n_cmd_delete_cell | D | 231.2 | 230.9 | 1.002 [0.989, 1.005] | 132.9 | 129.8 | 0.981 [0.961, 0.984] | -1153.0 |
| n_cmd_update_cell | B | 231.4 | 232.3 | 1.006 [1.001, 1.010] | 134.0 | 131.0 | 0.980 [0.975, 0.990] | -4.1 |
| n_cmd_update_cell | C | 231.4 | 226.4 | 0.980 [0.970, 0.985] | 134.0 | 130.4 | 0.978 [0.962, 0.987] | 178.2 |
| n_cmd_update_cell | D | 231.4 | 231.0 | 1.001 [0.990, 1.004] | 134.0 | 131.0 | 0.981 [0.962, 0.987] | 192.5 |

## Summary

Gating cells (subject and controls, arms B, C, D): SLOWER 1, FASTER 2, SAME 7, UNRESOLVED 2, PARITY-FAIL 0, WEAK 0, INVALID 0, ERR 0.

GATE: complete (no gating cell is WEAK, INVALID, PARITY-FAIL, ERR or MISSING)

n_crudcell: ONSET: none (no arm is UPDATE-ONLY SLOWER: B SAME (controls moved: n_cmd_read_cell); C SAME; D FASTER (controls moved: n_cmd_insert_cell))

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: ok (every gating cell has a verdict that is not WEAK or INVALID).**
ok
