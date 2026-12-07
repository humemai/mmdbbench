# tv217m summary

## cand: candidate policy, sift128, 200k base, 60k adds at 400/s

- r1: counted (main: throttle 0.0%, other processes 0.09 cores; PR: throttle 0.0%, other processes -0.02 cores)

1 counted pairs of 1: NOT READ (figures below are of all pairs, information only)

| figure (median over pairs) | main | PR | PR / main per pair: median (min to max) |
| --- | ---: | ---: | ---: |
| delay p50 ms | 0.0541 (0.0541 to 0.0541) | 0.0541 (0.0541 to 0.0541) | 1.000 (1.000 to 1.000) |
| delay p99 ms | 0.1340 (0.1340 to 0.1340) | 0.1060 (0.1060 to 0.1060) | 0.791 (0.791 to 0.791) |
| longest delay ms | 5.15 (5.15 to 5.15) | 4.98 (4.98 to 4.98) | 0.967 (0.967 to 0.967) |
| time in add p99 ms | 0.0223 (0.0223 to 0.0223) | 0.0219 (0.0219 to 0.0219) | 0.982 (0.982 to 0.982) |
| longest time in add ms | 2.05 (2.05 to 2.05) | 2.00 (2.00 to 2.00) | 0.975 (0.975 to 0.975) |
| adds late over 100 ms | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| back-pressure waits | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| seals beside a merge | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long merges | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| longest merge s | 0.8100 (0.8100 to 0.8100) | 0.8000 (0.8000 to 0.8000) | 0.988 (0.988 to 0.988) |
| merges | 4.00 (4.00 to 4.00) | 4.00 (4.00 to 4.00) | 1.000 (1.000 to 1.000) |
| stream s | 3.00 (3.00 to 3.00) | 3.00 (3.00 to 3.00) | 1.000 (1.000 to 1.000) |
| drain s | 1.30 (1.30 to 1.30) | 1.20 (1.20 to 1.20) | 0.923 (0.923 to 0.923) |
| peak MB held | 16.27 (16.27 to 16.27) | 16.26 (16.26 to 16.26) | 0.999 (0.999 to 0.999) |
| all searches | 301 (301 to 301) | 301 (301 to 301) | 1.000 (1.000 to 1.000) |
| all p50 us | 443 (443 to 443) | 432 (432 to 432) | 0.977 (0.977 to 0.977) |
| all p99 us | 1,768 (1,768 to 1,768) | 1,727 (1,727 to 1,727) | 0.977 (0.977 to 0.977) |
| all recall | 0.9990 (0.9990 to 0.9990) | 0.9990 (0.9990 to 0.9990) | 1.000 (1.000 to 1.000) |
| all segments mean | 1.73 (1.73 to 1.73) | 1.74 (1.74 to 1.74) | 1.006 (1.006 to 1.006) |
| all segments max | 2.00 (2.00 to 2.00) | 2.00 (2.00 to 2.00) | 1.000 (1.000 to 1.000) |
| all tail mean | 1,454 (1,454 to 1,454) | 1,433 (1,433 to 1,433) | 0.986 (0.986 to 0.986) |
| long searches | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long p50 us | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long p99 us | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long recall | NA (NA to NA) | NA (NA to NA) | nan (nan to nan) |
| long segments mean | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long segments max | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long tail mean | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |

## def: default policy, sift128, 200k base, 40k adds at 400/s (control)

- r1: counted (main: throttle 0.0%, other processes 0.03 cores; PR: throttle 0.0%, other processes 0.01 cores)

1 counted pairs of 1: NOT READ (figures below are of all pairs, information only)

