# New pre-registration of the lane pilot: five cells, this host only, stops on 2026-12-18

This comment registers a new pilot before any of its runs. The question: does a cell measured on one compare lane (2 CPUs) take the same wall time as the same cell measured on the solo lane (12 CPUs), within 5 percent, with the second compare lane idle or running a compute neighbour? The verdict per class decides what the parallel pass of #195 may cover on this host: #195 waited for legs L5 and L6, and it now waits for this pilot. Nothing in it carries to the new host. Nothing is asked of readers.

It is the new registration that my note above announces. The first registration (2026-11-24) stands as run for legs L0 to L4 and the heat run. Its legs L5 and L6 will not be run. I queue nothing of this pilot before this comment, and a change after its first data run makes it another pilot.

## 1. Cells

A script picked them from the solo runs of the comparator rerun for #114 (rounds 1 and 2 and the part of round 3 that had ended when I read them on 2026-11-27, harness commit `e7ddfe6548`). Screens: small size, memory cap of at most 12 GiB, median solo wall from 60 to 1200 s, at most 1.5 busy cores on average, and at least two solo runs, all within 2 percent of each other. Then at most two cells per class, of different engines, shortest first. The classes are assigned by rule (strict durability is "disk I/O", relaxed graph transactions are "cache and latency", the other relaxed cells here are "compute"), not measured.

| Cell | Class | Solo wall, s (each run) | Spread | Busy cores |
| --- | --- | --- | --- | --- |
| Neo4j with Qdrant, atomicity (e2) | compute | 106 (106, 106) | 0.00% | 1.16 |
| SurrealDB server, atomicity (e2) | compute | 207 (207, 207, 207) | 0.00% | 0.89 |
| MongoDB graph transactions, strict (l2 sf1) | disk I/O | 801 (799, 803) | 0.50% | 0.98 |
| ArangoDB graph transactions, strict (l2 sf1) | disk I/O | 898 (897, 900) | 0.33% | 0.98 |
| MongoDB graph transactions, relaxed (l2 sf1) | cache and latency | 788 (788, 788) | 0.00% | 0.99 |

No memory-bandwidth cell passes the screens, and cache and latency has one cell. The screens keep stable cells, so a verdict speaks about stable cells only.

<details>
<summary>What I had seen before I wrote these rules</summary>

The comparator rerun also ran each of these cells once on `compare2`. I had seen those runs and the solo walls when I set the 2 percent and 1200 s screens. No rule uses the `compare2` runs, and none of them is data of this pilot.

| Cell | `compare2` wall, s (one run) | Over median solo wall |
| --- | --- | --- |
| Neo4j with Qdrant, atomicity (e2) | 109 | 1.028 |
| SurrealDB server, atomicity (e2) | 224 | 1.082 |
| MongoDB graph transactions, strict (l2 sf1) | 833 | 1.040 |
| ArangoDB graph transactions, strict (l2 sf1) | 906 | 1.008 |
| MongoDB graph transactions, relaxed (l2 sf1) | 789 | 1.001 |

</details>

## 2. Arms, order, and n

| Arm | Cell runs on | Meanwhile |
| --- | --- | --- |
| solo (reference) | `solo`, cores 0-11 | nothing else |
| idle neighbour | `compare1`, cores 0,2 | `compare2` held and idle |
| compute neighbour | `compare1`, cores 0,2 | `compare2` runs the `cpu` probe for the whole run: one process in a loop of integer and floating point work that stays in its own core's cache |

- 6 rounds. A round is one run of each arm for each of the five cells (15 runs), so n is 6 per cell and arm.
- Order (seed 20261127, written to a file): the cell order rotates over the rounds, each cell runs its idle arm first in three rounds and its compute arm first in three, and odd rounds run solo first while even rounds run compare first.
- `compare3` is not used, so at most two lanes are busy. I queue nothing else on the host while a claim of the pilot runs.
- The `compare1` claim carries no cell class (its cells are of three classes), and the `compare2` claim is `compute`. The host record admits only the `compute` class on `compare2`, and these cells are kept on `compare1`. So no memory or disk neighbour, no second real cell, and no other target lane is tested.
- Every run of a cell uses the same container image ids and the same harness commit. A smoke (the shortest cell once in each arm, never data) locks the image ids and has to pass first. A fault that the smoke shows may be fixed before the first data run, and I post the change and the new hashes here.

