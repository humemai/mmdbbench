# ab.py score: the query vector as a list / float64 array, base wheel (main 40ce107) vs PR #107 head wheel

ab.py --noise, ABBA, round 0 dropped. Ratio B / A (A = base, B = head): < 1 means the head is faster. `excess_p50_ms` = the form's p50 minus the float32-array control's p50 of the same arm and round (encode cost on top of the query).

| unit | figure | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|
| jvm1536-pos_list | p50_ms | 18 | 0.838 | [0.824, 0.843] | B better by 16 to 18 percent |
| jvm1536-pos_list | p95_ms | 18 | 0.903 | [0.869, 0.919] | B better by 8 to 13 percent |
| jvm1536-pos_list | excess_p50_ms | 14 | 0.194 | [0.119, 0.332] | B better by 67 to 88 percent |
| jvm1536-named_list | p50_ms | 16 | 0.837 | [0.826, 0.850] | B better by 15 to 17 percent |
| jvm1536-named_list | p95_ms | 16 | 0.895 | [0.884, 0.910] | B better by 9 to 12 percent |
| jvm1536-named_list | excess_p50_ms | 15 | 0.125 | [0.084, 0.217] | B better by 78 to 92 percent |
| jvm1536-named_f64 | p50_ms | 18 | 0.820 | [0.807, 0.836] | B better by 16 to 19 percent |
| jvm1536-named_f64 | p95_ms | 18 | 0.869 | [0.855, 0.901] | B better by 10 to 15 percent |
| jvm1536-named_f64 | excess_p50_ms | 13 | 0.140 | [0.070, 0.182] | B better by 82 to 93 percent |
| jvm1536-ctl_pos_f32 | p50_ms | 17 | 0.994 | [0.980, 1.014] | no detectable difference |
| jvm1536-ctl_pos_f32 | p95_ms | 17 | 0.997 | [0.955, 1.017] | no detectable difference |
| jvm1536-ctl_pos_f64 | p50_ms | 18 | 0.994 | [0.980, 1.016] | no detectable difference |
| jvm1536-ctl_pos_f64 | p95_ms | 18 | 0.995 | [0.988, 1.006] | no detectable difference |
| native1536-pos_list32 | p50_ms | 18 | 0.805 | [0.800, 0.809] | B better by 19 to 20 percent |
| native1536-pos_list32 | p95_ms | 18 | 0.828 | [0.822, 0.837] | B better by 16 to 18 percent |
| native1536-pos_list32 | excess_p50_ms | 17 | 0.086 | [0.067, 0.099] | B better by 90 to 93 percent |
| native1536-named_list32 | p50_ms | 18 | 0.802 | [0.800, 0.807] | B better by 19 to 20 percent |
| native1536-named_list32 | p95_ms | 18 | 0.831 | [0.828, 0.833] | B better by 17 to 17 percent |
| native1536-named_list32 | excess_p50_ms | 17 | 0.091 | [0.073, 0.124] | B better by 88 to 93 percent |
| native1536-ctl_pos_list64 | p50_ms | 17 | 1.006 | [1.002, 1.010] | B worse by 0 to 1 percent |
| native1536-ctl_pos_list64 | p95_ms | 17 | 1.007 | [0.994, 1.009] | no detectable difference |
| native1536-ctl_pos_f32 | p50_ms | 19 | 1.004 | [0.995, 1.006] | no detectable difference |
| native1536-ctl_pos_f32 | p95_ms | 19 | 0.991 | [0.987, 1.004] | no detectable difference |
| jvm256-pos_list | p50_ms | 17 | 0.935 | [0.929, 0.959] | B better by 4 to 7 percent |
| jvm256-pos_list | p95_ms | 17 | 0.948 | [0.881, 0.996] | B better by 0 to 12 percent |
| jvm256-pos_list | excess_p50_ms | 11 | 0.368 | [0.245, 0.630] | B better by 37 to 75 percent |
| jvm256-named_list | p50_ms | 17 | 0.950 | [0.931, 0.956] | B better by 4 to 7 percent |
| jvm256-named_list | p95_ms | 17 | 0.970 | [0.941, 1.008] | no detectable difference |
| jvm256-named_list | excess_p50_ms | 12 | 0.520 | [0.164, 0.683] | B better by 32 to 84 percent |
| jvm256-named_f64 | p50_ms | 18 | 0.944 | [0.928, 0.952] | B better by 5 to 7 percent |
| jvm256-named_f64 | p95_ms | 18 | 0.970 | [0.954, 0.987] | B better by 1 to 5 percent |
| jvm256-named_f64 | excess_p50_ms | 13 | 0.357 | [0.274, 0.438] | B better by 56 to 73 percent |
| jvm256-ctl_pos_f32 | p50_ms | 16 | 0.993 | [0.979, 1.013] | no detectable difference |
| jvm256-ctl_pos_f32 | p95_ms | 16 | 1.018 | [0.971, 1.047] | no detectable difference |
| jvm256-ctl_pos_f64 | p50_ms | 17 | 1.005 | [0.991, 1.014] | no detectable difference |
| jvm256-ctl_pos_f64 | p95_ms | 17 | 0.987 | [0.953, 1.021] | no detectable difference |
| native256-pos_list32 | p50_ms | 15 | 0.922 | [0.906, 0.928] | B better by 7 to 9 percent |
| native256-pos_list32 | p95_ms | 15 | 0.929 | [0.905, 0.947] | B better by 5 to 10 percent |
| native256-pos_list32 | excess_p50_ms | 14 | 0.132 | [0.060, 0.216] | B better by 78 to 94 percent |
| native256-named_list32 | p50_ms | 18 | 0.925 | [0.919, 0.928] | B better by 7 to 8 percent |
| native256-named_list32 | p95_ms | 18 | 0.945 | [0.939, 0.961] | B better by 4 to 6 percent |
| native256-named_list32 | excess_p50_ms | 16 | 0.186 | [0.142, 0.256] | B better by 74 to 86 percent |
| native256-ctl_pos_list64 | p50_ms | 18 | 1.009 | [1.008, 1.014] | B worse by 1 to 1 percent |
| native256-ctl_pos_list64 | p95_ms | 18 | 1.012 | [1.000, 1.019] | no detectable difference |
| native256-ctl_pos_f32 | p50_ms | 19 | 0.999 | [0.996, 1.004] | no detectable difference |
| native256-ctl_pos_f32 | p95_ms | 19 | 1.003 | [0.996, 1.016] | no detectable difference |

