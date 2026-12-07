I am writing the rules of this measurement down before its first timed run.

**Question.** On the `arcadedb` (native) and `arcadedb-jvm` wheels at @VERSION@, what do the bulk ingest paths (`insert_columns`, `insert_dataframe` with pandas and polars, `insert_arrow`, `insert_many`), the registration modes of a Python function in SQL (`register_function`), and the record callbacks (`db.on`) cost against each other? Declared property types and the batch size of `insert_dataframe` are measured the same way.

Each pair is one comparison on one wheel: A is the reference, B the compared arm, and the figure is the wall time of the call. For ingest it is `total`, the call plus the conversion an arm needs that the others do not (`insert_columns` on a datetime column converts it to Python datetimes first, because the JVM bridge refuses datetime64). The containers (data frame, Arrow table, column dict, row dicts) are built before the clock. The two wheels are scored separately and never in one ratio. @NPAIRS@ pairs per wheel, @NAA@ of them A/A controls (the same arm on both sides) that give each family its own noise floor: ingest (`insert_columns` against itself, tier 1, also the control of tier 3), UDF (`python_function` against itself), callbacks (`none` against itself).

@PAIRS@

Every run is one fresh Python process on one wheel: it generates the data from a seed, runs the arm, checks the answer (counts and sums, floats to 1e-6), and prints the figure. The materialize arm is not part of this study (result transport has its own study).

**Verdict.** Per pair and wheel, the median of the per-round ratios B / A (above 1.00 means B costs more) with a 95% bootstrap interval (10,000 resamples, seed 1). The deciding figure is `total` for the ingest pairs and `seconds` for the UDF and callback pairs. Every other figure is reported only.

| verdict | condition |
|---|---|
| no difference | the interval lies inside [0.97, 1.03] |
| not resolved | the interval contains 1.00 and leaves that band |
| B faster | the upper end is below 1.00 |
| B slower | the lower end is above 1.00 |

A verdict stands only with at least 12 clean pairs and no collision with another timed job. Every pair is its own claim: I make no sentence about "columnar wins everywhere" unless each pair it names passes on its own. A pair whose arm was chosen on a ground other than speed (for example declared types for schema safety) is called no worse only if the lower end of its interval for the adopted arm is at most 1.03.

**A/A rule.** The A/A pair of a family and wheel is judged by the same validity rules as every pair. An A/A control is clean when its interval lies inside [0.97, 1.03], and noisy otherwise. A pair of its family is reported only if the A/A control is clean, or the pair's interval lies wholly outside the A/A control's interval. Otherwise it reports nothing. An invalid or weak A/A control makes every pair of its family on that wheel report nothing.

<details>
<summary>Pins, validity, interference rule, repetitions, and limits</summary>

**Pins.**

| What | Pin |
|---|---|
| native wheel `arcadedb`, linux x86_64 | sha256 `@NATIVE_SHA@` |
| JVM wheel `arcadedb-jvm`, linux x86_64 | sha256 `@JVM_SHA@` |
| bindings commit | `@COMMIT@` |
| engine | @VERSION@, one build in every run |
| Python | 3.12, JPype1 1.7.1 (JVM wheel only), numpy, pandas, polars, pyarrow, psutil at the versions of `config.env` |
| settings | every setting is the wheel's default. Heap: the same explicit maximum of 3 GB (`-Xmx3g`) on both wheels in every run (see the heap paragraph below). `insert_many` and `insert_columns` get `commit_every=10000` and the dataframe and Arrow arms a batch size of 10,000 on both wheels (the native default of `insert_many` is 1,000, the JVM default 10,000) |
| host | my laptop (Core Ultra X9 388H, Linux), two pinned E cores, turbo off, `powersave` governor, editor, browser, and agent sessions held on other cores. The figures are relative only |
| kit | the checksum file of the scripts has sha256 `@KIT@` |

**Validity, checked before any verdict.** A pair is INVALID when a run did not report the wheel of its package, when a wheel pin differs from the unzipped files, when three runs in a row printed no result, or when another timed job overlapped a round (collision, from my interference sampler). A run counts only when its answer check passed. A pair is WEAK with fewer than 12 clean pairs at the round cap. INVALID and WEAK pairs report nothing and stay on disk with their reason.

**Interference rule.** A run starts when the package is at most 70 C, after at most 180 s of waiting, and the second arm of a round also at most 2 C above the first arm's start. A round is dropped as a pair when the two arms' throttled share of the run differs by more than 1 percentage point, when their start temperatures differ by more than 5 C, or when my interference sampler marked either arm (more than half a core of other work on other cores, other benchmark work outside cores 0 to 3 and outside the accepted sibling compare lanes, a camera, or a suspend). See the amendment of 2026-12-07 below.

