# Wider and more numerous compare lanes (tae898/humem-ops#599): rules, fixed before any run

Written 2026-11-28, before any run. One file for both kits (`lanes599-mini-20261128`, `lanes599-laptop-20261128`); each host's numbers are in its `config.json`. The code and the rules are sealed in `SHA256SUMS`. A rule changed after a first data run makes it another study.

## 1. Question

For each layout that could use more of a host than today's compare lanes do: is it worth it? The user asked in particular whether the mini can have 6 compare lanes.

## 2. Layouts

Mini (i9-12900HK, turbo off, 6 P cores with 2 threads each on cpus 0-11, one L2 per P core, E cores 12-19 in two L2 groups, 24 MB L3 for all).

| Layout | Lanes (cpus) | What it asks | Set |
|---|---|---|---|
| T (today) | 0,2 / 4,6 / 8,10 | baseline of the gain | main, main-b |
| S6 | 0 / 2 / 4 / 6 / 8 / 10 | 6 lanes, one P core each, sibling idle | main |
| SIB6 | 0,2 / 1,3 / 4,6 / 5,7 / 8,10 / 9,11 | 6 lanes, sibling threads shared (0,2 beside 1,3) | main |
| W3t | 0-3 / 4-7 / 8-11 | 3 wider lanes with both threads | main |
| S12 | 0 / 1 / ... / 11 | two one-core lanes on each P core's two threads | main |
| W2x3 | 0,2,4 / 6,8,10 | 2 wider lanes of 3 P cores | main-b |
| E | T plus 12-15 | a fourth lane on E cores while bulk is idle, for paired A/B only | main-b |

