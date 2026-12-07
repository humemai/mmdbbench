# ab.py score: native UPDATE through command(), the published wheels 26.11.1 (A, Z), post1 stand-in (B), post2 (C), post3 (D)

Kept runs: 130 (rounds 0..12); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. X/A below 1.00 = the arm is faster (latency per operation). Rule: README sections 3 and 4.

Wheels seen (arm:version:commit): A:26.11.1:2f28a328beb4, B:26.11.1.post1:dbe16709dd60, C:26.11.1.post2:145480900454, D:26.11.1.post3:55b427a51d2e, Z:26.11.1:2f28a328beb4

txWalFlush as the engine reported it (arm:text): A:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; B:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; C:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; D:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; Z:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl

## Verdicts (X/A median of the per-round ratios [95% CI] and clean pairs, per arm; A/A = Z/A)

| figure | role | A median us | Z median us | A/A [CI] | B median us | B/A [CI] (pairs) | B verdict | C median us | C/A [CI] (pairs) | C verdict | D median us | D/A [CI] (pairs) | D verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| n_cmd_insert | control | 68.095 | 68.041 | 1.000 [0.999, 1.002] | 68.212 | 1.000 [0.996, 1.005] (11) | SAME | 68.464 | 1.007 [1.004, 1.009] (12) | SAME | 64.407 | 0.945 [0.944, 0.948] (12) | FASTER |
| n_cmd_read | control | 20.481 | 20.442 | 1.002 [0.994, 1.007] | 20.980 | 1.027 [1.021, 1.032] (11) | UNRESOLVED | 20.735 | 1.012 [1.010, 1.021] (12) | SAME | 20.640 | 1.009 [0.999, 1.023] (12) | SAME |
| n_cmd_delete | control | 144.3 | 144.1 | 1.000 [0.997, 1.000] | 144.3 | 1.000 [0.998, 1.004] (11) | SAME | 144.0 | 0.998 [0.994, 1.005] (12) | SAME | 140.3 | 0.974 [0.970, 0.974] (12) | SAME |
| n_cmd_update | subject | 65.588 | 65.624 | 1.000 [0.998, 1.001] | 65.140 | 0.995 [0.989, 0.997] (11) | SAME | 65.370 | 0.996 [0.991, 0.999] (12) | SAME | 60.897 | 0.928 [0.926, 0.930] (12) | FASTER |
| n_cmd_insert_mean | info | 71.045 | 70.963 | 1.000 [0.997, 1.002] | 70.966 | 0.999 [0.994, 1.006] (11) | INFO:SAME | 71.449 | 1.007 [1.001, 1.011] (12) | INFO:SAME | 67.197 | 0.946 [0.944, 0.950] (12) | INFO:FASTER |
| n_cmd_read_mean | info | 21.052 | 21.051 | 1.003 [0.996, 1.008] | 21.581 | 1.029 [1.020, 1.034] (11) | INFO:UNRESOLVED | 21.328 | 1.012 [1.008, 1.020] (12) | INFO:SAME | 21.228 | 1.009 [0.996, 1.021] (12) | INFO:SAME |
| n_cmd_update_mean | info | 69.066 | 69.066 | 1.000 [0.997, 1.002] | 68.450 | 0.993 [0.988, 0.998] (11) | INFO:SAME | 68.789 | 0.994 [0.990, 0.998] (12) | INFO:SAME | 64.125 | 0.928 [0.925, 0.931] (12) | INFO:FASTER |
| n_cmd_delete_mean | info | 148.3 | 148.3 | 0.999 [0.998, 1.001] | 148.6 | 1.001 [0.997, 1.004] (11) | INFO:SAME | 148.2 | 1.000 [0.997, 1.003] (12) | INFO:SAME | 144.4 | 0.973 [0.972, 0.975] (12) | INFO:SAME |
| n_cmd_insert_1k | control | 66.481 | 66.232 | 1.001 [0.993, 1.006] | 66.323 | 0.999 [0.995, 1.003] (11) | SAME | 66.664 | 1.009 [0.999, 1.012] (11) | SAME | 62.460 | 0.939 [0.933, 0.950] (10) | FASTER |
| n_cmd_read_1k | control | 20.255 | 20.230 | 1.002 [0.996, 1.004] | 20.829 | 1.028 [1.025, 1.041] (11) | UNRESOLVED | 20.608 | 1.019 [1.011, 1.032] (11) | UNRESOLVED | 20.407 | 1.005 [0.994, 1.019] (10) | SAME |
| n_cmd_delete_1k | control | 127.7 | 127.8 | 1.001 [0.993, 1.009] | 127.3 | 1.001 [0.989, 1.005] (11) | SAME | 126.9 | 0.998 [0.987, 1.001] (11) | SAME | 124.1 | 0.970 [0.964, 0.979] (10) | UNRESOLVED |
| n_cmd_update_1k | subject | 65.869 | 65.232 | 0.993 [0.984, 1.009] | 64.911 | 0.986 [0.982, 0.997] (11) | SAME | 65.289 | 0.995 [0.983, 1.003] (11) | SAME | 60.466 | 0.922 [0.910, 0.933] (10) | FASTER |
| n_cmd_insert_1k_mean | info | 69.047 | 69.115 | 0.998 [0.986, 1.014] | 68.757 | 0.996 [0.985, 1.001] (11) | INFO:SAME | 69.380 | 1.005 [0.998, 1.012] (11) | INFO:SAME | 64.789 | 0.938 [0.928, 0.951] (10) | INFO:FASTER |
| n_cmd_read_1k_mean | info | 20.426 | 20.434 | 1.003 [0.995, 1.006] | 21.030 | 1.032 [1.026, 1.037] (11) | INFO:SLOWER | 20.906 | 1.029 [1.013, 1.038] (11) | INFO:UNRESOLVED | 20.640 | 1.013 [0.999, 1.020] (10) | INFO:SAME |
| n_cmd_update_1k_mean | info | 68.794 | 68.043 | 0.996 [0.983, 1.004] | 67.774 | 0.987 [0.983, 0.991] (11) | INFO:SAME | 67.662 | 0.993 [0.977, 0.998] (11) | INFO:SAME | 63.619 | 0.927 [0.915, 0.937] (10) | INFO:FASTER |
| n_cmd_delete_1k_mean | info | 130.1 | 130.4 | 1.000 [0.993, 1.010] | 129.8 | 0.998 [0.997, 1.003] (11) | INFO:SAME | 129.8 | 0.998 [0.992, 1.009] (11) | INFO:SAME | 126.2 | 0.968 [0.963, 0.976] (10) | INFO:FASTER |
| n_cmd_update_notx | info | 54.787 | 54.857 | 1.001 [1.000, 1.002] | 54.396 | 0.993 [0.988, 0.995] (11) | INFO:SAME | 53.808 | 0.982 [0.979, 0.983] (12) | INFO:SAME | 53.799 | 0.982 [0.979, 0.983] (12) | INFO:SAME |
| n_cmd_update_notx_mean | info | 58.859 | 58.840 | 1.000 [0.996, 1.003] | 58.444 | 0.992 [0.985, 0.994] (11) | INFO:SAME | 57.817 | 0.982 [0.977, 0.987] (12) | INFO:SAME | 57.825 | 0.980 [0.978, 0.985] (12) | INFO:SAME |

