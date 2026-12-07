# ab.py score: native UPDATE through command(), the published wheels 26.11.1 (A, Z), post1 stand-in (B), post2 (C), post3 (D)

Kept runs: 20 (rounds 0..1); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. X/A below 1.00 = the arm is faster (latency per operation). Rule: README sections 3 and 4.

Wheels seen (arm:version:commit): A:26.11.1:2f28a328beb4, B:26.11.1.post1:dbe16709dd60, C:26.11.1.post2:145480900454, D:26.11.1.post3:55b427a51d2e, Z:26.11.1:2f28a328beb4

txWalFlush as the engine reported it (arm:text): A:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; B:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; C:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; D:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; Z:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl

## Verdicts (X/A median of the per-round ratios [95% CI] and clean pairs, per arm; A/A = Z/A)

| figure | role | A median us | Z median us | A/A [CI] | B median us | B/A [CI] (pairs) | B verdict | C median us | C/A [CI] (pairs) | C verdict | D median us | D/A [CI] (pairs) | D verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| n_cmd_insert | control | 75.683 | 75.807 | - | 72.839 | - | WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median | 72.497 | - | WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median | 70.306 | - | WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_cmd_read | control | 22.402 | 21.951 | - | 24.046 | - | WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median | 23.151 | - | WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median | 22.712 | - | WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_cmd_delete | control | 126.4 | 129.3 | - | 130.9 | - | WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median | 127.7 | - | WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median | 125.0 | - | WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_cmd_update | subject | 73.958 | 75.626 | - | 75.381 | - | WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median | 75.063 | - | WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median | 69.291 | - | WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_cmd_insert_mean | info | 88.780 | 88.737 | - | 84.542 | - | WEAK 1 clean pairs (< 10) | 85.158 | - | WEAK 1 clean pairs (< 10) | 82.518 | - | WEAK 0 clean pairs (< 10) |
| n_cmd_read_mean | info | 22.932 | 22.338 | - | 24.243 | - | WEAK 1 clean pairs (< 10) | 23.718 | - | WEAK 1 clean pairs (< 10) | 23.323 | - | WEAK 0 clean pairs (< 10) |
| n_cmd_update_mean | info | 84.209 | 86.696 | - | 87.136 | - | WEAK 1 clean pairs (< 10) | 85.616 | - | WEAK 1 clean pairs (< 10) | 80.870 | - | WEAK 0 clean pairs (< 10) |
| n_cmd_delete_mean | info | 134.8 | 139.6 | - | 141.1 | - | WEAK 1 clean pairs (< 10) | 138.1 | - | WEAK 1 clean pairs (< 10) | 135.3 | - | WEAK 0 clean pairs (< 10) |
| n_cmd_insert_1k | control | 71.494 | 76.739 | - | 73.646 | - | WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median | 75.905 | - | WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median | 69.236 | - | WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_cmd_read_1k | control | 22.312 | 22.463 | - | 23.385 | - | WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median | 22.902 | - | WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median | 22.230 | - | WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_cmd_delete_1k | control | 124.6 | 126.6 | - | 123.2 | - | WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median | 122.0 | - | WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median | 127.3 | - | WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_cmd_update_1k | subject | 74.970 | 73.942 | - | 70.881 | - | WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median | 70.735 | - | WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median | 68.713 | - | WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median |
| n_cmd_insert_1k_mean | info | 74.343 | 78.461 | - | 75.422 | - | WEAK 0 clean pairs (< 10) | 77.935 | - | WEAK 0 clean pairs (< 10) | 71.601 | - | WEAK 0 clean pairs (< 10) |
| n_cmd_read_1k_mean | info | 22.577 | 23.117 | - | 23.631 | - | WEAK 0 clean pairs (< 10) | 23.177 | - | WEAK 0 clean pairs (< 10) | 22.519 | - | WEAK 0 clean pairs (< 10) |
| n_cmd_update_1k_mean | info | 101.9 | 100.9 | - | 98.028 | - | WEAK 0 clean pairs (< 10) | 93.754 | - | WEAK 0 clean pairs (< 10) | 91.356 | - | WEAK 0 clean pairs (< 10) |
| n_cmd_delete_1k_mean | info | 126.4 | 126.4 | - | 124.6 | - | WEAK 0 clean pairs (< 10) | 122.8 | - | WEAK 0 clean pairs (< 10) | 127.7 | - | WEAK 0 clean pairs (< 10) |
| n_cmd_update_notx | info | 61.699 | 60.135 | - | 61.478 | - | WEAK 1 clean pairs (< 10) | 60.014 | - | WEAK 1 clean pairs (< 10) | 61.346 | - | WEAK 0 clean pairs (< 10) |
| n_cmd_update_notx_mean | info | 71.986 | 70.778 | - | 72.361 | - | WEAK 1 clean pairs (< 10) | 70.610 | - | WEAK 1 clean pairs (< 10) | 73.166 | - | WEAK 0 clean pairs (< 10) |

