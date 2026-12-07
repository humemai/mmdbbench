# Dry run (untimed, cores 14,15, NIGHT_DRY=1, SCALE 8: 200 timed calls per run, equal explicit 5 GiB heaps; no claims)

40 of 40 runs have CHECK ok (every run also proves the path: the head takes the fast path for the treated forms only, the base never; the read-only open leaves the database files unchanged).

| unit | arm | round | CHECK ok | run s | p50 ms (dry, not a claim) | p95 ms | db files unchanged | proof (spy on the real db.query call) |
|---|---|---|---|---|---|---|---|---|
| jvm1536-ctl_pos_f32 | A | 0 | yes | 5 | 4.51782 | 5.50334 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object [F n 1536 elements [F |
| jvm1536-ctl_pos_f32 | A | 1 | yes | 6 | 4.81660 | 6.91295 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object [F n 1536 elements [F |
| jvm1536-ctl_pos_f32 | B | 0 | yes | 5 | 4.69444 | 8.63316 | yes | jvm has_boxed_doubles True crossings 0 crossing_len 0 object [F n 1536 elements [F |
| jvm1536-ctl_pos_f32 | B | 1 | yes | 6 | 4.94050 | 6.78899 | yes | jvm has_boxed_doubles True crossings 0 crossing_len 0 object [F n 1536 elements [F |
| jvm1536-ctl_pos_f64 | A | 0 | yes | 6 | 4.68348 | 5.68216 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object [F n 1536 elements [F |
| jvm1536-ctl_pos_f64 | A | 1 | yes | 5 | 4.60665 | 5.36528 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object [F n 1536 elements [F |
| jvm1536-ctl_pos_f64 | B | 0 | yes | 7 | 6.94956 | 9.93668 | yes | jvm has_boxed_doubles True crossings 0 crossing_len 0 object [F n 1536 elements [F |
| jvm1536-ctl_pos_f64 | B | 1 | yes | 6 | 4.69296 | 11.2226 | yes | jvm has_boxed_doubles True crossings 0 crossing_len 0 object [F n 1536 elements [F |
| jvm1536-named_f64 | A | 0 | yes | 6 | 5.17311 | 6.39099 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-named_f64 | A | 1 | yes | 7 | 5.90004 | 12.4482 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-named_f64 | B | 0 | yes | 6 | 4.81131 | 12.2472 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 1536 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-named_f64 | B | 1 | yes | 6 | 4.84003 | 8.62843 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 1536 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-named_list | A | 0 | yes | 7 | 5.39457 | 13.3552 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-named_list | A | 1 | yes | 6 | 4.86800 | 12.1896 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-named_list | B | 0 | yes | 6 | 4.88254 | 5.90841 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 1536 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-named_list | B | 1 | yes | 6 | 4.67876 | 8.83147 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 1536 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-pos_list | A | 0 | yes | 7 | 5.24269 | 7.15266 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-pos_list | A | 1 | yes | 6 | 5.36707 | 7.81864 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-pos_list | B | 0 | yes | 5 | 4.76776 | 5.82098 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 1536 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-pos_list | B | 1 | yes | 6 | 5.12191 | 9.15215 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 1536 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm256-ctl_pos_f32 | A | 0 | yes | 5 | 3.18203 | 6.48125 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object [F n 256 elements [F |
| jvm256-ctl_pos_f32 | A | 1 | yes | 4 | 3.00724 | 6.69415 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object [F n 256 elements [F |
| jvm256-ctl_pos_f32 | B | 0 | yes | 4 | 2.84045 | 3.55184 | yes | jvm has_boxed_doubles True crossings 0 crossing_len 0 object [F n 256 elements [F |
| jvm256-ctl_pos_f32 | B | 1 | yes | 5 | 3.37823 | 9.28783 | yes | jvm has_boxed_doubles True crossings 0 crossing_len 0 object [F n 256 elements [F |
| jvm256-ctl_pos_f64 | A | 0 | yes | 4 | 2.81007 | 3.58698 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object [F n 256 elements [F |
| jvm256-ctl_pos_f64 | A | 1 | yes | 4 | 3.63862 | 7.67346 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object [F n 256 elements [F |
| jvm256-ctl_pos_f64 | B | 0 | yes | 4 | 2.73198 | 3.36654 | yes | jvm has_boxed_doubles True crossings 0 crossing_len 0 object [F n 256 elements [F |
| jvm256-ctl_pos_f64 | B | 1 | yes | 5 | 3.33224 | 6.80435 | yes | jvm has_boxed_doubles True crossings 0 crossing_len 0 object [F n 256 elements [F |
| jvm256-named_f64 | A | 0 | yes | 5 | 3.34913 | 6.52307 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-named_f64 | A | 1 | yes | 5 | 3.16063 | 6.09034 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-named_f64 | B | 0 | yes | 4 | 3.24969 | 6.63249 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 256 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-named_f64 | B | 1 | yes | 5 | 3.49459 | 8.67174 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 256 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-named_list | A | 0 | yes | 6 | 4.00801 | 7.01161 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-named_list | A | 1 | yes | 5 | 3.04381 | 4.86698 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-named_list | B | 0 | yes | 5 | 3.38839 | 6.62236 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 256 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-named_list | B | 1 | yes | 4 | 2.89074 | 3.56572 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 256 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-pos_list | A | 0 | yes | 6 | 3.55421 | 8.56522 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-pos_list | A | 1 | yes | 5 | 4.12120 | 9.69324 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-pos_list | B | 0 | yes | 5 | 3.35421 | 6.39851 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 256 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-pos_list | B | 1 | yes | 5 | 3.09360 | 6.61811 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 256 object java.util.ArrayList n 256 elements java.lang.Double |

| unit | round | same 10 ids base vs head | same Java object / side buffer base vs head (expected: yes for controls, no for treated forms whose buffer type changed) |
|---|---|---|---|
| jvm1536-ctl_pos_f32 | 0 | yes | yes |
| jvm1536-ctl_pos_f32 | 1 | yes | yes |
| jvm1536-ctl_pos_f64 | 0 | yes | yes |
| jvm1536-ctl_pos_f64 | 1 | yes | yes |
| jvm1536-named_f64 | 0 | yes | yes |
| jvm1536-named_f64 | 1 | yes | yes |
| jvm1536-named_list | 0 | yes | yes |
| jvm1536-named_list | 1 | yes | yes |
| jvm1536-pos_list | 0 | yes | yes |
| jvm1536-pos_list | 1 | yes | yes |
| jvm256-ctl_pos_f32 | 0 | yes | yes |
| jvm256-ctl_pos_f32 | 1 | yes | yes |
| jvm256-ctl_pos_f64 | 0 | yes | yes |
| jvm256-ctl_pos_f64 | 1 | yes | yes |
| jvm256-named_f64 | 0 | yes | yes |
| jvm256-named_f64 | 1 | yes | yes |
| jvm256-named_list | 0 | yes | yes |
| jvm256-named_list | 1 | yes | yes |
| jvm256-pos_list | 0 | yes | yes |
| jvm256-pos_list | 1 | yes | yes |

maximum heaps seen (MiB): 4096.

DRY OK
