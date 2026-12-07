I am writing the rules of these measurements down before their first run.

**Questions.** (1) With the write-ahead log on in both routes, how does a vertex load of the native wheel compare before and after #335? (2) What does a 1,000,000-row `insert_dataframe` vertex load take before and after, on both wheels? These are the two runs that are still open on this issue.

| Arm | native wheel | JVM wheel | route and write-ahead log |
|---|---|---|---|
| A | `arcadedb` 26.11.1 (PyPI) | `arcadedb-jvm` 26.11.1 (PyPI) | released route, `graph_batch`, with `use_wal=True` added to every call |
| B | CI build of `main` at `f257597` | `arcadedb-jvm` 26.11.1.post4 (PyPI) | columnar route, as shipped (log on, the database default) |
| Z | A again (A/A control) | A again | as A |

Engine 26.11.1 in every arm. For the JVM B arm I use the released post4 wheel, because the CI builds of `main` carry a newer engine.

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
<summary>Pins, validity, throttle rule, repetitions, and limits</summary>

**Pins.**

| What | Pin |
|---|---|
| A native | sha256 `3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54` |
| B native | linux x86_64 wheel of CI run `45905152816`, sha256 `dab39a260d90646a6e58e831898a3f36e8d074d2927e2fabad68c03ee779c4c1` |
| A JVM | sha256 `fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934` |
| B JVM | sha256 `f36c1af14778ceff8554134aec4329446b4cd925d59014292211ad4705e7dee5` |
| Python | 3.12, numpy 2.5.4, pyarrow 26.0.0, pandas 3.1.0, JPype1 1.7.1 |
| heap | native: `-Xmx` at half of the physical memory in every arm. JVM: the package default |
| log setting, JVM | `-Darcadedb.txWAL=true` in every arm |
| host | my laptop (Core Ultra X9 388H, Linux), two pinned E cores, turbo on, `powersave` governor, editor, browser, and agent sessions held on other cores. The figures are relative only |
| kit | the checksum file of the scripts has sha256 `4ea8a39ee0ca6ec6f5ca33eb938dc9cc1e9ba94347f24b4cbc7efceaca34ccdf` |

**Validity, checked before any verdict.** In every process an untimed load of 500 rows takes the same call and shows (a) the route: A and Z call `graph_batch` with `use_wal=True` and never the columnar entry, B calls the columnar entry and never `graph_batch`; and (b) the log: bytes are appended to the database's `*.wal` files in every arm, and in A and Z the same probe with `use_wal=False` appends at most a tenth as many. A unit is INVALID when one of these fails, the engine differs between cells, the stored data differ from the generator (row count, sums, counts per value, and single records read back), or another timed job overlapped. A figure is INVALID when its A/A interval neither contains 1.00 nor lies inside [0.97, 1.03]. A figure is WEAK with fewer than 10 clean pairs for B/A or Z/A, or with an interval wider than 0.10 (above a median of 1.00: wider than a tenth of the median). INVALID and WEAK report no result.

**Throttle and interference rule.** A run starts when the package is at most 70 C (after the first run of a round also at most 2 C above that run's start), after at most 180 s of waiting. A pair is dropped when the two runs' throttled share of the timed window (core throttle time of the two cores) differs by more than 1 percentage point, when their start temperatures differ by more than 5 C, or when my interference sampler marked either run (more than half a core of other work on a group of cores, other benchmark work, a camera, or a suspend).

**Repetitions and stopping.** Three units run one after the other: the three native 100,000-row loads (one process per arm), the native 1M load, and the JVM 1M load. The arms run back to back in each round, the order rotated and reversed from round to round. Rounds 0 to 12 (round 0 is dropped), then 2 more while a unit is WEAK, at most 19 rounds. No round starts that is not expected to end by 06:50 KST, and the verdict is then read from the finished rounds under the same rules. No round is added because a result looks close.

**Rehearsal.** Every unit runs 2 rounds at tiny sizes first. It checks the setup and is never read as a result. A unit whose rehearsal fails a check is not run.

**Reruns and changes.** A GRAY is final. After INVALID or WEAK, one unchanged rerun replaces the figures that reported nothing. A change of arms, sizes, thresholds, or pins after a timed run is a new study with a new comment first.

**Limits.**

- The log is on in both routes. I do not measure it off in both.
- The commit size stays as each route ships it: the released route commits through `GraphBatch`, the columnar route every 10,000 rows. So this compares the two routes as a user gets them with the log on, not the encoding alone.
- A native is the published 26.11.1 wheel and B a CI build. Two native builds of one commit have differed by about 32 percent on one operation (#404), so read a native ratio near 1.00 with care.
- JVM B is a release, so it also holds every other change made between 26.11.1 and post4.
- One host, relative figures only.

</details>