## Parity (the table after each phase, a scan of ckey, pkey, qty, against the generator; digest of the text in the run files)

| figure | A and Z | B | C | D |
|---|---|---|---|---|
| n_cmd_delete | ok ce36b375ef669f0b | ok ce36b375ef669f0b | ok ce36b375ef669f0b | ok ce36b375ef669f0b |
| n_cmd_delete_1k | ok ce36b375ef669f0b | ok ce36b375ef669f0b | ok ce36b375ef669f0b | ok ce36b375ef669f0b |
| n_cmd_insert | ok 3e23b4f7b7b2171d | ok 3e23b4f7b7b2171d | ok 3e23b4f7b7b2171d | ok 3e23b4f7b7b2171d |
| n_cmd_insert_1k | ok e93d1997c549e3e2 | ok e93d1997c549e3e2 | ok e93d1997c549e3e2 | ok e93d1997c549e3e2 |
| n_cmd_read | ok 3e23b4f7b7b2171d | ok 3e23b4f7b7b2171d | ok 3e23b4f7b7b2171d | ok 3e23b4f7b7b2171d |
| n_cmd_read_1k | ok e93d1997c549e3e2 | ok e93d1997c549e3e2 | ok e93d1997c549e3e2 | ok e93d1997c549e3e2 |
| n_cmd_state | ok cb93653b18a9823b | ok cb93653b18a9823b | ok cb93653b18a9823b | ok cb93653b18a9823b |
| n_cmd_update | ok 3e09f6f575afc702 | ok 3e09f6f575afc702 | ok 3e09f6f575afc702 | ok 3e09f6f575afc702 |
| n_cmd_update_1k | ok dfa2aa5bf35ddcfd | ok dfa2aa5bf35ddcfd | ok dfa2aa5bf35ddcfd | ok dfa2aa5bf35ddcfd |
| n_cmd_update_notx | ok 7981b64b960fe33f | ok 7981b64b960fe33f | ok 7981b64b960fe33f | ok 7981b64b960fe33f |
| warmup_state | ok ce36b375ef669f0b | ok ce36b375ef669f0b | ok ce36b375ef669f0b | ok ce36b375ef669f0b |

## BISECT (the rule of the README: onset = the first arm whose update is SLOWER while no control moved)

**n_crud** (20,000 operations per figure)

| arm | wheel | n_cmd_update X/A [CI] | classification |
|---|---|---|---|
| B | 26.11.1.post1 (CI build of the tag) | - | INCONCLUSIVE (update figure WEAK) |
| C | 26.11.1.post2 | - | INCONCLUSIVE (update figure WEAK) |
| D | 26.11.1.post3 | - | INCONCLUSIVE (update figure WEAK) |

ONSET: none (no arm is UPDATE-ONLY SLOWER: B INCONCLUSIVE (update figure WEAK); C INCONCLUSIVE (update figure WEAK); D INCONCLUSIVE (update figure WEAK))

Adjacent arms (the per-round ratio of the later to the earlier arm, update figure; DIFFER = the interval excludes 1.00 and the median is beyond 3 percent):

| pair | later/earlier [CI] (pairs) | |
|---|---|---|
| B vs A | - | no pairs |
| C vs B | - | no pairs |
| D vs C | - | no pairs |

**n_crud1k** (1,000 operations per figure)

| arm | wheel | n_cmd_update_1k X/A [CI] | classification |
|---|---|---|---|
| B | 26.11.1.post1 (CI build of the tag) | - | INCONCLUSIVE (update figure WEAK) |
| C | 26.11.1.post2 | - | INCONCLUSIVE (update figure WEAK) |
| D | 26.11.1.post3 | - | INCONCLUSIVE (update figure WEAK) |

ONSET: none (no arm is UPDATE-ONLY SLOWER: B INCONCLUSIVE (update figure WEAK); C INCONCLUSIVE (update figure WEAK); D INCONCLUSIVE (update figure WEAK))

Adjacent arms (the per-round ratio of the later to the earlier arm, update figure; DIFFER = the interval excludes 1.00 and the median is beyond 3 percent):