## 3. Figure and decision rules

The figure is the cell's wall time in seconds, as the harness prints it (load and queries included). For each cell and arm, each round gives one pair: d = ln(arm wall / solo wall of the same round).

| Level | PASS | FAIL | UNDECIDED |
| --- | --- | --- | --- |
| Arm | the 90 percent t interval of the mean of d, written as a ratio, lies inside 0.952 to 1.050 | the 95 percent interval lies wholly outside that range | anything else, or fewer than 5 valid pairs |
| Cell | both arms PASS | any arm FAILs | otherwise |
| Class | all its cells PASS | any cell FAILs | otherwise |

PASS is two one-sided tests at 5 percent each (equivalence within the bound). There is no interim verdict, and no separate rule on the spread of the solo runs: noise widens the interval.

**Why 5 percent and 6 rounds.** The rule, applied by script: the smallest bound of 3, 4, 5, 6, 8, and 10 percent, then the smallest of 4 or 6 rounds, at which a class of two cells with no real shift is PASS in at least 80 percent of simulated draws, and a cell shifted by twice the bound is FAIL in at least 80 percent. The noise assumed is a run-to-run standard deviation of 1.99 percent. That is the 75th percentile, over the 98 cells that fit a compare lane and take 60 s or more, of the deviation estimated from their solo wall times logged on the host up to 2026-11-23. With the 3 percent of the first registration, a class of two with no shift would PASS in only 6.5 percent of draws at that noise.

## 4. Validity and throttle rule

A run is invalid, and its pair is not read, when any of these holds:

- the harness row is not clean (exit code, error, durability, cores, engine version, or server image differ)
- the package was above 70 C at its start after 900 s of waiting
- the throttle time of its lane's cores (core and package counters) is above 1 percent of its wall time, or cannot be read
- the process was not confined to its lane's cores
- in the compute arm, the neighbour covered less than 95 percent of the run
- the Worker's end record shows a co-runner on a solo claim, cores outside the lane, or a wrong governor, turbo, or latency setting
- the image ids or harness commit differ from the first valid run of that cell
- it started after the stop date

If a planned run is made twice, the first one counts. After the 6 rounds, a cell with fewer than 6 valid pairs in an arm gets a top-up round (its three runs), at most two times, decided by validity only. If more than 20 percent of the compare-lane runs are throttled once 20 of them exist, I stop the pilot and read what exists.

## 5. How often each verdict comes out

Simulated with the judge's own verdict code, 20,000 draws per line. Assumptions: normal run-to-run noise in the logarithm with the standard deviation shown, the same for solo and compare runs unless stated; "stage drift" is a random shift shared by the runs of one stage; an "outlier" is a run that takes 10 percent longer; "invalid" is a run lost to the rules above. None of these is measured for this pilot. A "shift" is the true difference between the compare figure and the solo figure, the same in both arms unless stated.

**A class of two cells** (compute, disk I/O), percent of draws:

