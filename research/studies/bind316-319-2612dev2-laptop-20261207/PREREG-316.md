I am writing the rules of this measurement down before its first run. They replace the rules I posted here on 2026-11-27: that kit never ran, and it pinned a CI build of `main` with engine 26.11.1 on the laptop lane compare1, inside a night window.

**Question.** On the native wheel `arcadedb` @VERSION@, does `insert_arrow` of a table with one `date32` column cost more than the same table with that column as a plain number? This is the run that is still open on this issue.

| Arm | `l_shipdate` in Arrow | property type |
|---|---|---|
| A | `int32` (days since 1970-01-01) | `INTEGER` |
| B | `date32` (the same days) | `DATE` |
| Z | A again (A/A control) | `INTEGER` |

The table has 10 columns (6 numbers, 3 strings, and `l_shipdate`), as in my run of 2026-11-10 above. Each run is a fresh process on a new database: 1 untimed warm-up call into a second type of the same shape, then 4 timed calls of 122,880 rows.

**Verdict.** Two gating figures, wall time and process CPU time of the 4 calls, each read on its own as the median of the per-round ratios B/A with a 95% bootstrap interval (10,000 resamples, seed 1). I also report rows per second and CPU per row, and a Mann-Whitney U p.

| verdict | condition |
|---|---|
| WITHIN | upper end at most 1.10 |
| COSTS MORE | lower end above 1.10 |
| GRAY | anything else |

The date case counts as within the numeric case only if both figures are WITHIN. COSTS MORE leaves the issue open until the gap is explained. Peak RSS and `RssAnon` are information only. The route each arm takes (the columnar entry or the per-row fallback) is recorded in every cell by an untimed probe and reported with the figure. If the date32 column takes the fallback on this wheel, the ratio is the cost of that route and that is the finding; it is not a validity failure.

<details>
<summary>Pins, validity, throttle rule, repetitions, amendments, and limits</summary>

**Pins.**

| What | Pin |
|---|---|
| wheel, every arm | `arcadedb` (native) @VERSION@, linux x86_64, from PyPI, sha256 `@B_NATIVE@` |
| bindings commit | `@COMMIT@` |
| engine | @ENGINE@ |
| Python | 3.12, numpy 2.5.4, pyarrow 26.0.0 |
| heap | `-Xmx@HEAP@`, the same in every arm (see the heap paragraph below) |
| host | my laptop (Core Ultra X9 388H, Linux), two pinned E cores, turbo off (`no_turbo` 1, the E cores run at about 1.7 GHz), `powersave` governor. The editor, browser, and agent sessions are held on cores 0 to 3 by the Worker for the length of the job. The figures are relative only |
| kit | the checksum file of the scripts has sha256 `@KIT@` |

**Validity, checked before any verdict.** The unit is INVALID when a cell did not have the column type of its arm (an untimed probe in every process), the engine differs between cells, the stored data differ from the generator (row count, sums, and counts per value of the string and date columns), or another timed job overlapped. A figure is INVALID when its A/A interval neither contains 1.00 nor lies inside [0.97, 1.03]. A figure is WEAK with fewer than 10 clean pairs for B/A or Z/A, or with an interval wider than 0.10 (above a median of 1.00: wider than a tenth of the median). INVALID and WEAK report no result.

