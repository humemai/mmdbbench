# Tier merge latency diagnostic: scoring of T30 to T37

Attempt 1 (tag own-vector-20261107-fix10md, results-tier-merge-diag/mixed.jsonl): 40 of 40 runs VOID by the T30 checks (cpus seen 5, cpus expected 4; before the quiet_pre bound); no verdict was computed from it and none of its rows is used below.
Tag `own-vector-20261107-fix10me`; 40 rows read, 0 later rows replaced an earlier row of the same arm and rep; unknown arms: none.

## Runs (T30: VOID runs are shown and left out of every verdict)

| arm | rep | status | quiet p99 us | loop p99 us | F_pace | n in-merge | n clean | F_total | F_clean | F_merge | swap | pub x | merges | busy | bp waits | GC in merge ms | freq pre / in / clean MHz (mean, p10) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| m0 | 1 | ok | 267.6 | 1498 | 5.60 | 5118 | 5298 | 3.58 | 5.91 | 0.61 | 0.90 | 0.68 | 17 | 1.39 | 0 | 114 | 1562, 400 / 3135, 400 / 726, 400 |
| m0 | 2 | ok | 234.1 | 1564 | 6.68 | 5117 | 5273 | 3.95 | 7.38 | 0.54 | 0.80 | 0.73 | 17 | 1.40 | 0 | 106 | 2263, 400 / 3479, 3500 / 791, 400 |
| m0 | 3 | ok | 227.4 | 1530 | 6.73 | 5118 | 5279 | 4.07 | 7.34 | 0.55 | 0.89 | 0.74 | 17 | 1.40 | 0 | 132 | 2412, 400 / 2955, 400 / 592, 400 |
| m0 | 4 | ok | 226.4 | 1614 | 7.13 | 5113 | 5262 | 4.04 | 7.62 | 0.53 | 0.83 | 0.63 | 17 | 1.40 | 0 | 121 | 1950, 400 / 2908, 400 / 564, 400 |
| m0 | 5 | ok | 230.0 | 1539 | 6.69 | 5106 | 5279 | 4.04 | 7.33 | 0.55 | 0.83 | 0.75 | 17 | 1.40 | 0 | 107 | 1822, 400 / 3479, 3500 / 718, 400 |
| d400 | 1 | ok | 230.4 | 860 | 3.73 | 0 | 11996 | na | 3.73 | na | na | na | 0 | 0.06 | 0 | 0 | 2574, 400 / na / 744, 400 |
| d400 | 2 | ok | 232.2 | 922 | 3.97 | 0 | 11996 | na | 3.97 | na | na | na | 0 | 0.06 | 0 | 0 | 1645, 400 / na / 667, 400 |
| d400 | 3 | ok | 229.0 | 881 | 3.85 | 0 | 11996 | na | 3.86 | na | na | na | 0 | 0.06 | 0 | 0 | 2207, 400 / na / 687, 400 |
| d400 | 4 | ok | 232.6 | 951 | 4.09 | 0 | 11996 | na | 4.10 | na | na | na | 0 | 0.06 | 0 | 0 | 2260, 400 / na / 663, 400 |
| d400 | 5 | ok | 230.1 | 890 | 3.87 | 0 | 11996 | na | 3.87 | na | na | na | 0 | 0.06 | 0 | 0 | 1950, 400 / na / 657, 400 |
| d4000 | 1 | ok | 230.9 | 761 | 3.30 | 0 | 11992 | na | 3.30 | na | na | na | 0 | 0.53 | 0 | 0 | 2724, 400 / na / 753, 400 |
| d4000 | 2 | ok | 249.9 | 739 | 2.96 | 0 | 12000 | na | 2.96 | na | na | na | 0 | 0.52 | 0 | 0 | 2880, 400 / na / 775, 400 |
| d4000 | 3 | ok | 232.8 | 730 | 3.13 | 0 | 11985 | na | 3.13 | na | na | na | 0 | 0.51 | 0 | 0 | 2569, 400 / na / 734, 400 |
| d4000 | 4 | ok | 226.0 | 783 | 3.47 | 0 | 11985 | na | 3.47 | na | na | na | 0 | 0.55 | 0 | 0 | 1951, 400 / na / 641, 400 |
| d4000 | 5 | ok | 227.3 | 724 | 3.19 | 0 | 11980 | na | 3.19 | na | na | na | 0 | 0.51 | 0 | 0 | 2104, 400 / na / 768, 400 |
| d0 | 1 | ok | 226.4 | 234 | 1.03 | 0 | 11992 | na | 1.03 | na | na | na | 0 | 1.14 | 0 | 0 | 2260, 400 / na / 1818, 400 |
| d0 | 2 | ok | 232.8 | 231 | 0.99 | 0 | 11962 | na | 0.99 | na | na | na | 0 | 1.14 | 0 | 0 | 2083, 400 / na / 1884, 400 |
| d0 | 3 | ok | 232.8 | 231 | 0.99 | 0 | 11930 | na | 0.99 | na | na | na | 0 | 1.13 | 0 | 0 | 3116, 400 / na / 2370, 400 |
| d0 | 4 | ok | 227.1 | 234 | 1.03 | 0 | 11944 | na | 1.03 | na | na | na | 0 | 1.13 | 0 | 0 | 1950, 400 / na / 1849, 400 |
| d0 | 5 | ok | 228.3 | 233 | 1.02 | 0 | 11961 | na | 1.02 | na | na | na | 0 | 1.13 | 0 | 0 | 2259, 400 / na / 2143, 400 |
| st1 | 1 | ok | 226.1 | 2694 | 11.92 | 0 | 1196 | na | 11.92 | na | na | na | 0 | 0.17 | 0 | 0 | 1640, 400 / na / 666, 400 |
| st1 | 2 | ok | 227.9 | 2439 | 10.70 | 0 | 1199 | na | 10.70 | na | na | na | 0 | 0.17 | 0 | 0 | 1950, 400 / na / 616, 400 |
| st1 | 3 | ok | 226.5 | 2575 | 11.37 | 0 | 1199 | na | 11.37 | na | na | na | 0 | 0.17 | 0 | 0 | 1796, 400 / na / 607, 400 |
| st1 | 4 | ok | 232.8 | 2642 | 11.35 | 0 | 1196 | na | 11.35 | na | na | na | 0 | 0.17 | 0 | 0 | 2104, 400 / na / 862, 400 |
| st1 | 5 | ok | 235.2 | 2622 | 11.15 | 0 | 1199 | na | 11.15 | na | na | na | 0 | 0.17 | 0 | 0 | 2261, 400 / na / 923, 400 |
| st2 | 1 | ok | 344.5 | 3121 | 9.06 | 0 | 1200 | na | 9.06 | na | na | na | 0 | 0.18 | 0 | 0 | 1948, 400 / na / 695, 400 |
| st2 | 2 | ok | 343.8 | 3443 | 10.01 | 0 | 1200 | na | 10.01 | na | na | na | 0 | 0.17 | 0 | 0 | 2144, 400 / na / 928, 400 |
| st2 | 3 | ok | 338.0 | 2924 | 8.65 | 0 | 1200 | na | 8.65 | na | na | na | 0 | 0.18 | 0 | 0 | 1271, 400 / na / 635, 400 |
| st2 | 4 | ok | 340.7 | 2662 | 7.81 | 0 | 1200 | na | 7.81 | na | na | na | 0 | 0.18 | 0 | 0 | 1368, 400 / na / 597, 400 |
| st2 | 5 | ok | 342.3 | 2951 | 8.62 | 0 | 1200 | na | 8.62 | na | na | na | 0 | 0.17 | 0 | 0 | 2531, 400 / na / 728, 400 |
| m0bt2 | 1 | NOKEEPUP | 230.3 | 1546 | 6.72 | 6602 | 3565 | 3.97 | 7.81 | 0.51 | 0.81 | 0.62 | 13 | 1.31 | 50179 | 129 | 2210, 400 / 2445, 400 / 600, 400 |
| m0bt2 | 2 | NOKEEPUP | 229.0 | 1581 | 6.91 | 6603 | 3581 | 4.01 | 8.66 | 0.46 | 0.75 | 0.64 | 13 | 1.31 | 47715 | 127 | 1485, 400 / 2421, 400 / 589, 400 |
| m0bt2 | 3 | NOKEEPUP | 225.6 | 1558 | 6.91 | 6616 | 3571 | 4.04 | 8.05 | 0.50 | 0.80 | 0.61 | 13 | 1.31 | 47586 | 128 | 1640, 400 / 2941, 400 / 701, 400 |
| m0bt2 | 4 | NOKEEPUP | 227.9 | 1572 | 6.90 | 6588 | 3566 | 4.01 | 7.85 | 0.51 | 0.78 | 0.69 | 13 | 1.31 | 51202 | 137 | 1692, 400 / 2473, 400 / 570, 400 |
| m0bt2 | 5 | NOKEEPUP | 228.7 | 1537 | 6.72 | 6618 | 3568 | 3.97 | 8.04 | 0.49 | 0.76 | 0.58 | 13 | 1.31 | 50312 | 124 | 1949, 400 / 2539, 400 / 584, 400 |
| m0bt6 | 1 | ok | 235.4 | 2770 | 11.77 | 4191 | 5956 | 16.06 | 7.02 | 2.29 | 0.83 | 0.76 | 19 | 1.46 | 0 | 157 | 1639, 400 / 3476, 3500 / 719, 400 |
| m0bt6 | 2 | ok | 226.4 | 2901 | 12.81 | 4180 | 5971 | 16.62 | 7.42 | 2.24 | 0.84 | 0.61 | 19 | 1.46 | 0 | 162 | 2105, 400 / 3461, 3500 / 692, 400 |
| m0bt6 | 3 | ok | 230.6 | 2141 | 9.28 | 4241 | 5961 | 15.92 | 7.57 | 2.10 | 0.80 | 0.66 | 19 | 1.46 | 0 | 177 | 2265, 400 / 3444, 3500 / 731, 400 |
| m0bt6 | 4 | ok | 224.4 | 2043 | 9.10 | 4167 | 5981 | 16.60 | 7.73 | 2.15 | 0.80 | 0.73 | 19 | 1.46 | 0 | 174 | 1330, 400 / 3469, 3500 / 667, 400 |
| m0bt6 | 5 | ok | 228.7 | 2675 | 11.69 | 4130 | 6021 | 16.33 | 7.34 | 2.22 | 0.86 | 0.67 | 19 | 1.46 | 0 | 130 | 2077, 400 / 3457, 3500 / 582, 400 |