| Case | PASS | FAIL | UNDECIDED |
| --- | --- | --- | --- |
| noise 1%, no shift | 100.0 | 0.0 | 0.0 |
| noise 1%, shift of half the bound | 90.9 | 0.0 | 9.1 |
| noise 1%, shift of twice the bound | 0.0 | 100.0 | 0.0 |
| **planning noise 1.99%**, no shift | 82.5 | 0.0 | 17.5 |
| planning noise, shift of half the bound | 15.6 | 0.0 | 84.3 |
| planning noise, shift at the bound | 0.0 | 9.2 | 90.8 |
| planning noise, compute arm only at twice the bound | 0.0 | 99.2 | 0.8 |
| planning noise, shift of twice the bound | 0.0 | 100.0 | 0.0 |
| noise 3%, no shift | 14.3 | 0.0 | 85.6 |
| noise 3%, shift of twice the bound | 0.0 | 95.8 | 4.2 |
| noise 1% with 1% stage drift, no shift | 99.7 | 0.0 | 0.3 |
| noise 1%, compare runs twice as noisy, no shift | 98.3 | 0.0 | 1.7 |
| noise 1%, 5% of runs outliers, no shift | 32.6 | 0.0 | 67.4 |
| noise 1%, 10% of runs invalid, no shift | 84.0 | 0.0 | 16.0 |
| all of the bad cases at once, no shift | 1.5 | 0.0 | 98.4 |
| all of the bad cases at once, twice the bound | 0.0 | 85.6 | 14.4 |

**The one-cell class** (cache and latency):

| Case | PASS | FAIL | UNDECIDED |
| --- | --- | --- | --- |
| **planning noise 1.99%**, no shift | 91.1 | 0.0 | 8.9 |
| planning noise, shift of half the bound | 40.5 | 0.0 | 59.5 |
| planning noise, shift at the bound | 1.0 | 4.7 | 94.3 |
| planning noise, compute arm only at twice the bound | 0.0 | 92.1 | 7.9 |
| planning noise, shift of twice the bound | 0.0 | 98.1 | 1.9 |

- At the planning noise the rules can both pass (82.5 percent with no shift) and fail (100.0 percent at twice the bound).
- A true shift between about half the bound and the bound will mostly end UNDECIDED at that noise. At the bound itself, a class of two still ends FAIL in up to 10 percent of draws, and PASS in less than 1 percent.
- Occasional slow runs are the weak point: they push the result to UNDECIDED, not to a wrong PASS.
- Whole pilot, no shift, planning noise: at least one class gets PASS or FAIL in 99.7 percent of draws, and all three in 62.0 percent. At a noise of 1 percent both are 100 percent.

<details>
<summary>All simulated cases</summary>

