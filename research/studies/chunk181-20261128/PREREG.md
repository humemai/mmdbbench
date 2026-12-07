<!-- REMOVE WHEN: humemai/tiervec#181 is closed. PRIVATE (this notes repository has no remote). Written 2026-11-28 KST before any run of this kit on the benchmark host. -->
# chunk181: graph chunks of 64 slots against 1,024 (tiervec#181)

The rules that decide the result are sections 3 to 8. `PREREG-comment-181.md` is the same set without host names, paths, or private figures, and is what goes on tiervec#181.

## 1. Question

What do graph chunks of 64 slots cost against 1,024 (`CHUNK_SHIFT` 6 against 10, idea S3 of `docs/SCREEN-IDEAS.md`) in the write and in the single-thread search of the live graph `GraphIndex` at 10,000 and 100,000 rows, on JDK 21 and JDK 25? This is the timed condition of #181 ("shows no cost I am not willing to pay, or picks another chunk size that does"). Section 8 says how the result decides it. The library tests of #181 are a separate condition and not part of this kit.

## 2. What it takes from the #169 kit (vkern169), and what differs

The earlier study of #169 ended WEAK because its width limit was absolute on a ratio (stricter the further the ratio is from 1), and because it ran one JVM per arm per round and took the median of values that sit in a few separate levels per JVM (`../vkern169-20261128/PREREG.md`, section 2). This kit keeps what answered that: the width is the upper end divided by the lower end; the geometric mean of the round ratios; planned rounds with a floor of clean rounds; and the width decides only where the conclusion depends on it. It also keeps the A/A arm, the six arm orders in turn, the throttle rule, the temperature gate, and a smoke that prints no figure. At 100,000 rows it runs one JVM per arm per round, as a run there takes minutes; section 5 says what that costs.

| Difference from vkern169 | Why |
| --- | --- |
| no recall band; every run of one JDK and size must give the same answers bit for bit, arms included | the chunk size changes where nodes are stored, not what the graph is (the screen showed equal recall and distance counts); equal answers are the stricter check |
| exit codes 3 (WEAK) and 6 (INVALID), declared in `END_CODES` | the Tower then shows a study that ran and was read as done; 2 stays a refusal |
| a launch that the deadline stops before the planned rounds are done prints no figure and can be continued | the run times are not measured, and continuing must not depend on a value |
| `study.py`, `report.py`, `compile.sh`, `run_ab.sh`, `sizing.py`, `Common.java` are shared with `snap163-20261128` (byte-identical); what differs is in `spec.py`, `config.env`, the harness class, and `src` | one engine, tested twice |

## 3. Pins and arms

| arm | code | role |
| --- | --- | --- |
| A | tiervec `9754ef8a79672a3fa3df8f826a6d39033cd40c1e`, `src/main` (`CHUNK_SHIFT` 10, 1,024 slots) | now |
| B | tiervec `570cfcc3e692c22ce1d376dc2217d9e580f933aa`, `src/main` (`CHUNK_SHIFT` 6, 64 slots) | the change |
| Z | A again, the same class directory, a separate JVM | A/A control |

- These are the two commits the screen ran for S3. B is a child of A, and they differ in one line of `GraphIndex.java`; the job refuses any other set of differing files. Only `GraphIndex.class` and `GraphIndex$Chunk.class` differ after compiling. `GraphIndex.java` and the kernels of A are byte-identical in `main` at `eec68b4`, so the graph measured is the one `main` has.
- `src/A` and `src/B` are `git archive` of the two commits (`src/main`). `harness/` holds `GraphSize.java` and `Common.java`. One javac (Temurin `21.0.12+8-LTS`) compiles A, B, and the harness inside the job, untimed. The harness is compiled against both arms and must give the same bytes. Both JDKs run the same class files.
- JDKs: Temurin `21.0.12+8-LTS` and `25.0.5+8-LTS`, both already on the host (`~/build-scratch/study-106-20261123/`). Both, because the change moves where memory is allocated, and the collector and the compiler of the two versions may treat that differently.
- JVM flags, every arm and run: `-Xms4g -Xmx4g -XX:+AlwaysPreTouch --add-modules jdk.incubator.vector`, default collector (checked to be G1) and compiler.
- Host: the mini (i9-12900HK), turbo off, governor `powersave`, lane `compare1` (two performance cores, one thread each), claimed as `bw_heavy`: 100,000 vectors of dimension 768 are about 300 MB, far more than the shared cache, so the figures are memory-bound. The mini's record admits that class in `compare1` only, and it holds for memory-bound figures beside compute neighbours only: no memory-heavy or disk-heavy job should run beside it.
- `SHA256SUMS` pins every file of the kit; the job refuses to start when one differs.

## 4. Workloads and figures

Data: clustered synthetic vectors of dimension 768 (seed 23, 100 clusters, the generator of the tests with `StrictMath`), cosine, default parameters (M 16, efConstruction 200, efSearch 100, alpha 1.0), one thread. Dimension 768 is the one of the screen and of the memory figures of S3. At this dimension and heap, a 1,024-slot chunk holds a vector array of about 3 MB, which G1 allocates apart as a humongous object, and a 64-slot chunk one of about 196 KB, an ordinary allocation (read from the G1 defaults, not observed), so the write path differs most here.

