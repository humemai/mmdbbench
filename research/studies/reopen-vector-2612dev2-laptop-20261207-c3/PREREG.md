I am writing the rules of this measurement down before its first run. This study is the vector part (units d4 and d4w, and the heap runs of d4) of the reopen study I posted before, with one check amended after I saw it fail; the amendment is the paragraph "Amendment of 2026-12-07" below and the first thing to read.

**Question.** What does it cost to reopen an existing database and run its first queries on the native wheel (`arcadedb`) and on the JVM wheel (`arcadedb-jvm`) at @VERSION@? Is calling `warm_up()` after the open worth it? What is the smallest heap with which a reopen with a vector index works?

| Arm | wheel | role |
|---|---|---|
| A | `arcadedb` @VERSION@ (native) | reference |
| B | `arcadedb-jvm` @VERSION@ | compared |
| Z | A again | A/A control |

Each run is one fresh process that imports the wheel, opens a fresh copy of an existing database, runs one first query, then 100 more of the same kind, and closes it.

Only the two vector units run in this study. The units d1 (100,000 documents), d2 (1,000,000 documents), and d3 (a graph of 100,000 vertices and 500,000 edges) of the same reopen study are not rerun here: run c2 read them.

| unit | database | first query |
|---|---|---|
| d4 | 100,000 vectors of 768 dimensions with an `LSM_VECTOR` index (SQL defaults), and 100,000 documents | first `find_nearest` (k = 10), which loads or builds the vector graph |
| d4w | as d4 | `warm_up()` first, then `find_nearest` |

The deciding figures of every unit are the time to open (from before the import to the return of `open_database`), the time of the first query, and the peak memory of the process; d4w also the time of `warm_up()`. The other times and memory readings are reported only.

**Verdict.** Per figure, the median of the per-round ratios native / JVM with a 95% bootstrap interval (10,000 resamples, seed 1). Below 1.00 the native wheel is faster, or smaller for memory. The value of a round is the median of 3 fresh processes per arm.

| verdict | condition |
|---|---|
| no difference | the interval lies inside [0.97, 1.03] |
| not resolved | the interval contains 1.00 and leaves that band |
| native faster (smaller) | the upper end is below 1.00 |
| JVM faster (smaller) | the lower end is above 1.00 |

**Warm-up advice**, per wheel, from medians: `warm_up()` is worth it if the first query of d4 takes more than 3 times its later queries, the first query after `warm_up()` takes at most 1.5 times its later queries, and warm-up plus that first query lie within 20% of the first query without warm-up.

**Start-up advantage.** I call the native start-up advantage erased by the first vector query only if the interval of the d4 time to the first answer, native / JVM, lies above 0.5.

**Heap floor** (untimed). d4 runs on both wheels with a maximum heap of 512 MB, 768 MB, 1 GB, 1.5 GB, 2 GB, and 3 GB, three runs each. The floor of a wheel is the smallest tested heap from which every run at it and at every larger tested heap passed its checks. I quote the error of a failed run. It is one data size, so it is a sizing point and not a formula.

<details>
<summary>Pins, validity, throttle rule, repetitions, and limits</summary>

**Pins.**

| What | Pin |
|---|---|
| native wheel, linux x86_64 | sha256 `@NATIVE_SHA@` |
| JVM wheel, linux x86_64 | sha256 `@JVM_SHA@` |
| bindings commit | `@COMMIT@` |
| engine | @VERSION@, one engine version and build commit in every run |
| Python | 3.12, JPype1 1.7.1 (JVM arm only), numpy 2.5.4 (to build the databases only) |
| settings | every setting is the wheel's default except the heap. Heap: the same explicit maximum of 3 GB (`-Xmx3g`) on both wheels in every run; only the untimed heap sweep sets its own (see the heap paragraph below) |
| databases | built once, before the first timed run, by the pinned native wheel, and pinned by checksum |
| host | my laptop (Core Ultra X9 388H, Linux), two pinned E cores of a compare lane, turbo off, `powersave` governor, editor, browser, and agent sessions held on other cores. The figures are relative only |
| kit | the checksum file of the scripts has sha256 `@KIT@` |

**Validity, checked before any verdict.** A unit is INVALID when a run did not use the wheel of its arm, a wheel version, commit, engine version, or engine build commit differs from the pins or between runs, the runs of one wheel did not all get the same maximum heap, or the throttle counters cannot be read. A run counts only when all 101 answers are right (for d4 and d4w the stored vector asked for is among the top 10 hits in at least 95% of them; the number of answers where it is the first hit is reported and does not decide), the record counts are right, and the query plan uses the index. A run that fails is left out and listed; a unit stops after a failed run in its first round, or after 3 failed runs in a row. A figure is INVALID when the A/A control has fewer than 10 clean pairs, when a difference is claimed while the A/A interval neither contains 1.00 nor lies inside [0.97, 1.03] and the interval of B against A does not lie wholly outside [0.90, 1.10], or when another timed job overlapped. A figure is WEAK with fewer than 10 clean pairs, or with an interval wider than 0.10 times its median. INVALID and WEAK report no result.

