# Tiervec three-way comparison, phase 1: rules T40 to T47 (pre-registered BEFORE the run)

Written 2026-11-08 22:31 KST (from `date`). Source: the reviewed DRAFT `research/tiervec-three-way-DRAFT-20261108.md`, with the seven decisions of the parent session of 2026-11-08 applied. Nothing in this section has run, no row tagged `own-vector-20261107-fix12tw` exists, and `PREREGISTRATION.md` is NOT edited by this file: the parent appends it after reading. Every figure and threshold below is computed by `research/tiervec-three-way-gen-20261108.py` from the existing rows and files (never typed), and the scorer `research/own-vector-three-way-20261108.py` implements T40 to T47 as written here (`--selftest`, `--check-wrapper`, `--crosscheck`). Files of the study: wrapper `repros/own-vector-20261107/three-way/run_three_way.sh`, test `three-way/test_three_way.sh`, scorer and generator above.

## Decisions applied (binding, from the parent session)

1. The tiervec arms run from the tiervec REPOSITORY at a pinned SHA through the pinned build (`src/harness/build-pinned.sh`, `run-pinned.sh`, `PINNED=<sha12>`), not from the harness copies. The jvector arm is `src/harness/JvectorIndex.java` (jvector 4.0.2) as in the draft, compiled into the SAME harness build, so both arms run in the same JVM harness. The SHA is `THREEWAY_SHA` or, by default, origin/main of the clone as it is when the wrapper starts (no fetch); it is recorded in `PINNED.txt`, in the log and in the `sources` column of every row (`tiervec@<40 hex>`).
2. Headline build profile E: layer 0 degree 32 and efConstruction 100, ArcadeDB's default and the setting that does not flatter tiervec (our default is 200). Profile T (efConstruction 200 at the same degree) is reported next to it and is not the headline.
3. Phase 1 only. There is NO ArcadeDB arm in this section: no `ArcadeIndex`, no real engine, no `AD-*` rows. `JV-*` is jvector standalone shaped like the engine (its parameters and lifecycle), not the engine, and every sentence that quotes a result calls it jvector, never ArcadeDB. A phase 2 with a real engine arm is a dated amendment after `ArcadeIndex` exists.
4. Untimed lane (cores 8 to 11), descriptive per DECISIONS #240: this is the screen. A timed A/B on cores 6 and 7 only follows if a 1.3x claim is to be quoted outside the notes.
5. Foreign-CPU bar: the busy share of cores 8 to 11 at most 0.05 over 3 s windows of `/proc/stat`, with the wait-for-quiet of the diag wrapper (up to 120 s before each JVM).
6. 5 fresh JVMs per arm and run kind, rep-major order (with rotation, see Protocol).
7. The existing `matched-*` suite groups' rows (`matched-jvector`, `matched-graph`) are used in no rule. Their numbers appear below only as the labelled, degree-mismatched columns `JV16-200` and `G32-100`.

## Premises checked against the files

