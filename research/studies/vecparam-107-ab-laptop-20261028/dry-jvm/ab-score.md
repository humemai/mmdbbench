# ab.py score: the query vector as a list / float64 array, base wheel (main 40ce107) vs PR #107 head wheel

ab.py --noise, ABBA, round 0 dropped. Ratio B / A (A = base, B = head): < 1 means the head is faster. `excess_p50_ms` = the form's p50 minus the float32-array control's p50 of the same arm and round (encode cost on top of the query).

| unit | figure | clean pairs | median ratio | 95% CI | verdict |
|---|---|---|---|---|---|
| jvm1536-pos_list | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-pos_list | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-pos_list | excess_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-named_list | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-named_list | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-named_list | excess_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-named_f64 | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-named_f64 | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-named_f64 | excess_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-ctl_pos_f32 | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-ctl_pos_f32 | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-ctl_pos_f64 | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm1536-ctl_pos_f64 | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm256-pos_list | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm256-pos_list | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm256-pos_list | excess_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm256-named_list | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm256-named_list | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm256-named_list | excess_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm256-named_f64 | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm256-named_f64 | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm256-named_f64 | excess_p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm256-ctl_pos_f32 | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm256-ctl_pos_f32 | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm256-ctl_pos_f64 | p50_ms | 0 | - | - | too few clean pairs (need >= 7) |
| jvm256-ctl_pos_f64 | p95_ms | 0 | - | - | too few clean pairs (need >= 7) |

## Verdict by the rule (generated; README.md "Rule")

| unit | role | p50 B/A CI (n) | excess B/A CI (n) | wins (upper CI < 1.00) | verdict |
|---|---|---|---|---|---|
| jvm1536-pos_list | treated | - | - | NO | not evaluable |
| jvm1536-named_list | treated | - | - | NO | not evaluable |
| jvm1536-named_f64 | treated | - | - | NO | not evaluable |
| jvm1536-ctl_pos_f32 | control | - | - | - | not evaluable |
| jvm1536-ctl_pos_f64 | control | - | - | - | not evaluable |
| jvm256-pos_list | treated | - | - | NO | not evaluable |
| jvm256-named_list | treated | - | - | NO | not evaluable |
| jvm256-named_f64 | treated | - | - | NO | not evaluable |
| jvm256-ctl_pos_f32 | control | - | - | - | not evaluable |
| jvm256-ctl_pos_f64 | control | - | - | - | not evaluable |

Correctness: 0 run(s) without CHECK ok (0 of them answer/path/dbfiles failures); 20 (unit, round) pairs compared: the 10 ids of the first 100 queries differ in 0; Java-object / side-buffer digests that differ: 0.

Absolute medians over kept rounds >= 1 (ms; context, not a figure of the rule):

| unit | A p50 | B p50 | A p95 | B p95 |
|---|---|---|---|---|
| jvm1536-pos_list | 5.367 | 5.122 | 7.819 | 9.152 |
| jvm1536-named_list | 4.868 | 4.679 | 12.190 | 8.831 |
| jvm1536-named_f64 | 5.900 | 4.840 | 12.448 | 8.628 |
| jvm1536-ctl_pos_f32 | 4.817 | 4.941 | 6.913 | 6.789 |
| jvm1536-ctl_pos_f64 | 4.607 | 4.693 | 5.365 | 11.223 |
| jvm256-pos_list | 4.121 | 3.094 | 9.693 | 6.618 |
| jvm256-named_list | 3.044 | 2.891 | 4.867 | 3.566 |
| jvm256-named_f64 | 3.161 | 3.495 | 6.090 | 8.672 |
| jvm256-ctl_pos_f32 | 3.007 | 3.378 | 6.694 | 9.288 |
| jvm256-ctl_pos_f64 | 3.639 | 3.332 | 7.673 | 6.804 |

**Result: WEAK, not reportable: rerun on mini or a later night (jvm1536-pos_list p50_ms: 0 clean pairs (need 10); jvm1536-pos_list excess_p50_ms: 0 clean pairs (need 10); jvm1536-named_list p50_ms: 0 clean pairs (need 10); jvm1536-named_list excess_p50_ms: 0 clean pairs (need 10); jvm1536-named_f64 p50_ms: 0 clean pairs (need 10); jvm1536-named_f64 excess_p50_ms: 0 clean pairs (need 10); and 10 more).**

WEAK: jvm1536-pos_list p50_ms: 0 clean pairs (need 10); jvm1536-pos_list excess_p50_ms: 0 clean pairs (need 10); jvm1536-named_list p50_ms: 0 clean pairs (need 10); jvm1536-named_list excess_p50_ms: 0 clean pairs (need 10); jvm1536-named_f64 p50_ms: 0 clean pairs (need 10); jvm1536-named_f64 excess_p50_ms: 0 clean pairs (need 10); jvm1536-ctl_pos_f32 p50_ms: 0 clean pairs (need 10); jvm1536-ctl_pos_f64 p50_ms: 0 clean pairs (need 10); jvm256-pos_list p50_ms: 0 clean pairs (need 10); jvm256-pos_list excess_p50_ms: 0 clean pairs (need 10); jvm256-named_list p50_ms: 0 clean pairs (need 10); jvm256-named_list excess_p50_ms: 0 clean pairs (need 10); jvm256-named_f64 p50_ms: 0 clean pairs (need 10); jvm256-named_f64 excess_p50_ms: 0 clean pairs (need 10); jvm256-ctl_pos_f32 p50_ms: 0 clean pairs (need 10); jvm256-ctl_pos_f64 p50_ms: 0 clean pairs (need 10)
