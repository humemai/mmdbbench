# tv217m summary

## cand: candidate policy, sift128, 200k base, 60k adds at 400/s

- r1: counted (main: throttle 0.0%, other processes 0.06 cores; fold: throttle 0.0%, other processes -0.02 cores)

1 counted pairs of 1: READ

| figure (median over pairs) | main | fold | fold / main per pair: median (min to max) |
| --- | ---: | ---: | ---: |
| delay p50 ms | 0.0541 (0.0541 to 0.0541) | 0.0541 (0.0541 to 0.0541) | 1.000 (1.000 to 1.000) |
| delay p99 ms | 0.1120 (0.1120 to 0.1120) | 0.1230 (0.1230 to 0.1230) | 1.098 (1.098 to 1.098) |
| longest delay ms | 4.53 (4.53 to 4.53) | 4.64 (4.64 to 4.64) | 1.024 (1.024 to 1.024) |
| time in add p99 ms | 0.0203 (0.0203 to 0.0203) | 0.0193 (0.0193 to 0.0193) | 0.951 (0.951 to 0.951) |
| longest time in add ms | 2.85 (2.85 to 2.85) | 2.02 (2.02 to 2.02) | 0.708 (0.708 to 0.708) |
| adds late over 100 ms | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| back-pressure waits | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| seals beside a merge | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long merges | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| longest merge s | 0.8300 (0.8300 to 0.8300) | 0.8200 (0.8200 to 0.8200) | 0.988 (0.988 to 0.988) |
| merges | 4.00 (4.00 to 4.00) | 4.00 (4.00 to 4.00) | 1.000 (1.000 to 1.000) |
| rows built by merges | 62,994 (62,994 to 62,994) | 62,878 (62,878 to 62,878) | 0.998 (0.998 to 0.998) |
| stream s | 3.00 (3.00 to 3.00) | 3.00 (3.00 to 3.00) | 1.000 (1.000 to 1.000) |
| drain s | 1.30 (1.30 to 1.30) | 1.30 (1.30 to 1.30) | 1.000 (1.000 to 1.000) |
| peak MB held | 16.28 (16.28 to 16.28) | 16.28 (16.28 to 16.28) | 1.000 (1.000 to 1.000) |
| all searches | 301 (301 to 301) | 301 (301 to 301) | 1.000 (1.000 to 1.000) |
| all p50 us | 460 (460 to 460) | 439 (439 to 439) | 0.954 (0.954 to 0.954) |
| all p99 us | 1,713 (1,713 to 1,713) | 1,946 (1,946 to 1,946) | 1.136 (1.136 to 1.136) |
| all recall | 0.9983 (0.9983 to 0.9983) | 0.9993 (0.9993 to 0.9993) | 1.001 (1.001 to 1.001) |
| all segments mean | 1.72 (1.72 to 1.72) | 1.72 (1.72 to 1.72) | 1.000 (1.000 to 1.000) |
| all segments max | 2.00 (2.00 to 2.00) | 2.00 (2.00 to 2.00) | 1.000 (1.000 to 1.000) |
| all tail mean | 1,485 (1,485 to 1,485) | 1,471 (1,471 to 1,471) | 0.991 (0.991 to 0.991) |
| long searches | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long p50 us | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long p99 us | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long recall | NA (NA to NA) | NA (NA to NA) | nan (nan to nan) |
| long segments mean | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long segments max | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long tail mean | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |

P1 not applicable: main did not wait in every counted pair, so no rebuild outlasted the tail
P2a, all searches during the writes: p50 ratio 0.954 (bound 1.10), p99 ratio 1.136 (bound 1.25), recall difference +0.00100 (bound -0.005): PASS
P2b, searches during long merges: not applicable (fewer than 100 such searches in a run)

Periods of cand (declared in advance, information only):

| period | pairs | searches main / fold | p50 us main / fold | p50 ratio median (min to max) | p99 us main / fold | p99 ratio | recall difference | segments mean main / fold |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |

- segments at the end, main: median 1; first counted pair [22000]
- segments at the end, fold: median 1; first counted pair [22000]

## def: default policy, sift128, 200k base, 40k adds at 400/s (control)

- r1: counted (main: throttle 0.0%, other processes 0.09 cores; fold: throttle 0.0%, other processes 0.18 cores)

1 counted pairs of 1: READ

| figure (median over pairs) | main | fold | fold / main per pair: median (min to max) |
| --- | ---: | ---: | ---: |
| delay p50 ms | 0.0572 (0.0572 to 0.0572) | 0.0556 (0.0556 to 0.0556) | 0.972 (0.972 to 0.972) |
| delay p99 ms | 0.1090 (0.1090 to 0.1090) | 0.0920 (0.0920 to 0.0920) | 0.844 (0.844 to 0.844) |
| longest delay ms | 4.78 (4.78 to 4.78) | 4.44 (4.44 to 4.44) | 0.928 (0.928 to 0.928) |
| time in add p99 ms | 0.0221 (0.0221 to 0.0221) | 0.0210 (0.0210 to 0.0210) | 0.950 (0.950 to 0.950) |
| longest time in add ms | 2.18 (2.18 to 2.18) | 1.86 (1.86 to 1.86) | 0.851 (0.851 to 0.851) |
| adds late over 100 ms | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| back-pressure waits | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| seals beside a merge | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long merges | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| longest merge s | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| merges | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| rows built by merges | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| stream s | 3.00 (3.00 to 3.00) | 3.00 (3.00 to 3.00) | 1.000 (1.000 to 1.000) |
| drain s | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| peak MB held | 16.07 (16.07 to 16.07) | 16.07 (16.07 to 16.07) | 1.000 (1.000 to 1.000) |
| all searches | 301 (301 to 301) | 301 (301 to 301) | 1.000 (1.000 to 1.000) |
| all p50 us | 972 (972 to 972) | 728 (728 to 728) | 0.749 (0.749 to 0.749) |
| all p99 us | 1,875 (1,875 to 1,875) | 1,782 (1,782 to 1,782) | 0.950 (0.950 to 0.950) |
| all recall | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| all segments mean | 3.35 (3.35 to 3.35) | 3.38 (3.38 to 3.38) | 1.009 (1.009 to 1.009) |
| all segments max | 6.00 (6.00 to 6.00) | 6.00 (6.00 to 6.00) | 1.000 (1.000 to 1.000) |
| all tail mean | 1,318 (1,318 to 1,318) | 1,257 (1,257 to 1,257) | 0.954 (0.954 to 0.954) |
| long searches | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long p50 us | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long p99 us | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long recall | NA (NA to NA) | NA (NA to NA) | nan (nan to nan) |
| long segments mean | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long segments max | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long tail mean | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |

P3 (no seal beside a merge, no wait, in every counted run): PASS
P2a, all searches during the writes: p50 ratio 0.749 (bound 1.10), p99 ratio 0.950 (bound 1.25), recall difference +0.00000 (bound -0.005): PASS
P2b, searches during long merges: not applicable (fewer than 100 such searches in a run)

## defdel: default policy, sift128, 300k base, 31% deleted, 25k adds at 500/s

- r1: counted (main: throttle 0.0%, other processes 0.14 cores; fold: throttle 0.0%, other processes 0.09 cores)

1 counted pairs of 1: READ