## Per merge and per bucket (valid runs)

| arm | rep | merge mean s | merge max s | merge share of loop | p99 turns 0-99 | 100-199 | 200-299 | p50 turns 0-99 |
|---|---|---|---|---|---|---|---|---|
| m0 | 1 | 3.83 | 18.47 | 0.43 | 2446 | 1266 | 1314 | 311 |
| m0 | 2 | 3.88 | 18.69 | 0.44 | 3956 | 1289 | 1378 | 703 |
| m0 | 3 | 3.85 | 18.54 | 0.44 | 3475 | 1378 | 1319 | 686 |
| m0 | 4 | 3.85 | 18.44 | 0.44 | 3339 | 1429 | 2045 | 769 |
| m0 | 5 | 3.85 | 18.67 | 0.44 | 3840 | 1558 | 1399 | 744 |
| d400 | 1 | na | 0.00 | 0.00 | 821 | 866 | 823 | 593 |
| d400 | 2 | na | 0.00 | 0.00 | 861 | 1011 | 841 | 569 |
| d400 | 3 | na | 0.00 | 0.00 | 845 | 788 | 784 | 593 |
| d400 | 4 | na | 0.00 | 0.00 | 798 | 888 | 826 | 556 |
| d400 | 5 | na | 0.00 | 0.00 | 871 | 971 | 938 | 574 |
| d4000 | 1 | na | 0.00 | 0.00 | 534 | 616 | 659 | 234 |
| d4000 | 2 | na | 0.00 | 0.00 | 543 | 694 | 686 | 227 |
| d4000 | 3 | na | 0.00 | 0.00 | 535 | 678 | 705 | 232 |
| d4000 | 4 | na | 0.00 | 0.00 | 546 | 657 | 706 | 235 |
| d4000 | 5 | na | 0.00 | 0.00 | 550 | 704 | 688 | 237 |
| d0 | 1 | na | 0.00 | 0.00 | 245 | 240 | 252 | 193 |
| d0 | 2 | na | 0.00 | 0.00 | 243 | 246 | 236 | 194 |
| d0 | 3 | na | 0.00 | 0.00 | 241 | 239 | 245 | 193 |
| d0 | 4 | na | 0.00 | 0.00 | 245 | 244 | 241 | 196 |
| d0 | 5 | na | 0.00 | 0.00 | 242 | 241 | 249 | 195 |
| st1 | 1 | na | 0.00 | 0.00 | 3303 | 1164 | 1527 | 755 |
| st1 | 2 | na | 0.00 | 0.00 | 2642 | 1363 | 1382 | 755 |
| st1 | 3 | na | 0.00 | 0.00 | 3801 | 1311 | 1882 | 729 |
| st1 | 4 | na | 0.00 | 0.00 | 2878 | 1335 | 1442 | 709 |
| st1 | 5 | na | 0.00 | 0.00 | 3358 | 1302 | 1422 | 708 |
| st2 | 1 | na | 0.00 | 0.00 | 3861 | 1741 | 1870 | 1052 |
| st2 | 2 | na | 0.00 | 0.00 | 4484 | 2007 | 1935 | 1070 |
| st2 | 3 | na | 0.00 | 0.00 | 3773 | 1743 | 2000 | 1048 |
| st2 | 4 | na | 0.00 | 0.00 | 3980 | 1697 | 1995 | 1089 |
| st2 | 5 | na | 0.00 | 0.00 | 3142 | 1878 | 1821 | 1070 |
| m0bt2 | 1 | 7.33 | 27.19 | 0.61 | 3495 | 1357 | 1514 | 706 |
| m0bt2 | 2 | 7.28 | 26.84 | 0.61 | 3250 | 1464 | 1549 | 756 |
| m0bt2 | 3 | 7.30 | 26.83 | 0.61 | 3675 | 1511 | 1682 | 713 |
| m0bt2 | 4 | 7.35 | 27.27 | 0.61 | 4428 | 1333 | 1510 | 687 |
| m0bt2 | 5 | 7.35 | 27.01 | 0.61 | 3462 | 1300 | 1349 | 726 |
| m0bt6 | 1 | 2.76 | 14.44 | 0.35 | 4248 | 1384 | 1397 | 710 |
| m0bt6 | 2 | 2.75 | 14.55 | 0.35 | 3358 | 1508 | 1512 | 732 |
| m0bt6 | 3 | 2.79 | 14.59 | 0.35 | 3499 | 1379 | 1359 | 693 |
| m0bt6 | 4 | 2.74 | 14.67 | 0.35 | 3458 | 1230 | 1369 | 684 |
| m0bt6 | 5 | 2.72 | 14.26 | 0.34 | 3832 | 1358 | 1588 | 773 |