```
seed 20261127, 20000 draws per line; judge.py: bound 0.05, rounds 6, at least 5 pairs

BOUND RULE at sigma 0.0199: PASS of a class of two with no shift, FAIL of one target shifted by twice the bound (percent)
  bound    3%  rounds 4:  PASS   0.5  FAIL  46.8
  bound    3%  rounds 6:  PASS   6.5  FAIL  71.0
  bound    4%  rounds 4:  PASS   6.3  FAIL  65.5
  bound    4%  rounds 6:  PASS  44.1  FAIL  89.3
  bound    5%  rounds 4:  PASS  27.0  FAIL  79.8
  bound    5%  rounds 6:  PASS  82.5  FAIL  97.0  meets both
  bound    6%  rounds 4:  PASS  56.5  FAIL  89.5
  bound    6%  rounds 6:  PASS  96.9  FAIL  99.5  meets both
  bound    8%  rounds 4:  PASS  93.0  FAIL  97.9  meets both
  bound    8%  rounds 6:  PASS 100.0  FAIL 100.0  meets both
  bound   10%  rounds 4:  PASS  99.5  FAIL  99.7  meets both
  bound   10%  rounds 6:  PASS 100.0  FAIL 100.0  meets both
CHOSEN: bound 5 percent, 6 rounds

ONE TARGET (also the cache and latency class, which has one cell): PASS FAIL UNDECIDED in percent
  sigma 0.5%
    A no shift                                     100.0   0.0   0.0
    B both arms at half the bound                  100.0   0.0   0.0
    C compute arm only at half the bound           100.0   0.0   0.0
    D both arms at the bound                         1.0   4.7  94.3
    E compute arm only at twice the bound            0.0 100.0   0.0
    F both arms at twice the bound                   0.0 100.0   0.0
    G compare lane faster by twice the bound         0.0 100.0   0.0
    H idle arm at 8.2 percent (phase P, one cell)    0.0 100.0   0.0
  sigma 1.0%
    A no shift                                     100.0   0.0   0.0
    B both arms at half the bound                   95.2   0.0   4.8
    C compute arm only at half the bound            97.4   0.0   2.6
    D both arms at the bound                         1.0   4.7  94.3
    E compute arm only at twice the bound            0.0 100.0   0.0
    F both arms at twice the bound                   0.0 100.0   0.0
    G compare lane faster by twice the bound         0.0 100.0   0.0
    H idle arm at 8.2 percent (phase P, one cell)    0.0  99.8   0.2
  sigma 1.99% (reference)
    A no shift                                      91.1   0.0   8.9
    B both arms at half the bound                   40.5   0.0  59.5
    C compute arm only at half the bound            55.6   0.0  44.4
    D both arms at the bound                         1.0   4.7  94.3
    E compute arm only at twice the bound            0.0  92.1   7.9
    F both arms at twice the bound                   0.0  98.1   1.9
    G compare lane faster by twice the bound         0.0  98.2   1.8
    H idle arm at 8.2 percent (phase P, one cell)    0.0  74.5  25.5
  sigma 3.0%
    A no shift                                      37.5   0.0  62.5
    B both arms at half the bound                   15.4   0.2  84.4
    C compute arm only at half the bound            19.7   0.1  80.2
    D both arms at the bound                         1.0   4.7  94.3
    E compute arm only at twice the bound            0.0  62.3  37.7
    F both arms at twice the bound                   0.0  79.9  20.1
    G compare lane faster by twice the bound         0.0  80.0  20.0
    H idle arm at 8.2 percent (phase P, one cell)    0.0  44.6  55.4
  sigma 5.55% (p90, noisy cell)
    A no shift                                       0.9   0.2  98.9
    B both arms at half the bound                    0.5   1.0  98.6
    C compute arm only at half the bound             0.5   0.6  98.9
    D both arms at the bound                         0.2   4.7  95.0
    E compute arm only at twice the bound            0.0  23.6  76.4
    F both arms at twice the bound                   0.0  37.3  62.7
    G compare lane faster by twice the bound         0.0  37.8  62.2
    H idle arm at 8.2 percent (phase P, one cell)    0.0  20.2  79.7
  1.0%, compare noise x2
    A no shift                                      99.2   0.0   0.8
    B both arms at half the bound                   57.0   0.0  43.0
    C compute arm only at half the bound            74.3   0.0  25.7
    D both arms at the bound                         0.4   4.9  94.7
    E compute arm only at twice the bound            0.0  98.7   1.3
    F both arms at twice the bound                   0.0 100.0   0.0
    G compare lane faster by twice the bound         0.0  99.9   0.1
    H idle arm at 8.2 percent (phase P, one cell)    0.0  92.2   7.8
  1.0%, stage shift 1%
    A no shift                                      99.9   0.0   0.1
    B both arms at half the bound                   73.5   0.0  26.5
    C compute arm only at half the bound            81.8   0.0  18.2
    D both arms at the bound                         1.7   4.3  94.0
    E compute arm only at twice the bound            0.0  99.7   0.3
    F both arms at twice the bound                   0.0  99.9   0.1
    G compare lane faster by twice the bound         0.0  99.9   0.1
    H idle arm at 8.2 percent (phase P, one cell)    0.0  91.6   8.4
  1.0%, outliers 5% of runs
    A no shift                                      57.0   0.0  43.0
    B both arms at half the bound                   48.4   0.0  51.6
    C compute arm only at half the bound            50.4   0.0  49.6
    D both arms at the bound                         0.6   2.8  96.7
    E compute arm only at twice the bound            0.0  76.1  23.9
    F both arms at twice the bound                   0.0  78.9  21.1
    G compare lane faster by twice the bound         0.0  94.6   5.4
    H idle arm at 8.2 percent (phase P, one cell)    0.0  73.8  26.2
  1.0%, 10% runs invalid
    A no shift                                      91.7   0.0   8.3
    B both arms at half the bound                   87.0   0.0  13.0
    C compute arm only at half the bound            89.3   0.0  10.7
    D both arms at the bound                         0.7   4.3  95.0
    E compute arm only at twice the bound            0.0  95.3   4.7
    F both arms at twice the bound                   0.0  98.8   1.2
    G compare lane faster by twice the bound         0.0  98.8   1.2
    H idle arm at 8.2 percent (phase P, one cell)    0.0  98.4   1.6
  pessimistic: 1.99%, x2, stage 1%, outlier 5%, invalid 10%
    A no shift                                      11.1   0.0  88.9
    B both arms at half the bound                    4.6   0.3  95.1
    C compute arm only at half the bound             6.2   0.1  93.7
    D both arms at the bound                         0.3   4.3  95.3
    E compute arm only at twice the bound            0.0  43.1  56.9
    F both arms at twice the bound                   0.0  62.4  37.6
    G compare lane faster by twice the bound         0.0  64.5  35.5
    H idle arm at 8.2 percent (phase P, one cell)    0.0  33.7  66.3

A CLASS OF TWO TARGETS (compute; disk I/O): PASS FAIL UNDECIDED in percent
  sigma 0.5%
    A no shift                                     100.0   0.0   0.0
    B both arms at half the bound                  100.0   0.0   0.0
    C compute arm only at half the bound           100.0   0.0   0.0
    D both arms at the bound                         0.0   9.2  90.8
    E compute arm only at twice the bound            0.0 100.0   0.0
    F both arms at twice the bound                   0.0 100.0   0.0
    G compare lane faster by twice the bound         0.0 100.0   0.0
    H idle arm at 8.2 percent (phase P, one cell)    0.0 100.0   0.0
  sigma 1.0%
    A no shift                                     100.0   0.0   0.0
    B both arms at half the bound                   90.9   0.0   9.1
    C compute arm only at half the bound            95.0   0.0   5.0
    D both arms at the bound                         0.0   9.2  90.8
    E compute arm only at twice the bound            0.0 100.0   0.0
    F both arms at twice the bound                   0.0 100.0   0.0
    G compare lane faster by twice the bound         0.0 100.0   0.0
    H idle arm at 8.2 percent (phase P, one cell)    0.0 100.0   0.0
  sigma 1.99% (reference)
    A no shift                                      82.5   0.0  17.5
    B both arms at half the bound                   15.6   0.0  84.3
    C compute arm only at half the bound            30.2   0.0  69.8
    D both arms at the bound                         0.0   9.2  90.8
    E compute arm only at twice the bound            0.0  99.2   0.8
    F both arms at twice the bound                   0.0 100.0   0.0
    G compare lane faster by twice the bound         0.0 100.0   0.0
    H idle arm at 8.2 percent (phase P, one cell)    0.0  93.4   6.6
  sigma 3.0%
    A no shift                                      14.3   0.0  85.6
    B both arms at half the bound                    2.2   0.3  97.5
    C compute arm only at half the bound             3.7   0.2  96.1
    D both arms at the bound                         0.0   9.2  90.8
    E compute arm only at twice the bound            0.0  85.8  14.2
    F both arms at twice the bound                   0.0  95.8   4.2
    G compare lane faster by twice the bound         0.0  96.0   4.0
    H idle arm at 8.2 percent (phase P, one cell)    0.0  69.8  30.2
  sigma 5.55% (p90, noisy cell)
    A no shift                                       0.0   0.5  99.5
    B both arms at half the bound                    0.0   1.9  98.1
    C compute arm only at half the bound             0.0   1.3  98.7
    D both arms at the bound                         0.0   9.2  90.8
    E compute arm only at twice the bound            0.0  42.4  57.6
    F both arms at twice the bound                   0.0  61.3  38.7
    G compare lane faster by twice the bound         0.0  60.8  39.2
    H idle arm at 8.2 percent (phase P, one cell)    0.0  36.3  63.7
  1.0%, compare noise x2
    A no shift                                      98.3   0.0   1.7
    B both arms at half the bound                   31.9   0.0  68.1
    C compute arm only at half the bound            54.5   0.0  45.5
    D both arms at the bound                         0.0   9.6  90.4
    E compute arm only at twice the bound            0.0 100.0   0.0
    F both arms at twice the bound                   0.0 100.0   0.0
    G compare lane faster by twice the bound         0.0 100.0   0.0
    H idle arm at 8.2 percent (phase P, one cell)    0.0  99.5   0.5
  1.0%, stage shift 1%
    A no shift                                      99.7   0.0   0.3
    B both arms at half the bound                   60.5   0.0  39.5
    C compute arm only at half the bound            70.8   0.0  29.2
    D both arms at the bound                         0.3   7.6  92.1
    E compute arm only at twice the bound            0.0 100.0   0.0
    F both arms at twice the bound                   0.0 100.0   0.0
    G compare lane faster by twice the bound         0.0 100.0   0.0
    H idle arm at 8.2 percent (phase P, one cell)    0.0  97.8   2.2
  1.0%, outliers 5% of runs
    A no shift                                      32.6   0.0  67.4
    B both arms at half the bound                   23.0   0.0  77.0
    C compute arm only at half the bound            25.4   0.0  74.6
    D both arms at the bound                         0.0   5.5  94.5
    E compute arm only at twice the bound            0.0  94.7   5.3
    F both arms at twice the bound                   0.0  95.9   4.1
    G compare lane faster by twice the bound         0.0  99.6   0.4
    H idle arm at 8.2 percent (phase P, one cell)    0.0  93.6   6.4
  1.0%, 10% runs invalid
    A no shift                                      84.0   0.0  16.0
    B both arms at half the bound                   75.7   0.0  24.3
    C compute arm only at half the bound            79.5   0.0  20.5
    D both arms at the bound                         0.0   9.0  91.0
    E compute arm only at twice the bound            0.0  99.8   0.2
    F both arms at twice the bound                   0.0 100.0   0.0
    G compare lane faster by twice the bound         0.0 100.0   0.0
    H idle arm at 8.2 percent (phase P, one cell)    0.0 100.0   0.0
  pessimistic: 1.99%, x2, stage 1%, outlier 5%, invalid 10%
    A no shift                                       1.5   0.0  98.4
    B both arms at half the bound                    0.2   0.5  99.2
    C compute arm only at half the bound             0.4   0.3  99.3
    D both arms at the bound                         0.0   8.5  91.5
    E compute arm only at twice the bound            0.0  67.0  33.0
    F both arms at twice the bound                   0.0  85.6  14.4
    G compare lane faster by twice the bound         0.0  87.3  12.7
    H idle arm at 8.2 percent (phase P, one cell)    0.0  55.6  44.4

THE WHOLE PILOT (compute 2 targets, disk I/O 2, cache and latency 1, drawn independently): percent
  world                                                      truth                             all three classes have PASS or FAIL  at least one has  all three PASS
  sigma 0.5%                                                 A no shift                                                      100.0             100.0           100.0
  sigma 0.5%                                                 F both arms at twice the bound                                  100.0             100.0             0.0
  sigma 1.0%                                                 A no shift                                                      100.0             100.0           100.0
  sigma 1.0%                                                 F both arms at twice the bound                                  100.0             100.0             0.0
  sigma 1.99% (reference)                                    A no shift                                                       62.0              99.7            62.0
  sigma 1.99% (reference)                                    F both arms at twice the bound                                   98.0             100.0             0.0
  sigma 3.0%                                                 A no shift                                                        0.8              54.2             0.8
  sigma 3.0%                                                 F both arms at twice the bound                                   73.4             100.0             0.0
  sigma 5.55% (p90, noisy cell)                              A no shift                                                        0.0               2.2             0.0
  sigma 5.55% (p90, noisy cell)                              F both arms at twice the bound                                   14.0              90.6             0.0
  1.0%, compare noise x2                                     A no shift                                                       95.9             100.0            95.9
  1.0%, compare noise x2                                     F both arms at twice the bound                                  100.0             100.0             0.0
  1.0%, stage shift 1%                                       A no shift                                                       99.3             100.0            99.3
  1.0%, stage shift 1%                                       F both arms at twice the bound                                   99.9             100.0             0.0
  1.0%, outliers 5% of runs                                  A no shift                                                        6.1              80.5             6.1
  1.0%, outliers 5% of runs                                  F both arms at twice the bound                                   72.6             100.0             0.0
  1.0%, 10% runs invalid                                     A no shift                                                       64.8              99.8            64.8
  1.0%, 10% runs invalid                                     F both arms at twice the bound                                   98.7             100.0             0.0
  pessimistic: 1.99%, x2, stage 1%, outlier 5%, invalid 10%  A no shift                                                        0.0              13.8             0.0
  pessimistic: 1.99%, x2, stage 1%, outlier 5%, invalid 10%  F both arms at twice the bound                                   45.7              99.2             0.0

THE BOUND OF THE FIRST REGISTRATION (3 percent) with this design, class of two, no shift: PASS FAIL UNDECIDED
  sigma 0.50%: 100.0   0.0   0.0
  sigma 1.00%:  97.2   0.0   2.8
  sigma 1.99%:   6.5   0.0  93.5
```

