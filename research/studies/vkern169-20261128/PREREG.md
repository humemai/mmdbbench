<!-- REMOVE WHEN: humemai/tiervec#169 is closed. PRIVATE (this notes repository has no remote). Written 2026-11-28 KST before any run of this kit on the benchmark host. -->
# vkern169: what the fixed-order lane sum (tiervec#105) costs in speed

The rules that decide the result are sections 3 to 8. `PREREG-comment-169.md` is the same set without host names, paths, or private figures, and is what goes on tiervec#169.

## 1. Question

What does #105 cost in ns per call of `VKern.dot`, `VKern.l2`, and `VKern.dotQ8` at n = 768 and 128, and in the single-thread search p50 at the default `efSearch` (100), on JDK 21 and JDK 25? The result is one input of the decision in #169 (keep the sum, use a cheaper fixed order, or handle the one-ulp difference another way). The kit takes no decision.

## 2. Why the earlier run (tiervec-vkern-order-ab-20261112, before the merge) ended WEAK, and what changed

Read from its kept files (`mmdbbench/.notes/bench/repros/tiervec-vkern-order-ab-20261112/vkern-order-ab/`). Private figures.

- Its width limit was ABSOLUTE on the ratio B/A: wider than 0.04 on a gating kernel figure was WEAK. Two JDK 21 kernel figures had ratios near 3: dot768 2.848 [2.785, 2.990] and dotQ8 768 3.354 [3.293, 3.365]. Their widths are 0.205 and 0.072, which as a share of the ratio is about 7 and 2 percent. An absolute limit gets stricter as the ratio moves away from 1: at a ratio of 3 it asked for about 1.3 percent. dotQ8 768 would have passed a 4 percent relative limit.
- dot768 was also really noisy, and the noise was between JVMs, not inside one. The first and second half of a run's 21 timed blocks agreed to 0.1 percent in the median (4.6 percent at the 95th percentile over all cells), while runs of the SAME arm took separate levels (JDK 21 arm A dot768 from 53 to 63 ns, the A/A ratio of single rounds from 0.90 to 1.12; B levels near 28 and 38 ns on dot128). Something fixed per JVM decides the level; the address alignment of the arrays and the compile outcome are the candidates, and the data does not separate them.
- It ran one JVM per arm per round and took the MEDIAN of the round ratios. With values in a few separate levels a median jumps between levels, so its interval stays wide.
- More rounds did not help: it ran to its cap (22 clean pairs).

| Change | Answers |
| --- | --- |
| width is the upper end divided by the lower end | the scale dependence |
| every 4-byte alignment of both arguments is used inside each JVM | alignment as a per-JVM level |
| 6 JVMs per arm per round for the kernels (one per order of the three arms), 2 for the search | per-JVM levels average out inside a round |
| geometric mean of the round ratios, not the median | a median on separate levels |
| 24 planned rounds, at least 20 clean | precision, with room for throttled rounds |
| the width decides only where the conclusion depends on it (section 5) | a large effect is not rejected for imprecision that changes nothing |

Sizing (`sizing.py`, output `sizing.out.txt`): 1,000 simulated studies that resample the earlier run's per-JVM values (no alignment averaging, so pessimistic), 24 rounds, 5 JVMs per arm per round for kernels and 2 for search, true ratio set to the margin, 300 bootstrap resamples each. Median hi/lo was 1.004 to 1.047 by figure; the 99th percentile at most 1.065. The A/A estimate left [0.97, 1.03] in 0.3 percent of studies for one figure (JDK 25 l2 128) and never for the others. No figure was ever wider than 1.15. Wider than 1.05: one figure (JDK 21 dot128) in 35 percent of studies and one (JDK 25 l2 128) in 0.2 percent, which matters only if the interval contains 1.03. The kit runs 6 kernel JVMs, one more than simulated. The earlier run was on another CPU, so these are a guide, not a promise.

## 3. Pins and arms

