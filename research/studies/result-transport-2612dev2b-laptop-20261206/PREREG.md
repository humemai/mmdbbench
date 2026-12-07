I am writing the rules of this measurement down before its first run.

**Question.** For each way of reading a query result from Python, how fast is the native wheel (`arcadedb`) against the JVM wheel (`arcadedb-jvm`) on @VERSION@, which read API should I recommend for each wheel, and is any path far enough behind on one wheel to be worth a fix?

| Arm | wheel | role |
|---|---|---|
| A | `arcadedb` @VERSION@ (native) | reference |
| B | `arcadedb-jvm` @VERSION@ | compared |
| Z | A again | A/A control |

Each run is one fresh process on a fresh copy of a database of 1,000,000 documents. A call is `SELECT <all columns> FROM D LIMIT n` plus the read path, timed until the caller has the result. A figure is the median of the calls after the first (12 calls under 0.02 s, 6 under 0.2 s, 3 under 2 s, else the one call). Four table shapes: narrow (4 scalar columns), wide (50 columns), and the 4 scalar columns with a 128-dimension or a 768-dimension vector. Row counts 1,000, 100,000, and 1,000,000. The 100,000 and 1,000,000 figures decide; the 1,000 figures are reported only.

| part | read paths | runs |
|---|---|---|
| 1 (`main`) | `first`, `iter_json_batches`, `to_arrow`, `to_columns`, `to_dataframe`, `to_json_list`, `to_polars` (the seven whose figures stayed weak in my first run) | 1, at most 2 |
| 2 (`rest`) | `iter_dicts`, `to_list`, `list(rs)`, iterating with `to_dict()`, `count`, iterating with `get`, and the last two on record rows (`SELECT FROM D`) | 1, at most 2 |

**Verdict.** Per figure, the median of the per-round ratios native / JVM with a 95% bootstrap interval (10,000 resamples, seed 1). Below 1.00 the native wheel is faster.

| verdict | condition |
|---|---|
| no difference | the interval lies inside [0.97, 1.03] |
| not resolved | the interval contains 1.00 and leaves that band |
| native faster | the upper end is below 1.00 |
| JVM faster | the lower end is above 1.00 |

An outlier is a read figure where one wheel is more than 1.5 times slower by the median, or a path that raises on one wheel only. A recommended read API for a wheel is the fastest row-returning and the fastest columnar path by median, for each table shape and row count, named only from figures that were read. A statement over several figures is made only if every figure in it passes on its own. Medians taken from two different runs are compared only as absolute times, and I will say so where I do. Peak memory and total time are reported and decide nothing.

**Third run on the same wheels, turbo off (2026-12-06).** The second full run (`main-r2-n1`, kit `0ea653b2a4a3863dcda2998545029bf0dec1ab50be3bcc81fe85e3d7c0499168`) read 29 of the 44 deciding figures, and 15 stayed unread. This run repeats part 1 (`main`) on the same paths, sizes, thresholds, and `26.12.1.dev2` wheels, under the amended interference rule above, in a new kit with the checksum `@KIT@`, on the compare lane compare4 (cores 10 and 11). The laptop now runs with turbo off, which is a change of the host after a timed run, so this is a new study and this comment comes first. Its figures stand beside the second run: the 29 verdicts already read there stay as they are, and this run is read for the figures that stayed unread. Absolute times of the two runs are not compared.

<details>
<summary>Pins, validity, throttle rule, repetitions, and limits</summary>

**Pins.**

| What | Pin |
|---|---|
| native wheel, linux x86_64 | sha256 `@NATIVE_SHA@` |
| JVM wheel, linux x86_64 | sha256 `@JVM_SHA@` |
| bindings commit | `@COMMIT@` |
| engine | @VERSION@, one engine version and build commit in every run |
| Python | 3.12, numpy 2.5.4, pyarrow 26.0.0, pandas 3.1.0, polars 2.1.0, JPype1 1.7.1 (JVM arm only) |
| heap | JVM wheel: its default (half of the physical memory). Native wheel: the equal `-Xmx`, which is its default written out |
| host | my laptop (Core Ultra X9 388H, Linux), two pinned E cores, turbo off, `powersave` governor, editor, browser, and agent sessions held on other cores. The figures are relative only |
| kit | the checksum file of the scripts has sha256 `@KIT@` |