</details>

## 6. What each verdict lets me say

| Class verdict | What I may say | #195 and this host |
| --- | --- | --- |
| PASS | for each tested cell of the class, the typical (geometric mean) wall time on `compare1`, with `compare2` idle or running the compute probe, is within 5 percent of the solo wall time. This is about the mean over rounds, not about every single run | #195 may cover cells of this class that meet the screens of section 1 |
| FAIL | for at least one tested cell of the class and one arm, the typical wall time differs from solo by more than 5 percent (I name cell and arm) | the class stays solo and is not in #195 |
| UNDECIDED | the runs do not show it either way | the class stays solo and is not in #195 |

In every case:

- Nothing is said about the new host (February 2027). A PASS is a reason to repeat the method there, not a result for it.
- No figure of this pilot goes on the page, into a release, or into a paper, and none says anything about an engine.
- The compute neighbour is light: it keeps one of its lane's two cores busy and puts almost no load on the shared cache or memory. A PASS is no evidence that a cell can run beside another cell.
- Nothing is said about two real cells side by side, memory or disk neighbours, `compare2` or `compare3` as the lane of the cell, cells that fail the screens (more threads, more memory, shorter, or noisier), the large size, or memory-bandwidth cells.
- A PASS is not a claim that the figures are equal, and no correction factor is derived. Load time and query time are reported beside the wall time and decide nothing; latency percentiles are not judged.
- A class verdict rests on one or two cells.

