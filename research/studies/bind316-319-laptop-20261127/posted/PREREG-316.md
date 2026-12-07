I am writing the rules of this measurement down before its first run.

**Question.** On the current native wheel, does `insert_arrow` of a table with one `date32` column cost more than the same table with that column as a plain number? This is the run that is still open on this issue.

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

The date case counts as within the numeric case only if both figures are WITHIN. COSTS MORE leaves the issue open until the gap is explained. Peak RSS and `RssAnon` are information only.

<details>
<summary>Pins, validity, throttle rule, repetitions, and limits</summary>

**Pins.**

| What | Pin |
|---|---|
| wheel, every arm | `arcadedb` (native), linux x86_64, from CI run `45905152816` of `main` at `f257597`, sha256 `dab39a260d90646a6e58e831898a3f36e8d074d2927e2fabad68c03ee779c4c1` |
| engine | 26.11.1 |
| Python | 3.12, numpy 2.5.4, pyarrow 26.0.0 |
| heap | `-Xmx` at half of the physical memory, the same in every arm |
| host | my laptop (Core Ultra X9 388H, Linux), two pinned E cores, turbo on, `powersave` governor, editor, browser, and agent sessions held on other cores. The figures are relative only |
| kit | the checksum file of the scripts has sha256 `4ea8a39ee0ca6ec6f5ca33eb938dc9cc1e9ba94347f24b4cbc7efceaca34ccdf` |

**Validity, checked before any verdict.** The unit is INVALID when a cell did not load through the columnar entry or did not have the column type of its arm (an untimed probe in every process), the engine differs between cells, the stored data differ from the generator (row count, sums, and counts per value of the string and date columns), or another timed job overlapped. A figure is INVALID when its A/A interval neither contains 1.00 nor lies inside [0.97, 1.03]. A figure is WEAK with fewer than 10 clean pairs for B/A or Z/A, or with an interval wider than 0.10 (above a median of 1.00: wider than a tenth of the median). INVALID and WEAK report no result.

**Throttle and interference rule.** A run starts when the package is at most 70 C (after the first run of a round also at most 2 C above that run's start), after at most 180 s of waiting. A pair is dropped when the two runs' throttled share of the timed window (core throttle time of the two cores) differs by more than 1 percentage point, when their start temperatures differ by more than 5 C, or when my interference sampler marked either run (more than half a core of other work on a group of cores, other benchmark work, a camera, or a suspend).

**Repetitions and stopping.** The arms run back to back in each round, the order rotated and reversed from round to round. Rounds 0 to 12 (round 0 is dropped), then 2 more while a figure is WEAK, at most 19 rounds. No round starts that is not expected to end by 06:50 KST, and the verdict is then read from the finished rounds under the same rules. No round is added because a result looks close.

**Rehearsal.** One run of every arm in 2 rounds at 5,000 rows comes first. It checks the setup and is never read as a result. The study runs only if it passes the checks.

**Reruns and changes.** A GRAY is final. After INVALID or WEAK, one unchanged rerun replaces the figures that reported nothing. A change of arms, sizes, thresholds, or pins after a timed run is a new study with a new comment first.

**Limits.** One table shape, one host, the native wheel only. Timestamp, decimal, and binary columns are not in this run. It compares two column types in one build, not the build before the change.

</details>