## Parity (the table after each phase, a scan of ckey, pkey, qty, against the generator; digest of the text in the run files)

| figure | A and Z | B | C | D |
|---|---|---|---|---|
| n_cmd_delete | ok ce36b375ef669f0b | ok ce36b375ef669f0b | ok ce36b375ef669f0b | ok ce36b375ef669f0b |
| n_cmd_delete_1k | ok ce36b375ef669f0b | ok ce36b375ef669f0b | ok ce36b375ef669f0b | ok ce36b375ef669f0b |
| n_cmd_insert | ok 8c7871d63aa58424 | ok 8c7871d63aa58424 | ok 8c7871d63aa58424 | ok 8c7871d63aa58424 |
| n_cmd_insert_1k | ok b25a9a028b8f1f6d | ok b25a9a028b8f1f6d | ok b25a9a028b8f1f6d | ok b25a9a028b8f1f6d |
| n_cmd_read | ok 8c7871d63aa58424 | ok 8c7871d63aa58424 | ok 8c7871d63aa58424 | ok 8c7871d63aa58424 |
| n_cmd_read_1k | ok b25a9a028b8f1f6d | ok b25a9a028b8f1f6d | ok b25a9a028b8f1f6d | ok b25a9a028b8f1f6d |
| n_cmd_state | ok cb93653b18a9823b | ok cb93653b18a9823b | ok cb93653b18a9823b | ok cb93653b18a9823b |
| n_cmd_update | ok e73b40fa0e0fbf5b | ok e73b40fa0e0fbf5b | ok e73b40fa0e0fbf5b | ok e73b40fa0e0fbf5b |
| n_cmd_update_1k | ok 15a680a9ad4e9cfa | ok 15a680a9ad4e9cfa | ok 15a680a9ad4e9cfa | ok 15a680a9ad4e9cfa |
| n_cmd_update_notx | ok da2c2e4b462071b3 | ok da2c2e4b462071b3 | ok da2c2e4b462071b3 | ok da2c2e4b462071b3 |
| warmup_state | ok ce36b375ef669f0b | ok ce36b375ef669f0b | ok ce36b375ef669f0b | ok ce36b375ef669f0b |