## 7. Stop date

- The first run is on 2026-12-11 at the earliest. The release day (12-02) and the landing days (12-03 to 12-10) stay free.
- A run that starts after 2026-12-18 24:00 KST is not read. I judge once, when the planned rounds and any top-up are done, or on that date with the rows that exist.
- If no class is PASS or FAIL by then, the pilot ends without extension, I close #195, and I test the method on the new host.

## 8. Host time

Estimates from the solo walls above, with assumed overhead per run and an assumed compare-lane slowdown of 0 to 15 percent.

| Part | Hours: low / central / high |
| --- | --- |
| smoke | 0.2 / 0.3 / 0.6 |
| solo-lane runs of the six rounds | 5.0 / 5.9 / 7.3 |
| both compare lanes held, six rounds | 9.9 / 11.8 / 15.1 |
| smoke and six rounds in all | 15.1 / 18.1 / 23.0 |
| one top-up round of all five cells (at most two) | 2.5 / 3.0 / 3.7 |

The ceiling with two full top-ups at the high estimate is 30.5 h. The claims go into the start queue in three calls (smoke, rounds 1 to 4, and rounds 5 and 6), and each claim waits for the one before it, so the solo and compare claims run in the registered order. Central hours per call: smoke 0.3, rounds 1 to 4 11.8, rounds 5 and 6 5.9. Plan: smoke and rounds on 12-11 to 12-13, any top-up by 12-15, verdict by 12-17. The rounds are queued only when they can end before the weekly reference job of Sunday 12-13 05:30 KST, or else after it.

