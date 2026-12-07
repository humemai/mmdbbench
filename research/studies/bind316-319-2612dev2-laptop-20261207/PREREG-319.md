I am writing the rules of these measurements down before their first run. They replace the rules I posted here on 2026-11-27: that kit never ran, and it pinned a CI build of `main` and `arcadedb-jvm` 26.11.1.post4 (engine 26.11.1) on the laptop lane compare1, inside a night window.

**Questions.** (1) How does a vertex load of the native wheel compare between the released wheel @A_VERSION@ and the wheel @VERSION@, each as it ships with its default settings? (2) What does a 1,000,000-row `insert_dataframe` vertex load take on each, on both wheels? These are the two runs that are still open on this issue. Each wheel takes whatever route it takes and writes the write-ahead log as its defaults say; I record the route and the log of every cell and report them with the figures.

| Arm | native wheel | JVM wheel | route and write-ahead log |
|---|---|---|---|
| A | `arcadedb` @A_VERSION@ (PyPI) | `arcadedb-jvm` @A_VERSION@ (PyPI) | as the wheel ships, default settings, nothing added to any call |
| B | `arcadedb` @VERSION@ (PyPI) | `arcadedb-jvm` @VERSION@ (PyPI) | as the wheel ships, default settings, nothing added to any call |
| Z | A again (A/A control) | A again | as A |

Engine: arms A and Z run engine @A_ENGINE@, arm B runs engine @ENGINE@ (the @VERSION@ wheels carry it). So B / A holds the engine change and every other change between the two wheels, not #335 alone, and I read it as the user-visible change between the two wheels. This differs from the rules of 2026-11-27, which had one engine in every arm; the check is now per arm: every cell of an arm must report one build of that arm's engine.

| figure | call | timed rows | warm-up rows (untimed, second type) |
|---|---|---:|---:|
| g1, native | `insert_dataframe`: `id` LONG with a unique index, `name`, `age`, `city` | 20 calls of 5,000 | 4 calls of 5,000 |
| e2, native | `insert_arrow`: two integers and a 64-dimension float vector | 2 calls of 50,000 | 50,000 |
| l3d, native | `insert_arrow`: one integer and a 96-dimension float vector | 10 calls of 10,000 | 2 calls of 10,000 |
| 1M, native | `insert_dataframe`, the g1 columns | 1 call of 1,000,000 | 100,000 |
| 1M, JVM | the same | 1 call of 1,000,000 | 100,000 |

**Verdict.** For every figure, wall time and process CPU time are each read on their own as the median of the per-round ratios B/A with a 95% bootstrap interval (10,000 resamples, seed 1). I also report rows per second and CPU per row, and a Mann-Whitney U p.

| verdict | condition |
|---|---|
| FASTER | upper end below 0.90 |
| NO CHANGE | the interval lies inside [0.97, 1.03] |
| SLOWER | lower end above 1.03 |
| GRAY | anything else |

Peak RSS and `RssAnon` are information only.

<details>
<summary>Pins, validity, throttle rule, repetitions, amendments, and limits</summary>

**Pins.**

| What | Pin |
|---|---|
| A native | `arcadedb` @A_VERSION@, sha256 `@A_NATIVE@` |
| B native | `arcadedb` @VERSION@, sha256 `@B_NATIVE@` |
| A JVM | `arcadedb-jvm` @A_VERSION@, sha256 `@A_JVM@` |
| B JVM | `arcadedb-jvm` @VERSION@, sha256 `@B_JVM@` |
| bindings commit of B | `@COMMIT@` |
| Python | 3.12, numpy 2.5.4, pyarrow 26.0.0, pandas 3.1.0, JPype1 1.7.1 |
| heap | `-Xmx@HEAP@` on both wheels in every arm (see the heap paragraph below) |
| log setting | the default of each wheel, nothing set |
| host | my laptop (Core Ultra X9 388H, Linux), two pinned E cores, turbo off (`no_turbo` 1, the E cores run at about 1.7 GHz), `powersave` governor. The editor, browser, and agent sessions are held on cores 0 to 3 by the Worker for the length of the job. The figures are relative only |
| kit | the checksum file of the scripts has sha256 `@KIT@` |

**Validity, checked before any verdict.** In every process an untimed load of 500 rows takes the same call and records (a) the route (`graph_batch`, the columnar entry, or the per-row fallback) and (b) the bytes appended to the database's `*.wal` files. Both are reported with the figure and neither decides validity. A unit is INVALID when the engine differs between cells of one arm, the stored data differ from the generator (row count, sums, counts per value, and single records read back), or another timed job overlapped. A figure is INVALID when its A/A interval neither contains 1.00 nor lies inside [0.97, 1.03]. A figure is WEAK with fewer than 10 clean pairs for B/A or Z/A, or with an interval wider than 0.10 (above a median of 1.00: wider than a tenth of the median). INVALID and WEAK report no result.