1. Degree matching. Our layer 0 has `2 * M` neighbours (`GraphIndex.java`: `this.maxDeg0 = 2 * p.M()`) and jvector's `maxConn` is the layer 0 degree (`new GraphIndexBuilder(bsp, dim, maxConn, beamWidth, ...)`, no hierarchy). Our default `M=16` (degree 32) matches jvector `M=32` (degree 32, the ArcadeDB default `maxConnections` 32, `beamWidth` 100). `matched-jvector` builds jvector with `M=16` (degree 16) and `matched-graph` builds ours with `M=32` (degree 64): both are mismatched although the suite.sh comments call them matched. The pair of this study is tier `M=16` against jvector `M=32`, and the one remaining difference is efConstruction, which the two profiles close.
2. jvector arm. `JvectorIndex` keeps the engine's lifecycle (adds go to an exact-scanned delta, `build()` is a full rebuild) and the engine's build parameters (`M` 32, `beamWidth` 100, overflow 1.2, alpha 1.2, no hierarchy, one pool of cpus - 1 threads). Its `describe()` line goes to stderr; the wrapper saves it per run and the scorer checks it (T40).
3. No engine arm exists in the harness (decision 3).
4. Hardware: the laptop has no AVX-512 (`/proc/cpuinfo` flags: avx2 yes, any avx512 flag no; model Intel(R) Core(TM) Ultra X9 388H; cores 8 to 11 max 4000000 kHz, `thread_siblings_list` of cpu8 is `8`, no SMT siblings). Every JVM arm uses the 256-bit AVX2 species.
5. Source sets. The existing rows below were measured on the harness COPIES of the tiervec sources (`src/tier`, `src/graph`, `src/flat`), which differ from the repo (`diff` line counts against origin/main `981b0b7 2026-11-08 Filtered search: opt-in scan-first plan for a small allowed share (#57)`: TieredIndex 755, Kernels 121). New rows come from the repo at the pinned SHA. The state table is therefore context for the thresholds, not a baseline of any rule; the regression cell of the queue line `ownvec-pinned-build-test` (T17 cell (99750, 250) split beam at the pinned build against the harness-copy rows) is the check that the two source sets agree, and it is read before this study's result is interpreted.

## The question

Is tiervec at least as good as jvector standalone, per tier, on sift128 (n = 100000, 128 dims, L2) and dbpedia768 (n = 100000, 768 dims, cosine), fp32, k = 10? "Per tier" means the three states the tiered index is in: a sealed graph segment (T1), a split-beam layout of two segments (T2s) and a graph segment plus an exact tail (T1t). "At least as good" is defined by the rules, never by the word. Untimed lane, descriptive: a speed claim for the paper or an upstream post is a timed A/B later.

## State at registration (existing rows; n=1, one build per arm, cores 8 to 11, `cpus` 4; harness-copy sources; computed by the generator)

p50 and p99 at equal recall are linearly interpolated between the two neighbouring ef points of the arm's own sweep (the T17 arithmetic); `out` = the target is outside the arm's sweep. `T1-200`, `T2s-200`, `T1t-200` are the T17 rows of the layouts (n-m, m) = (100000, 0), split beam (98000, 2000) and 99500 plus an exact tail of 500; `G-200` is `--index graph` (the mutable graph); `JV-100` is jvector `M=32,beamWidth=100`; `JV16-200` and `G32-100` are the degree-mismatched rows of premise 1, shown and used in no rule.

| dataset | arm | recall ef50 | recall ef100 | p50 us at 0.95 | p99 us at 0.95 | p50 us at 0.99 | p99 us at 0.99 | build s | held MB | RSS MB after sweep | cpus |
|---|---|---|---|---|---|---|---|---|---|---|---|
| sift128 | T1-200 | 0.9832 | 0.996 | 76.8 | 110.6 | 143.0 | 181.1 | 11.2 | 61.8 | 451 | 4 |
| sift128 | T2s-200 | 0.9839 | 0.9958 | 82.7 | 116.0 | 150.4 | 193.8 | 11.0 | 61.7 | 467 | 4 |
| sift128 | T1t-200 | 0.9835 | 0.9959 | 90.9 | 121.2 | 158.1 | 201.1 | 11.1 | 62.2 | 452 | 4 |
| sift128 | G-200 | 0.9828 | 0.9967 | 88.8 | 118.9 | 166.8 | 214.9 | 27.9 | 70.9 | 338 | 4 |
| sift128 | JV-100 | 0.9916 | 0.9983 | 121.8 | 172.7 | 208.2 | 272.9 | 16.0 | 67.1 | 451 | 4 |
| sift128 | JV16-200 | 0.9634 | 0.9897 | 151.2 | 257.4 | 248.0 | 349.1 | 16.7 | 61.0 | 395 | 4 |
| sift128 | G32-100 | 0.9829 | 0.9968 | 96.3 | 140.0 | 183.0 | 255.6 | 16.6 | 70.6 | 329 | 4 |
| dbpedia768 | T1-200 | 0.9598 | 0.9843 | 378.3 | 501.3 | 1059.8 | 1322.8 | 53.1 | 307.5 | 1885 | 4 |
| dbpedia768 | T2s-200 | 0.9609 | 0.984 | 449.0 | 591.5 | 1159.6 | 1435.9 | 57.5 | 307.5 | 1970 | 4 |
| dbpedia768 | T1t-200 | 0.96 | 0.9853 | 420.9 | 557.4 | 1058.3 | 1315.9 | 52.5 | 310.3 | 1956 | 4 |
| dbpedia768 | G-200 | 0.9598 | 0.9841 | 400.6 | 523.9 | 1085.5 | 1337.3 | 148.6 | 317.3 | 935 | 4 |
| dbpedia768 | JV-100 | 0.9681 | 0.9868 | 505.1 | 741.0 | 1360.1 | 1815.7 | 59.7 | 311.3 | 1243 | 4 |
| dbpedia768 | JV16-200 | 0.9324 | 0.9671 | 517.5 | 716.9 | 1723.2 | 2327.1 | 50.1 | 305.2 | 1190 | 4 |
| dbpedia768 | G32-100 | 0.9772 | 0.9912 | 483.8 | 676.0 | 1089.3 | 1428.9 | 158.6 | 321.9 | 945 | 4 |