**Repetitions and stopping.** Rounds 0 to @ROUNDS@ for every pair (round 0 is warm-up and dropped), the two arms in alternating order (A then B, B then A), then one more round at a time while the deciding figure has fewer than 12 clean pairs, at most up to round @MAXR@. No round starts after the time limit of a run (11 hours); the study goes on in the next run, at most 3 runs, and nothing is read between the runs. After the last run the verdict is read from the finished rounds under the same rules. No round is added because a result looks close.

**Rehearsal.** Every pair runs on both wheels for 2 rounds at 20,000 and 5,000 rows first. It checks the setup and is never read as a result.

**Reruns and changes.** A read verdict is final, including "not resolved". A change of pairs, sizes, thresholds, or pins after a timed run is a new study with a new comment first. A rerun after INVALID or WEAK is announced with its own comment before it starts.

**Rerun on the same wheels with one exclusion rule changed (2026-12-07).** This is a new study of the same pairs, sizes, thresholds, and `@VERSION@` wheels, in a new kit with the checksum `@KIT@`, on one laptop compare lane (compare1 to compare4). It is made after the first run of this study (kit `0215f79f3458dc883293e60073109a83eeb339cdbef8bb39fcad4d302a999986`, run `main-n1` on compare1), which could not be read: of 56 pairs, 36 items were not reportable (WEAK), because the interference rule dropped 251 of the 678 rounds that reached the deciding figures, every one for other benchmark load (OTHER-BENCH). The outputs of the first run are kept and not rescored, and the two runs are never pooled. Three things differ. First, other benchmark load on cores 0 to 3 (the owner and system cores) no longer drops a pair. Since 2026-12-07 every process that is not a job lives there by layout, the Worker confines my own programs there, and agent builds run there. Of the 7,715 samples of the first run, 1,912 showed more than half a core of other benchmark load outside the accepted sibling compare lanes. The sampler records the load of the first run per group of cores, not per process, so the scorer reads the part that the bulk cores 12 to 15 and the lane cores beyond the study's own two can hold: by that reading 675 of the 1,912 samples had it on cores 0 to 3 only and 1,237 still count. This is a change of an exclusion rule, not of a threshold: the half-core limit, the throttle and temperature rules, the A/A control, and the 12 clean pairs are as before and still decide validity. Load on the bulk cores 12 to 15, and on the cores of a lane that is not an accepted compare lane, still drops the pair, so pairs can end WEAK again. The sibling-lane rule of the first kit (humem-ops#767) is unchanged. The scorer prints the rounds that were kept only because the load was on cores 0 to 3 (`OWNER-CORES`). Second, two faults of the first kit are fixed: it read the thermal throttle counters of the lane cores `4-5` as a single core name, so `throttle_ms` was 0 in every round and the throttle rule was never tested, and it accepted only the lane compare1. Third, the rules I posted for the first run said turbo on, but that run had turbo off (`no_turbo 1` in its `env.txt`); this run has turbo off as well, and the host row above says so. Absolute times of the two runs are not compared.

**Heap of every run (addendum 2026-12-06, written before any run of this kit).** Both wheels get the same explicit maximum heap of 3 GB in every run, replacing the wheels' default of half of the physical memory (about 15 GB on this laptop). Why: with the default, a job on this laptop took far more memory than the 4 GB it declares to the lane (other studies on this laptop peaked at 5 to 10 GB), which kept my other jobs from running beside it. 3 GB is the value the load study on this laptop ran 500 full-size runs with (1,000,000 rows loaded through `insert_many`, `graph_batch`, and SQL, both wheels), without an out-of-memory error; its largest process peak was 3.8 GB, which fits the 4 GB declared. For this study: a 1,000,000-row numeric ingest through `insert_columns` and `insert_dataframe` grew the process by at most 643 MB in my earlier run at a 4 GB heap, and the other shapes and the UDF runs at 1,000,000 rows have not been measured at full size. Both wheels get the same value, so no arm is favoured. The wheels size ArcadeDB's page cache as a quarter of the heap, so the page cache is 768 MB in every run instead of a quarter of the default heap, the same for both wheels. The rehearsal (20,000 and 5,000 rows) must pass at this heap before any timed run; it cannot show that 1,000,000 rows fit, so a run that ends with an out-of-memory error is a failed run and is listed, and the heap is then raised in a new kit before any timed figure is read. The kit sha in the post is the one that includes this setting.

**Limits.**

- Ingest and callbacks run at 1,000,000 rows, UDF at 100,000 and 1,000,000 rows, one thread, one host.
- The A/A control of a family is one pair of one shape and size. The noise floor of another shape or size in that family may differ.
- Native against JVM is not compared here: each wheel is a separate set of pairs.
- One laptop, relative figures only.

</details>