| figure (median over pairs) | main | PR | PR / main per pair: median (min to max) |
| --- | ---: | ---: | ---: |
| delay p50 ms | 0.0572 (0.0572 to 0.0572) | 0.0572 (0.0572 to 0.0572) | 1.000 (1.000 to 1.000) |
| delay p99 ms | 0.1070 (0.1070 to 0.1070) | 0.1030 (0.1030 to 0.1030) | 0.963 (0.963 to 0.963) |
| longest delay ms | 5.40 (5.40 to 5.40) | 4.67 (4.67 to 4.67) | 0.865 (0.865 to 0.865) |
| time in add p99 ms | 0.0231 (0.0231 to 0.0231) | 0.0230 (0.0230 to 0.0230) | 0.996 (0.996 to 0.996) |
| longest time in add ms | 2.28 (2.28 to 2.28) | 1.78 (1.78 to 1.78) | 0.782 (0.782 to 0.782) |
| adds late over 100 ms | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| back-pressure waits | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| seals beside a merge | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long merges | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| longest merge s | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| merges | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| stream s | 3.00 (3.00 to 3.00) | 3.00 (3.00 to 3.00) | 1.000 (1.000 to 1.000) |
| drain s | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| peak MB held | 16.07 (16.07 to 16.07) | 16.07 (16.07 to 16.07) | 1.000 (1.000 to 1.000) |
| all searches | 301 (301 to 301) | 301 (301 to 301) | 1.000 (1.000 to 1.000) |
| all p50 us | 910 (910 to 910) | 935 (935 to 935) | 1.027 (1.027 to 1.027) |
| all p99 us | 1,998 (1,998 to 1,998) | 1,915 (1,915 to 1,915) | 0.959 (0.959 to 0.959) |
| all recall | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| all segments mean | 3.35 (3.35 to 3.35) | 3.35 (3.35 to 3.35) | 1.000 (1.000 to 1.000) |
| all segments max | 6.00 (6.00 to 6.00) | 6.00 (6.00 to 6.00) | 1.000 (1.000 to 1.000) |
| all tail mean | 1,320 (1,320 to 1,320) | 1,324 (1,324 to 1,324) | 1.003 (1.003 to 1.003) |
| long searches | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long p50 us | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long p99 us | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long recall | NA (NA to NA) | NA (NA to NA) | nan (nan to nan) |
| long segments mean | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long segments max | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long tail mean | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |

## defdel: default policy, sift128, 300k base, 31% deleted, 25k adds at 500/s

- r1: counted (main: throttle 0.0%, other processes 0.04 cores; PR: throttle 0.0%, other processes 0.13 cores)

1 counted pairs of 1: NOT READ (figures below are of all pairs, information only)

| figure (median over pairs) | main | PR | PR / main per pair: median (min to max) |
| --- | ---: | ---: | ---: |
| delay p50 ms | 0.0564 (0.0564 to 0.0564) | 0.0564 (0.0564 to 0.0564) | 1.000 (1.000 to 1.000) |
| delay p99 ms | 0.0810 (0.0810 to 0.0810) | 0.0920 (0.0920 to 0.0920) | 1.136 (1.136 to 1.136) |
| longest delay ms | 4.21 (4.21 to 4.21) | 4.14 (4.14 to 4.14) | 0.983 (0.983 to 0.983) |
| time in add p99 ms | 0.0154 (0.0154 to 0.0154) | 0.0163 (0.0163 to 0.0163) | 1.058 (1.058 to 1.058) |
| longest time in add ms | 1.04 (1.04 to 1.04) | 1.02 (1.02 to 1.02) | 0.982 (0.982 to 0.982) |
| adds late over 100 ms | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| back-pressure waits | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| seals beside a merge | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long merges | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| longest merge s | 0.5400 (0.5400 to 0.5400) | 0.5500 (0.5500 to 0.5500) | 1.019 (1.019 to 1.019) |
| merges | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| stream s | 3.00 (3.00 to 3.00) | 3.00 (3.00 to 3.00) | 1.000 (1.000 to 1.000) |
| drain s | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| peak MB held | 17.47 (17.47 to 17.47) | 17.47 (17.47 to 17.47) | 1.000 (1.000 to 1.000) |
| all searches | 301 (301 to 301) | 301 (301 to 301) | 1.000 (1.000 to 1.000) |
| all p50 us | 840 (840 to 840) | 926 (926 to 926) | 1.102 (1.102 to 1.102) |
| all p99 us | 2,007 (2,007 to 2,007) | 1,912 (1,912 to 1,912) | 0.952 (0.952 to 0.952) |
| all recall | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| all segments mean | 3.27 (3.27 to 3.27) | 3.27 (3.27 to 3.27) | 1.000 (1.000 to 1.000) |
| all segments max | 6.00 (6.00 to 6.00) | 6.00 (6.00 to 6.00) | 1.000 (1.000 to 1.000) |
| all tail mean | 1,228 (1,228 to 1,228) | 1,225 (1,225 to 1,225) | 0.998 (0.998 to 0.998) |
| long searches | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long p50 us | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long p99 us | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long recall | NA (NA to NA) | NA (NA to NA) | nan (nan to nan) |
| long segments mean | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long segments max | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| long tail mean | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |

## dbdel: default policy, dbpedia768, 100k base, 31% deleted, 16k adds at 500/s

- r1: counted (main: throttle 0.0%, other processes 0.09 cores; PR: throttle 0.0%, other processes 0.08 cores)

1 counted pairs of 1: NOT READ (figures below are of all pairs, information only)

| figure (median over pairs) | main | PR | PR / main per pair: median (min to max) |
| --- | ---: | ---: | ---: |
| delay p50 ms | 0.0568 (0.0568 to 0.0568) | 0.0549 (0.0549 to 0.0549) | 0.967 (0.967 to 0.967) |
| delay p99 ms | 0.5860 (0.5860 to 0.5860) | 0.2160 (0.2160 to 0.2160) | 0.369 (0.369 to 0.369) |
| longest delay ms | 5.01 (5.01 to 5.01) | 4.51 (4.51 to 4.51) | 0.900 (0.900 to 0.900) |
| time in add p99 ms | 0.0712 (0.0712 to 0.0712) | 0.0555 (0.0555 to 0.0555) | 0.779 (0.779 to 0.779) |
| longest time in add ms | 1.98 (1.98 to 1.98) | 1.87 (1.87 to 1.87) | 0.947 (0.947 to 0.947) |
| adds late over 100 ms | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| back-pressure waits | 0.0000 (0.0000 to 0.0000) | 0.0000 (0.0000 to 0.0000) |  |
| seals beside a merge | 0.0000 (0.0000 to 0.0000) | 2.00 (2.00 to 2.00) |  |
| long merges | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| longest merge s | 1.06 (1.06 to 1.06) | 6.05 (6.05 to 6.05) | 5.708 (5.708 to 5.708) |
| merges | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| stream s | 2.50 (2.50 to 2.50) | 2.50 (2.50 to 2.50) | 1.000 (1.000 to 1.000) |
| drain s | 0.0000 (0.0000 to 0.0000) | 3.60 (3.60 to 3.60) |  |
| peak MB held | 57.64 (57.64 to 57.64) | 95.51 (95.51 to 95.51) | 1.657 (1.657 to 1.657) |
| all searches | 251 (251 to 251) | 251 (251 to 251) | 1.000 (1.000 to 1.000) |
| all p50 us | 1,707 (1,707 to 1,707) | 1,798 (1,798 to 1,798) | 1.054 (1.054 to 1.054) |
| all p99 us | 6,612 (6,612 to 6,612) | 5,403 (5,403 to 5,403) | 0.817 (0.817 to 0.817) |
| all recall | 0.9996 (0.9996 to 0.9996) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| all segments mean | 1.77 (1.77 to 1.77) | 1.00 (1.00 to 1.00) | 0.565 (0.565 to 0.565) |
| all segments max | 4.00 (4.00 to 4.00) | 1.00 (1.00 to 1.00) | 0.250 (0.250 to 0.250) |
| all tail mean | 2,614 (2,614 to 2,614) | 5,014 (5,014 to 5,014) | 1.918 (1.918 to 1.918) |
| long searches | 106 (106 to 106) | 247 (247 to 247) | 2.330 (2.330 to 2.330) |
| long p50 us | 1,574 (1,574 to 1,574) | 1,790 (1,790 to 1,790) | 1.138 (1.138 to 1.138) |
| long p99 us | 7,760 (7,760 to 7,760) | 4,917 (4,917 to 4,917) | 0.634 (0.634 to 0.634) |
| long recall | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| long segments mean | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| long segments max | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) | 1.000 (1.000 to 1.000) |
| long tail mean | 2,237 (2,237 to 2,237) | 5,094 (5,094 to 5,094) | 2.277 (2.277 to 2.277) |