## BISECT (the rule of the README: onset = the first arm whose update is SLOWER while no control moved)

**n_crud** (20,000 operations per figure)

| arm | wheel | n_cmd_update X/A [CI] | classification |
|---|---|---|---|
| B | 26.11.1.post1 (CI build of the tag) | 0.995 [0.989, 0.997] | SAME |
| C | 26.11.1.post2 | 0.996 [0.991, 0.999] | SAME |
| D | 26.11.1.post3 | 0.928 [0.926, 0.930] | FASTER (controls moved: n_cmd_insert) |

ONSET: none (no arm is UPDATE-ONLY SLOWER: B SAME; C SAME; D FASTER (controls moved: n_cmd_insert))

Adjacent arms (the per-round ratio of the later to the earlier arm, update figure; DIFFER = the interval excludes 1.00 and the median is beyond 3 percent):

| pair | later/earlier [CI] (pairs) | |
|---|---|---|
| B (26.11.1.post1 (CI build of the tag)) vs A (26.11.1) | 0.995 [0.989, 0.997] (11) | SAME |
| C (26.11.1.post2) vs B (26.11.1.post1 (CI build of the tag)) | 1.000 [0.998, 1.008] (11) | SAME |
| D (26.11.1.post3) vs C (26.11.1.post2) | 0.932 [0.929, 0.936] (12) | DIFFER |

**n_crud1k** (1,000 operations per figure)

| arm | wheel | n_cmd_update_1k X/A [CI] | classification |
|---|---|---|---|
| B | 26.11.1.post1 (CI build of the tag) | 0.986 [0.982, 0.997] | SAME |
| C | 26.11.1.post2 | 0.995 [0.983, 1.003] | SAME |
| D | 26.11.1.post3 | 0.922 [0.910, 0.933] | FASTER (controls moved: n_cmd_insert_1k) |

ONSET: none (no arm is UPDATE-ONLY SLOWER: B SAME; C SAME; D FASTER (controls moved: n_cmd_insert_1k))

Adjacent arms (the per-round ratio of the later to the earlier arm, update figure; DIFFER = the interval excludes 1.00 and the median is beyond 3 percent):

