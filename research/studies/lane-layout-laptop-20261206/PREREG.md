# lane-layout-laptop-20261206: pre-registration

REMOVE WHEN: `docs/lanes.md` of humem-ops carries the laptop layout from this study, or the owner drops the question. Private notes tree: never pushed.

Written 2026-12-06 before any timed claim. Rules change only by a new kit (`SHA256SUMS`). Screening study, not a benchmark result: no figure goes on a page or into a paper; it decides where the laptop's compare lanes sit on the cores.

## Question

The laptop has two compare lanes and a solo lane (layout C of #765, live since 2026-12-05). Most of the waiting laptop work is timed A/B pairs, and the cores 4,5 and 8,9 sit idle whenever no solo job runs. Can the laptop run four compare lanes on the E cores 4 to 11 and no solo lane, and does the package throttle when they all work at once?

Prior evidence, so the expectation is stated before the data: on 2026-11-28 the layout `M` of #599 (four lanes of two E cores, `4,5 / 6,7 / 8,9 / 10,11`) failed the bar for compute, A against B, cache and memory, and the package throttled in up to 42% of a run (up to 99 C). The ladder (mmdbbench#352) cost four copies 16 to 39% per copy. This study repeats that layout with the A/A control, the rules of the placement study of #765, a heat rule fixed now, and a control placement measured in the same shuffle. The likely result is that heat limits the useful number of busy lanes. The study decides whether that is so on this host today.

## Lane numbers of the candidate (said once)

The candidate numbers its lanes in core order: `compare1` = cpus 4,5; `compare2` = 6,7; `compare3` = 8,9; `compare4` = 10,11; no `solo` lane. Today's live profile names its lanes otherwise: compare1 is 6,7, compare2 is 10,11, and `solo` is 4,5,8,9. So the candidate renumbers the two live compare lanes (live compare1 6,7 becomes `compare2`; live compare2 10,11 becomes `compare4`). The control placement calls today's slots `now1` (6,7), `now2` (10,11) and `solo` (4,5,8,9) so that no name means two things.

## Placements and cells

One copy of the cell runs on every cpu of a slot, so a slot is a job that fills its lane. Slots named `bulk` are fillers (untimed work, nice 19): reported, never judged. Every slot runs the same cell. The owner cores 0 to 3 stay the desktop's (the Worker confines the desktop there for a job in the solo lane) and the system cpus 14,15 are free; the driver runs on cpu 14.

| placement | slots (cpus) | timed (judged) slots |
| --- | --- | --- |
| CTL (control, today's layout, measured again here) | now1 6,7; now2 10,11; solo 4,5,8,9; bulk 12,13 | now1, now2, solo |
| C4 (the candidate) | compare2 6,7; compare1 4,5; compare3 8,9; compare4 10,11; bulk 12,13 | compare1 to compare4 |

The first slot is the A/A slot and sits on cpus 6,7 in both placements (`now1`, `compare2`). The bulk filler is the same in both, as in the 2026-12-05 study, so the heat of the filler is in both.

Job types, each its own cell and its own claim, never mixed (the ladder's programs, byte for byte, one thread per copy, fixed seeds), as in `lane-layout-20261205`:

| type | cell | stands for |
| --- | --- | --- |
| compute | `w1` SQLite in memory, CPU and L2 bound | compute-bound studies |
| mixed | `w3` top-10 dot-product search, 614 MB of vectors | the shape of the vector studies |
| bandwidth | `w2` streaming sum over 1 GiB in 32 MiB chunks, above the L3 | scans and memcpy-style loads |
| io | `w4i` 4096-byte append plus fsync per commit, on the real disk (`~/build-scratch`, never tmpfs) | commit-heavy and ingest work |

## Runs

A round has, per placement: each slot alone, the A/A run (the first slot alone a second time: same cpus, same cell, same clock), and all slots at once. All runs of both placements of a round go in one seeded shuffle (seed 20261206, per round). Each run: cool-down gate (at least 20 s, then the package below 80 C, cap 300 s, the result recorded), copies pinned one cpu each with `taskset`, barrier, 5 s warm-up, 20 s measured, sampler every 2 s (package temperature, frequency of the used cpus, package throttle counter, busy share of every cpu the run does not use). 5 rounds per cell. Resumable. Before every run the driver waits until no other job unit of the host runs, and it refuses a run during which one started (see "The host to itself").

Per round and slot: ratio = median per-copy throughput with all slots running / median per-copy throughput of the same slot alone, same round. A/A ratio = second alone run / first alone run. Intervals: bootstrap over the 5 rounds (10000 resamples, seed 20261205 in the analyzer, median, 2.5 and 97.5 percent), by `analyze_place.py`.

## Decision rules (fixed now)

- R0, validity. A placement and cell is valid when its A/A interval lies inside 0.95 to 1.05. Otherwise it is UNDECIDED for that cell (reported, not a candidate).
- R1, slot grade (timed slots only). tight: median ratio at least 0.95 and lower bound at least 0.90. loose: median at least 0.90 and lower bound at least 0.85. Lower fails.
- H1, heat (new, fixed now). For a placement, over all its all-slots runs of all four cells (20 runs): the share of runs in which the package throttle counter rose during the run is at most 10%, and no run reached 99 C. A placement that does not meet H1 is not a candidate, whatever its ratios. Printed per placement with the counts, the hottest package, and the verdict `MET` or `NOT MET`. The cool-down gate and the temperature before each run are recorded too (reported, not judged).
- R2, candidates, per job type. A placement is a candidate for a type when it is valid for it, meets H1, and every timed slot is at least loose.
- R3, the winner. Compare-lane work = the sum of all copies' throughput of the compare slots with all slots running, same round (CTL: `now1`, `now2`; C4: `compare1` to `compare4`; the `solo` and `bulk` slots are not counted, because they are not paired-timing lanes). C4 beats CTL for a type when C4 is a candidate and the interval of (C4 compare-lane work / CTL compare-lane work, same round) lies above 1 and its work per compare cpu is at least 0.90 of CTL's (lower bound). When CTL is itself not a candidate for the type (it failed the loose bar in 2026-12-05 for compute, mixed and bandwidth), R3 gives no winner and the owner reads NOWORSE and the tables.
- NOWORSE, the check that matters when CTL fails its own bar. For each job type, per round and per compare lane of C4, quotient q = (the lane's ratio in C4) / (the ratio of its mapped CTL slot, same round). Map, fixed now: `compare2` to `now1` and `compare4` to `now2` (same cpus), `compare1` to `now1` and `compare3` to `now2` (the two lanes that today's layout does not have; they are compared with the lane they would sit beside most like). A lane passes when the median of q is at least 0.90 and its lower bound at least 0.85. C4 passes NOWORSE for a type when it is valid (R0, and CTL's A/A too) and every lane passes.
- C4 is usable as the layout of the compare lanes when, in all four job types, it is a candidate (R2, including H1) and passes NOWORSE. Printed as `C4 SUMMARY`. When it fails in some types only, the lane rule says which job types the extra lanes may run (a lock, as in R6 of `lane-layout-20261205`); when it fails H1, it is heat-limited at four busy lanes.
- R4, information for the owner: the absolute per-copy throughput of each slot alone and with all running, the throttle counter, the frequency, the foreign-busy count. The `solo` lane is dropped by C4; the data does not say whether four compare lanes are worth more than one solo lane. That is the owner's choice, and the tables give the cost of each side.

## Three busy lanes

The runs are alone (one slot busy) and all slots busy (four). A run with exactly three busy compare lanes is not in them, and the analysis does not read one. A leave-one-out run per round would add 5 runs per cell (about 8%); it is left out because the question "four against two" is decided without it, and because the pre-registered `H1` already says whether four busy lanes throttle. If C4 fails H1, the next kit is a three-lane placement, with a layout chosen from the throttle times seen here.

## The host to itself

The Worker does not give one job the whole host. A claim in the solo lane runs beside the compare lanes, and the `exclusive` lock is a barrier for bulk and lock-holding jobs only (humem-ops#780). The study therefore keeps the host to itself in three ways, none of them a Worker guarantee:

1. The claims are queued with `locks = exclusive` and a declared memory per claim of 3 GB (`l-smoke`), 5 GB (`l-w1`), 8 GB (`l-w3`), 10 GB (`l-w2`) and 2 GB (`l-io`): the copies of the heaviest all-slots run of each cell (10 copies; `w2` needs about 11.5 GB). Admission adds the host's 8 GB floor to the declared figure, and a first try with 12 GB did not fit the 18 GB that were free (`memory-short`); the driver's own check (MemAvailable less the copies' need at least 4 GB, before every run) stays and stops the claim with exit 3.
2. The owner leaves nothing else on the laptop queue: every other claim was closed or held for the profiling, and nothing is queued after it.
3. The driver polls every 30 s (up to 14 h) for other `humem-job-*` units before each run and refuses a run during which one started (the row is not `ok`, and three failed rows in a row stop the claim with exit 3). A cpu the run does not use that is more than 25% busy is counted in the analysis; the owner cores 0 to 3 count too and are the desktop's.

A claim that is stopped here is not a fault of the kit: the Worker may stop a job whose copies run on cores outside its lane (check 9 reads foreign benchmark processes). The smoke claim shows whether it does.

## Queue (Tower only, no cell_class, never by hand)

`l-smoke` first (writes `l-smoke/PASS`; proves the kit runs, that the widened affinity works, and that the guard sees the Worker's units), then `l-w1`, `l-w3`, `l-w2`, `l-io`, each `after` the smoke, as kind `study` in the laptop's `solo` lane with `locks = exclusive` and `memory_gb` 12. Estimated hours from `est_runs.py` (basis 64.7 s per run, 12 s per smoke run):

| claim (`OUT`) | runs | hours |
| --- | --- | --- |
| `l-smoke` | 26 | 0.09 |
| `l-w1`, `l-w3`, `l-w2`, `l-io` | 65 each | 1.17 each |
| all five | 286 | 4.76 |

## Limits (stated before the run)

Five rounds give a median and a rough interval. The cells are synthetic single-thread copies; a real timed pair uses two cores one after the other, so a compare lane here is busier than a real one, and the heat is an upper bound. The filler of the other slots is the same cell, not the jobs that will really run there. The desktop runs on cores 0 to 3 as on any day. Anything else that loads the laptop while a claim runs (a test run, a build, an agent's script, which the Worker does not confine) heats the package and shifts the ratios: the study must run with nothing else running on the laptop, and the analyzer counts the busy cpus the run does not use but cannot undo a hot neighbour. The rehearsal of the kit on 2026-12-06 saw the package at 96 C with no job running, while an agent ran tests. The control is today's layout as measured on 2026-12-05 (C), run again in the same shuffle: the earlier rows are not used. The package temperature is read from `coretemp`, as in `lane-layout-20261205`; the throttle counter is the kernel's `package_throttle_count`, not the Worker's `throttle_ms`. One day, the `powersave` governor, turbo allowed.