| figure (median over pairs) | main | fold | fold / main per pair: median (min to max) |
| --- | ---: | ---: | ---: |
| delay p50 ms | 0.0566 (0.0566 to 0.0566) | 0.0563 (0.0563 to 0.0563) | 0.995 (0.995 to 0.995) |
| delay p99 ms | 0.1750 (0.1750 to 0.1750) | 0.0980 (0.0980 to 0.0980) | 0.560 (0.560 to 0.560) |
| longest delay ms | 5.24 (5.24 to 5.24) | 4.57 (4.57 to 4.57) | 0.873 (0.873 to 0.873) |
| time in add p99 ms | 0.0194 (0.0194 to 0.0194) | 0.0168 (0.0168 to 0.0168) | 0.866 (0.866 to 0.866) |
| longest time in add ms | 1.17 (1.17 to 1.17) | 1.18 (1.18 to 1.18) | 1.013 (1.013 to 1.013) |
| adds late over 100 ms | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| back-pressure waits | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| seals beside a merge | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long merges | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| longest merge s | 0.5400 (0.5400 to 0.5400) | 0.5400 (0.5400 to 0.5400) | 1.000 (1.000 to 1.000) |
| merges | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| rows built by merges | 13,800 (13,800 to 13,800) | 13,800 (13,800 to 13,800) | 1.000 (1.000 to 1.000) |
| stream s | 3.00 (3.00 to 3.00) | 3.00 (3.00 to 3.00) | 1.000 (1.000 to 1.000) |
| drain s | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| peak MB held | 17.47 (17.47 to 17.47) | 17.47 (17.47 to 17.47) | 1.000 (1.000 to 1.000) |
| all searches | 301 (301 to 301) | 301 (301 to 301) | 1.000 (1.000 to 1.000) |
| all p50 us | 852 (852 to 852) | 877 (877 to 877) | 1.029 (1.029 to 1.029) |
| all p99 us | 2,224 (2,224 to 2,224) | 2,037 (2,037 to 2,037) | 0.916 (0.916 to 0.916) |
| all recall | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| all segments mean | 3.31 (3.31 to 3.31) | 3.28 (3.28 to 3.28) | 0.991 (0.991 to 0.991) |
| all segments max | 6.00 (6.00 to 6.00) | 6.00 (6.00 to 6.00) | 1.000 (1.000 to 1.000) |
| all tail mean | 1,205 (1,205 to 1,205) | 1,217 (1,217 to 1,217) | 1.010 (1.010 to 1.010) |
| long searches | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long p50 us | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long p99 us | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long recall | NA (NA to NA) | NA (NA to NA) | nan (nan to nan) |
| long segments mean | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long segments max | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long tail mean | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |

P1 not applicable: main did not wait in every counted pair, so no rebuild outlasted the tail
P2a, all searches during the writes: p50 ratio 1.029 (bound 1.10), p99 ratio 0.916 (bound 1.25), recall difference +0.00000 (bound -0.005): PASS
P2b, searches during long merges: not applicable (fewer than 100 such searches in a run)

Periods of defdel (declared in advance, information only):

| period | pairs | searches main / fold | p50 us main / fold | p50 ratio median (min to max) | p99 us main / fold | p99 ratio | recall difference | segments mean main / fold |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |

- segments at the end, main: median 6; first counted pair [13800,2246,2000,2000,2000,2000]
- segments at the end, fold: median 6; first counted pair [13800,2296,2000,2000,2000,2000]

## dbdel: default policy, dbpedia768, 100k base, 31% deleted, 16k adds at 500/s

- r1: counted (main: throttle 0.0%, other processes 0.01 cores; fold: throttle 0.0%, other processes 0.10 cores)

1 counted pairs of 1: READ