**Throttle and interference rule.** A run starts when the package is at most 70 C (after the first run of a round also at most 2 C above that run's start), after at most 180 s of waiting. A pair is dropped when the two runs' throttled share of the timed window (core throttle time of the two cores) differs by more than 1 percentage point, when their start temperatures differ by more than 5 C, or when my interference sampler marked either run (more than half a core of other work on a group of cores, other benchmark work outside cores 0 to 3 and outside the accepted sibling compare lanes, a camera, or a suspend). See the amendment below.

**Repetitions and stopping.** The arms run back to back in each round, the order rotated and reversed from round to round. Rounds 0 to @ROUNDS@ (round 0 is dropped), then 2 more while a figure is WEAK, at most @MAXR@ rounds. No round starts that is not expected to end 15 minutes before the time limit of the run (11 hours), and the verdict is then read from the finished rounds under the same rules. No round is added because a result looks close.

**Rehearsal.** One run of every arm in 2 rounds at 5,000 rows comes first (the rehearsal of the same kit also runs the 1,000,000-row cells of #319 at the heap below). It checks the setup and is never read as a result. The study runs only if it passes the checks.

**Reruns and changes.** A GRAY is final. After INVALID or WEAK, one unchanged rerun replaces the figures that reported nothing. A change of arms, sizes, thresholds, or pins after a timed run is a new study with a new comment first.

**What differs from the rules of 2026-11-27 (this is a new kit, written before any run of it).** The question, the arms, the table, the sizes, the verdict thresholds, the A/A rule, the 10 clean pairs and the width limit are unchanged. Five things differ, all in how and on what it runs.

| | 2026-11-27 | this kit |
|---|---|---|
| wheel | CI build of `main` at `f257597`, engine 26.11.1 | PyPI `arcadedb` @VERSION@, engine @ENGINE@ |
| lane | compare1 only | any laptop compare lane (compare1 to compare4) with exactly two cores, each with its own timed lock; the run is queued on compare2 |
| time | a night window, 20:00 to 06:30 KST, the desktop held by a unit of this kit | any hour; the Worker holds the desktop on cores 0 to 3 while the job runs; the time limit is 11 hours |
| host | turbo on | turbo off |
| heap | half of the physical memory | `-Xmx@HEAP@` in every arm |

**Other benchmark load, amendment of 2026-12-07 (made after I saw data of an earlier study, not of this one).** Other benchmark load on cores 0 to 3 (the owner and system cores: every process that is not a job lives there by layout, the Worker confines my programs there, and agent builds run there) no longer drops a pair. Load on the bulk cores 12 to 15 and on the cores of a lane that is not an accepted compare lane still drops it. Load pinned inside another accepted compare lane (compare1 to compare4) is kept as before and printed as `SIBLING-LANE`, because this run shares the laptop with the other compare lanes. This is a change of an exclusion rule, not of a threshold: the half-core limit, the throttle and temperature rules, the A/A control, and the 10 clean pairs are as before and still decide validity. I made it after the bindings ingest study on the same wheels (arcadedb-python#353, first run), whose strict rule left 36 items WEAK, so I could have chosen the rule with that outcome in view. This study has no data yet. The scorer prints the rounds that were kept only for this reason as `OWNER-CORES`.

**Amendment of 2026-12-07, after the first rehearsal and before any timed figure (made after a rehearsal, not after seeing a figure).** The first rehearsal of this kit (checksum `@FIRSTKIT@`, on the lane compare2) failed its own checks on the real wheels, so the rules and the kit changed. In a one-off run on `arcadedb` @A_VERSION@ and on @VERSION@ (not a timed figure), a `date32` column returned None from both `columnar.pack` and `insert_columns_fast` and the batch went through the per-row `insert_many` path, on both wheels, while the `int32` column went through the columnar entry. So the rule "INVALID when a cell did not load through the columnar entry" is dropped. The question is unchanged: the cost of one `date32` column against the same column as a plain number, on the shipped wheel. The route of each cell is recorded and reported instead (see the verdict section). Nothing else of the rules of this run changed.

**Heap of every run.** Every arm gets the same explicit maximum heap of @HEAP@ (`-Xmx@HEAP@`), replacing the wheel's default of half of the physical memory (about 15 GB on this laptop). Why: this job declares 4 GB to the lane, and a default heap lets it take far more, which keeps my other jobs from running beside it. The table of this unit is 491,520 rows of 10 columns in 4 calls, so I expect it to fit. The rehearsal (5,000 rows) cannot show that, so a run that ends with an out-of-memory error is a failed cell and is listed, and the heap is then raised in a new kit before any timed figure is read.

**Limits.** One table shape, one host, the native wheel only. Timestamp, decimal, and binary columns are not in this run. It compares two column types in one build, not the build before the change.

</details>
