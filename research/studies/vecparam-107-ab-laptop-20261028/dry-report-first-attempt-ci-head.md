# Dry run (untimed, cores 14,15, NIGHT_DRY=1, SCALE 8: 200 timed calls per run, equal explicit 5 GiB heaps; no claims)

72 of 72 runs have CHECK ok (every run also proves the path: the head takes the fast path for the treated forms only, the base never; the read-only open leaves the database files unchanged).

| unit | arm | round | CHECK ok | run s | p50 ms (dry, not a claim) | p95 ms | db files unchanged | proof (spy on the real db.query call) |
|---|---|---|---|---|---|---|---|---|
| jvm1536-ctl_pos_f32 | A | 0 | yes | 4 | 3.87789 | 5.13778 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object [F n 1536 elements [F |
| jvm1536-ctl_pos_f32 | A | 1 | yes | 7 | 4.89932 | 12.2356 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object [F n 1536 elements [F |
| jvm1536-ctl_pos_f32 | B | 0 | yes | 4 | 4.08202 | 5.12298 | yes | jvm has_boxed_doubles True crossings 0 crossing_len 0 object [F n 1536 elements [F |
| jvm1536-ctl_pos_f32 | B | 1 | yes | 6 | 4.89848 | 11.5931 | yes | jvm has_boxed_doubles True crossings 0 crossing_len 0 object [F n 1536 elements [F |
| jvm1536-ctl_pos_f64 | A | 0 | yes | 4 | 4.06085 | 5.09955 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object [F n 1536 elements [F |
| jvm1536-ctl_pos_f64 | A | 1 | yes | 6 | 4.77641 | 11.0821 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object [F n 1536 elements [F |
| jvm1536-ctl_pos_f64 | B | 0 | yes | 4 | 3.98451 | 5.09300 | yes | jvm has_boxed_doubles True crossings 0 crossing_len 0 object [F n 1536 elements [F |
| jvm1536-ctl_pos_f64 | B | 1 | yes | 6 | 4.72988 | 5.90470 | yes | jvm has_boxed_doubles True crossings 0 crossing_len 0 object [F n 1536 elements [F |
| jvm1536-named_f64 | A | 0 | yes | 4 | 4.58213 | 5.67533 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-named_f64 | A | 1 | yes | 7 | 5.17210 | 10.6783 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-named_f64 | B | 0 | yes | 4 | 4.12829 | 5.36147 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 1536 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-named_f64 | B | 1 | yes | 8 | 9.96316 | 16.0785 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 1536 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-named_list | A | 0 | yes | 4 | 4.39372 | 5.58140 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-named_list | A | 1 | yes | 8 | 6.59802 | 14.1086 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-named_list | B | 0 | yes | 4 | 4.10054 | 5.29515 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 1536 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-named_list | B | 1 | yes | 8 | 6.01961 | 11.0458 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 1536 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-pos_list | A | 0 | yes | 4 | 4.29892 | 5.54428 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-pos_list | A | 1 | yes | 7 | 5.21278 | 8.78206 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-pos_list | B | 0 | yes | 4 | 4.10299 | 5.33479 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 1536 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm1536-pos_list | B | 1 | yes | 7 | 5.65905 | 11.0699 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 1536 object java.util.ArrayList n 1536 elements java.lang.Double |
| jvm256-ctl_pos_f32 | A | 0 | yes | 3 | 2.38000 | 2.75529 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object [F n 256 elements [F |
| jvm256-ctl_pos_f32 | A | 1 | yes | 5 | 2.93597 | 3.76480 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object [F n 256 elements [F |
| jvm256-ctl_pos_f32 | B | 0 | yes | 3 | 2.44819 | 2.93572 | yes | jvm has_boxed_doubles True crossings 0 crossing_len 0 object [F n 256 elements [F |
| jvm256-ctl_pos_f32 | B | 1 | yes | 5 | 2.98013 | 3.84815 | yes | jvm has_boxed_doubles True crossings 0 crossing_len 0 object [F n 256 elements [F |
| jvm256-ctl_pos_f64 | A | 0 | yes | 3 | 2.39397 | 3.03016 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object [F n 256 elements [F |
| jvm256-ctl_pos_f64 | A | 1 | yes | 5 | 3.23117 | 5.63173 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object [F n 256 elements [F |
| jvm256-ctl_pos_f64 | B | 0 | yes | 3 | 2.40460 | 2.87853 | yes | jvm has_boxed_doubles True crossings 0 crossing_len 0 object [F n 256 elements [F |
| jvm256-ctl_pos_f64 | B | 1 | yes | 5 | 3.15966 | 7.36866 | yes | jvm has_boxed_doubles True crossings 0 crossing_len 0 object [F n 256 elements [F |
| jvm256-named_f64 | A | 0 | yes | 3 | 2.45355 | 3.04637 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-named_f64 | A | 1 | yes | 5 | 3.28170 | 11.2379 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-named_f64 | B | 0 | yes | 3 | 2.54801 | 2.95461 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 256 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-named_f64 | B | 1 | yes | 5 | 3.02868 | 3.72969 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 256 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-named_list | A | 0 | yes | 3 | 2.55580 | 2.98448 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-named_list | A | 1 | yes | 5 | 4.03680 | 9.54182 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-named_list | B | 0 | yes | 3 | 2.33520 | 2.86892 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 256 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-named_list | B | 1 | yes | 5 | 3.26590 | 5.92146 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 256 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-pos_list | A | 0 | yes | 4 | 3.26745 | 4.28796 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-pos_list | A | 1 | yes | 5 | 3.43240 | 9.36042 | yes | jvm has_boxed_doubles False crossings 0 crossing_len 0 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-pos_list | B | 0 | yes | 3 | 2.44906 | 2.86158 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 256 object java.util.ArrayList n 256 elements java.lang.Double |
| jvm256-pos_list | B | 1 | yes | 5 | 3.63713 | 10.0628 | yes | jvm has_boxed_doubles True crossings 1 crossing_len 256 object java.util.ArrayList n 256 elements java.lang.Double |
| native1536-ctl_pos_f32 | A | 0 | yes | 5 | 5.88626 | 8.44760 | yes | native text_bytes 37 side_buffer_bytes 6144 floats 1536 has_tag_BL False |
| native1536-ctl_pos_f32 | A | 1 | yes | 5 | 6.48615 | 9.13562 | yes | native text_bytes 37 side_buffer_bytes 6144 floats 1536 has_tag_BL False |
| native1536-ctl_pos_f32 | B | 0 | yes | 5 | 5.86498 | 8.34072 | yes | native text_bytes 37 side_buffer_bytes 6144 floats 1536 has_tag_BL False |
| native1536-ctl_pos_f32 | B | 1 | yes | 5 | 6.55876 | 9.25329 | yes | native text_bytes 37 side_buffer_bytes 6144 floats 1536 has_tag_BL False |
| native1536-ctl_pos_list64 | A | 0 | yes | 5 | 7.01647 | 9.71658 | yes | native text_bytes 34189 side_buffer_bytes 0 floats 0 has_tag_BL False |
| native1536-ctl_pos_list64 | A | 1 | yes | 6 | 7.74931 | 10.5413 | yes | native text_bytes 34189 side_buffer_bytes 0 floats 0 has_tag_BL False |
| native1536-ctl_pos_list64 | B | 0 | yes | 5 | 7.05075 | 9.64498 | yes | native text_bytes 34189 side_buffer_bytes 0 floats 0 has_tag_BL False |
| native1536-ctl_pos_list64 | B | 1 | yes | 6 | 7.81922 | 10.8211 | yes | native text_bytes 34189 side_buffer_bytes 0 floats 0 has_tag_BL False |
| native1536-named_list32 | A | 0 | yes | 5 | 7.01791 | 10.1134 | yes | native text_bytes 34206 side_buffer_bytes 0 floats 0 has_tag_BL False |
| native1536-named_list32 | A | 1 | yes | 6 | 7.69537 | 11.0631 | yes | native text_bytes 34206 side_buffer_bytes 0 floats 0 has_tag_BL False |
| native1536-named_list32 | B | 0 | yes | 5 | 6.02031 | 8.45519 | yes | native text_bytes 45 side_buffer_bytes 6144 floats 1536 has_tag_BL True |
| native1536-named_list32 | B | 1 | yes | 6 | 6.66973 | 11.2768 | yes | native text_bytes 45 side_buffer_bytes 6144 floats 1536 has_tag_BL True |
| native1536-pos_list32 | A | 0 | yes | 6 | 7.36862 | 11.3230 | yes | native text_bytes 34199 side_buffer_bytes 0 floats 0 has_tag_BL False |
| native1536-pos_list32 | A | 1 | yes | 6 | 7.70708 | 10.8489 | yes | native text_bytes 34199 side_buffer_bytes 0 floats 0 has_tag_BL False |
| native1536-pos_list32 | B | 0 | yes | 5 | 6.00147 | 8.48168 | yes | native text_bytes 38 side_buffer_bytes 6144 floats 1536 has_tag_BL True |
| native1536-pos_list32 | B | 1 | yes | 6 | 6.71442 | 9.58589 | yes | native text_bytes 38 side_buffer_bytes 6144 floats 1536 has_tag_BL True |
| native256-ctl_pos_f32 | A | 0 | yes | 2 | 2.67321 | 3.17614 | yes | native text_bytes 36 side_buffer_bytes 1024 floats 256 has_tag_BL False |
| native256-ctl_pos_f32 | A | 1 | yes | 2 | 3.29708 | 4.35588 | yes | native text_bytes 36 side_buffer_bytes 1024 floats 256 has_tag_BL False |
| native256-ctl_pos_f32 | B | 0 | yes | 2 | 3.26732 | 4.10178 | yes | native text_bytes 36 side_buffer_bytes 1024 floats 256 has_tag_BL False |
| native256-ctl_pos_f32 | B | 1 | yes | 2 | 3.48739 | 4.27890 | yes | native text_bytes 36 side_buffer_bytes 1024 floats 256 has_tag_BL False |
| native256-ctl_pos_list64 | A | 0 | yes | 2 | 2.99803 | 3.55931 | yes | native text_bytes 5590 side_buffer_bytes 0 floats 0 has_tag_BL False |
| native256-ctl_pos_list64 | A | 1 | yes | 2 | 3.60046 | 4.44655 | yes | native text_bytes 5590 side_buffer_bytes 0 floats 0 has_tag_BL False |
| native256-ctl_pos_list64 | B | 0 | yes | 2 | 2.92051 | 3.57983 | yes | native text_bytes 5590 side_buffer_bytes 0 floats 0 has_tag_BL False |
| native256-ctl_pos_list64 | B | 1 | yes | 2 | 3.62841 | 4.43727 | yes | native text_bytes 5590 side_buffer_bytes 0 floats 0 has_tag_BL False |
| native256-named_list32 | A | 0 | yes | 2 | 3.00702 | 3.58117 | yes | native text_bytes 5596 side_buffer_bytes 0 floats 0 has_tag_BL False |
| native256-named_list32 | A | 1 | yes | 2 | 3.61476 | 4.54514 | yes | native text_bytes 5596 side_buffer_bytes 0 floats 0 has_tag_BL False |
| native256-named_list32 | B | 0 | yes | 2 | 2.92103 | 3.48395 | yes | native text_bytes 44 side_buffer_bytes 1024 floats 256 has_tag_BL True |
| native256-named_list32 | B | 1 | yes | 2 | 3.39184 | 4.37459 | yes | native text_bytes 44 side_buffer_bytes 1024 floats 256 has_tag_BL True |
| native256-pos_list32 | A | 0 | yes | 2 | 2.89414 | 3.42135 | yes | native text_bytes 5589 side_buffer_bytes 0 floats 0 has_tag_BL False |
| native256-pos_list32 | A | 1 | yes | 2 | 3.61281 | 4.33512 | yes | native text_bytes 5589 side_buffer_bytes 0 floats 0 has_tag_BL False |
| native256-pos_list32 | B | 0 | yes | 2 | 2.89578 | 3.44421 | yes | native text_bytes 37 side_buffer_bytes 1024 floats 256 has_tag_BL True |
| native256-pos_list32 | B | 1 | yes | 2 | 3.47401 | 4.29575 | yes | native text_bytes 37 side_buffer_bytes 1024 floats 256 has_tag_BL True |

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
| native1536-ctl_pos_f32 | 0 | yes | yes |
| native1536-ctl_pos_f32 | 1 | yes | yes |
| native1536-ctl_pos_list64 | 0 | yes | yes |
| native1536-ctl_pos_list64 | 1 | yes | yes |
| native1536-named_list32 | 0 | yes | no |
| native1536-named_list32 | 1 | yes | no |
| native1536-pos_list32 | 0 | yes | no |
| native1536-pos_list32 | 1 | yes | no |
| native256-ctl_pos_f32 | 0 | yes | yes |
| native256-ctl_pos_f32 | 1 | yes | yes |
| native256-ctl_pos_list64 | 0 | yes | yes |
| native256-ctl_pos_list64 | 1 | yes | yes |
| native256-named_list32 | 0 | yes | no |
| native256-named_list32 | 1 | yes | no |
| native256-pos_list32 | 0 | yes | no |
| native256-pos_list32 | 1 | yes | no |

maximum heaps seen (MiB): 0, 4096.

DRY OK
