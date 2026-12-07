Dry run 2026-10-26 11:03 (untimed, cores 14,15, through tools/quiet_build.sh, `NIGHT_DRY=1`, rounds 0..1, shapes base=300000 w1=60000 scans=1 look=30000; command `NEED_GB=6 JOB_MEM_GB=8 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh`, output `dry/`, `dry.log`). No claim: the numbers below only show the plumbing and feed the estimate.

CHECK ok lsmscan printed in 20 of 20 runs (2 families x 5 arms x 2 rounds = 20 expected).

| family | arm | round | CHECK ok | run s | setup ms | W1 ms | W2 ms | W3 ms | failed CHECK parts |
|---|---|---|---|---|---|---|---|---|---|
| g1 | A | 0 | yes | 9 | 2887 | 524 | 792 | 366 | - |
| g1 | A | 1 | yes | 8 | 2762 | 465 | 686 | 297 | - |
| g1 | B | 0 | yes | 8 | 2795 | 482 | 745 | 351 | - |
| g1 | B | 1 | yes | 8 | 2853 | 462 | 878 | 278 | - |
| g1 | C | 0 | yes | 9 | 3079 | 540 | 740 | 398 | - |
| g1 | C | 1 | yes | 8 | 2765 | 484 | 756 | 371 | - |
| g1 | D | 0 | yes | 8 | 2982 | 465 | 908 | 350 | - |
| g1 | D | 1 | yes | 8 | 2894 | 472 | 719 | 313 | - |
| g1 | Z | 0 | yes | 8 | 2849 | 502 | 790 | 324 | - |
| g1 | Z | 1 | yes | 8 | 2769 | 512 | 716 | 369 | - |
| ser | A | 0 | yes | 9 | 3781 | 622 | 769 | 343 | - |
| ser | A | 1 | yes | 8 | 3474 | 573 | 748 | 286 | - |
| ser | B | 0 | yes | 9 | 3658 | 602 | 744 | 345 | - |
| ser | B | 1 | yes | 9 | 3408 | 579 | 865 | 327 | - |
| ser | C | 0 | yes | 9 | 3715 | 626 | 852 | 332 | - |
| ser | C | 1 | yes | 9 | 3558 | 609 | 913 | 300 | - |
| ser | D | 0 | yes | 9 | 3836 | 592 | 698 | 329 | - |
| ser | D | 1 | yes | 9 | 3522 | 557 | 810 | 330 | - |
| ser | Z | 0 | yes | 9 | 3560 | 590 | 734 | 283 | - |
| ser | Z | 1 | yes | 9 | 3497 | 586 | 782 | 301 | - |

- g1: dry run median 8 s = overhead 3 s (container start, javac, JVM start, DB create, compactions, gc) + phases setup_load 2.9 s x 6.7, w1_insert 0.5 s x 5.0, w2_scan 0.8 s x 19.2, w3_lookup 0.4 s x 16.7 -> full-shape run about 45 s
- ser: dry run median 9 s = overhead 4 s (container start, javac, JVM start, DB create, compactions, gc) + phases setup_load 3.6 s x 6.7, w1_insert 0.6 s x 5.0, w2_scan 0.8 s x 19.2, w3_lookup 0.3 s x 16.7 -> full-shape run about 51 s

One round = 2 families x 5 arms x (run + 30 s gate/cool-down) = 13 min. Typical = rounds 0..12 plus one +2 top-up = 15 rounds x 13 min = 3.2 h; cap = round 30 = 31 rounds = 6.7 h.
Estimate: 3.2 h typical (cap 6.7 h). A model: the dry phases scaled by the work ratio (setup x6.7, W1 x5.0, W2 x19.2, W3 x16.7), the overhead kept constant; the dry run is on a loaded laptop (cores 14,15, other jobs), so the real run seconds are not these.
