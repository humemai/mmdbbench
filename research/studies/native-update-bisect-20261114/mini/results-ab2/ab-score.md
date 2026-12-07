# ab.py score: native UPDATE through command(), VARIANT rebuild (README amendment 5): A and Z = 26.11.1 published, B = post3 CI-BUILT, C = post3 PUBLISHED, D = post2 published

Kept runs: 105 (rounds 0..20); runs without CHECK ok: 0; cpus seen: 2; ab.py --noise, ABBA, round 0 dropped. X/A below 1.00 = the arm is faster (latency per operation). Rule: README sections 3 and 4.

Wheels seen (arm:version:commit): A:26.11.1:2f28a328beb4, B:26.11.1.post3:55b427a51d2e, C:26.11.1.post3:55b427a51d2e, D:26.11.1.post2:145480900454, Z:26.11.1:2f28a328beb4

txWalFlush as the engine reported it (arm:text): A:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; B:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; C:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; D:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl; Z:,_{'key':_'arcadedb.txWalFlush',_'value':_0,_'description':_'Flushes_the_WAL_on_disk_at_commit_time._It_can_be_0_=_no_fl

## Verdicts (X/A median of the per-round ratios [95% CI] and clean pairs, per arm; A/A = Z/A)

| figure | role | A median us | Z median us | A/A [CI] | B median us | B/A [CI] (pairs) | B verdict | C median us | C/A [CI] (pairs) | C verdict | D median us | D/A [CI] (pairs) | D verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| n_cmd_insert_cell | control | 79.729 | 79.913 | 1.003 [0.992, 1.010] | 87.959 | 1.100 [1.037, 1.193] (20) | WEAK CI [1.037, 1.193] wider than 0.10 x median 1.100 | 74.510 | 0.932 [0.924, 0.941] (20) | FASTER | 79.250 | 0.993 [0.986, 0.997] (20) | SAME |
| n_cmd_read_cell | control | 23.652 | 23.699 | 1.003 [0.998, 1.015] | 24.427 | 1.034 [1.027, 1.044] (20) | SLOWER | 24.278 | 1.026 [1.022, 1.031] (20) | UNRESOLVED | 24.734 | 1.046 [1.035, 1.059] (20) | SLOWER |
| n_cmd_delete_cell | control | 166.6 | 167.6 | 1.003 [0.998, 1.006] | 162.5 | 0.975 [0.974, 0.977] (20) | SAME | 172.0 | 1.032 [1.008, 1.045] (20) | SLOWER | 178.1 | 1.074 [1.059, 1.092] (20) | SLOWER |
| n_cmd_update_cell | subject | 73.493 | 73.407 | 1.004 [0.988, 1.010] | 71.716 | 0.976 [0.971, 0.981] (20) | SAME | 97.028 | 1.323 [1.313, 1.331] (20) | SLOWER | 102.5 | 1.390 [1.385, 1.408] (20) | SLOWER |
| n_cmd_insert_cell_mean | info | 98.961 | 99.745 | 1.012 [0.981, 1.026] | 104.8 | 1.042 [1.035, 1.056] (20) | INFO:SLOWER | 91.441 | 0.920 [0.897, 0.935] (20) | INFO:FASTER | 95.756 | 0.962 [0.943, 0.971] (20) | INFO:FASTER |
| n_cmd_read_cell_mean | info | 23.827 | 23.922 | 1.003 [1.000, 1.019] | 24.884 | 1.050 [1.035, 1.061] (20) | INFO:SLOWER | 24.525 | 1.033 [1.020, 1.040] (20) | INFO:SLOWER | 25.162 | 1.056 [1.042, 1.075] (20) | INFO:SLOWER |
| n_cmd_update_cell_mean | info | 76.546 | 76.550 | 1.002 [0.991, 1.010] | 74.033 | 0.966 [0.962, 0.971] (20) | INFO:FASTER | 94.703 | 1.233 [1.227, 1.249] (20) | INFO:SLOWER | 100.3 | 1.307 [1.304, 1.326] (20) | INFO:SLOWER |
| n_cmd_delete_cell_mean | info | 170.4 | 170.8 | 1.001 [0.999, 1.004] | 165.6 | 0.971 [0.969, 0.975] (20) | INFO:UNRESOLVED | 175.0 | 1.030 [1.009, 1.038] (20) | INFO:UNRESOLVED | 182.3 | 1.072 [1.059, 1.088] (20) | INFO:SLOWER |
| n_cmd_neworder_cell | info | 199.6 | 200.4 | 1.005 [0.997, 1.018] | 196.0 | 0.986 [0.985, 0.989] (20) | INFO:SAME | 209.2 | 1.043 [1.005, 1.065] (20) | INFO:SLOWER | 204.5 | 1.030 [1.024, 1.032] (20) | INFO:UNRESOLVED |
| n_cmd_neworder_cell_mean | info | 214.0 | 215.0 | 1.002 [0.998, 1.021] | 211.8 | 0.994 [0.988, 1.000] (20) | INFO:SAME | 222.3 | 1.039 [1.026, 1.048] (20) | INFO:SLOWER | 221.3 | 1.038 [1.027, 1.049] (20) | INFO:SLOWER |
| n_cmd_payment_cell | info | 168.8 | 168.3 | 1.001 [0.995, 1.006] | 165.1 | 0.981 [0.974, 0.990] (20) | INFO:SAME | 169.6 | 1.009 [1.003, 1.017] (20) | INFO:SAME | 177.0 | 1.047 [1.042, 1.054] (20) | INFO:SLOWER |
| n_cmd_payment_cell_mean | info | 169.6 | 170.2 | 1.002 [0.994, 1.012] | 166.8 | 0.984 [0.974, 0.998] (20) | INFO:SAME | 175.9 | 1.040 [1.028, 1.045] (20) | INFO:SLOWER | 183.2 | 1.080 [1.073, 1.088] (20) | INFO:SLOWER |
| n_cell_build_s | info | 7.038 | 7.052 | 1.002 [0.998, 1.011] | 5.135 | 0.727 [0.720, 0.740] (20) | INFO:FASTER | 5.040 | 0.715 [0.712, 0.723] (20) | INFO:FASTER | 5.057 | 0.719 [0.714, 0.732] (20) | INFO:FASTER |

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

## VARIANT READING (README amendment 5: the release-order onset rule does not apply to this arm set)

**n_crudcell** (1,000, after the cell's load and OLTP warm-up operations per figure)

| arm | wheel | n_cmd_update_cell X/A [CI] | classification |
|---|---|---|---|
| B | 26.11.1.post3 CI-BUILT (run 43520464492) | 0.976 [0.971, 0.981] | INCONCLUSIVE (a control is WEAK) |
| C | 26.11.1.post3 PUBLISHED | 1.323 [1.313, 1.331] | GLOBAL SHIFT (update SLOWER, controls moved: n_cmd_insert_cell, n_cmd_delete_cell) |
| D | 26.11.1.post2 published | 1.390 [1.385, 1.408] | GLOBAL SHIFT (update SLOWER, controls moved: n_cmd_read_cell, n_cmd_delete_cell) |

VARIANT READING 2: BUILD EFFECT (the published post3 wheel is slower than the CI build of the same commit, which is as fast as 26.11.1)

Adjacent arms (the per-round ratio of the later to the earlier arm, update figure; DIFFER = the interval excludes 1.00 and the median is beyond 3 percent):

| pair | later/earlier [CI] (pairs) | |
|---|---|---|
| B (26.11.1.post3 CI-BUILT (run 43520464492)) vs A (26.11.1 published) | 0.976 [0.971, 0.981] (20) | SAME |
| C (26.11.1.post3 PUBLISHED) vs B (26.11.1.post3 CI-BUILT (run 43520464492)) | 1.359 [1.347, 1.362] (20) | DIFFER |
| D (26.11.1.post2 published) vs C (26.11.1.post3 PUBLISHED) | 1.055 [1.048, 1.059] (20) | DIFFER |

PRs between the adjacent arms (listed by `prs_between.sh` from the git history of the bindings, first-parent merges; file prs-between.txt; read the section of the range the onset or a DIFFER line names):

```
(variant: the PR ranges of the release order do not apply to this arm set)
```

## Resource profile (INFO, never gating): process readings between phases; X/A of the peak RSS and of RssAnon at the end of the phase, with their ab.py intervals; anon growth per operation (median over rounds >= 1)

| figure | arm | A peak MiB | X peak MiB | peak X/A [CI] | A anon MiB | X anon MiB | anon X/A [CI] | X anon B/op |
|---|---|---|---|---|---|---|---|---|
| n_cmd_insert_cell | B | 261.6 | 260.4 | 0.995 [0.991, 0.996] | 134.8 | 130.5 | 0.965 [0.956, 0.973] | -24545.3 |
| n_cmd_insert_cell | C | 261.6 | 260.1 | 0.995 [0.992, 1.000] | 134.8 | 130.8 | 0.967 [0.963, 0.975] | -24975.4 |
| n_cmd_insert_cell | D | 261.6 | 255.0 | 0.974 [0.970, 0.977] | 134.8 | 130.2 | 0.965 [0.962, 0.970] | -24713.2 |
| n_cmd_read_cell | B | 236.9 | 236.4 | 0.997 [0.995, 0.999] | 134.9 | 130.9 | 0.969 [0.964, 0.972] | 0.0 |
| n_cmd_read_cell | C | 236.9 | 235.7 | 0.995 [0.992, 0.998] | 134.9 | 130.8 | 0.970 [0.965, 0.975] | 0.0 |
| n_cmd_read_cell | D | 236.9 | 230.9 | 0.975 [0.973, 0.977] | 134.9 | 130.6 | 0.969 [0.965, 0.971] | 0.0 |
| n_cmd_delete_cell | B | 236.8 | 236.4 | 0.998 [0.995, 0.999] | 133.6 | 130.0 | 0.971 [0.965, 0.974] | -972.8 |
| n_cmd_delete_cell | C | 236.8 | 235.8 | 0.996 [0.993, 0.999] | 133.6 | 130.2 | 0.973 [0.967, 0.978] | -825.3 |
| n_cmd_delete_cell | D | 236.8 | 231.1 | 0.977 [0.974, 0.978] | 133.6 | 129.7 | 0.970 [0.967, 0.974] | -917.5 |
| n_cmd_update_cell | B | 237.1 | 236.7 | 0.997 [0.995, 0.999] | 134.8 | 130.8 | 0.969 [0.965, 0.973] | -47.1 |
| n_cmd_update_cell | C | 237.1 | 236.0 | 0.996 [0.993, 0.999] | 134.8 | 130.8 | 0.971 [0.966, 0.975] | -59.4 |
| n_cmd_update_cell | D | 237.1 | 231.2 | 0.976 [0.974, 0.977] | 134.8 | 130.5 | 0.971 [0.967, 0.972] | 49.2 |

## Summary

Gating cells (subject and controls, arms B, C, D): SLOWER 6, FASTER 1, SAME 3, UNRESOLVED 1, PARITY-FAIL 0, WEAK 1, INVALID 0, ERR 0.

GATE: INCOMPLETE (n_cmd_insert_cell B)

n_crudcell: VARIANT READING 2: BUILD EFFECT (the published post3 wheel is slower than the CI build of the same commit, which is as fast as 26.11.1)

Runs without CHECK ok (kept on disk, left out of every figure):

- none

**Result: WEAK or INVALID (1 item(s); first: n_cmd_insert_cell B: WEAK CI [1.037, 1.193] wider than 0.10 x median 1.100), not reportable until rerun.**
WEAK 1