## 9. Locked files

<details>
<summary>SHA256 of the files of this registration</summary>

The files are locked by these hashes. A stand-in dry run of the claims on my laptop (no engine, nothing measured) ended as expected.

```
8ed8ee541e24a2b170a665e20f3ec589639f712e4a90881e8211cd4a25ed174d  select.py
8c6387acf62c9b028463de6066d480666cd55d924dbec8cdeba1cc2221b010ec  inputs/cmp-solo-20261127.tar
aadd77f5a2d14fcab429d2c2c0e1ef4b80614bc1dfd492a77b7092d0948434df  inputs/cmp-phaseP-walls-20261127.txt
6050f2069e553b126e8c5fc99ffcc4a9797fa7eb2517c35518a7a18135e9993d  study/targets.json
d52a187a52b0ec263812d75e2b3f9b536021114f6ddc2cfc6513114ff148cd67  plan.py
2ca7e4caaf09474a8a8d80f7a84fc49ca980f09415b0042951ffb6bf539ba0af  study/order-smoke.json
419b301d987dd3e92bc7a111d9abea3b681edc9fb792afc92a32153f8b787e08  study/order.json
3e4f8d869650396724b8acc16c844129b1c8e76916d7527b290c7bb700fa0dfb  claims.tsv
d8971afae2b89568cf98123ed02337bb8ac4f0087a929919f9b370caa9c977fc  plan.out.txt
5de6fcaeedf9ea0eab4b3df38bc14603a84933272d7d57862909a9798b4cc1fe  study/judge.py
8439114d96c263f4a749d9c58cb00302ac5ec203238ea447b511dce6b728120e  odds.py
14ca8762e9d6a9e973a462cc1a3f51ceb6a6772d81b943ed02be38c54fcd6896  odds.out.txt
ad8cfec1bacbb195c7ab17b9f8a9fab904115059f161aa889ecdb97a3bf2dea2  study/cell_run.py
008d27248c6f1951a723ba1191f96e03a6ba2c6066c90f5f0c29421eac049bf2  study/pilot_run.py
542cc53e2c66d8c43e82eba748d69cccee8099caaeebcbdaf4c0c02182fbc03d  study/probes.py
ee999e678ff03fe33b5b283a4afce8a9a0418aa9a8a1622ef56eb281795d95f5  study/run_ab.sh
c2994058244a0e982f3df09af97615498257a287b9ad5e039064be943b096f6a  study/preflight.sh
a3055bec5991186dc477d554779034c80bd0af2e158c3b8b0a81f7ebf709e913  build.sh
88414e7da002f174d95693717b29ba02188696e58e607f62e241b245a37b42a7  inputs/spread195.py
4c1d8c96f7736447c36a1b0016bbcd2cbc393dc470f61303c0600d71fd8256e7  inputs/spread195.out.txt
9845ef0658ff1692253b03aa0b3b3ecb650fbd78681a2dfdb8ae11a663133338  PREREG.md.in
7ba6d79d88fb368abbb884781fb2599631924e417ed7813f5b7e05864b6f669f  build_prereg.py
78d164a16757fe834f9f96ae663929054f600b4a94a3ce437c1de3fc62a38d4c  SHA256SUMS of the built study folder
```

</details>
