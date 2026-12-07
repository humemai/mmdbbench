# ab.py score: the query vector as a list / float64 array, base wheel (main 40ce107) vs PR #107 head wheel

ab.py --noise, ABBA, round 0 dropped. Ratio B / A (A = base, B = head): < 1 means the head is faster. `excess_p50_ms` = the form's p50 minus the float32-array control's p50 of the same arm and round (encode cost on top of the query).

| unit | figure | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|
| jvm1536-pos_list | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-pos_list | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-pos_list | excess_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-named_list | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm1536-named_list | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm1536-named_list | excess_p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm1536-named_f64 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm1536-named_f64 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm1536-named_f64 | excess_p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm1536-ctl_pos_f32 | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-ctl_pos_f32 | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-ctl_pos_f64 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm1536-ctl_pos_f64 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native1536-pos_list32 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native1536-pos_list32 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native1536-pos_list32 | excess_p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native1536-named_list32 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native1536-named_list32 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native1536-named_list32 | excess_p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native1536-ctl_pos_list64 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native1536-ctl_pos_list64 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native1536-ctl_pos_f32 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native1536-ctl_pos_f32 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm256-pos_list | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm256-pos_list | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm256-pos_list | excess_p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm256-named_list | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm256-named_list | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm256-named_list | excess_p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm256-named_f64 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm256-named_f64 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm256-named_f64 | excess_p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm256-ctl_pos_f32 | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm256-ctl_pos_f32 | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm256-ctl_pos_f64 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| jvm256-ctl_pos_f64 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native256-pos_list32 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native256-pos_list32 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native256-pos_list32 | excess_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| native256-named_list32 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native256-named_list32 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native256-named_list32 | excess_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| native256-ctl_pos_list64 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native256-ctl_pos_list64 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native256-ctl_pos_f32 | p50_ms | 1 | - | - | too few clean pairs (need >= 7) |
| native256-ctl_pos_f32 | p95_ms | 1 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated; README.md "Rule")

| unit | role | p50 B/A CI (n) | excess B/A CI (n) | wins (upper CI < 1.00) | verdict |
|---|---|---|---|---|---|
| jvm1536-pos_list | treated | - | - | NO | not evaluable |
| jvm1536-named_list | treated | - | - | NO | not evaluable |
| jvm1536-named_f64 | treated | - | - | NO | not evaluable |
| jvm1536-ctl_pos_f32 | control | - | - | - | not evaluable |
| jvm1536-ctl_pos_f64 | control | - | - | - | not evaluable |
| native1536-pos_list32 | treated | - | - | NO | not evaluable |
| native1536-named_list32 | treated | - | - | NO | not evaluable |
| native1536-ctl_pos_list64 | control | - | - | - | not evaluable |
| native1536-ctl_pos_f32 | control | - | - | - | not evaluable |
| jvm256-pos_list | treated | - | - | NO | not evaluable |
| jvm256-named_list | treated | - | - | NO | not evaluable |
| jvm256-named_f64 | treated | - | - | NO | not evaluable |
| jvm256-ctl_pos_f32 | control | - | - | - | not evaluable |
| jvm256-ctl_pos_f64 | control | - | - | - | not evaluable |
| native256-pos_list32 | treated | - | - | NO | not evaluable |
| native256-named_list32 | treated | - | - | NO | not evaluable |
| native256-ctl_pos_list64 | control | - | - | - | not evaluable |
| native256-ctl_pos_f32 | control | - | - | - | not evaluable |

Correctness: 0 run(s) without CHECK ok (0 of them answer/path/dbfiles failures); 36 (unit, round) pairs compared: the 10 ids of the first 100 queries differ in 0; Java-object / side-buffer digests that differ: 0.

Absolute medians over kept rounds >= 1 (ms; context, not a figure of the rule):