Merge CPU proxy (T-figures, PROXY only: includes seals and the insert path; the exact figure needs P7): (median `m0` loop_cpu_s minus median `d400` loop_cpu_s) / median merges = 11.82 cpu-s per merge

## Verdicts

### T31 pacing (H-P): F_pace = loop p99 / quiet_pre p99, status against 2.0
- d400: above; F_pace per run 3.73 3.97 3.85 4.09 3.87
- d4000: above; F_pace per run 3.30 2.96 3.13 3.47 3.19
- d0: below; F_pace per run 1.03 0.99 0.99 1.03 1.02
- H-P HOLDS (needs `d400` above AND `d0` below); `d4000` is the dose and decides nothing
- consistency check (reported, not decisive): median `d400` loop p50 602.0 us against median `m0` CLEAN-STEADY p50 1035.7 us, ratio 0.58 (within 25 percent: no)
### T32 state (H-S, H-L): median over the runs of the p99 over turns 0-99 (and 100-199, 200-299)
- turns 0-99: F_ins (st1/d400) 3.91 ranges disjoint; F_seg (st2/st1) 1.17 ranges overlap; H-S holds, H-L no
- turns 100-199: F_ins (st1/d400) 1.48 ranges disjoint; F_seg (st2/st1) 1.33 ranges disjoint; H-S holds, H-L holds
- turns 200-299: F_ins (st1/d400) 1.74 ranges disjoint; F_seg (st2/st1) 1.34 ranges overlap; H-S holds, H-L no
- F_state (median `m0` CLEAN-STEADY p99 / median `d400` loop p99): 1.90 (printed, decides nothing)
- a factor that holds in turns 0-99 and not in 100-199 and 200-299 is a warm-up effect (T21) and is called so: read the three lines above
### T33 the claim: is the in-merge excess merge-specific? (valid, keeping-up `m0` runs)
- F_merge per run 0.61 0.54 0.55 0.53 0.55; F_total per run 3.58 3.95 4.07 4.04 4.04; median F_merge 0.55, median F_total/2 2.02
- T33 verdict: **not merge-specific**
### T34 dose and resource (H-C, H-B); read only if T33 is merge-specific or split
- T34 verdict: **not read (T33 is not merge-specific)**
### T35 GC and allocation (H-G): pooled over the valid, keeping-up `m0` runs
- slow in-merge queries 22994, overlapping a VM pause 16 (share 0.00); queries in merge 25572, overlapping a pause 16; relative risk 1.11
- pause ms inside merge windows per run (collector / other safepoints): 114 / 0; 106 / 0; 132 / 0; 121 / 0; 107 / 0; share of merge wall time 0.00 0.00 0.00 0.00 0.00; longest pause per run (ms) 25.50 19.39 27.06 20.12 14.32
- T35 verdict: **GC is not the cause**
### T36 the swap (H-W): POST-PUBLISH p99 / CLEAN-STEADY p99, and the longest PUBLISH WINDOW query
- swap ratio per run 0.90 0.80 0.89 0.83 0.83 -> no swap effect
- longest publish-window query / CLEAN-STEADY p99, median over the big merges, per run 0.68 0.73 0.74 0.63 0.75 -> no publish spike
  - rep 1 per big merge: na na 0.57 0.68 0.68 na
  - rep 2 per big merge: na na 0.60 0.74 0.73 na
  - rep 3 per big merge: na na 0.74 0.74 0.68 na
  - rep 4 per big merge: na na 0.69 0.63 0.59 na
  - rep 5 per big merge: na na 0.72 0.79 0.75 na
