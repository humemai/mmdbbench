# Pre-registration: the small comparator cells a second time, two at once, five runs each



I register this study before any of its data runs. The question: on this host, does a small-size comparator cell give the same figure when it runs beside another cell as when it runs alone on the solo lane? A cell that does may run two at once on this host from then on. Nothing in it carries to the new host, no figure from it goes on the page, and nothing is asked of readers.

It replaces earlier plans in this thread. On 2026-12-01 I decided to run this pass now, without waiting for another pilot (#164). It uses two slots, not three compare lanes. The figure it judges is the one a parallel run actually produces, with its neighbours, not a modelled idle-neighbour figure, because that is the figure I would use afterwards. The effect of the neighbour is estimated beside it. The bound is 3 percent where the solo runs allow it and wider where they do not, as set out in section 4.

## 1. Cells

87 cells: 71 of the comparator rerun (#114), 2 CrateDB transaction cells (#202), and 14 SurrealDB lifecycle cells (#211), all at the small size. The solo reference is the three solo runs of those reruns, made at a 10 microsecond CPU idle hold.

Left out:

- 6 cells whose containers may take more than half of the host's memory. They stay solo:

- `l2/sf1full/arangodb_graph/olap`
- `l2/sf1full/duckpgq_graph/olap`
- `l2/sf1full/ladybug_graph/olap`
- `l2/sf1full/mongodb_graph/olap`
- `l2/sf1full/neo4j_graph/olap`
- `l2/sf1full/pgage_graph/olap`

- 11 cells with no solo figure or no timed metric to compare. The list is in `cells.json`.
- Arms that the reruns did not run again have no solo figure at the same hold, so they are not part of this.

## 2. How two cells run at once

- One claim on the solo lane, so the host admits nothing beside it. Its runner starts at most two cells, in slot A (cpus 0 to 5) and slot B (cpus 6 to 11). Each slot is three performance cores with both threads. I do not use two claims on compare lanes: those are 2 cpus and 12 GB wide, and the host admits only compute-class jobs beside each other, so most cells would need a label they do not have.
- Each cell is one `runner.py` call built exactly as its solo study builds it: the same harness commit (`e7ddfe6548`, `d59ce8e8f2`, `d0ae668cac`), the same container images (checked id for id), the same time caps, durability classes, per-size settings, and the 10 microsecond idle hold. Three things differ, and a script checks that nothing else does: the cpu set, the repetition count of five, and one second-pass result folder per run. Two settings follow from running two at once: each slot has its own runner lock file and its own lifecycle database folder.
- Each cell keeps its own memory caps. The caps of two cells that run together fit in 48 GB.
- The width is part of what is measured. A cell has 6 cpus here and 12 solo, and an engine that sizes its threads from its cpu set gets the smaller number.

## 3. Schedule

Fixed by script with seed 20261202, written to `schedule.json`.

- Five classes of about equal size, assigned by rank from the solo runs: memory in use, disk (cells whose writes wait for the disk at commit first, then bytes moved per second), busy cores, package temperature, and `light` for the rest. Counts: memory 18, disk 18, compute 17, heat 17, light 17. They name what a cell is high in relative to the others. They are not measured resource limits.
- Five rounds. Each cell has one data run per round, in pairs. In round r a cell of class i is paired with a cell of class (r - i) mod 5, so over five rounds every cell has exactly one neighbour of each class. Partners are matched by solo duration with a seeded jitter.
- Every cell has 2 or 3 of its 5 data runs in each slot.
- 222 pairs, of which 9 use a stand-in neighbour (a cell of the wanted class that is not read in that pair).
- The two cells of a pair start together after one temperature gate (the solo reruns' own gate: at most 70 C, wait at most 900 s). The cell that ends first runs again and again until the other ends, so the neighbour is there for the whole run. Those repeats are never data, and the last one is stopped.
- 79 anchor runs: each cell with a solo run of at most 15 minutes runs once alone in one slot, half in A and half in B. They separate the effect of the narrower cpu set from the effect of the neighbour.
- 20 solo checks: ten short cells run alone on cpus 0 to 11 at the start and at the end, to see whether the host moved since the solo runs.
- 15 claims, queued in order. The solo lane lets no other job run beside one. Another job may run between two claims only if it leaves the container images unchanged.
- At most two cells are busy at once, which keeps to the heat limit I set for shared lanes.

## 4. Figure and decision rules

- A cell's decision metrics are its median latencies, its throughputs, and its load time, as the rows record them (for analytics queries the per-query time, for lifecycle cells the session and cold-open times, for the dense second pass the median over passes of the median latency). A latency that stands at the query's own time limit in a solo run is left out.
- For one run, the index is the mean over the decision metrics of the logarithm of the value, with the sign turned for a throughput. The cell's ratio is the exponential of the mean index of its 5 data runs minus that of its 3 solo runs. Above 1 is slower in parallel.
- Intervals are Welch t intervals.
- Bound of a cell: B = max(3 percent, exp(3.2 s) - 1), where s is the larger of the cell's own solo standard deviation of the index and the median of that deviation over cells of the same workload family. The same formula gives each metric its own bound. 3.2 is the smallest step of 0.1 at which a cell with no true shift passes in at least 80 percent of the decidable simulated draws at a solo deviation of 2 percent. All bounds are in `bounds.txt`, computed before the first parallel run.

| Verdict | Rule, read in this order |
| --- | --- |
| NOT-DECIDABLE | B is above 10 percent |
| FAIL | two or more data runs ended at their time cap, or the 95 percent interval of the ratio lies wholly outside the bound, or that of one metric lies wholly outside the metric's bound |
| UNDECIDED | fewer than 4 valid data runs, fewer than 3 solo runs, or one data run at its cap |
| PASS | the 90 percent interval of the ratio lies inside 1/(1+B) to 1+B |
| UNDECIDED | anything else |

- Class: FAIL when at least 20 percent of its PASS, FAIL, and UNDECIDED cells are FAIL. PASS when none is FAIL and at least 80 percent are PASS. UNDECIDED otherwise.
- What it decides: a cell may run two at once on this host, in this two-slot layout, only if its own verdict is PASS and its class is not FAIL. Every other cell stays solo. A figure taken this way is labelled as measured beside another cell.
- There is no interim verdict.

## 5. Validity, throttle, and reruns

A data, anchor, or solo-check run is invalid, and is not read, when any of these holds:

- the runner reported an error or wrote no clean row (a run that ends at its time cap is a result, not invalid)
- a row is not at the 10 microsecond hold, or did not run on its slot's cpus
- in a pair, the other slot had a cell running for less than 90 percent of the run, or the two data runs started more than 5 s apart
- another run overlapped an anchor or a solo check
- a container that this study did not start was running
- the mean load on cpus 12 to 19, where no cell is pinned, was above 1.0 busy core, or the host samples are missing
- the host's job runner halted the claim, saw another job beside it, or recorded a wrong governor, turbo, or latency setting
- the run started after 2026-12-18

A claim stops before its first cell if an image id, the release pair, or a version pin differs. The first valid run of a planned run counts. An invalid data or anchor run is repeated in a top-up claim, in the same slot with the same neighbour, at most twice, decided by validity only.

Throttle time and a failed temperature gate void nothing, as for the solo rows. They are recorded for every run and are part of what running in parallel does. Stop rule: once 20 data runs exist, if more than 20 percent of the data runs spent more than 1 percent of their wall time in package throttle, no further claim runs a cell, and the verdicts are read from what exists.

If a solo check falls outside its cell's bound, I report it beside the verdicts, which are not adjusted.

## 6. Covariates and the neighbour model

Recorded for every run, fixed now: package temperature, package and core throttle time, busy cores of the own slot, the other slot, and the cpus outside both, the lowest available memory, and bytes read and written. Memory bandwidth is not exposed on this host.

Per class of the target cell, a least-squares model of the run's index (minus the cell's solo mean) on the cell, the neighbour's class (anchors are the idle neighbour), the slot, the throttled share, and the temperature. Per cell, the anchor over solo ratio and the pair over anchor ratio. These describe; no verdict reads them.

## 7. How often each verdict comes out

Simulated with the analysis script's own verdict code. Assumptions: normal run-to-run noise of the index, none of it measured by this study.

<details>
<summary>Simulated cases</summary>

```
seed 20261202, 4000 draws per line, rule of analyze.py, K = 3.2

K rule at a solo deviation of 2 % (the 3 % floor rarely binds): PASS with no shift, percent
  K 2.0: PASS  48.9 of the decidable draws (0.2 not decidable)
  K 2.1: PASS  53.6 of the decidable draws (0.6 not decidable)
  K 2.2: PASS  57.7 of the decidable draws (0.8 not decidable)
  K 2.3: PASS  62.0 of the decidable draws (1.1 not decidable)
  K 2.4: PASS  65.3 of the decidable draws (1.8 not decidable)
  K 2.5: PASS  68.2 of the decidable draws (2.4 not decidable)
  K 2.6: PASS  70.8 of the decidable draws (3.2 not decidable)
  K 2.7: PASS  73.1 of the decidable draws (4.2 not decidable)
  K 2.8: PASS  74.9 of the decidable draws (5.5 not decidable)
  K 2.9: PASS  76.8 of the decidable draws (6.6 not decidable)
  K 3.0: PASS  78.2 of the decidable draws (8.1 not decidable)
  K 3.1: PASS  79.4 of the decidable draws (9.4 not decidable)
  K 3.2: PASS  80.7 of the decidable draws (10.8 not decidable)
  smallest K with at least 80 %: 3.2

case                                           PASS   FAIL  UNDEC  NOT-D   (percent)
solo deviation 0.5%
  no shift                                    100.0    0.0    0.0    0.0
  shift of half the bound                      94.3    0.0    5.7    0.0
  shift at the bound                            4.5    2.0   93.5    0.0
  shift of twice the bound                      0.0  100.0    0.0    0.0
  no shift, parallel runs twice as noisy       99.8    0.0    0.2    0.0
  no shift, 5 % of parallel runs 10 % slow     78.0    0.0   22.1    0.0
solo deviation 1.0%
  no shift                                     98.8    0.0    1.2    0.0
  shift of half the bound                      61.9    0.0   38.1    0.0
  shift at the bound                            4.5    2.0   93.5    0.0
  shift of twice the bound                      0.0   97.0    3.0    0.0
  no shift, parallel runs twice as noisy       72.5    0.0   27.5    0.0
  no shift, 5 % of parallel runs 10 % slow     77.4    0.0   22.6    0.0
solo deviation 2.0%
  no shift                                     72.0    0.0   17.2   10.8
  shift of half the bound                      41.0    0.1   48.0   10.8
  shift at the bound                            4.4    2.0   82.8   10.8
  shift of twice the bound                      0.0   72.8   16.4   10.8
  no shift, parallel runs twice as noisy       39.8    0.1   49.3   10.8
  no shift, 5 % of parallel runs 10 % slow     61.0    0.0   28.2   10.8
solo deviation 3.0%
  no shift                                     40.7    0.1   21.7   37.6
  shift of half the bound                      23.3    0.2   38.9   37.6
  shift at the bound                            3.7    2.0   56.7   37.6
  shift of twice the bound                      0.1   43.9   18.5   37.6
  no shift, parallel runs twice as noisy       16.5    0.1   45.8   37.6
  no shift, 5 % of parallel runs 10 % slow     36.0    0.1   26.4   37.6
```

</details>

- A shift between half the bound and twice the bound will often end UNDECIDED. With 3 solo and 5 parallel runs the study separates large differences from small ones, not fine ones.
- The simulation covers the rule on the index. It does not cover the rule on single metrics, which can only add FAIL verdicts.
- With this many cells, some single verdicts are expected to be wrong. I read the classes with that in mind.

## 8. What I had seen before these rules

I had seen the solo runs of the three reruns, and the earlier pilot's legs (#164). Classes, schedule, and bounds come from the solo runs by script. No run of this study exists.

A smoke claim runs first and is never data. A fault it shows may be fixed before the first data run, and I post the change and the new hashes here. A change after the first data run makes this another study.

## What is not claimed

- No figure here is a benchmark row, and none goes on the page or into a paper.
- Nothing about the new host, other sizes, three slots, other slot widths, or the cells left out.
- A PASS says the figure was recovered within the stated bound in this layout. It does not say a neighbour has no effect.

## Lock block

```
1197269d1b1831d65a51218bec7f761fff792a8d96398b7b2fd1c288d6c43053  SHA256SUMS
7f6c20eb41b377c442eda51c038dd2b2be08c91cf86fe349382aba32ff58b8a5  cells.json
0f2c49c276dda1b8b9c27365eef3095d57491d450471a99108d8f75a3344417c  schedule.json
4af011937c9e0ea95d46a2057a33daded05f082ced050a48e6ae4924fc311688  bounds.txt
94122326f1a2edc3dba2496c0a6f38b6f156a5b0a98feb94bfcb14d2db6576b1  analyze.py
f647eaef3ea3a99d04a04ebc49397cc458825c469f1090165d27ee5380e440ee  common.py
d0133d6a45849313dc35ac7c761cf64d4b285da3b4546846e6a99740cb3d34da  inventory.py
2c5a912c29db86d9959b4af52083b5e781b80237212bf5afbf3bbb7fe692ec9f  plan.py
c88d010da2c9f0e37a248adf8e0ce6085dfa65af205f841db0362b6a9a9a19a8  pair_driver.py
7c26a065e03a65d806655c29a17cef94c6582aa082a362e18a2f86240b15aced  cellspec.py
b54075582e37a1b2b654fc94bd7d3d12545cb46235d1452f9eee13beacc46f44  slot_runner.py
```