| unit | A p50 | B p50 | A p95 | B p95 |
|---|---|---|---|---|
| jvm1536-pos_list | 5.213 | 5.659 | 8.782 | 11.070 |
| jvm1536-named_list | 6.598 | 6.020 | 14.109 | 11.046 |
| jvm1536-named_f64 | 5.172 | 9.963 | 10.678 | 16.079 |
| jvm1536-ctl_pos_f32 | 4.899 | 4.898 | 12.236 | 11.593 |
| jvm1536-ctl_pos_f64 | 4.776 | 4.730 | 11.082 | 5.905 |
| native1536-pos_list32 | 7.707 | 6.714 | 10.849 | 9.586 |
| native1536-named_list32 | 7.695 | 6.670 | 11.063 | 11.277 |
| native1536-ctl_pos_list64 | 7.749 | 7.819 | 10.541 | 10.821 |
| native1536-ctl_pos_f32 | 6.486 | 6.559 | 9.136 | 9.253 |
| jvm256-pos_list | 3.432 | 3.637 | 9.360 | 10.063 |
| jvm256-named_list | 4.037 | 3.266 | 9.542 | 5.921 |
| jvm256-named_f64 | 3.282 | 3.029 | 11.238 | 3.730 |
| jvm256-ctl_pos_f32 | 2.936 | 2.980 | 3.765 | 3.848 |
| jvm256-ctl_pos_f64 | 3.231 | 3.160 | 5.632 | 7.369 |
| native256-pos_list32 | 3.613 | 3.474 | 4.335 | 4.296 |
| native256-named_list32 | 3.615 | 3.392 | 4.545 | 4.375 |
| native256-ctl_pos_list64 | 3.600 | 3.628 | 4.447 | 4.437 |
| native256-ctl_pos_f32 | 3.297 | 3.487 | 4.356 | 4.279 |

**Result: WEAK, not reportable: rerun on mini or a later night (jvm1536-pos_list p50_ms: 0 clean pairs (need 10); jvm1536-pos_list excess_p50_ms: 0 clean pairs (need 10); jvm1536-named_list p50_ms: 1 clean pairs (need 10); jvm1536-named_list excess_p50_ms: 1 clean pairs (need 10); jvm1536-named_f64 p50_ms: 1 clean pairs (need 10); jvm1536-named_f64 excess_p50_ms: 1 clean pairs (need 10); and 22 more).**

WEAK: jvm1536-pos_list p50_ms: 0 clean pairs (need 10); jvm1536-pos_list excess_p50_ms: 0 clean pairs (need 10); jvm1536-named_list p50_ms: 1 clean pairs (need 10); jvm1536-named_list excess_p50_ms: 1 clean pairs (need 10); jvm1536-named_f64 p50_ms: 1 clean pairs (need 10); jvm1536-named_f64 excess_p50_ms: 1 clean pairs (need 10); jvm1536-ctl_pos_f32 p50_ms: 0 clean pairs (need 10); jvm1536-ctl_pos_f64 p50_ms: 1 clean pairs (need 10); native1536-pos_list32 p50_ms: 1 clean pairs (need 10); native1536-pos_list32 excess_p50_ms: 1 clean pairs (need 10); native1536-named_list32 p50_ms: 1 clean pairs (need 10); native1536-named_list32 excess_p50_ms: 1 clean pairs (need 10); native1536-ctl_pos_list64 p50_ms: 1 clean pairs (need 10); native1536-ctl_pos_f32 p50_ms: 1 clean pairs (need 10); jvm256-pos_list p50_ms: 1 clean pairs (need 10); jvm256-pos_list excess_p50_ms: 1 clean pairs (need 10); jvm256-named_list p50_ms: 1 clean pairs (need 10); jvm256-named_list excess_p50_ms: 1 clean pairs (need 10); jvm256-named_f64 p50_ms: 1 clean pairs (need 10); jvm256-named_f64 excess_p50_ms: 1 clean pairs (need 10); jvm256-ctl_pos_f32 p50_ms: 0 clean pairs (need 10); jvm256-ctl_pos_f64 p50_ms: 1 clean pairs (need 10); native256-pos_list32 p50_ms: 1 clean pairs (need 10); native256-pos_list32 excess_p50_ms: 0 clean pairs (need 10); native256-named_list32 p50_ms: 1 clean pairs (need 10); native256-named_list32 excess_p50_ms: 0 clean pairs (need 10); native256-ctl_pos_list64 p50_ms: 1 clean pairs (need 10); native256-ctl_pos_f32 p50_ms: 1 clean pairs (need 10)