## Decision by the posted rules

- P3: None; P1 passes in [] of the applicable []; P2 failures: none
- NOT DECIDED: the control cell or every long-merge cell is not read

## Layouts (information only)

| file | layout | split beam | recall at ef 100 | p50 us at ef 100 | p50 us at recall 0.95 | at 0.99 |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| layout-db | extra0_tail8000 | false | 0.99760 | 1775.28 | 1204.61 | 1436.96 |
| layout-db | extra0_tail8000 | true | 0.99760 | 1765.17 | 1188.45 | 1434.87 |
| layout-db | extra0_tail4000 | false | 0.99710 | 935.68 | 467.48 | 686.40 |
| layout-db | extra0_tail4000 | true | 0.99710 | 942.05 | 472.76 | 680.85 |
| layout-db | extra1_tail4000 | false | 0.99760 | 1523.37 | 602.83 | 993.66 |
| layout-db | extra1_tail4000 | true | 0.99330 | 1039.56 | 585.85 | 919.80 |
| layout-db | extra2_tail4000 | false | 0.99820 | 2147.54 | 747.44 | 1221.65 |
| layout-db | extra2_tail4000 | true | 0.98890 | 1146.40 | 713.33 | 1161.24 |
| layout-db | extra4_tail4000 | false | 0.99900 | 3408.39 | 1018.70 | 1681.97 |
| layout-db | extra4_tail4000 | true | 0.97680 | 1273.13 | 964.46 | 1610.48 |
| layout-db | extra8_tail4000 | false | 0.99950 | 5625.43 | 1456.70 | 2464.16 |
| layout-db | extra8_tail4000 | true | 0.96010 | 1518.65 | 1443.83 | 2463.82 |
| layout-sift | extra0_tail8000 | false | 0.99990 | 252.15 | 183.98 | 196.07 |
| layout-sift | extra0_tail8000 | true | 0.99990 | 254.29 | 183.92 | 196.34 |
| layout-sift | extra0_tail4000 | false | 0.99990 | 161.67 | 99.00 | 111.84 |
| layout-sift | extra0_tail4000 | true | 0.99990 | 161.14 | 99.33 | 112.01 |
| layout-sift | extra1_tail4000 | false | 0.99980 | 242.06 | 115.50 | 137.14 |
| layout-sift | extra1_tail4000 | true | 0.99890 | 179.49 | 114.82 | 135.80 |
| layout-sift | extra2_tail4000 | false | 0.99980 | 310.71 | 124.23 | 158.89 |
| layout-sift | extra2_tail4000 | true | 0.99740 | 193.36 | 124.37 | 149.83 |
| layout-sift | extra4_tail4000 | false | 0.99980 | 481.61 | 167.44 | 212.89 |
| layout-sift | extra4_tail4000 | true | 0.99410 | 225.09 | 170.89 | 205.14 |
| layout-sift | extra8_tail4000 | false | 0.99990 | 943.52 | 270.07 | 327.63 |
| layout-sift | extra8_tail4000 | true | 0.98100 | 292.75 | 270.74 | 331.54 |