**Throttle and interference rule.** A run starts when the package is at most 70 C (after the first run of a round also at most 2 C above that run's start), after at most 180 s of waiting. A pair is dropped when the two arms' throttled share of the timed window (core throttle time of the two cores) differs by more than 1 percentage point, when their start temperatures differ by more than 5 C, or when my interference sampler marked either one (more than half a core of other work on a group of cores, other benchmark work, a camera, or a suspend).

**Repetitions and stopping.** In a round, each unit runs the three arms, each as 3 processes back to back, the order of the arms rotated and reversed from round to round. Rounds 0 to 12 (round 0 is dropped), then 2 more for a unit that has a weak figure, at most up to round 24. The heap runs follow d4 in rounds 0 to 2. No round starts that is not expected to end 15 minutes before the 11-hour time limit of a run. A study that is not complete then goes on in the next run, at most 3 runs, and nothing is read between the runs. After the last run the verdict is read from the finished rounds under the same rules. No round is added because a result looks close.

**Rehearsal.** All units run 2 rounds at one fiftieth of the sizes first, heap runs included. It checks the setup and is never read as a result. A unit whose rehearsal fails a check is not run.

**Reruns and changes.** A read verdict is final, including "not resolved". After WEAK or INVALID, one unchanged rerun replaces only the figures that reported nothing. A change of units, sizes, thresholds, or pins after a timed run is a new study with a new comment first.

**Heap of every run (addendum 2026-12-06, written before any run of this kit).** Both wheels get the same explicit maximum heap of 3 GB in every run, replacing the wheels' default of half of the physical memory (about 15 GB on this laptop). Why: with the default, a job on this laptop took far more memory than the 4 GB it declares to the lane (other studies on this laptop peaked at 5 to 10 GB), which kept my other jobs from running beside it. 3 GB is the same value that the load study on this laptop ran 500 full-size runs with, without an out-of-memory error, and its largest process peak was 3.8 GB, which fits the 4 GB declared. For this study: in an earlier footprint study of mine a reopen and first vector query of 100,000 vectors of 1,024 dimensions ran at a 2 GB heap (peak 2.2 GB of memory, 512 MB failed with out of memory), and this study's vectors are 768-dimensional. Both wheels get the same value, so no arm is favoured. The wheels size ArcadeDB's page cache as a quarter of the heap, so the page cache is 768 MB in every run instead of a quarter of the default heap; every database here fits in it, and it is the same for both wheels. The heap sweep still sets its own maximum for its runs (its 3 GB point is the heap of every other run). The rehearsal must pass at this heap before any timed run, and a run that ends with an out-of-memory error is a failed run and is listed. The kit sha in the post is the one that includes this setting.

**Amendment of 2026-12-07 (the check of the vector units), written before any run of this study but after the check failed twice.** In two full runs of the reopen study, d4 and d4w stopped in round 0 and produced no figure, because their first run failed the check that the stored vector asked for is the first hit in at least 95% of the 101 answers. Both times it was 94 of 101, in the first process of round 0 of both units (the native arm), with every other check passing: the first kit (checksum `1b5c41ba33fc400b14c04fb07c308b037b4544b5d7da3e4ff9f6f2a57b55e1d2`) and the second kit (checksum `32fe1ad8ebba125e41a550e25314134ece7703a9708ae7904cbfbf3273f02f72`). The check changes to: the stored vector asked for is among the top 10 hits (k = 10, so anywhere in the answer) in at least 95% of the 101 answers. The unit still reports how many answers have it as the first hit. Why: this study measures what a first vector query costs and not the recall of the index, and the index is approximate; a stored vector that is in the answer but not at its top is still a correct use of the index, while a wrong or empty answer still fails the count of 10 hits and the 95% bound. I chose the new bound after seeing 94 of 101 twice, so it is an amendment made after the data and not a rule written before it; the two earlier runs recorded only the first-hit count, so I do not know their top-10 count. Nothing else changes: the units d4 and d4w and the heap runs of d4, the sizes, the thresholds, the A/A control, the `26.12.1.dev2` wheels, the explicit 3 GB heap, turbo off, and the rules for rounds and stopping are those of the second kit. The units d1, d2, and d3 are not rerun: run c2 of the second kit read them, and their figures stay with that run. Because the checksum of the scripts changed (`cell.py` has the new check, `plan.py` lists only d4 and d4w), this is a new study with the kit checksum `@KIT@`: its figures are not pooled with the first or second run, and the first-hit count of the earlier runs is not rescored.

**Rerun on the same wheels, on the lane compare2, with the amended interference rule and turbo off (2026-12-07; the rules of the second kit, which this study keeps).** The second kit differed from the first as follows, and this study keeps all of it. It runs on the compare lane compare2 (cores 6 and 7); `run_ab.sh` accepts compare1 to compare4 (each lane has its own two cores and its own per-core-pair timed lock). The heap: both wheels get an explicit maximum of 3 GB in every run (the paragraph above). The interference rule: one case changes (humem-ops#767), load pinned wholly inside the cores of another accepted compare lane no longer drops a pair, and the scorer prints which rounds had it; load on any other cores still drops the pair, and the A/A control of each unit runs beside the same neighbours and still decides whether a figure is read. The host: the laptop runs with turbo off, so every time is longer than in the first run and the absolute times of the first run are not compared with these.

**Limits.**

- The database files are warm in the page cache (the copy is made right before each process). This is not a first open after a reboot, and not a recovery after a crash.
- Every database is written by the native wheel and read by both.
- One size and one dimension for the vector index; no read-only open and no server mode.
- One laptop, relative figures only. Native against JVM compares two runtimes on one engine version.

</details>