| pair | later/earlier [CI] (pairs) | |
|---|---|---|
| B vs A | - | no pairs |
| C vs B | - | no pairs |
| D vs C | - | no pairs |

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
| n_cmd_insert | B | 147.8 | 147.8 | - | 77.1 | 77.1 | - | 7383.0 |
| n_cmd_insert | C | 147.8 | 148.3 | - | 77.1 | 77.2 | - | 7577.6 |
| n_cmd_insert | D | 147.8 | 147.1 | - | 77.1 | 76.7 | - | 7270.4 |
| n_cmd_read | B | 147.8 | 147.8 | - | 77.1 | 77.1 | - | 0.0 |
| n_cmd_read | C | 147.8 | 148.3 | - | 77.1 | 77.2 | - | 0.0 |
| n_cmd_read | D | 147.8 | 147.1 | - | 77.1 | 76.7 | - | 0.0 |
| n_cmd_delete | B | 148.7 | 148.7 | - | 77.8 | 77.7 | - | 399.4 |
| n_cmd_delete | C | 148.7 | 149.3 | - | 77.8 | 77.7 | - | 378.9 |
| n_cmd_delete | D | 148.7 | 148.4 | - | 77.8 | 77.5 | - | 368.6 |
| n_cmd_update | B | 148.5 | 148.5 | - | 77.5 | 77.5 | - | 921.6 |
| n_cmd_update | C | 148.5 | 149.0 | - | 77.5 | 77.6 | - | 1024.0 |
| n_cmd_update | D | 148.5 | 148.1 | - | 77.5 | 77.4 | - | 1761.3 |
| n_cmd_insert_1k | B | 144.8 | 144.9 | - | 74.3 | 74.3 | - | 0.0 |
| n_cmd_insert_1k | C | 144.8 | 145.3 | - | 74.3 | 74.3 | - | 0.0 |
| n_cmd_insert_1k | D | 144.8 | 144.2 | - | 74.3 | 73.9 | - | 0.0 |
| n_cmd_read_1k | B | 144.8 | 144.9 | - | 74.3 | 74.3 | - | 0.0 |
| n_cmd_read_1k | C | 144.8 | 145.3 | - | 74.3 | 74.3 | - | 0.0 |
| n_cmd_read_1k | D | 144.8 | 144.2 | - | 74.3 | 73.9 | - | 0.0 |
| n_cmd_delete_1k | B | 147.3 | 147.6 | - | 76.6 | 77.0 | - | 0.0 |
| n_cmd_delete_1k | C | 147.3 | 147.8 | - | 76.6 | 76.6 | - | 0.0 |
| n_cmd_delete_1k | D | 147.3 | 146.8 | - | 76.6 | 76.3 | - | 0.0 |
| n_cmd_update_1k | B | 147.4 | 147.9 | - | 76.6 | 77.0 | - | 14192.6 |
| n_cmd_update_1k | C | 147.4 | 148.0 | - | 76.6 | 76.6 | - | 12308.5 |
| n_cmd_update_1k | D | 147.4 | 147.1 | - | 76.6 | 76.3 | - | 12492.8 |
| n_cmd_update_notx | B | 147.7 | 148.1 | - | 76.6 | 76.8 | - | -1177.6 |
| n_cmd_update_notx | C | 147.7 | 148.3 | - | 76.6 | 76.7 | - | -1136.6 |
| n_cmd_update_notx | D | 147.7 | 148.8 | - | 76.6 | 77.7 | - | 20.5 |

## Summary

Gating cells (subject and controls, arms B, C, D): SLOWER 0, FASTER 0, SAME 0, UNRESOLVED 0, PARITY-FAIL 0, WEAK 24, INVALID 0, ERR 0.

GATE: INCOMPLETE (n_cmd_delete B, n_cmd_delete C, n_cmd_delete D, n_cmd_delete_1k B, n_cmd_delete_1k C, n_cmd_delete_1k D, n_cmd_insert B, n_cmd_insert C, n_cmd_insert D, n_cmd_insert_1k B, n_cmd_insert_1k C, n_cmd_insert_1k D, n_cmd_read B, n_cmd_read C, n_cmd_read D, n_cmd_read_1k B, n_cmd_read_1k C, n_cmd_read_1k D, n_cmd_update B, n_cmd_update C, n_cmd_update D, n_cmd_update_1k B, n_cmd_update_1k C, n_cmd_update_1k D)

n_crud: ONSET: none (no arm is UPDATE-ONLY SLOWER: B INCONCLUSIVE (update figure WEAK); C INCONCLUSIVE (update figure WEAK); D INCONCLUSIVE (update figure WEAK))
n_crud1k: ONSET: none (no arm is UPDATE-ONLY SLOWER: B INCONCLUSIVE (update figure WEAK); C INCONCLUSIVE (update figure WEAK); D INCONCLUSIVE (update figure WEAK))

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (24 item(s); first: n_cmd_insert B: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; n_cmd_insert C: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; n_cmd_insert D: WEAK 0 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; n_cmd_read B: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median; n_cmd_read C: WEAK 1 clean pairs (< 10); A/A has fewer than 10 clean pairs or a CI wider than 0.10 x its median), not reportable until rerun.**
WEAK 24