Ratios from the same rows (tiervec arm over the other arm; below 1 = tiervec faster at equal recall):

| dataset | recall | tiervec arm | p50 / JV-100 | p99 / JV-100 | p50 / JV16-200 (mismatched) | p50 / T1-200 (the layout cost, T17) |
|---|---|---|---|---|---|---|
| sift128 | 0.95 | T1-200 | 0.63 | 0.64 | 0.51 | 1.00 |
| sift128 | 0.95 | T2s-200 | 0.68 | 0.67 | 0.55 | 1.08 |
| sift128 | 0.95 | T1t-200 | 0.75 | 0.70 | 0.60 | 1.18 |
| sift128 | 0.99 | T1-200 | 0.69 | 0.66 | 0.58 | 1.00 |
| sift128 | 0.99 | T2s-200 | 0.72 | 0.71 | 0.61 | 1.05 |
| sift128 | 0.99 | T1t-200 | 0.76 | 0.74 | 0.64 | 1.11 |
| dbpedia768 | 0.95 | T1-200 | 0.75 | 0.68 | 0.73 | 1.00 |
| dbpedia768 | 0.95 | T2s-200 | 0.89 | 0.80 | 0.87 | 1.19 |
| dbpedia768 | 0.95 | T1t-200 | 0.83 | 0.75 | 0.81 | 1.11 |
| dbpedia768 | 0.99 | T1-200 | 0.78 | 0.73 | 0.62 | 1.00 |
| dbpedia768 | 0.99 | T2s-200 | 0.85 | 0.79 | 0.67 | 1.09 |
| dbpedia768 | 0.99 | T1t-200 | 0.78 | 0.72 | 0.61 | 1.00 |

The largest ratio of any tiervec tier over `JV-100` in p50 or p99, both datasets, both recalls: 0.89. Same-arm session-to-session spread: the ladder registration table of `PREREGISTRATION.md` has the `graph` arm at ef 50 with p50 125.4 us (sift128) and 452.7 us (dbpedia768); the T17 rows of the same arm and ef have 119.2 and 429.8; the ratios are 1.052 and 1.053, so the same arm moves about 5 percent between two sessions on this lane.

Mixed phase rows (500 turns, 1 insert then 4 queries per turn at ef 100, base 100000, the latest row per index; the `tier` row is the natural default policy, NOT the one-segment layout, so it is a reference for the insert path only; the insert p99 of the tier across the 16 long T18 rows is 6.7 to 23.6 us):