## Verdict by the rule (generated; README.md "Rule")

| unit | role | p50 B/A CI (n) | excess B/A CI (n) | wins (upper CI < 1.00) | verdict |
|---|---|---|---|---|---|
| jvm1536-pos_list | treated | [0.824, 0.843] (18) | [0.119, 0.332] (14) | yes | faster |
| jvm1536-named_list | treated | [0.826, 0.850] (16) | [0.084, 0.217] (15) | yes | faster |
| jvm1536-named_f64 | treated | [0.807, 0.836] (18) | [0.070, 0.182] (13) | yes | faster |
| jvm1536-ctl_pos_f32 | control | [0.980, 1.014] (17) | - | - | unchanged |
| jvm1536-ctl_pos_f64 | control | [0.980, 1.016] (18) | - | - | unchanged |
| native1536-pos_list32 | treated | [0.800, 0.809] (18) | [0.067, 0.099] (17) | yes | faster |
| native1536-named_list32 | treated | [0.800, 0.807] (18) | [0.073, 0.124] (17) | yes | faster |
| native1536-ctl_pos_list64 | control | [1.002, 1.010] (17) | - | - | unchanged |
| native1536-ctl_pos_f32 | control | [0.995, 1.006] (19) | - | - | unchanged |
| jvm256-pos_list | treated | [0.929, 0.959] (17) | [0.245, 0.630] (11) | yes | faster |
| jvm256-named_list | treated | [0.931, 0.956] (17) | [0.164, 0.683] (12) | yes | faster |
| jvm256-named_f64 | treated | [0.928, 0.952] (18) | [0.274, 0.438] (13) | yes | faster |
| jvm256-ctl_pos_f32 | control | [0.979, 1.013] (16) | - | - | unchanged |
| jvm256-ctl_pos_f64 | control | [0.991, 1.014] (17) | - | - | unchanged |
| native256-pos_list32 | treated | [0.906, 0.928] (15) | [0.060, 0.216] (14) | yes | faster |
| native256-named_list32 | treated | [0.919, 0.928] (18) | [0.142, 0.256] (16) | yes | faster |
| native256-ctl_pos_list64 | control | [1.008, 1.014] (18) | - | - | unchanged |
| native256-ctl_pos_f32 | control | [0.996, 1.004] (19) | - | - | unchanged |

Correctness: 0 run(s) without CHECK ok (0 of them answer/path/dbfiles failures); 378 (unit, round) pairs compared: the 10 ids of the first 100 queries differ in 0; Java-object / side-buffer digests that differ: 0.

Absolute medians over kept rounds >= 1 (ms; context, not a figure of the rule):

| unit | A p50 | B p50 | A p95 | B p95 |
|---|---|---|---|---|
| jvm1536-pos_list | 2.751 | 2.298 | 3.701 | 3.296 |
| jvm1536-named_list | 2.744 | 2.318 | 3.697 | 3.327 |
| jvm1536-named_f64 | 2.764 | 2.254 | 3.735 | 3.291 |
| jvm1536-ctl_pos_f32 | 2.214 | 2.215 | 3.190 | 3.169 |
| jvm1536-ctl_pos_f64 | 2.218 | 2.204 | 3.194 | 3.179 |
| native1536-pos_list32 | 5.293 | 4.266 | 6.676 | 5.571 |
| native1536-named_list32 | 5.322 | 4.261 | 6.664 | 5.530 |
| native1536-ctl_pos_list64 | 5.283 | 5.316 | 6.692 | 6.734 |
| native1536-ctl_pos_f32 | 4.158 | 4.173 | 5.448 | 5.421 |
| jvm256-pos_list | 1.264 | 1.187 | 1.849 | 1.730 |
| jvm256-named_list | 1.262 | 1.191 | 1.804 | 1.777 |
| jvm256-named_f64 | 1.264 | 1.186 | 1.834 | 1.774 |
| jvm256-ctl_pos_f32 | 1.172 | 1.163 | 1.691 | 1.704 |
| jvm256-ctl_pos_f64 | 1.167 | 1.172 | 1.723 | 1.677 |
| native256-pos_list32 | 1.863 | 1.706 | 2.323 | 2.155 |
| native256-named_list32 | 1.842 | 1.699 | 2.289 | 2.132 |
| native256-ctl_pos_list64 | 1.848 | 1.863 | 2.302 | 2.331 |
| native256-ctl_pos_f32 | 1.671 | 1.670 | 2.089 | 2.126 |

**Result: READY: identical answers, the fast path taken on the head only, every treated form faster at 1536-d, no regression, controls unchanged.**

ok