| Size | Per JVM, in order |
| --- | --- |
| 10,000 rows | one warm-up build of 10,000 rows (not timed); 2 timed builds of 10,000 rows, each from an empty graph after a `System.gc()`; search on the second |
| 100,000 rows | one warm-up build of 10,000 rows (not timed); 1 timed build of 100,000 rows from an empty graph after a `System.gc()`; search on it |

- **Write** (ns per row): the time of the add loops of the timed builds divided by the rows added. It is the average cost of an add while a graph grows to that size, chunk allocations and collections included.
- **Search** (ns): 1,000 queries, `k` = 10, `ef` 100, no filter; 10 warm-up passes, then 10 timed passes; the p50 of the 10,000 timed searches.
- The chunk length of every run is read from the graph object, not from a compiled constant.

**Figures, 8, all deciding:** `write10k`, `search10k`, `write100k`, and `search100k` on each of the two JDKs. Information only, never deciding: bytes held per row, the add time over the last tenth of the rows, collections and their time during the builds, p99 and mean of the search.

## 5. Rounds, estimator, and verdicts

**Rounds.** A round runs, for each JDK and each size, one unit: 2 slots at 10,000 rows and 1 slot at 100,000, each slot one fresh JVM of A, B, and Z next to each other. The six orders of three arms are used in turn, so over 18 rounds each order occurs 6 times at 10,000 rows and 3 times at 100,000, per JDK. The JDK order alternates every round and the size order every second round. A unit starts when the package is at most 70 C, after at most 180 s of waiting.

