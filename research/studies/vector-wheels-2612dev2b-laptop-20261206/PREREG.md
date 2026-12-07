I am writing the rules of this measurement down before its first run.

**Question.** How fast does the native wheel (`arcadedb`) build a vector index and search it, compared with the JVM wheel (`arcadedb-jvm`), at @VERSION@? That is the vector row of the which-package table: the index build, `find_nearest` and SQL `vectorNeighbors` with the default beam and with the safe beam (`ef_search=100`), at 128, 768, and 1536 dimensions with 100,000 vectors, and at 1,000,000 x 128-d. Does the earlier build gap (in an earlier profile the native wheel took 1.64 times as long as the JVM wheel at 128-d and 100,000 vectors) persist on this pair? Which beam does each wheel need to give good recall?

| Arm | wheel | role |
|---|---|---|
| A | `arcadedb` @VERSION@ (native) | reference |
| B | `arcadedb-jvm` @VERSION@ | compared |
| Z | A again | A/A control |

Each run is one fresh process that copies an empty database, loads the vectors with `insert_columns` (slices of 10,000), builds the index with `create_vector_index` after the load, searches, and closes. Every setting is the wheel's default except dimensions, `id_property`, and `distance_function`. So the index is the Python default (INT8 quantization, hierarchy on, graph built at once), not the SQL `CREATE INDEX` default.

| unit | vectors | data | distance |
|---|---|---|---|
| vec128 | 100,000 x 128-d | first rows of SIFT1M | Euclidean |
| vec768 | 100,000 x 768-d | seeded clustered mixture (seed 20261026) | cosine |
| vec1536 | 100,000 x 1536-d | seeded clustered mixture (seed 20261026) | cosine |
| vec128m | 1,000,000 x 128-d | first rows of SIFT1M | Euclidean |

The mixture has 256 unit cluster centres, a 12-dimensional latent subspace, and a little isotropic noise, with rows normalised to unit length. I chose it for structure, so that recall means something, and I did not tune it against a result. The two SIFT files are pinned by sha256. Data and queries are identical on every arm.

After the build, each run answers 250 untimed warm-up queries per mode, then four timed blocks of 2,000 queries each, one query at a time, k = 10, the same queries in every block:

| mode | call |
|---|---|
| fn_def | `find_nearest(q, 10)` |
| fn_safe | `find_nearest(q, 10, ef_search=100)` |
| sql_def | `SELECT record.id AS id, distance FROM (SELECT expand(vectorNeighbors('Doc[vec]', ?, 10)))` and `to_list()` |
| sql_safe | the same with 100 as the fourth argument of `vectorNeighbors` |

The deciding figures of every unit are `build_s` (the wall time of `create_vector_index`) and the p50 of the four modes. The reported figures are the p99 and the throughput of each mode, `vec_load_s`, the peak memory after the build and at the end, the price of the safe beam inside a wheel, and recall at k = 10 against exact answers (300 queries, numpy brute force).

**Verdict.** Per figure, the median of the per-round ratios native / JVM with a 95% bootstrap interval (10,000 resamples, seed 1). For time and memory, below 1.00 the native wheel is faster or smaller. For throughput, above 1.00 the native wheel is faster. The value of a round is that of its one process per arm.

| verdict | condition |
|---|---|
| no difference | the interval lies inside [0.97, 1.03] |
| not resolved | the interval contains 1.00 and leaves that band |
| native faster (smaller) | the upper end is below 1.00 |
| JVM faster (smaller) | the lower end is above 1.00 |

A p99, a throughput, or a memory figure is read only when its interval is at most 0.25 times its median wide, else I call it inconclusive. Recall is reported per arm, with the native minus JVM difference, and flagged above 0.01. It is never a ratio.

**The build gap.** At vec128, `build_s` native / JVM with the interval inside [0.97, 1.03] or containing 1.00 means the gap is closed. A lower end above 1.00 (and not inside the band) means it persists and the JVM wheel builds faster. An upper end below 1.00 means it is reversed.

**The safe beam.** Per wheel and unit, I call the safe beam recommended when the median recall of the safe mode minus the default mode is at least 0.02. Its price is the median of the per-round ratio safe p50 / default p50 inside that wheel, with the minimum and the maximum. The recall gain is a statement about the engine and the cost is a statement about the call. Neither is a speed claim between wheels.