- T36 verdict: **no swap effect, no publish spike**
- a swap effect never explains the T18 failure (T18's window ends at the swap)
### T37 scope and repeats
- verdicts are for sift128 on this machine, one insert rate, one seed
- dbpedia768 repeat of `m0` and `d400` (5 runs each): no (T33 is not merge-specific; the dbpedia768 rows with F_merge of 1.0 or more are the keep-up regime, H-K)
- a ratio of 1.3 or more that decides a reading and comes from fewer than 5 valid runs is not quoted: every verdict above is a no verdict then

## The reading in advance

Outcome number: **7** (several or none) (readings 1 to 6 that apply: [1, 2]; 7 = several hold or none)
all 8 arms have 5 valid runs
The meaning of each outcome is the list in the registered section; this script only names the number.

## Readings where the registered text is open

- run order: the wrapper runs REP-MAJOR (rep 1 to 5 outer, the 8 arms in a fixed order inner) so that machine drift (heat, clocks, governor) is spread over all arms and cannot sit on one; the registered text does not fix the order and this scorer does not depend on it (runs are keyed by arm and rep)
- the harness copy of TieredIndex swaps differently from tiervec main (main: publish() with held views and settleFloor(); harness: a bare view assignment and cleanupFloor); doMerge and build are the same, so T36 (the swap) may not transfer to tiervec main while T33 to T35 should (tiervec 4808544)
- T30 quiet_pre bound, as amended by Amendment 1 (written after attempt 1): a run is VOID when its quiet_pre p99 is more than 1.25 times above or below the median quiet_pre p99 of the runs of its OWN arm (the registered first text used the median of all runs, which voids st2 for its two-segment layout)
- T33, T35, T36 count 'at least 4 of 5' as at least 4 eligible runs (valid and keeping up); with fewer than 4 eligible runs the rule gives no verdict; T30 says an arm needs 5 valid runs
- T35 relative risk: P(slow | overlaps a VM pause) over P(slow | no pause) among the IN-MERGE queries; a slow query is above 2x the run's quiet_pre p99; 'pause' = collector pauses and other safepoints, tolerance 200 us; rr undefined (no slow query outside a pause) counts as not 2.0 or more unless every slow query overlaps a pause (then infinite)