| arm | code | role |
| --- | --- | --- |
| A | tiervec `cbc3be7ecee5560d2d79b2786fc9905f789217c3`, `src/main` (the parent of the merge of #105) | before |
| B | tiervec `9128fa7c66c388c296d93337ad673a9bffb6109c`, `src/main` (the merge of #105) | after |
| Z | A again, the same class directory, a separate JVM | A/A control |

Why the merge commit and not current main: between A and B only `VKern.java` differs under `src/main`, so a difference belongs to #105. Current main (`7320c0f` when this was written) differs from A in dozens of files under `src/main`, among them the graph index and the tiers. `VKern.java`, `VKernels.java`, `Kern.java`, `Kernels.java`, and `NKernels.java` are byte-identical in B and in current main, so the kernels measured are the ones main has.

- Sources: `src/before` and `src/after` are `git archive` of the two commits (`src/main`). `harness/` holds `KernMicro.java`, `SearchP50.java`, and `GraphT.java` (from `src/test` of A).
- One javac (Temurin `21.0.12+8-LTS`) compiles A, B, and the harness (once, against A) inside the job, untimed. Both JDKs run the same class files. The job refuses if the two source trees or the two class directories differ in anything but `VKern`.
- JDKs: Temurin `21.0.12+8-LTS` and `25.0.5+8-LTS`, both already on the host (`~/build-scratch/study-106-20261123/`).
- JVM flags, every arm and run: `-Xms1g -Xmx1g -XX:+AlwaysPreTouch --add-modules jdk.incubator.vector`, default collector and compiler.
- Host: the mini (i9-12900HK), turbo off, governor `powersave`, lane `compare1` (two performance cores, one thread each), claimed as `compute`. The Worker pins the unit; the job checks it.
- `SHA256SUMS` pins every file of the kit; the job refuses to start when one differs.

## 4. Workloads and figures

**Kernels** (`KernMicro`): per JVM, n = 768 and 128, the three kernels; the two argument offsets change with every call and cover every 4-byte alignment in 256 calls (for `dotQ8`, whose query starts at index 0, eight query copies at different addresses and 64 code offsets). Data is fixed (seeded) and small enough for the first-level cache; calls are independent of each other. Warm-up: 2,000 rotations of 1,024 calls per cell (about 2 million calls per kernel and length). Then 15 timed blocks per cell in rotation, 102,400 calls per block at 768 and 409,600 at 128. The value of a cell in a run is total timed nanoseconds divided by calls (so garbage collection inside the timed region counts).

**Search** (`SearchP50`): 20,000 vectors of dimension 128 from the generator of `GraphTest.bench` (seed 23, 100 clusters), cosine, default parameters (M 16, efConstruction 200, efSearch 100), built with one thread; 1,000 queries, k = 10; 10 warm-up passes, 10 timed passes; the value of a run is the p50 of the 10,000 timed searches in nanoseconds. Recall at 10 against an exact scan.

**Figures, 14, all gating:** per JDK, `dot768`, `l2768`, `dotq8768`, `dot128`, `l2128`, `dotq8128` (ns per call) and `search` (p50 ns). Information only, never deciding: p99, mean, build seconds, bytes allocated per kernel call, collections in the timed region, the median block value.

## 5. Rounds, estimator, and verdicts

**Rounds.** A round runs, for each JDK and each workload, one unit: 6 slots (kernels) or 2 slots (search), each slot one fresh JVM of A, B, and Z next to each other. The six orders of three arms are used in turn, so the six kernel slots of a round use each order once and the search uses each order 8 times over 24 rounds. The JDK order and the workload order alternate between rounds. A unit starts when the package is at most 70 C, after at most 180 s of waiting.

**Stopping.** Rounds 1 to 24. One more round at a time only while a figure has fewer than 20 clean rounds, up to round 28. No round is added for any other reason. No new unit starts after 11.5 h of one launch (the lane's limit is 14 h).

**Clean.** A round counts for a figure when every run of that unit (JDK and workload) finished, passed its checks, and had core throttle time (the two lane cores, summed) and package throttle time each at most 1 percent of its wall time, both readable.

**Estimate.** An arm's value in a round is the geometric mean of its runs in the unit. The ratio of a round is B divided by A (above 1 means the fixed order is slower). The estimate is the geometric mean of the ratios over the clean rounds, with a 95 percent percentile bootstrap interval over rounds (10,000 resamples, seed 1). The A/A estimate is the same with Z for B. No correction for 14 figures.

**Verdict of a figure**, applied in this order:

1. INVALID: the A/A estimate is outside [0.97, 1.03]; for `search` also when the recall ratio B/A or Z/A (geometric mean over clean rounds) is outside [0.995, 1.005].
2. WEAK: fewer than 20 clean rounds; or the interval's upper end divided by its lower end is above 1.15; or the interval contains 1.03 and that quotient is above 1.05.
3. COST: the lower end is above 1.03.
4. WITHIN: the upper end is at most 1.03 (when it is below 1, the table also says faster).
5. AT THE MARGIN: otherwise (the interval contains 1.03 and is narrow).

**The limits, and why.**

| Limit | Why |
| --- | --- |
| margin 3 percent | the no-harm margin of my registrations for a change made for correctness, the one the earlier run used; not moved after seeing that run |
| A/A in [0.97, 1.03] | if the same code against itself moves by more than the margin, the figure cannot decide at that margin |
| width as upper over lower | the same relative demand at every ratio |
| 1.15 anywhere | away from the margin the interval only has to size the cost: about plus or minus 7 percent separates a cost of a few percent from one of tens of percent |
| 1.05 when it contains 1.03 | near the margin a figure is reported as at the margin only if it is located to about plus or minus 2.5 percent; wider says nothing |
| 20 clean rounds (24 planned) | twice the 10 runs per arm my rule asks for effects below 1.3x; 4 rounds of room |
| recall in [0.995, 1.005] | the change moves rounding only; another recall means the latencies compare different searches |
| throttle 1 percent | the rule of the other kits on this host |

## 6. Validity of the job

The job stops at once (exit 4, nothing reported) when a run fails a harness check: no `END ok`; another `VKern.class` than the arm's; another JDK version; not on exactly the lane's cores; not 8 float lanes; the Vector API kernels not in use; a missing cell; another `efSearch` than 100 or other sizes than registered; or arm B returning different result bits at the first calls, after the warm-up, and after the timed blocks. It refuses to start (exit 2 or 5) on a wrong sum, lane, core set, turbo, governor, JDK, or source difference. A halted job resumes: finished units are kept, an unfinished unit runs again from its start.

## 7. Smoke

`OUT=smoke`: one round with one slot per unit, full settings per run. It prints which runs passed their checks and whether they were clean, and the wall time per unit. It prints no figure and is never read as a result; its raw files are not read for figures. The study is queued only if the smoke has no failed run.

## 8. Reruns, changes, reporting

- The study passes #169's first condition (a valid paired A/B) when all 14 figures are read (COST, WITHIN, or AT THE MARGIN).
- A figure that is INVALID or WEAK reports no ratio. If the first run leaves any such figure, the whole study runs once more, unchanged (`OUT=main-r2`), and the second run is the one reported, for all 14 figures. A figure unread in the second run stays unreported. No rerun otherwise.
- Any change of arms, workloads, settings, limits, or pins after a timed run is a new study with a new section written first.
- Every number posted is printed by `report.py` from the result files. Intervals, never a single percentage. Unread runs stay on disk with their reason.

## 9. Limits

One x86-64 machine (8 float lanes, AVX2), turbo off, two cores per JVM; JVM only (a native image uses `NKernels`, which #105 did not change). The kernel calls are independent and in cache. The search is one synthetic set of 20,000 vectors at dimension 128, single thread; no search at 768 dimensions, no SQ8 search (so `dotQ8` is measured only as a kernel), no concurrent search. Nothing is said about aarch64, 16 float lanes, or other JDKs.

## 10. State

Prepared 2026-11-28 KST. Nothing queued, nothing run on the host, nothing timed. The kit is not on the host yet. Rules posted before any run: tiervec#169 comment 7224291468 (2026-11-27T17:20:11Z; the posted text equals `PREREG-comment-169.md`).

**Checks done on the laptop** (nothing timed, no figure read):

- `bash -n` on the shell files, `compile()` and pyflakes on `report.py` and `study.py`.
- Stand-in dry runs of `run_ab.sh` (`VK_DRYRUN=1`, no JVM): smoke and a clean study pass (exit 0); injected cases give COST, AT THE MARGIN, INVALID by A/A and by recall (exit 2), WEAK by width and by throttling (exit 3), and a stop (exit 4) for a failed run, a wrong class, changed bits in arm B, wrong cores, and a wrong class in the smoke. A resumed job reran only the unit without a marker. Each arm order occurred equally often per JDK and workload.
- `compile.sh` and the harness at tiny sizes through `tools/quiet_build.sh` (cores 12 to 15), JDK 21.0.12 and 25.0.5: A and B differ in `VKern.class` only; the two `VKern.class` hashes (`57b7df3f…`, `4e17aec1…`) equal those of the earlier run, so the kernel bytes are the same as then; every run passed `report.check`; at these sizes arm A on JDK 25 changed result bits in some cells and arm B in none; the check of the class hash caught the class of the other arm.

**Not tested:** `run_ab.sh`'s host checks (lane, turbo, governor, JDK paths), the throttle and temperature files of the host, and the full-size run times. The smoke on the host covers them.

**Estimate** (not measured): smoke about 0.1 h. Study about 3 h for 24 rounds (2.5 to 4.5 h), from about 6 s per kernel JVM and 18 s per search JVM, scaled from the earlier run's times on a faster clock; at 28 rounds about 3.5 h. No new unit after 11.5 h.

**Queue** (Tower, `host=mini`, `lane=compare1`, `cell_class=compute`, `memory_gb=4`, issue `humemai/tiervec#169`): `smoke` first, then `main` with `after` the smoke. Copy first: `rsync -a vkern169-20261128 mini:humem-drill/repros/`. Queue it only when no other timed job is wanted beside it; it shares lane `compare1` with `ins16-20261127` and `jvh121-20261125`, whose registrations ask for no other lane job beside them, so never queue it into another lane while they run.