**Rerun on the same wheels, with the amended interference rule and turbo off (2026-12-06).** The first full run of this study (kit `3a0d2454df328dfc4834c2791057145b6b51d3fc84d774e7cb7760f1f2503b29`, run `main-n1`) could not be read: the strict rule above dropped every pair for other benchmark load on cores outside the arm's own, so every gating figure came out WEAK with no clean pair. This run uses the same units, sizes, thresholds, and `26.12.1.dev2` wheels, in a new kit with the checksum `@KIT@`, on the compare lane compare3 (cores 8 and 9). Two things differ. One case of the interference rule changes (humem-ops#767): load pinned wholly inside the cores of another accepted compare lane no longer drops a pair, and the scorer prints which rounds had it. Load on any other cores still drops the pair. The A/A control of each unit runs beside the same neighbour and still decides whether a figure is read. Also, the laptop now runs with turbo off, so every time is longer than in the first run, and absolute times of the two runs are not compared. The first run's outputs are kept and not rescored.

<details>
<summary>Pins, validity, throttle rule, repetitions, and limits</summary>

**Pins.**

| What | Pin |
|---|---|
| native wheel, linux x86_64 | sha256 `@NATIVE_SHA@` |
| JVM wheel, linux x86_64 | sha256 `@JVM_SHA@` |
| bindings commit | `@COMMIT@` |
| engine | @VERSION@, one engine version and build commit in every run |
| Python | 3.12, JPype1 1.7.1 (JVM arm only), numpy 2.5.4 |
| settings | every setting is the wheel's default (see above). Heap: the JVM wheel's default (half of the physical memory); the native wheel gets the equal `-Xmx`, which is its default written out |
| data | the SIFT files `sift_train.npy` and `sift_test.npy` of SIFT1M, checked against their sha256 before the first run |
| host | my laptop (Core Ultra X9 388H, Linux), two pinned E cores, turbo off, `powersave` governor, editor, browser, and agent sessions held on other cores. The figures are relative only |
| kit | the checksum file of the scripts has sha256 `@KIT@` |

**Validity, checked before any verdict.** A unit is INVALID when a run did not use the wheel of its arm, a wheel version, commit, engine version, or engine build commit differs from the pins or between runs, the runs of one wheel did not all get the same maximum heap, or the throttle counters cannot be read. A run counts only when the count of vectors is right, the stored vector of the middle id equals the generated one, every query returned exactly 10 hits, and the recall of both safe modes is at least 0.30 (a plumbing check: unrelated answers give about 0). A run that fails is left out and listed; a unit stops after a failed run in its first round, or after 3 failed runs in a row. A gating figure is INVALID when the A/A control has fewer than 10 clean pairs, when a difference is claimed while the A/A interval neither contains 1.00 nor lies inside [0.97, 1.03] and the interval of B against A does not lie wholly outside [0.90, 1.10], or when another timed job overlapped. It is WEAK with fewer than 10 clean pairs, or with an interval wider than 0.10 times its median. INVALID and WEAK report no result.

**Throttle and interference rule.** A run starts when the package is at most 70 C (after the first run of a round also at most 2 C above that run's start), after at most 180 s of waiting. A pair is dropped when the two arms' throttled share of the timed window (core throttle time of the two cores) differs by more than 1 percentage point, when their start temperatures differ by more than 5 C, or when my interference sampler marked either one (more than half a core of other work on a group of cores, other benchmark work, a camera, or a suspend).

**Repetitions and stopping.** In a round, each unit runs the three arms once each, in an order rotated and reversed from round to round. Rounds 0 to 12 (round 0 is dropped), then 2 more for a unit that has a weak figure, at most up to round 20. No round starts that is not expected to end 15 minutes before the 11-hour time limit of a run. The study is split in two: `main` holds vec128, vec768, and vec1536 (at most 2 runs), and `big` holds vec128m (at most 3 runs, because one round of it is longer than the other three units together). A study that is not complete then goes on in the next run and nothing is read between the runs. After the last run the verdict is read from the finished rounds under the same rules. No round is added because a result looks close.

**Rehearsal.** All units run 2 rounds at one fiftieth of the sizes first (vec128m at 20,000 vectors, the others at 2,000). It checks the setup and is never read as a result. A unit whose rehearsal fails a check is not run.

**Reruns and changes.** A read verdict is final, including "not resolved". After WEAK or INVALID, one unchanged rerun replaces only the figures that reported nothing. A change of units, sizes, thresholds, or pins after a timed run is a new study with a new comment first. The final 26.12.1 wheels will be a new kit.

**Limits.**

- The default beam is the engine's own choice (`max(2k, 20)` from 10,000 vectors), so the safe beam is a second setting and not a tuned one.
- One size per dimension, plus the 1,000,000 x 128-d case. No quantizer other than the default, no filtered search, no concurrency, no inserts after the build.
- The databases are built in the run, in a fresh directory on a warm page cache.
- One laptop, relative figures only. Native against JVM compares two runtimes on one engine version.
- The other figures of the docs audit (the `float32` query buffer, `include_vector=False`, the agent write table, the Highway kernels, the AOT table) are not in this study.

</details>