**Grid.** Row-returning paths run where rows times values per row is at most 150 million, columnar paths where it is at most 800 million. With the 768-dimension vector, the record-row, JSON, and columnar paths run at 1,000 rows only, because their projected peak memory on the JVM was above 12,000 MiB.

**Validity, checked before any verdict.** A table shape is INVALID when a run did not use the wheel of its arm, a wheel version, commit, engine version, or engine build commit differs from the pins or between runs, the runs of one wheel did not all get the same maximum heap, the decoded first 20 rows differ between runs of the same wheel, or the throttle counters cannot be read. A run counts only when the table has 1,000,000 rows, a stored record equals the generator, and every call returned the right number of rows. A run that fails is left out and listed; a table shape stops after a failed run in its first round, or after 3 failed runs in a row. A difference between the wheels in the decoded rows is listed as a finding. A figure is INVALID when the A/A control has fewer than 10 clean pairs, or its interval excludes 1.00 and overlaps the interval of B against A, or another timed job overlapped. A figure is WEAK with fewer than 10 clean pairs of B against A, or with an interval wider than 0.10 times its median. INVALID and WEAK report no result.

**Throttle and interference rule.** A run starts when the package is at most 70 C (after the first run of a round also at most 2 C above that run's start), after at most 180 s of waiting. A pair is dropped when the two runs' throttled share of the timed window (core throttle time of the two cores) differs by more than 1 percentage point, when their start temperatures differ by more than 5 C, or when my interference sampler marked either run (more than half a core of other work on a group of cores, other benchmark work, a camera, or a suspend).

**Repetitions and stopping.** In a round, each table shape runs the three arms back to back, the order rotated and reversed from round to round. Rounds 0 to 12 (round 0 is dropped), then 2 more for a shape that has a weak or invalid figure, at most up to round 20. No round starts that is not expected to end 15 minutes before the 11-hour time limit of a run. A study that is not complete then goes on in the next run, at most 2 runs, and nothing is read between the runs. After the last run the verdict is read from the finished rounds under the same rules. No round is added because a result looks close.

**Rehearsal.** All four shapes and all fifteen paths run 2 rounds at 20,000 rows first. It checks the setup and is never read as a result. A shape whose rehearsal fails a check is not run.

**Reruns and changes.** A read verdict is final, including "not resolved". After WEAK or INVALID, one unchanged rerun replaces only the figures that reported nothing. A change of paths, sizes, thresholds, or pins after a timed run is a new study with a new comment first.

**Amended interference rule (humem-ops#767, 2026-12-05).** The first full run of this study (kit `596deff5f85348958d797e99a23dc4cbca433cd4270bbef40128b8c0073f6ddc`) could not be read: the strict rule above dropped a pair for any other benchmark load, so the load of the other compare lane on the same laptop (cores 10 and 11 beside my cores 6 and 7) removed almost every pair, and every gating figure came out WEAK with no clean pair. The rerun uses the same paths, sizes, thresholds, and pins. Only one case of the interference rule changes: load pinned wholly inside the cores of another accepted compare lane no longer drops a pair, and the scorer prints which rounds had it. Load on any other cores still drops the pair. The A/A control of each unit runs beside the same neighbour and still decides whether the figure is read. The kit with the new scorer has the checksum `@KIT@`. The rehearsal of the old kit is void, so the rehearsal is run again on the new kit, and the first run's outputs are kept and not rescored.

**Limits.**

- One laptop, relative figures only.
- The database files are warm in the page cache (the copy is made right before each process), and every figure but a one-call figure is a warm call.
- The vector read paths at 100,000 rows and above are covered by the 128-dimension shape, not the 768-dimension one.
- Native against JVM compares two runtimes on one engine version. No single change is measured, and no figure is compared or pooled with my earlier runs on older wheels.

</details>