Laptop (Core Ultra X9 388H, turbo on, E cores 4-11 in two L2 groups 4-7 and 8-11 of 4 MiB, 18 MiB L3 shared with the owner's P cores 0-3).

| Layout | Lanes (cpus) | What it asks |
|---|---|---|
| T (today) | 6,7 / 10,11 | baseline of the gain |
| W | 4-7 / 8-11 | wider |
| M | 4,5 / 6,7 / 8,9 / 10,11 | more: two lanes in one L2 group, four at once |
| X | 4 / 5 / ... / 11 | most: eight one-core lanes |

Left out, with reasons. The owner cores of the laptop (0-3): they are his. The laptop's LP-E cores (12-15): no L3, they hold the bulk lane and the system cores. Mini E cores 16-19: 18,19 run the Worker and the Tower, so a second E lane there would take them. Disk-bound cells: the disk is shared whatever the cores do, and the existing rule already keeps one. A different number of mini bulk cores: not a compare layout.

## 3. Cells and shapes

Every cell is a paired A/B inside one process: arm A, arm B, and A2 (the code of A) in rotating order for the whole run, round 0 dropped. One run gives the work rate (rounds per second), the paired answer (median B/A) and the A/A noise (median A2/A).

| Cell | A | B | Class | Role |
|---|---|---|---|---|
| `int` | four independent integer chains | one dependent multiply chain | compute | decides |
| `cache` | four chains | pointer chase over a table that fits one L2 when alone (768 KiB mini, 1536 KiB laptop) | cache | decides |
| `llc` | the `cpu` kernel of the Humem Ops qualification probes | the same plus its 16 MiB walk | paired_ab | decides |
| `mem` | streaming copy, 64 MiB | pointer chase over 256 MiB | memory | information only (memory-bound work keeps one lane today, and is not up for change here) |

Shapes: narrow = one process per lane (work that cannot use more than one core); wide = one process per logical cpu of the lane (work that can use all of them). `int` and `cache` run in both shapes, `llc` and `mem` narrow only. In a layout of one-cpu lanes the narrow runs stand for both shapes.

## 4. Runs

- A run measures one cell in one shape for 10 s in every lane of one case at the same instant. Cases: `alone` (one reference lane, nothing else busy), `layout` (every lane of the layout), and `aa` (the control lane alone a second time: 0,2 on the mini, 6,7 on the laptop). Each judged lane has a reference lane alone: itself, or the lane on the same cores (mini: SIB6 9,11 against 8,10; S12 cpu 1 against 0 and cpu 11 against 10) or in the same L2 group (laptop: M 4,5 against 6,7; X 4 against 6 and 11 against 10).
- 11 rounds. A round holds every such run once. An odd round draws the order from seed 599, an even round is the round before it reversed.
- After round 3, one sustained run per layout: every lane busy with `int` wide for 8 minutes (mini) or 6 minutes (laptop).
- Before each run the package should be at most 70 C (mini, at most 15 s of waiting) or 65 C (laptop, 20 s); after that the run goes on and its start temperature is recorded. A start temperature is explanation; throttling is what decides.
- Mini: `main` is the first claim (T, S6, SIB6, W3t, S12), `main-b` the second (T, W2x3, E). Laptop: `main` (T, W, M, X).
- Deadline: no round and no sustained run starts if it cannot end within 6.4 h (mini `main`) or 5.0 h (`main-b`), both also not after 05:10 KST on 2026-11-29, or 6.3 h (laptop). What exists is analysed and marked INCOMPLETE (exit 7). A study that hangs is stopped 15 minutes after its deadline (the smoke after 45 minutes) with exit 4.
- `smoke` runs every distinct run once for 1.5 s and the sustained runs for 10 s, checks cores, probes, readings and counters, runs the analysis into nothing, and prints no figure. A main label is queued only behind a smoke that passed.

## 5. Which readings decide

Per layout, cell, and shape, over the rounds, each round pairing a run with the reference run of the same round. The statistics and the outcome rule are those of the Humem Ops qualification (median, 95 percent bootstrap interval of the median with 10,000 resamples and seed 1). Bar: 3 percent on the mini (turbo off) and 4 percent on the laptop (turbo on). These are the bars of the existing qualification plans and of the installed records, so the verdicts can be compared with them; the laptop's clean A/A pairs of 2026-11-22 lay within 0.984 to 1.018.

| Reading | Ratio | Judged lanes |
|---|---|---|
| 1. paired answer | B/A of the lane beside, over B/A of its reference alone | judged lanes |
| 2a. slowdown | work rate beside over work rate alone | judged lanes (not the E lane) |
| 2b. noise | A2/A inside the run | every lane of the layout |
| A/A control | the control lane's second run alone over its first, work rate and B/A | per cell and shape |
| 3. throttle | the longest core or package throttle time of a lane's cpus over the run's time | every lane, every layout run and the sustained run |
| 4. gain | work rate summed over all lanes of the layout over the same for today's layout, same cell, shape, and round | all lanes |

Outcome of 1, 2a, and 2b:

- PASS: at least 10 valid rounds, median within 1 plus or minus the bar, interval within 1 plus or minus twice the bar, and at most 10 percent of the rounds invalid.
- FAIL: the whole interval lies beyond 1 plus or minus the bar, with at least 3 rounds for an effect of 2 times or more, 5 for 1.3 to 2 times, 10 for less.
- UNDECIDED: anything else. 1 and 2a are always UNDECIDED when the A/A control of that cell and shape is not clean (at least 3 rounds, median within the bar, interval within twice the bar, for the work rate and for B/A).

Throttle outcome of a layout: FAIL if more than 10 percent of its layout runs have a lane throttled for more than 1 percent of the run, or any lane is above 1 percent in the sustained run; PASS if neither and the sustained run was read; otherwise UNDECIDED. Package temperature is reported beside it and decides nothing by itself.

Quality of a layout for a class (all cells and shapes of the class, 1, 2a, 2b, and 3): FAIL if any is FAIL; PASS if all are PASS; else UNDECIDED.

Verdict of a layout for a class:

- WORTH IT: quality PASS, the lower end of the gain interval is at least 1.15 in at least one shape, and in no shape below 1 minus the bar.
- NOT WORTH IT: quality FAIL; or the upper end of the gain interval is below 1.15 in every shape; or below 1 minus the bar in any shape.
- UNDECIDED: otherwise.

1.15 is "clearly above 1": five times the mini's bar.

If today's layout fails a class too, the verdicts of that class are printed as they are and marked so, and the ratios are read against today's.

The E layout is for paired A/B only: the E lane is judged by 1 and 2b, the P lanes beside it by 1, 2a, and 2b. A separate reading says whether an answer from E cores is interchangeable with one from P cores: B/A of 12-15 alone over B/A of 0,2 alone, same rule. If that is not PASS, an E lane can only serve a study whose both arms run on E cores and whose reader knows it.

Six compare lanes on the mini ("can we have 6?"):

- Form (a), one core each: yes for a class if S6 is WORTH IT for it. The cells are judged with one-core lanes; the wide rows say what a study that wants 2 threads gets there (one core).
- Form (b), sibling threads: yes if SIB6 (lanes of 2 threads) is WORTH IT; S12 answers the same for one-core cells.
- Both need the throttle outcome PASS with all their lanes busy. The heat of 2026-11-22 (91 C, 33 to 48 s throttled, humem-ops#480) was three busy lanes plus a build on the E cores; a sustained run here has no other work beside it, so a PASS does not cover a busy bulk lane.

## 6. When a run does not count

A probe failed, ran outside its lane, or was stopped; a lane had more than 0.25 cores of foreign load; the measured cores without a lane (mini 0-11, laptop 4-11) were busy by more than 0.25 cores; available memory fell below the floor; the host swapped more than 100 pages per second. Such a run is listed with its reason and not read. A restarted job keeps finished runs. One rerun per set is allowed (`main-r2`, `main-b-r2`), unchanged, only if a launch broke, the host was not as registered, or A/A controls were unclean; both are reported.

## 7. Explanation only (never decides), per lane and per run, sampled through the run

Package and core temperatures, clocks, throttle counts and times, busy and foreign cores, instructions per cycle, L3 references (that is, L2 misses) and L3 misses per thousand instructions, memory traffic (GB/s from the memory controller counters), package power, context switches and migrations, run queue wait, page faults, resident memory, available memory and swap, disk bytes and busy share, io wait, and the pressure stall of cpu, memory, and io. `analysis.txt` section 7 puts them side by side per layout (alone beside layout). Raw series are in `samples/` and `perf/`. The Worker's own `lane-evidence.json` and `lane-usage.json` cover the whole job and are read afterwards.

The counters come from `perf stat` and need `kernel.perf_event_paranoid` below 2. On 2026-11-28 it was 0 on both hosts, and a reboot resets it. The study reads it at start, writes it into `env.json`, and runs without counters if it is 2 or higher (said in the first lines of `analysis.txt`). The one command that restores it is `sudo sysctl -w kernel.perf_event_paranoid=0`; the study never changes a host setting. Without counters the verdicts are the same; lost are instructions per cycle, cache misses, memory traffic, and power, so a failed layout would have no stated cause. The RAPL files under `/sys/class/powercap` are readable by root only; power is read through perf instead.

## 8. Starting it

Mini: the Worker's `solo` lane (cpus 0-11; the orchestrator and sampler pin themselves to 18,19; the E arm of `main-b` pins its probes to 12-15, which belong to the bulk lane, empty while a solo job runs). Claims: `smoke` first, then `main` after it, `memory_gb` 8, no cell class.

Laptop: needs the solo lane's cores, so compare1, compare2, and bulk must be idle, the night sweep held, and no Stateloop job running. The desktop is confined to the cores 0-3 for the whole run by `confine.sh`. Either a claim of the laptop's `solo` lane (only once the laptop Worker drives that lane) or `bash start-by-hand.sh smoke`, read `smoke/analysis.txt`, then `bash start-by-hand.sh main`.

## 9. What changes if a layout is worth it

Every new layout changes the lane profile, so its layout hash: the installed qualification record stops counting and only the first compare lane is admitted until a new record exists (a qualification of the new profile with the repository's tool). This study decides whether that step is worth taking; it is not the record.

| Layout | Lane profile and code | Pages and docs |
|---|---|---|
| mini S6 | compare1..6 of one cpu, sibling idle (passes today's validation); compare4..6 added to the drivable lanes; memory caps to about 6 GB each beside bulk | host card, lanes.md target profile and table, hosts/mini.md, start-queue.md; study kits that require 2 cpus |
| mini SIB6 or S12 | two compare lanes on one core break rules L5 and L7: validation change; more drivable lanes; caps | same, plus the rules table |
| mini W3t | a compare lane with both threads of a core breaks rule L5: validation change; idle sets emptied | same; study kits that require 2 cpus |
| mini W2x3 | two lanes 0,2,4 and 6,8,10 (passes validation); compare3 removed | same; study kits |
| mini E | compare4 on 12-15 excluding bulk and excluded by it; a per-lane limit to paired A/B (new code); drivable lane; caps | same |
| laptop W | compare1 4-7, compare2 8-11, no idle cores, bulk's borrowed cores removed (passes validation) | lanes.md, hosts/laptop.md, the notes' core map; studies that pin 6,7 themselves must read the lane's cores |
| laptop M or X | two or four compare lanes in one L2 group break rule L6: validation change; more drivable laptop lanes; memory caps within the 20 GB budget; bulk's borrowed cores removed | same |

## 10. What can make a verdict unreadable

- Foreign load: the owner at the laptop outside the confined programs (compositor, bar, terminals not named), Stateloop audits on 10,11, a job queued beside by hand on the mini. Runs are dropped; more than one invalid run in 11 makes a PASS impossible.
- An unclean A/A control (a noisy window) makes every ratio of that cell UNDECIDED.
- A deadline stop before round 10 leaves no PASS possible, only FAILs.
- Today's layout failing the same class.
- Turbo and package power on the laptop: a layout can lose speed only because more cores are busy. That is a real effect and counts; the clocks and power in section 7 show it.
- The cells are synthetic. A real study has more threads (a JVM's collector), larger and changing working sets, and disk work; a PASS here is a reason to qualify the layout, not a proof for every study.
- Two lanes of each layout are judged against a reference; the other lanes are only read for noise, throttle, and gain.
- Mini E lane: the Tower and the Worker run on the E cores, so their bursts count as foreign load on that lane and drop its runs.
- The sustained run is 6 to 8 minutes; a study of hours with a busy bulk lane beside it is not covered.