**Throttle and interference rule.** A run starts when the package is at most 70 C (after the first run of a round also at most 2 C above that run's start), after at most 180 s of waiting. A pair is dropped when the two runs' throttled share of the timed window (core throttle time of the two cores) differs by more than 1 percentage point, when their start temperatures differ by more than 5 C, or when my interference sampler marked either run (more than half a core of other work on a group of cores, other benchmark work outside cores 0 to 3 and outside the accepted sibling compare lanes, a camera, or a suspend). See the amendment below.

**Repetitions and stopping.** Three units run one after the other: the three native 100,000-row loads (one process per arm), the native 1M load, and the JVM 1M load. The arms run back to back in each round, the order rotated and reversed from round to round. Rounds 0 to @ROUNDS@ (round 0 is dropped), then 2 more while a unit is WEAK, at most @MAXR@ rounds. No round starts that is not expected to end 15 minutes before the time limit of the run (11 hours), and the verdict is then read from the finished rounds under the same rules. No round is added because a result looks close.

**Rehearsal.** Every unit runs 2 rounds first, at tiny sizes except the 1,000,000-row units, which run at their full size. It checks the setup and is never read as a result. A unit whose rehearsal fails a check is not run.

**Reruns and changes.** A GRAY is final. After INVALID or WEAK, one unchanged rerun replaces the figures that reported nothing. A change of arms, sizes, thresholds, or pins after a timed run is a new study with a new comment first.

**What differs from the rules of 2026-11-27 (this is a new kit, written before any run of it).** The questions, the arms and their routes, the figures and sizes, the verdict thresholds, the A/A rule, the 10 clean pairs and the width limit are unchanged. These differ.

| | 2026-11-27 | this kit |
|---|---|---|
| B wheels | CI build of `main` at `f257597` (native), `arcadedb-jvm` 26.11.1.post4 | PyPI `arcadedb` and `arcadedb-jvm` @VERSION@ |
| route and log | `graph_batch` with `use_wal=True` forced in A and Z, the columnar route in B, with validity checks on both | each wheel as it ships, default settings, route and log recorded and reported, not checked |
| engine | 26.11.1 in every arm | @A_ENGINE@ in A and Z, @ENGINE@ in B (checked per arm) |
| lane | compare1 only | any laptop compare lane (compare1 to compare4) with exactly two cores, each with its own timed lock; the run is queued on compare2 |
| time | a night window, 20:00 to 06:30 KST, the desktop held by a unit of this kit | any hour; the Worker holds the desktop on cores 0 to 3 while the job runs; the time limit is 11 hours |
| host | turbo on | turbo off |
| heap | native: half of the physical memory; JVM: the package default | `-Xmx@HEAP@` on both wheels in every arm |

**Other benchmark load, amendment of 2026-12-07 (made after I saw data of an earlier study, not of this one).** Other benchmark load on cores 0 to 3 (the owner and system cores: every process that is not a job lives there by layout, the Worker confines my programs there, and agent builds run there) no longer drops a pair. Load on the bulk cores 12 to 15 and on the cores of a lane that is not an accepted compare lane still drops it. Load pinned inside another accepted compare lane (compare1 to compare4) is kept as before and printed as `SIBLING-LANE`, because this run shares the laptop with the other compare lanes. This is a change of an exclusion rule, not of a threshold: the half-core limit, the throttle and temperature rules, the A/A control, and the 10 clean pairs are as before and still decide validity. I made it after the bindings ingest study on the same wheels (arcadedb-python#353, first run), whose strict rule left 36 items WEAK, so I could have chosen the rule with that outcome in view. This study has no data yet. The scorer prints the rounds that were kept only for this reason as `OWNER-CORES`.

**Amendment of 2026-12-07, after the first rehearsal and before any timed figure (made after a rehearsal, not after seeing a figure).** The first rehearsal of this kit (checksum `@FIRSTKIT@`, on the lane compare2) failed its own checks on the real wheels, so the rules and the kit changed. The rehearsal showed that on @A_VERSION@ and on @VERSION@ alike a vertex load through `insert_dataframe` and `insert_arrow` goes through `db.graph_batch()` with its default arguments (a one-off run, not a timed figure), and that the `*.wal` files did not grow in the arm B probe. The premises of the first rules (A through `graph_batch` with the log forced on, B through the columnar entry with the log on) do not hold, so the forcing and the route and log checks are dropped: the arms are the two wheels as shipped with default settings, and the route and the log bytes are recorded per cell. The questions are the same two, asked of the shipped wheels, and the verdict rules are unchanged. Separately, the `pid` property of the e2 unit is `LONG` instead of `INTEGER`: the first kit declared `INTEGER` and its probe loaded values past 2,147,483,647, which the released wheel refuses; that was a fault of the kit, not a change of the question.

**Heap of every run.** Every arm of both wheels gets the same explicit maximum heap of @HEAP@ (`-Xmx@HEAP@`), replacing the native default of half of the physical memory and the JVM package default (about 15 GB on this laptop). Why: this job declares 4 GB to the lane, and a default heap lets it take far more, which keeps my other jobs from running beside it. A load study on this laptop ran 500 full-size runs of 1,000,000 rows through `insert_many`, `graph_batch`, and SQL at 3 GB without an out-of-memory error, with a largest process peak of 3.8 GB. The 1M loads here go through `insert_dataframe` and have not been run at this heap. The rehearsal runs the 1,000,000-row cells of both arms at this heap, and the heap stays only if they finish without an out-of-memory error and with a peak below the 4 GB declared; otherwise the kit changes to a 6 GB heap and 8 GB declared before any timed figure. A timed run that ends with an out-of-memory error is a failed cell and is listed, and the heap is then raised in a new kit before any timed figure is read.

**Limits.**

- The log, the commit size, and the route are whatever each wheel ships. If the wheels differ in them, that is part of B / A and is reported; I do not measure the log off or on in both.
- A and B are two PyPI releases of different engines. Every other change between them is in B / A.
- One host, relative figures only.

</details>