| pair | later/earlier [CI] (pairs) | |
|---|---|---|
| B (26.11.1.post1 (CI build of the tag)) vs A (26.11.1) | 0.986 [0.982, 0.997] (11) | SAME |
| C (26.11.1.post2) vs B (26.11.1.post1 (CI build of the tag)) | 1.004 [1.000, 1.010] (12) | SAME |
| D (26.11.1.post3) vs C (26.11.1.post2) | 0.925 [0.919, 0.938] (11) | DIFFER |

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
| n_cmd_insert | B | 144.9 | 144.9 | 1.000 [0.999, 1.002] | 59.7 | 59.7 | 1.007 [0.993, 1.011] | -724.7 |
| n_cmd_insert | C | 144.9 | 145.4 | 1.003 [1.002, 1.005] | 59.7 | 60.1 | 1.005 [0.993, 1.018] | -709.9 |
| n_cmd_insert | D | 144.9 | 144.8 | 1.000 [0.997, 1.002] | 59.7 | 62.0 | 1.036 [1.027, 1.073] | -603.2 |
| n_cmd_read | B | 140.6 | 140.8 | 1.001 [1.001, 1.002] | 68.4 | 68.5 | 1.002 [0.995, 1.009] | 199.1 |
| n_cmd_read | C | 140.6 | 141.3 | 1.006 [1.000, 1.009] | 68.4 | 68.5 | 1.002 [0.994, 1.009] | 204.5 |
| n_cmd_read | D | 140.6 | 142.1 | 1.010 [1.008, 1.013] | 68.4 | 70.0 | 1.026 [1.023, 1.031] | 224.8 |
| n_cmd_delete | B | 146.0 | 146.4 | 1.003 [0.996, 1.006] | 71.5 | 72.1 | 1.004 [0.999, 1.011] | -96.4 |
| n_cmd_delete | C | 146.0 | 146.7 | 1.005 [1.001, 1.008] | 71.5 | 72.2 | 1.006 [1.000, 1.020] | -76.3 |
| n_cmd_delete | D | 146.0 | 147.7 | 1.011 [1.007, 1.014] | 71.5 | 72.1 | 1.008 [0.999, 1.020] | -156.5 |
| n_cmd_update | B | 145.1 | 145.5 | 1.003 [1.001, 1.006] | 70.9 | 71.7 | 1.008 [1.001, 1.021] | 88.9 |
| n_cmd_update | C | 145.1 | 145.9 | 1.006 [1.004, 1.009] | 70.9 | 71.1 | 1.005 [1.000, 1.011] | 74.8 |
| n_cmd_update | D | 145.1 | 147.3 | 1.015 [1.013, 1.020] | 70.9 | 74.1 | 1.037 [1.028, 1.049] | 113.8 |
| n_cmd_insert_1k | B | 143.6 | 143.8 | 1.002 [1.000, 1.005] | 72.3 | 72.4 | 1.002 [1.000, 1.004] | -36.9 |
| n_cmd_insert_1k | C | 143.6 | 144.2 | 1.005 [1.003, 1.005] | 72.3 | 72.4 | 1.002 [0.998, 1.003] | -24.6 |
| n_cmd_insert_1k | D | 143.6 | 143.4 | 1.000 [0.998, 1.009] | 72.3 | 72.6 | 1.005 [1.001, 1.007] | -47.1 |
| n_cmd_read_1k | B | 143.8 | 144.0 | 1.002 [1.000, 1.003] | 72.6 | 72.7 | 1.001 [0.999, 1.003] | 8.2 |
| n_cmd_read_1k | C | 143.8 | 144.4 | 1.003 [1.002, 1.004] | 72.6 | 72.6 | 1.001 [0.997, 1.002] | 20.5 |
| n_cmd_read_1k | D | 143.8 | 143.6 | 1.000 [0.999, 1.002] | 72.6 | 72.8 | 1.005 [1.001, 1.006] | 20.5 |
| n_cmd_delete_1k | B | 142.6 | 142.8 | 1.002 [1.000, 1.003] | 67.7 | 67.8 | 1.001 [0.998, 1.004] | -3831.8 |
| n_cmd_delete_1k | C | 142.6 | 143.2 | 1.005 [1.002, 1.009] | 67.7 | 67.8 | 1.002 [0.996, 1.010] | -3727.4 |
| n_cmd_delete_1k | D | 142.6 | 143.2 | 1.004 [1.003, 1.007] | 67.7 | 68.9 | 1.018 [1.014, 1.020] | -3610.6 |
| n_cmd_update_1k | B | 144.0 | 144.1 | 1.002 [1.001, 1.003] | 71.0 | 71.3 | 1.003 [0.999, 1.006] | -1437.7 |
| n_cmd_update_1k | C | 144.0 | 144.5 | 1.004 [1.003, 1.007] | 71.0 | 71.3 | 1.002 [0.996, 1.009] | -1407.0 |
| n_cmd_update_1k | D | 144.0 | 143.8 | 1.000 [0.999, 1.002] | 71.0 | 72.0 | 1.013 [1.008, 1.016] | -878.6 |
| n_cmd_update_notx | B | 154.2 | 155.5 | 1.009 [1.000, 1.014] | 79.1 | 79.6 | 1.011 [0.996, 1.023] | 238.3 |
| n_cmd_update_notx | C | 154.2 | 155.9 | 1.007 [0.997, 1.015] | 79.1 | 79.9 | 1.011 [1.006, 1.026] | 274.7 |
| n_cmd_update_notx | D | 154.2 | 155.9 | 1.009 [0.998, 1.014] | 79.1 | 79.8 | 1.007 [1.001, 1.017] | 90.6 |

## Summary

Gating cells (subject and controls, arms B, C, D): SLOWER 0, FASTER 4, SAME 16, UNRESOLVED 4, PARITY-FAIL 0, WEAK 0, INVALID 0, ERR 0.

GATE: complete (no gating cell is WEAK, INVALID, PARITY-FAIL, ERR or MISSING)

n_crud: ONSET: none (no arm is UPDATE-ONLY SLOWER: B SAME; C SAME; D FASTER (controls moved: n_cmd_insert))
n_crud1k: ONSET: none (no arm is UPDATE-ONLY SLOWER: B SAME; C SAME; D FASTER (controls moved: n_cmd_insert_1k))

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: ok (every gating cell has a verdict that is not WEAK or INVALID).**
ok