**Stopping.** Rounds 1 to 18. One more round at a time only while a figure has fewer than 15 clean rounds, up to round 22. No round is added for any other reason. No new unit starts after 11.5 h of one launch (the lane's limit is 14 h).

**Clean.** A round counts for a figure when every run of that unit finished, passed its checks, and had core throttle time (the two lane cores, summed) and package throttle time each at most 1 percent of its wall time, both readable.

**Estimate.** An arm's value in a round is the geometric mean of its runs in the unit (one run at 100,000 rows). The ratio of a round is B divided by A (above 1 means 64 slots are slower). The estimate is the geometric mean of the ratios over the clean rounds, with a 95 percent percentile bootstrap interval over rounds (10,000 resamples, seed 1). The A/A estimate is the same with Z for B. No correction for 8 figures.

**Verdict of a figure**, applied in this order:

1. INVALID: the A/A estimate is outside [0.97, 1.03].
2. WEAK: fewer than 15 clean rounds; or the interval's upper end divided by its lower end is above 1.15; or the interval contains 1.03 and that quotient is above 1.05.
3. COST: the lower end is above 1.03.
4. WITHIN: the upper end is at most 1.03 (when it is below 1, the table also says faster).
5. AT THE MARGIN: otherwise (the interval contains 1.03 and is narrow).

**The limits, and why.**

| Limit | Why |
| --- | --- |
| margin 3 percent | the no-harm margin of my rule for a default adopted for a reason that is not speed, here lower memory: adopted when no deciding interval has its lower end above 1.03. At 10,000 rows (`a10k`) the screen shows only about 2 percent less memory with 64 slots, so a larger cost at that size or above would buy almost nothing |
| A/A in [0.97, 1.03] | if the same code against itself moves by more than the margin, the figure cannot decide at that margin |
| width as upper over lower | the same relative demand at every ratio |
| 1.15 anywhere | away from the margin the interval only has to size the cost |
| 1.05 when it contains 1.03 | near the margin a figure is reported as at the margin only if it is located to about plus or minus 2.5 percent |
| 15 clean rounds (18 planned) | one and a half times the 10 runs per arm my rule asks for effects below 1.3x; 3 rounds of room for throttled ones |
| throttle 1 percent | the rule of the other kits on this host |

**Sizing** (`sizing.py`, output `sizing.out.txt`; the spread of one JVM run around its arm is assumed, nothing is measured, and no run of this workload exists to take it from). Take 18 rounds, one run per arm per round, and all 8 figures like that. With a true ratio of 1.00, all 8 were read in 100.0 percent of the simulated studies at a spread of 1 and of 2 percent, 87.2 percent at 3 percent, and 13.1 percent at 4 percent; with a true ratio of 1.03 in 100.0, 73.4, and 0.6 percent at 2, 3, and 4 percent. Only the four figures at 100,000 rows have one run per arm, so a real study does better than this where the spreads are equal. It can still end WEAK if runs at 100,000 rows scatter by 3 percent or more. More rounds were not planned, because 18 already take about a night.

## 6. Validity of the job

The job stops at once (exit 4, nothing reported) when a run fails a harness check: no `END ok`; another key class (`GraphIndex$Chunk.class`) than its arm's; another JDK version; not on exactly the lane's cores; not 8 float lanes; the Vector API kernels or G1 not in use; another setting than registered; a graph that does not hold every row, has a tombstone, or has another chunk length than its arm's (1,024 or 64); answers that change inside a run; or answers that differ from the first run of the same JDK and size, whatever the arm. It refuses to start (exit 2 or 5) on a wrong sum, lane, core set, turbo, governor, JDK, source difference, or class difference. A run is stopped after 900 s at 10,000 rows and 2,400 s at 100,000 (a failed run). A halted job resumes: finished units are kept, an unfinished unit runs again from its start.

## 7. Smoke

`OUT=smoke`: one round with one run per arm and unit, full settings per run (so six builds of 100,000 rows). It prints which runs passed their checks and whether they were clean, and the wall time per unit (all arms together). It prints no figure and is never read as a result; its raw files are not read for figures. The study starts only after the smoke ends with exit 0. The wall times of the smoke only update the estimate of section 10; no rule depends on them.

## 8. The decision, reruns, changes, reporting

- The study is valid when all 8 figures are read (COST, WITHIN, or AT THE MARGIN).
- **Decision.** 64 slots passes the timed condition of #181 when no figure is COST. AT THE MARGIN passes: it is a no-harm result, never a speed claim. With any COST figure, 64 slots does not pass as it is; the intervals are reported, and another chunk size is a new study with its own rules.
- A figure that is INVALID or WEAK reports no ratio. If the first run leaves any such figure, the whole study runs once more, unchanged (`OUT=main-r2`), and the second run is the one reported and decides, for all 8 figures. If the second run still leaves a figure unread, a read COST figure still fails 64 slots; otherwise the condition stays open. No rerun otherwise.
- A launch that the deadline stops before the 18 planned rounds are done prints no figure (exit 7). It is continued with `OUT=main-cont` (or `main-r2-cont`), which keeps the finished units. A launch that ends with a verdict, or that stopped on a failed check, is not continued.
- Any change of arms, workloads, settings, limits, or pins after a timed run is a new study with a new section written first.
- Every number posted is printed by `report.py` from the result files. Intervals, never a single percentage. Unread runs stay on disk with their reason.

## 9. Limits

One x86-64 machine (8 float lanes, AVX2), turbo off, two cores per JVM; JVM only. Synthetic data of dimension 768 at 10,000 and 100,000 rows; other dimensions and sizes are not covered, and neither are the small collections where the memory is saved (they are not timed). Writes are single-thread adds into a growing graph: no replace, delete, or consolidation, no concurrent writers, no search while writing. One searching thread, no filter, no SQ8. The seals and merges of the tier build their graphs through `GraphIndex` (read from the code), so the write figure bears on them, but the tier is not measured. Recall is not computed: the answers are equal in both arms, so the recall is too.

## 10. State

Prepared 2026-11-28 KST. Nothing queued, nothing copied to the host, nothing timed. Rules posted before any run: see the line below.

POSTED: tiervec#181 comment 7226815283 (2026-11-27T19:43:53Z); the posted text equals `PREREG-comment-181.md`.

**Checks done on the laptop** (no time printed or read):

- `bash -n` on the shell files, `compile()` and pyflakes on `report.py`, `study.py`, `spec.py`, and `sizing.py`.
- Stand-in runs of `run_ab.sh` (`KIT_DRYRUN=1`, no JVM): smoke and a clean study pass (exit 0); injected cases give COST, AT THE MARGIN, INVALID by A/A (exit 6), WEAK by width and by throttling (exit 3), a stop (exit 4) for a failed run, a wrong key class (also in the smoke), differing answers, changed answers, wrong cores, wrong settings, and a wrong state; a deadline stop gives exit 7 and no figure, its continuation finishes, a second continuation and a wrong label are refused (exit 2). A resumed job reran only the unit without a marker. Each arm order occurred equally often per JDK and size.
- `compile.sh` with javac 21.0.12 (niced, cores 12 to 15), then A and B once with `-Dp.check=true` at reduced sizes (2,500 and 3,000 rows in place of 10,000 and 100,000, 500 warm-up rows, 100 queries, 512 MB heap) on JDK 21.0.12 and 25.0.5: chunk lengths 1,024 and 64, answers identical between A and B and between the two JDKs, no time printed.

**Not tested:** the full sizes (memory at 100,000 rows with 4 GB of heap included), `run_ab.sh`'s host checks (lane, turbo, governor, JDK paths), the throttle and temperature files of the host, a timed run of the harness, and the run times. The smoke on the host covers them.

**Estimate** (not measured, and the weakest number here): a JVM at 100,000 rows 2.5 to 6 minutes, nearly all of it the build (guessed from the build seconds of the public #106 files, which used several build threads on another machine); a JVM at 10,000 rows 0.5 to 1 minute. Smoke about 0.5 h (0.3 to 0.8 h). Study about 9 h for 18 rounds (6 to 14 h): above 11.5 h it takes a continuation; 22 rounds would add about a fifth.

**Queue** (Tower; `host=mini`, `lane=compare1`, `cell_class=bw_heavy`, `memory_gb=6`, issue `humemai/tiervec#181`): `smoke` first, then `main` with `after` = `chunk181-20261128@smoke`. Copy first: `rsync -a chunk181-20261128 mini:humem-drill/repros/`. Queue it only when no other memory-heavy or timed job is wanted beside it.