| figure (median over pairs) | main | fold | fold / main per pair: median (min to max) |
| --- | ---: | ---: | ---: |
| delay p50 ms | 0.0570 (0.0570 to 0.0570) | 0.0557 (0.0557 to 0.0557) | 0.977 (0.977 to 0.977) |
| delay p99 ms | 0.3890 (0.3890 to 0.3890) | 0.1560 (0.1560 to 0.1560) | 0.401 (0.401 to 0.401) |
| longest delay ms | 4.50 (4.50 to 4.50) | 6.11 (6.11 to 6.11) | 1.356 (1.356 to 1.356) |
| time in add p99 ms | 0.0574 (0.0574 to 0.0574) | 0.0653 (0.0653 to 0.0653) | 1.138 (1.138 to 1.138) |
| longest time in add ms | 2.04 (2.04 to 2.04) | 1.78 (1.78 to 1.78) | 0.872 (0.872 to 0.872) |
| adds late over 100 ms | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| back-pressure waits | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| seals beside a merge | 0.0000 (0.0000 to 0.0000) | 2.00 (2.00 to 2.00) |  |
| long merges | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| longest merge s | 1.06 (1.06 to 1.06) | 6.05 (6.05 to 6.05) | 5.708 (5.708 to 5.708) |
| merges | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| rows built by merges | 6,900 (6,900 to 6,900) | 6,900 (6,900 to 6,900) | 1.000 (1.000 to 1.000) |
| stream s | 2.50 (2.50 to 2.50) | 2.50 (2.50 to 2.50) | 1.000 (1.000 to 1.000) |
| drain s | 0.0000 (0.0000 to 0.0000) | 5.30 (5.30 to 5.30) |  |
| peak MB held | 57.64 (57.64 to 57.64) | 95.52 (95.52 to 95.52) | 1.657 (1.657 to 1.657) |
| all searches | 251 (251 to 251) | 251 (251 to 251) | 1.000 (1.000 to 1.000) |
| all p50 us | 1,659 (1,659 to 1,659) | 1,776 (1,776 to 1,776) | 1.070 (1.070 to 1.070) |
| all p99 us | 5,697 (5,697 to 5,697) | 5,411 (5,411 to 5,411) | 0.950 (0.950 to 0.950) |
| all recall | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| all segments mean | 1.72 (1.72 to 1.72) | 1.00 (1.00 to 1.00) | 0.581 (0.581 to 0.581) |
| all segments max | 4.00 (4.00 to 4.00) | 1.00 (1.00 to 1.00) | 0.250 (0.250 to 0.250) |
| all tail mean | 2,714 (2,714 to 2,714) | 5,022 (5,022 to 5,022) | 1.850 (1.850 to 1.850) |
| long searches | 106 (106 to 106) | 248 (248 to 248) | 2.340 (2.340 to 2.340) |
| long p50 us | 1,550 (1,550 to 1,550) | 1,768 (1,768 to 1,768) | 1.141 (1.141 to 1.141) |
| long p99 us | 8,713 (8,713 to 8,713) | 5,411 (5,411 to 5,411) | 0.621 (0.621 to 0.621) |
| long recall | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| long segments mean | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| long segments max | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| long tail mean | 2,236 (2,236 to 2,236) | 5,082 (5,082 to 5,082) | 2.273 (2.273 to 2.273) |

P1 not applicable: main did not wait in every counted pair, so no rebuild outlasted the tail
P2a, all searches during the writes: p50 ratio 1.070 (bound 1.10), p99 ratio 0.950 (bound 1.25), recall difference +0.00000 (bound -0.005): PASS
P2b, searches during long merges: p50 ratio 1.141 (bound 1.10), p99 ratio 0.621 (bound 1.25), recall difference +0.00000 (bound -0.005): FAIL

Periods of dbdel (declared in advance, information only):

| period | pairs | searches main / fold | p50 us main / fold | p50 ratio median (min to max) | p99 us main / fold | p99 ratio | recall difference | segments mean main / fold |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| during | 1 | 106 / 249 | 1549 / 1768 | 1.141 (1.141 to 1.141) | 8713 / 5411 | 0.621 | +0.00000 | 1.00 / 1.00 |

- merges after the long merge, main (medians): 0 merges, 0 rows; the first: 0 rows, 0.00 s
- segments at the end, main: median 4; first counted pair [6900,4376,2123,2000]
- merges after the long merge, fold (medians): 0 merges, 0 rows; the first: 0 rows, 0.00 s
- segments at the end, fold: median 2; first counted pair [6900,10000]

## Decision by the posted rules

- P3: True; P1 passes in [] of the applicable []; P2 failures: ['dbdel long']
- NOT DECIDED: the control cell or every long-merge cell is not read