| dataset | index | q p50 us | q p99 us | insert p50 us | insert p99 us | fresh hit rate | row time |
|---|---|---|---|---|---|---|---|
| sift128 | jvector | 379 | 548 | 0.458 | 23.8 | 1.0 | 2026-11-07T18:00 |
| sift128 | graph | 229 | 328 | 480.716 | 947.7 | 1.0 | 2026-11-07T20:25 |
| sift128 | tier | 796 | 1252 | 1.585 | 17.9 | 1.0 | 2026-11-07T22:27 |
| dbpedia768 | jvector | 1181 | 1614 | 0.891 | 26.2 | 1.0 | 2026-11-07T18:14 |
| dbpedia768 | graph | 762 | 959 | 1738.465 | 3096.0 | 1.0 | 2026-11-07T19:53 |
| dbpedia768 | tier | 3769 | 4480 | 3.729 | 23.0 | 1.0 | 2026-11-07T23:07 |

## Arms and protocol

Profile E (headline): layer 0 degree 32 (tier `M=16`, jvector `M=32`), efConstruction 100. Profile T: efConstruction 200 at the same degree. Common arguments: `--dataset D --n 100000 --nq 1000 --mmap 0`, `XMX=4g`, `MEMMAX=6G`. TB = `M=16,buildThreads=3,tailLimit=1000000000,tailAgeMs=0,maxSegments=1000000,mergeRatePerSec=0` (the worker never seals or merges, so the layout is what the knobs say; `M` and `buildThreads` are written out so that the row's `ctor` proves them). MB = `M=16,buildThreads=3,maxSegments=1,mergeFan=2,mergeRatePerSec=0,mergeAll=true,tailLimit=2000` (the cap 1 baseline of T18: the base is merged into one segment before the first query, and 500 inserts stay inside the 2000-row tail). The table is exactly the block between `ARM-TABLE-BEGIN` and `ARM-TABLE-END` of the wrapper; the scorer's `--check-wrapper` compares it line by line.

| run | what | build knobs |
|---|---|---|
| recall `T1-100`, `T1-200` | tiervec, one sealed segment (100000, 0) | TB, efConstruction 100 or 200, `sealEvery=100000` |
| recall `T2s-100`, `T2s-200` | tiervec, split beam (98000, 2000) | TB, efConstruction 100 or 200, `sealEvery=98000,splitBeam=true` |
| recall `T1t-100`, `T1t-200` | tiervec, one segment 99500 plus exact tail 500 | TB, efConstruction 100 or 200, `sealEvery=99500,noFinalSeal=true` |
| recall `JV-100`, `JV-200` | jvector 4.0.2 standalone (the engine's parameters and lifecycle, emulated) | `M=32,beamWidth=100` or 200, `threads=3`, `workDir` in the study's own directory |
| mixed `T-100`, `T-200` | tiervec cap 1 plus the exact tail, insert and query loop | MB, efConstruction 100 or 200 |
| mixed `JV-100`, `JV-200` | jvector, adds into its exact delta map | as the recall arms |

Every recall run is one JVM: build, then the sweep `--sweep efSearch=10:20:50:100:200:400` on that one build (1 warm-up pass, then 3 measured passes of 1000 queries per ef), one row per ef. Every mixed run is one JVM: build, then `--turns 500 --insertsPerTurn 1 --set efSearch=100`. 5 fresh JVMs per run kind and arm (repetitions 1 to 5), each with its own build. The tier layouts at the mixed run are states of a workload, so `T2s` and `T1t` take no mixed run.

Protocol (the wrapper enforces each point, the scorer re-checks what a row can show):

- Pinned sources: `build-pinned.sh` is the only thing the wrapper builds, and only if `harness-pinned-<sha12>` does not exist yet (the directory is immutable per SHA and is reused). Batch 2 (T42) reads batch 1's SHA and ground-truth hash and refuses a different one.
- Each JVM is started under `taskset -c 8-11` with the wrapper asserting first that a process so pinned sees exactly 4 cpus; the row's `cpus` must be 4 (the diag attempt 1 lost every run to an inherited 5-cpu pin).
- Wait-for-quiet before every JVM: the busy share of cores 8 to 11 in 3 s windows of `/proc/stat` at most 0.05, for up to 120 s; the seconds waited are recorded; if it never gets quiet the run's `.foreign.txt` is written and the run is VOID. Only the time BEFORE a JVM is checked, not the run window itself (the lane discipline of CORES.md covers that).
- Order: repetition-major. The outer loop is the repetition, the inner loop runs the 12 runs of the table starting at position (rep - 1) mod 12, so the arms are interleaved in time and none always runs first. The registered statistic pairs the runs of one repetition (ratios `X rep i / Y rep i`) only for the top-up and guard words; the cell ratio is the ratio of medians.
- Per run: its own result file `<kind>-<ds>-<arm>-r<rep>.jsonl` (Bench `--results`), a GC log (`-Xlog:gc*,safepoint`), the JVM stderr (INFO and WARN lines, among them the jvector `describe()` line), the command line, the waited and foreign files. Bench has no per-query trace outside its p99 mode (which would change the measured loop), so there is none. Nothing outside `results-three-way-<ds>` and `three-way-<ds>` (and the pinned build) is written; the ground truth is read, never written, and its sha256 is recorded.
- Completeness: the wrapper exits 3 unless every arm of every run kind has 5 valid runs (right row count, `cpus` 4, tag and `sources` on every row, GC and stderr logs present, empty foreign-load file).

Held equal (the rows prove each one, see VOID): dataset files and the 1000 queries, the exact ground truth `gt/<ds>-n100000-nq1000-<metric>-k100.gt` (one file per dataset, its sha256 recorded), k 10, one query thread, the same ef values for every arm, layer 0 degree 32, heap `-Xmx4g`, cgroup 6G, G1 (the JDK 25 default), the same JDK 25, the flags `--add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Djvector.enable_native_vectorization=false` (the harness `run.sh`), cores 8 to 11 with `cpus` 4 (jvector `threads` 3 and tier `buildThreads` 3).

## Figures (per JVM; the report gives the median over the valid JVMs and the min to max; percentile = `sorted[ceil(p x n) - 1]` as the harness)

- F1 recall@10 at every ef of the sweep.
- F2 p50 and p99 per query at equal recall r in {0.95, 0.99}: per JVM, interpolated over that JVM's own sweep; a target outside the sweep makes the cell `incomplete`, never a pass.
- F3 build seconds (`build_s` of the recall run, equal build threads) and, separately, of the mixed run (a second build, policy-built for the tier arm, not comparable with the one-shot seal of `T1`).
- F4 memory: `bytes_held_mb` as the index reports it, `heap_delta_mb` after a full GC, `rss_after_sweep_mb` and its `RssAnon` part.
- F5 insert latency p50 and p99, `fresh_hit_rate` and the query p50 and p99 of the loop at ef 100 (mixed run).
- F6 identity: the `sources` SHA, the jvector `describe()` line, tier `tier_segmentSizes`, `tier_tailSize`, `tier_failures`, the ground-truth hash, `cpus`.

## VOID rules (T40; a run is VOID, shown with its reason and left out of every verdict, when one fails)

`cpus` is not 4; `n`, `dataset`, `index`, `harness` tag, `nq` or `metric` is not the arm's; the `ctor` of a row is not the arm's definition (the `workDir` path aside); no `sources` column, or `sources` not `tiervec@<40 hex>`, or different from the other runs of the dataset; a recall run without all six ef points or without exactly 6 rows (a mixed run without exactly 1 row); for tier arms `tier_segmentSizes` and `tier_tailSize` not the intended layout oldest first (recall: [100000] and 0, [98000, 2000] and 0, [99500] and 500; mixed: the first segment at least 100000 and segments plus tail adding to 100500) or `tier_failures` not 0 (the T17 rule); for jvector arms the stderr `describe()` line not carrying `jvector=4.0.2`, `arm=fp32`, `M=32`, the arm's `beamWidth`, `threads=3` and the `Panama` Vector API provider; a mixed row with `fresh_hit_rate` below 1.000 (reported as a failure, never averaged) or not 500 turns; no ground-truth hash file; foreign CPU load before the JVM (`.foreign.txt` nonempty) or no wait-for-quiet record; no GC log. A run VOID for any reason is replaced only through a dated amendment (the wrapper never overwrites). Fewer than 5 valid JVMs for an arm of a decision cell: the cell is `incomplete`. A change of an arm definition after the first row is a new experiment.

## Rules (pre-registered)

Status words as T13/T21: `above` = at least 4 of 5 valid runs (80 percent with 10) above the threshold, `below` = at least that many at or below it, else `split`. Two arms differ only when the min to max ranges of their 5 values do not overlap, otherwise `inconclusive`, never a verdict. A decision cell is (dataset D, tiervec arm X of the tiers T1, T2s, T1t at a profile, recall target r in {0.95, 0.99}); its comparator Y is the jvector arm of the SAME profile (profile E: `X-100` against `JV-100`; profile T: `X-200` against `JV-200`). q(X, Y) = median p50(X) / median p50(Y) at equal recall over the valid JVMs, and q99 the same for p99.

- T40 (validity). The VOID rules above, computed first. A dataset with an `incomplete` decision cell has no verdict.
- T41 (the latency claim, per tier). Status of a cell: `ahead` when q is at most 0.90 and the ranges are disjoint; `parity` when q is above 0.90 and at most 1.10, or q is at most 1.10 with overlapping ranges; `behind` when q is above 1.10 and the ranges are disjoint; else `inconclusive`. "At least as good" holds for the cell when it is `ahead` or `parity` in BOTH p50 and p99. Thresholds: 1.10 is about twice the 5 percent same-arm spread of the state table (1.052 and 1.053; the generator asserts it); 0.90 is the mirror. The existing rows put every tiervec tier at most 0.89 of `JV-100` (harness copies, profile mismatch included), so the bar leaves headroom and a `behind` result would be a surprise.
- T42 (claim size). A sentence "tiervec is N times faster at equal recall" is quoted only when q is at most 1/1.3 = 0.77 with disjoint ranges in BOTH p50 and p99 (the draft named p50; both is the stricter reading adopted here), with 5 valid JVMs per arm (the repetition rule: 1.3x or more needs 5 or more fresh JVMs), and with the note that it is a screen on the untimed lane; N is the smaller of the two factors, rounded down to 0.1. A cell with q between 0.77 and 1.10 is quoted as `ahead` or `parity` without a factor. Top-up: every cell whose p50 q is above 0.77 and below 1.30 and for which fewer than 4 of the 5 paired ratios (`X rep i / Y rep i`) lie in 0.90 to 1.10 gets 5 more fresh JVMs per arm of that dataset (`THREEWAY_BATCH=2`, repetitions 6 to 10, same SHA and ground truth), reported as a second batch next to batch 1 and as a combined table (80 percent words), never merged silently. By construction an `ahead` cell with q between 0.77 and 0.90 asks for the top-up; the screen is allowed to stay a screen.
- T43 (recall guard). At ef 100 the median recall of a tier arm is not below the matched jvector arm's by more than 0.01 (a curve that sits lower makes the interpolation read at a different ef; both curves are in the table). A miss makes the cell's verdict `NOT SHOWN`; the cells are still read at their interpolated recall.
- T44 (build guard, no speed claim). The recall-run build seconds of a tier arm over the jvector arm of the same profile are at most 2.0, by status words over the paired ratios (`ok` = `below`, `breach` = `above`). Source: the tier layouts build at 0.69 to 0.96 of `JV-100` across both datasets in the existing rows (T1-200: 11.2 s and 53.1 s against JV-100 16.0 s and 59.7 s), and the single-thread mutable graph `G-200` builds at 1.74 (sift128) and 2.49 (dbpedia768) of it. 2.0 is about twice the largest existing tier ratio; it is a generous screen: it flags the one-thread builder on dbpedia768 but NOT on sift128 (1.74 is below 2.0), so it does not separate the two cases there.
- T45 (memory guard). `bytes_held_mb` of a tier arm at most 1.10 of the matched jvector arm's, same status words and pairing. Existing T1 over JV-100: 0.920 (sift128) and 0.988 (dbpedia768); largest of the three tiers 0.997. RSS after the sweep has NO bar and is reported with its ratio; the existing rows have the tier at 1.00 (sift128) and 1.52 (dbpedia768) of JV-100 (1885 MB against 1243 MB), a gap that held memory does not explain; the report prints `RssAnon` and the heap delta next to it so that the reading can be checked.
- T46 (insert path). For the tier mixed arms `T-100` and `T-200`: `ins_p99_us` at most 50 in at least 4 of 5 runs (status words) and `fresh_hit_rate` 1.000 in every run (a miss is a VOID reason). The bar is the T18 bar (the 16 long T18 rows are 6.7 to 23.6 us). jvector (a delta map put: 0.46 and 0.89 us p50 and 23.8 and 26.2 us p99 in the existing rows) has no bar; the table shows both side by side with the semantics of each in the header.
- T47 (verdict, computed by the scorer, never typed). Per dataset, tier and profile: `AT LEAST AS GOOD as jvector` when T41 holds in both cells (recall 0.95 and 0.99) and T43 is `ok`, else `NOT SHOWN` with the reasons, or `NO VERDICT (incomplete)`. The guards T44, T45 (per tier arm) and T46 (per profile) are printed as `ok`, `breach` or `split`. The matrix is 3 tiers x 2 profiles x 2 datasets = 12 verdicts; profile E is the headline. The cross-profile cells (tiervec 200 against jvector 100: what a user gets by default) are printed descriptively and enter no rule.

## The reading in advance (the outcome number the scorer prints; precedence 0, 4, 5, 6, 3, 2, 1)

0. INCOMPLETE: a decision cell lacks valid runs, a dataset is missing, or a guard is incomplete. No outcome number, no verdict for that dataset.
4. A `behind` cell anywhere in the headline matrix (profile E): tiervec costs more than jvector at ArcadeDB's parameters in that cell. If the cell is a layout arm (T2s or T1t) while T1 holds, it is a regression against T17 (which allows 1.3 against the tier's own graph); the first suspect is the source set (premise 5), then the pin. If T1 itself is behind the existing rows were wrong or the pinned sources differ; the pinned regression cell decides which.
5. T43 miss in the headline matrix, nothing behind: not a failure by itself (equal recall is the fair axis) but it moves the interpolated cells to higher ef where the tiers differ in cost; the cells are read as printed.
6. A guard (T44, T45 or T46) not `ok` in the headline matrix with nothing behind: tiervec is faster per query but pays for it in build time, memory or insert latency, and the report says so in the same sentence as the speed result.
3. No `behind`, but at least one headline cell `inconclusive` (ranges overlap with q above 1.10): the top-up of T42 or the timed A/B decides; no sentence of "at least as good" for that tier. (Outcome 3 is new: the draft had no outcome for inconclusive cells.)
2. The headline (profile E) holds everywhere and profile T does not (a `behind`, `inconclusive` or T43 miss at efConstruction 200): the result depends on efConstruction, jvector gains more from the extra build effort than tiervec, and the claim is made at profile E only.
1. T41 holds in every cell of both profiles on both datasets, T43 `ok`, guards `ok`: tiervec's graph tier and its layouts cost no more than jvector's standalone graph at equal recall, on both datasets, on this lane, at ArcadeDB's build parameters and at ours. A screen result, not a speed claim: the next step is the timed A/B on cores 6 and 7 (`T1` against `JV`, A/A control, #240 rules). Where q is at most 0.77 the report may say "faster" only after T42.

(The draft's outcome 3, a real engine arm behind or within jvector, belongs to phase 2 and is dropped here; the numbering above is the registered one.)

## What it does not claim

Nothing about ArcadeDB itself: the arm is jvector standalone with the engine's parameters and lifecycle, one JVM harness, not the engine, SQL or Cypher (those add the path costs of `vector-paths-20261028`), and a faithful emulation is a question phase 2 answers. Nothing about speed on other hardware, at 1M vectors, in other dimensions, with quantization (fp32 only), under concurrent queries or with filters (T26 to T29 cover filters separately). jvector 4.0.2 is the version the engine ships, not the newest jvector. A single SHA of tiervec (the one recorded in the rows) and one JDK (25, untimed; the both-JDKs repeat belongs to a result that goes upstream). The foreign-load bar covers the time before each JVM, not the run window. Untimed lane: no cell of this study is a timed A/B and none is quoted as one.

## Run-time estimate (ESTIMATE from the existing rows, not measured)

Computed by the generator: per run, the build seconds of the existing row of the same layout (`T1-200`, `T2s-200`, `T1t-200`, `JV-100`; the mixed arms use the build of the existing cap 1 and jvector mixed rows), plus for recall runs the sweep at the p50 of the existing rows (6 ef values x 4 x 1000 queries, which underestimates the tail), plus 20 s of JVM start, data and ground-truth read, 6 s of typical wait-for-quiet (ASSUMPTION) and 3 s for the 500-turn loop. EfConstruction 100 builds faster and 200 slower than the rows used, so the figure is an upper bound for the first and a lower bound for the second.

| dataset | seconds per run for one repetition (12 runs) | hours per repetition | hours for 5 repetitions |
|---|---|---|---|
| sift128 | T1-100 44, T2s-100 44, T1t-100 44, JV-100 54, T1-200 44, T2s-200 44, T1t-200 44, JV-200 54, mixed T-100 54, mixed JV-100 44, mixed T-200 54, mixed JV-200 44 | 0.16 | 0.79 |
| dbpedia768 | T1-100 98, T2s-100 104, T1t-100 98, JV-100 117, T1-200 98, T2s-200 104, T1t-200 98, JV-200 117, mixed T-100 152, mixed JV-100 89, mixed T-200 152, mixed JV-200 89 | 0.37 | 1.83 |

About 0.79 h for sift128 and 1.83 h for dbpedia768 on the untimed lane, 2.6 h for the two. The draft's estimate for its six arms without the engine arm was (rows quoted from section C of the draft; it had no `T2s-100`, `T1t-100` or separate recall and mixed runs of profile E):

| dataset | seconds per arm (recall run plus mixed run) | hours (5 JVMs) |
|---|---|---|
| sift128 | T1-100 69, T1-200 69, T2s-200 69, T1t-200 70, JV-100 84, JV-200 84 | 0.62 |
| dbpedia768 | T1-100 165, T1-200 165, T2s-200 175, T1t-200 165, JV-100 191, JV-200 191 | 1.46 |

If the machine never gets quiet the wait-for-quiet adds up to 120 s per JVM, 2.0 h per dataset at most (and those runs are VOID). A T42 top-up adds up to the same again for the datasets concerned. Memory: NEED_GB 7 as the other tier lines (heap 4g, cgroup 6G).

## Procedure notes

- A VOID run is not rerun silently: the wrapper never overwrites, so a replacement is a dated amendment that names the (arm, rep) and the reason, run by a short wrapper call or by hand with the same command line (the `.cmd.txt` file of the run).
- The state table uses harness-copy rows and the pinned build is new: if the pinned regression cell shows the two source sets disagree, the state table stays context and T41 to T47 are read on the new rows only.
- The scorer prints VOID reasons, an INCOMPLETE notice and the outcome number; the verdict is the scorer's text. `--crosscheck` reproduces the draft's tables string for string from the existing rows.
- Phase 2 (a real engine arm) needs `ArcadeIndex` (draft prerequisite P1) and a dated amendment of this section; nothing here changes when it lands.
