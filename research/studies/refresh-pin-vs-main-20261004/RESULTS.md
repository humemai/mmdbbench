# Pin vs newest main: ArcadeDB embedded arms on the laptop (2026-10-04)

Internal triage only. A relative laptop measurement: never published, never merged into `runs.jsonl`, never copied to mini. Comparators were not re-run; the ratio new/pin of ArcadeDB's own arm says which published gaps moved.

**Status.** Main pass complete: every cell below has 3 pin/new pairs under the `balanced` power profile, measured 06:20Z to 08:06Z. A re-run pass of the 35 flagged balanced pairs (coordinator rule, see "Conditions") was started at 08:06:37Z and stopped before its first run ended, because the coordinator asked to be told first so the other laptop jobs can be held during it. It is ready to launch (`launch_reruns.sh` logic, about 90 minutes).

## What was compared

| | pin | new |
|---|---|---|
| engine (printed by the engine itself) | `417314c18da782620463bc7c09ac6bd34ac6fbda` (campaign pin) | `aad6c99673...` stamp, compiled from upstream merge `98a1fd8134` (2026-10-04); see PROOFS.md for why the stamp names the PR head |
| engine jar sha256 | `19094f6a...` (byte-identical to the jar in `dbbench:arcadedb`, which every published embedded row ran) | `52b75b61...` |
| image | `refresh-arcadedb:pin` (`92d2dc7857e6`) | `refresh-arcadedb:new` (`5668748ac320`) |

Both wheels were built by `bindings/python/scripts/build.sh linux/amd64 3.12 <jar dir>` from the same `git archive` of HEAD `5a6db49afe`, so the Python files are byte-identical and only the jars (the engine and its bundled libraries, including jvector 4.0.0-rc.9 to 4.0.1) differ. Both images derive from the campaign's client image (`dbbench:arcadedb` as of 2026-09-18) with only the wheel replaced. Full proofs: `PROOFS.md` (`proof_pin.txt`, `proof_new.txt`). Exact commands: `COMMANDS.md`.

## Setup and deviations from the published instrument

- **Cores**: every timed container on `--cpuset-cpus 0-3`, the laptop's P cores (max 5.1 to 5.2 GHz); cores 4 to 15 untouched by timed cells (builds, the side sampler, and the re-run driver on 12-15). One timed container at a time.
- **Memory**: 8 GB cap and 4 GB heap for every cell, both arms. Deviation: the published tiers give tpch1 and ts100 16g/8g, e2 12g/6g.
- **Order**: rep 1 pin, rep 1 new, rep 2 pin, rep 2 new, rep 3 pin, rep 3 new, cell by cell.
- **Lane code**: HEAD `5a6db49afe`'s `benchmarks/experiments`, run inside our own `docker run` exactly as `runner.run_cell()` runs an embedded arm (the runner itself was not used: its host lock and container sweep would have touched other agents' containers, and `--results-file` cannot leave the repo). Relaxed durability throughout.
- **Sizes**: documents analytics at TPC-H SF1 (the published tpch1; tpch10 needs about 18 GiB) with `BENCH_OLAP_ITER=5` (p50 of 5, p99 = max of 5) instead of 100; documents OLTP at SF0.1 (published tpch1) plus the skeleton's SF0.01; graph interactive on LDBC SF1 persons+knows (the published sf1) plus the synthetic micro; graph analytics on LDBC SF1 persons+knows (published is the full SF1 network with messages, so the LSQB queries are not measured); time series ts100 native arm with qOC's 90 s settle (the document arm was not run, about 45 min per run); dense 100k SIFT subset with brute-force ground truth (published smallest is 1M), lane row only; sparse BigANN base_small 100k through `sparse_multipass_driver.py` (the published tiny tier and the overlay the table reads); cross-model at 50k products (published e2).
- **Published gaps** come from the October preview payload (`results/web_benchmarks_next.json`, pin 417314c18) at the same scale (`triage_by_scale_full.py` -> `triage_oct_by_scale.json`). Time series, dense, and graph analytics have no October table yet, so their column shows the stock triage of the LIVE September page (8d6af9475, scales pooled), marked "[Sept, pooled]". "projected" = published gap times the laptop ratio, a triage projection, not a measurement.
- **Verdict rule**: a metric changed only if |ratio - 1| exceeds both 10% and the larger arm's spread ((max - min) / median over 3 reps). Sub-millisecond latencies are marked unreliable (laptop), and only ratios of throughputs and multi-millisecond latencies count.
- **Answer check**: every lane that records canonical answer digests returned identical digests on both arms and all reps (the sparse and dense lanes record recall instead, which matches).

## Conditions (coordinator rules, applied as asked)

- **Power profile**: the user switched the laptop from `power-saver` (P cores held near 1.3 GHz) to `balanced` between side samples at 06:19:13.9Z and 06:19:15.96Z. Rows before it are reported separately and never compared with balanced rows; the one run that spanned it (`docs_olap_tpch1 new r2`, 06:18:38Z to 06:20:25Z) is excluded. Every cell was then re-measured under balanced, which is the primary result below. `powerprofilesctl get` is recorded per pass (PASS lines in `driver.log`) and per run (`env_start`/`env_end`) from 06:20:28Z.
- **Load and clocks**: 1-minute load and cpu0-3 `scaling_cur_freq` at both ends of each run from 06:20:28Z; before that, load only. The pair table also gives the run's P-core clock as the median over 2-s samples of the fastest of cpu0-3 (`side_env.jsonl`, from 06:16:36Z) and the CPU on cores 0-3 that was not our container's (busy jiffies minus our cgroup `usage_usec`, from 06:18:23Z): 0.03 to 0.26 cores in every balanced pair where it was recorded, so cores 0-3 were mostly ours. The other investigations kept the machine-wide load between about 4 and 10, so `load>6` fires on most pairs and does not by itself identify a disturbed pair.
- **Memory pressure** (host PSI some/full, pswpin/pswpout, MemAvailable, and our container's own cgroup `memory.pressure`) was NOT recorded before 07:27:20Z (KST 16:27), the boundary between `dense_fp32_tiny` and `dense_int8_tiny`; rows before it say "not recorded". From then on the host showed swap-in during every run and memory stall in most; the dense int8 containers themselves stalled 0.6 to 1.9 s per run while their cgroup peaked at 2.7 of 8 GB, so that stall came from host reclaim, not from our cap.
- **Thermal** (x86_pkg_temp and cpu0-3 core/package throttle counts) was NOT recorded during the main pass; the sampler records it from 08:07:22Z (package at 98 to 99 C and package-throttling at idle at that moment). The re-run pass will carry it.
- **Flags**: a pair is flagged when either side's load exceeded 6, the sides' clocks differ by more than 10%, the window shows host memory stall or swap-in, the sides differ in throttle events (one throttled and the other not, or per-second rates more than 25% apart), or their package temperatures differ by more than 5 C. 35 of 39 balanced pairs are flagged (`flagged_pairs_balanced.json`), all queued for one re-run each.

## Summary (balanced profile, 3 pairs per cell)

### Gaps that newest main closed or narrowed

- **Documents analytics, tpch1** (the coordinator's top item): every query is several times faster with identical answers. Q1 p50 14,461 -> 2,124 ms (ratio 0.15, spread 29%), Q6 0.29, top parts 0.26, ship mode 0.11, by month 0.15, cold first query 0.19. Published October gaps to the median at tpch1 (Q1 3.8x, top parts 3.5x, ship mode 3.1x, by month 2.9x, cold first query 4.1x) all project to at or below the median. This is consistent with the claim that the post-pin planner/scan fixes own the gap; no bisect was run, so no specific PR is credited. tpch10 (Q1 32x) was not measurable in 8 GB.
- **Documents ingest**: 2.0x to 2.3x faster. SF1 inside the analytics cell 38,903 -> 89,951 docs/s (ratio 2.31, spread 11%); SF0.1 33,911 -> 69,571 (2.05, 12%). The load phase drives it (ingest s 0.41 to 0.46); the index build is unchanged. Published 2.1x gap at tpch1 projects to about 0.9x to 1.0x. The path is the bindings' `insert_many`, identical in both wheels, so the change is engine-side.
- **Time series, newest reading** (native arm, ts100): p50 3.68 -> 0.19 ms (ratio 0.05, spread 25%), p99 5.25 -> 3.38 ms (0.64, 9%). The September gap (p99 2.0x behind the median) projects to about 1.3x.
- **Graph interactive writes** (LDBC SF1): insert p50 0.75 and update p50 0.81 of the pin, both sub-millisecond on the laptop, so indicative only.
- Not published gaps, but large moves where ArcadeDB already led the median: graph analytics (GAV on) triangle count 86.6 s -> 2.56 s (0.03; the pin's triangle count was abandoned after its single cold pass), friends in same city 0.32, average friend age 0.41, degree distribution 0.74; graph interactive 3-hop filtered 0.48 and 2-hop p50 0.72; the OLTP phase of the graph lane took half the time.

### Gaps unchanged on newest main

- **Graph point lookup** (published 3.2x behind the median at sf1): p50 0.473 -> 0.438 ms (0.93, spread 17%; sub-ms), p99 1.00 -> 1.05 ms (1.05, 36%). Still the place to look.
- **Sparse search** (published 3.4x to 4.5x at tiny): int8 cold p50 7.88 -> 8.21 ms (1.04), warm p50 7.18 -> 7.01 (0.98); fp32 cold p50 0.90, warm p50 0.86, all inside 19% to 46% spreads; recall identical. Build unchanged.
- **Documents index build** (published 4.3x at tpch1): index s 0.93 of the pin at both SF0.1 and SF1, inside the spread.
- **Documents OLTP ops/s** (published 2.5x): 2,582 -> 2,556 (0.99).
- **Dense ingest+index** (September 1.7x, pooled): fp32 0.95, int8 1.02 at 100k; recall identical.
- **Time series 12h aggregate** (September p99 4.0x): p50 3.65 -> 3.83 ms (1.05, 32%), p99 110 -> 68 ms with a 122% spread, so no reading.
- **Peak memory** (published 2x to 6x behind the median in most tables): unchanged in graph, time series, sparse, and dense.
- **Cross-model graph-filtered search** (published 1.0x): 1.16 inside a 36% spread.

### Cells that got worse (over 10% and beyond the spread)

1. **Documents analytics tpch1, peak anon memory: +17%.** pin 4,003 MiB (reps 4,002.9, 4,035.6, 3,998.9) -> new 4,667 MiB (4,693.5, 4,653.8, 4,666.9); spread 1%; heap fixed at 4 GB (`-Xms` = `-Xmx`), cap 8 GB, SF1. The published memory gap here is already 5.2x behind the median. Raw rows: `rows.jsonl`, `raw/rf_docs_olap_tpch1_{pin,new}_r{1,2}_balanced.json` and `_r3.json`.
2. **Cross-model 50k, peak anon memory: +22%.** pin 1,872 MiB (1,818.0, 2,177.6, 1,872.3) -> new 2,283 MiB (2,516.9, 2,283.0, 2,139.1); spread 19%. Published gap 2.7x. Raw rows: `raw/rf_e2_hybrid_50k_{pin,new}_r{1,2,3}_balanced.json`.
3. Watch item, not over the rule: cross-model latencies drift up on new (transaction p50 1.14, retrieval p50 1.11 with a 12% spread, graph-filtered p50 1.16), all inside their spreads. The re-run pass will say whether it holds.

Peak anon is sampled from the container's cgroup every 0.25 s; with the heap pinned at 4 GB it measures how much of the heap and off-heap the engine touched, not a leak. Both memory items are reported because they meet the rule, not because they are known to be engine defects.

### Power-saver rows (before 06:19Z), reported separately

Same direction everywhere they overlap with balanced: documents ingest 2.08x at SF0.1, tpch1 analytics Q1 8.2x faster (1 pair), graph traversals faster with point lookup unchanged, newest reading 11x faster. Two time-series items looked worse in the single power-saver pair (12h aggregate p50 +44%, grouped/ordered/limited p50 +27%, n=1 per arm); neither reproduced under balanced (1.05 and 0.98 over 3 pairs, inside the spread).

## Files

`rows.jsonl` (every run: the lane's full output, wall, sampled peak anon, image ids, env snapshots), `raw/` (lane artifacts), `logs/` (container logs), `side_env.jsonl` (2-s side samples), `tables.md` (generated by `analyze.py`), `verdicts_*.json`, `flagged_pairs_*.json`, `driver.log`, `refresh_ab.py`, `side_sampler.py`, `engine_proof.py`, `triage_full.txt` (stock September triage), `triage_oct_by_scale.json`.

---

# Generated tables (`python3 analyze.py`)

## Under the `balanced` power profile (PRIMARY: the standing profile since 06:19Z)

### Documents OLTP (l1tpc oltp, TPC-H SF0.01 ingest)

Cell `docs_oltp_sf0.01`: clean reps pin=3, new=3; container wall s pin 6.19, 5.98, 5.65 / new 5.11, 5.27, 5.25.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| ingest documents/s | 26,345 | 31,885 | 1.21 | 6% | better | (skeleton-size cell; gap mapped from the larger cell) |
| ingest total s | 2.36 | 1.95 | 0.83 | 6% | better | (skeleton-size cell; gap mapped from the larger cell) |
| ingest s (load only) | 2.06 | 1.71 | 0.83 | 6% | better | (skeleton-size cell; gap mapped from the larger cell) |
| index s | 0.270 | 0.250 | 0.93 | 26% | same | (skeleton-size cell; gap mapped from the larger cell) |
| new-order p50 ms | 0.814 | 0.623 | 0.77 | 18% | better (sub-ms, unreliable) | (skeleton-size cell; gap mapped from the larger cell) |
| new-order p99 ms | 1.7 | 1.43 | 0.84 | 141% | same | (skeleton-size cell; gap mapped from the larger cell) |
| payment p50 ms | 0.232 | 0.208 | 0.90 | 54% | same (sub-ms, unreliable) | (skeleton-size cell; gap mapped from the larger cell) |
| insert p50 ms | 0.327 | 0.067 | 0.20 | 66% | better (sub-ms, unreliable) | (skeleton-size cell; gap mapped from the larger cell) |
| read p50 ms | 0.038 | 0.037 | 0.97 | 39% | same (sub-ms, unreliable) | (skeleton-size cell; gap mapped from the larger cell) |
| update p50 ms | 0.114 | 0.124 | 1.09 | 80% | same (sub-ms, unreliable) | (skeleton-size cell; gap mapped from the larger cell) |
| delete p50 ms | 0.234 | 0.328 | 1.40 | 110% | same (sub-ms, unreliable) | (skeleton-size cell; gap mapped from the larger cell) |
| OLTP ops/s | 1,798 | 2,058 | 1.14 | 30% | same | (skeleton-size cell; gap mapped from the larger cell) |
| cold first query ms | 114.9 | 116.8 | 1.02 | 65% | same |  |
| peak anon MiB (sampled) | 1,612 | 845.4 | 0.52 | 55% | same | (skeleton-size cell; gap mapped from the larger cell) |
Answer digests: 6 of 6 identical across both arms and all reps.

### Documents OLTP (l1tpc oltp, TPC-H SF0.1 ingest)

Cell `docs_oltp_sf0.1`: clean reps pin=3, new=3; container wall s pin 24.0, 21.3, 21.1 / new 12.4, 11.8, 11.6.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| ingest documents/s | 33,911 | 69,571 | 2.05 | 12% | better | 6/8, 2.1x med, 11.0x best (ours = ArcadeDB (embedded) 4.679e+04) [Oct tpch1] |
| ingest total s | 18.3 | 8.92 | 0.49 | 13% | better | 6/8, 2.1x med, 11.0x best (ours = ArcadeDB (embedded) 132.5) [Oct tpch1] |
| ingest s (load only) | 17.3 | 7.97 | 0.46 | 13% | better | 6/8, 2.3x med, 10.5x best (ours = ArcadeDB (embedded) 126.3) [Oct tpch1] |
| index s | 1.02 | 0.950 | 0.93 | 18% | same | 4/5, 4.3x med, 610.5x best (ours = ArcadeDB (embedded) 6.105) [Oct tpch1] |
| new-order p50 ms | 0.497 | 0.535 | 1.08 | 15% | same (sub-ms, unreliable) | 4/7, 0.9x med, 38.2x best (ours = ArcadeDB (embedded) 0.458) [Oct tpch1] |
| new-order p99 ms | 1.01 | 1.36 | 1.34 | 94% | same | 5/7, 1.1x med, 33.3x best (ours = ArcadeDB (embedded) 0.9) [Oct tpch1] |
| payment p50 ms | 0.219 | 0.189 | 0.86 | 15% | same (sub-ms, unreliable) | 4/7, 0.4x med, 19.6x best (ours = ArcadeDB (embedded) 0.196) [Oct tpch1] |
| insert p50 ms | 0.116 | 0.059 | 0.51 | 18% | better (sub-ms, unreliable) | 5/7, 1.3x med, 17.2x best (ours = ArcadeDB (embedded) 0.103) [Oct tpch1] |
| read p50 ms | 0.033 | 0.034 | 1.03 | 18% | same (sub-ms, unreliable) | 2/8, 0.3x med, 15.0x best (ours = ArcadeDB (embedded) 0.03) [Oct tpch1] |
| update p50 ms | 0.116 | 0.075 | 0.65 | 21% | better (sub-ms, unreliable) | 4/7, 0.8x med, 14.3x best (ours = ArcadeDB (embedded) 0.086) [Oct tpch1] |
| delete p50 ms | 0.237 | 0.253 | 1.07 | 13% | same (sub-ms, unreliable) | 5/7, 1.6x med, 37.2x best (ours = ArcadeDB (embedded) 0.186) [Oct tpch1] |
| OLTP ops/s | 2,582 | 2,556 | 0.99 | 17% | same | 4/7, 2.5x med, 8.2x best (ours = ArcadeDB (embedded) 2586) [Oct tpch1] |
| cold first query ms | 165.8 | 102.8 | 0.62 | 39% | same |  |
| peak anon MiB (sampled) | 3,039 | 1,713 | 0.56 | 1% | better | 7/8, 5.2x med, 15.0x best (ours = ArcadeDB (embedded) 6.368) [Oct tpch1] |
Answer digests: 6 of 6 identical across both arms and all reps.

### Documents analytics (l1tpc olap, TPC-H SF1 = published tpch1; 5 iterations per query)

Cell `docs_olap_tpch1`: clean reps pin=3, new=3; container wall s pin 328.4, 349.8, 353.3 / new 103.0, 104.8, 115.2.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| Q1 p50 ms | 14,461 | 2,124 | 0.15 | 29% | better | 6/8, 3.8x med, 738.4x best (ours = ArcadeDB (embedded) 1.233e+04) [Oct tpch1] |
| Q1 p99 ms (max of 5) | 14,508 | 2,582 | 0.18 | 13% | better | 6/8, 3.8x med, 709.2x best (ours = ArcadeDB (embedded) 1.246e+04) [Oct tpch1] |
| Q6 p50 ms | 914.1 | 260.6 | 0.29 | 17% | better | 4/8, 0.6x med, 111.9x best (ours = ArcadeDB (embedded) 745.5) [Oct tpch1] |
| top parts p50 ms | 9,089 | 2,388 | 0.26 | 18% | better | 7/8, 3.5x med, 155.2x best (ours = ArcadeDB (embedded) 8138) [Oct tpch1] |
| ship mode p50 ms | 4,879 | 545.8 | 0.11 | 40% | better | 6/8, 3.1x med, 717.7x best (ours = ArcadeDB (embedded) 4041) [Oct tpch1] |
| by month p50 ms | 7,392 | 1,145 | 0.15 | 10% | better | 7/8, 2.9x med, 145.7x best (ours = ArcadeDB (embedded) 6299) [Oct tpch1] |
| cold first query ms | 15,712 | 2,995 | 0.19 | 12% | better | 6/8, 4.1x med, 528.0x best (ours = ArcadeDB (embedded) 6517) [Oct tpch1] |
| ingest documents/s | 38,903 | 89,951 | 2.31 | 11% | better | 6/8, 2.1x med, 11.0x best (ours = ArcadeDB (embedded) 4.679e+04) [Oct tpch1] |
| ingest total s | 159.4 | 68.9 | 0.43 | 11% | better | 6/8, 2.1x med, 11.0x best (ours = ArcadeDB (embedded) 132.5) [Oct tpch1] |
| ingest s (load only) | 152.0 | 61.8 | 0.41 | 11% | better | 6/8, 2.3x med, 10.5x best (ours = ArcadeDB (embedded) 126.3) [Oct tpch1] |
| index s | 7.69 | 7.19 | 0.93 | 23% | same | 4/5, 4.3x med, 610.5x best (ours = ArcadeDB (embedded) 6.105) [Oct tpch1] |
| peak anon MiB (sampled) | 4,003 | 4,667 | 1.17 | 1% | WORSE | 7/8, 5.2x med, 15.0x best (ours = ArcadeDB (embedded) 6.368) [Oct tpch1] |
Answer digests: 5 of 5 identical across both arms and all reps.

### Graph interactive (l2 oltp, LDBC SF1 persons+knows)

Cell `graph_oltp_sf1`: clean reps pin=3, new=3; container wall s pin 37.2, 36.9, 37.8 / new 20.5, 20.8, 20.2.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| point p50 ms | 0.473 | 0.438 | 0.93 | 17% | same (sub-ms, unreliable) | 7/9, 3.2x med, 11.0x best (ours = ArcadeDB (embedded) 0.485) [Oct sf1] |
| point p99 ms | 1 | 1.05 | 1.05 | 36% | same | 7/9, 2.6x med, 17.8x best (ours = ArcadeDB (embedded) 0.906) [Oct sf1] |
| 1-hop p50 ms | 0.581 | 0.496 | 0.85 | 34% | same (sub-ms, unreliable) | 5/9, 0.7x med, 2.9x best (ours = ArcadeDB (embedded) 0.454) [Oct sf1] |
| 1-hop p99 ms | 1.48 | 1.76 | 1.19 | 50% | same | no Oct l2 sf1 cell |
| 2-hop p50 ms | 0.945 | 0.685 | 0.72 | 18% | better (sub-ms, unreliable) | 4/9, 0.3x med, 3.4x best (ours = ArcadeDB (embedded) 0.711) [Oct sf1] |
| 2-hop p99 ms | 12.2 | 6.37 | 0.52 | 58% | same | no Oct l2 sf1 cell |
| 3-hop filtered p50 ms | 7.6 | 3.65 | 0.48 | 10% | better | 4/9, 0.3x med, 9.2x best (ours = ArcadeDB (embedded) 5.568) [Oct sf1] |
| 3-hop filtered p99 ms | 269.0 | 147.2 | 0.55 | 8% | better |  |
| warm point p50 ms | 0.159 | 0.116 | 0.73 | 48% | same (sub-ms, unreliable) |  |
| warm point p99 ms | 0.440 | 0.253 | 0.57 | 151% | same (sub-ms, unreliable) |  |
| warm 1-hop p50 ms | 0.253 | 0.214 | 0.85 | 11% | better (sub-ms, unreliable) |  |
| warm 2-hop p50 ms | 0.695 | 0.447 | 0.64 | 7% | better (sub-ms, unreliable) |  |
| warm 3-hop filtered p50 ms | 7.25 | 3.36 | 0.46 | 6% | better |  |
| OLTP phase total s | 32.9 | 16.4 | 0.50 | 5% | better |  |
| insert p50 ms | 0.552 | 0.413 | 0.75 | 4% | better (sub-ms, unreliable) | 5/8, 2.2x med, 3.2x best (ours = ArcadeDB (embedded) 0.492) [Oct sf1] |
| insert p99 ms | 1.02 | 0.871 | 0.86 | 45% | same |  |
| update p50 ms | 0.207 | 0.168 | 0.81 | 14% | better (sub-ms, unreliable) | 5/8, 1.4x med, 2.4x best (ours = ArcadeDB (embedded) 0.2) [Oct sf1] |
| delete p50 ms | 0.579 | 0.469 | 0.81 | 27% | same (sub-ms, unreliable) | 4/8, 0.6x med, 3.5x best (ours = ArcadeDB (embedded) 0.494) [Oct sf1] |
| ingest vertices+edges/s | 66,847 | 71,892 | 1.08 | 14% | same | 4/9, 0.8x med, 2.1x best (ours = ArcadeDB (embedded) 8.739e+04) [Oct sf1] |
| ingest total s | 2.85 | 2.65 | 0.93 | 14% | same | 4/9, 0.5x med, 2.1x best (ours = ArcadeDB (embedded) 2.18) [Oct sf1] |
| peak anon MiB (sampled) | 2,834 | 2,784 | 0.98 | 2% | same | 8/9, 6.0x med, 15.7x best (ours = ArcadeDB (embedded) 2.791) [Oct sf1] |
Answer digests: 8 of 8 identical across both arms and all reps.

### Graph interactive (l2 oltp, synthetic micro)

Cell `graph_oltp_micro`: clean reps pin=3, new=3; container wall s pin 7.4, 7.1, 7.43 / new 5.93, 6.22, 6.29.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| point p50 ms | 0.934 | 0.918 | 0.98 | 7% | same (sub-ms, unreliable) | (skeleton-size cell; gap mapped from the larger cell) |
| point p99 ms | 1.59 | 1.47 | 0.92 | 43% | same | (skeleton-size cell; gap mapped from the larger cell) |
| 1-hop p50 ms | 1.18 | 1.14 | 0.96 | 12% | same | (skeleton-size cell; gap mapped from the larger cell) |
| 1-hop p99 ms | 1.4 | 1.54 | 1.11 | 14% | same | (skeleton-size cell; gap mapped from the larger cell) |
| 2-hop p50 ms | 2.6 | 2.23 | 0.86 | 11% | better | (skeleton-size cell; gap mapped from the larger cell) |
| 2-hop p99 ms | 65.3 | 3.98 | 0.06 | 36% | better | (skeleton-size cell; gap mapped from the larger cell) |
| 3-hop filtered p50 ms | 18.1 | 11.2 | 0.62 | 16% | better | (skeleton-size cell; gap mapped from the larger cell) |
| 3-hop filtered p99 ms | 54.2 | 40.6 | 0.75 | 107% | same |  |
| warm point p50 ms | 0.138 | 0.102 | 0.74 | 19% | better (sub-ms, unreliable) |  |
| warm point p99 ms | 0.223 | 0.192 | 0.86 | 16% | same (sub-ms, unreliable) |  |
| warm 1-hop p50 ms | 0.188 | 0.178 | 0.95 | 22% | same (sub-ms, unreliable) |  |
| warm 2-hop p50 ms | 0.872 | 0.514 | 0.59 | 24% | better (sub-ms, unreliable) |  |
| warm 3-hop filtered p50 ms | 17.1 | 8.96 | 0.52 | 23% | better |  |
| OLTP phase total s | 4.81 | 3.64 | 0.76 | 4% | better |  |
| insert p50 ms | 0.791 | 0.730 | 0.92 | 53% | same (sub-ms, unreliable) | (skeleton-size cell; gap mapped from the larger cell) |
| insert p99 ms | 2.11 | 1.79 | 0.85 | 73% | same |  |
| update p50 ms | 0.326 | 0.242 | 0.74 | 30% | same (sub-ms, unreliable) | (skeleton-size cell; gap mapped from the larger cell) |
| delete p50 ms | 0.643 | 0.509 | 0.79 | 60% | same (sub-ms, unreliable) | (skeleton-size cell; gap mapped from the larger cell) |
| ingest vertices+edges/s | 45,087 | 43,707 | 0.97 | 14% | same | (skeleton-size cell; gap mapped from the larger cell) |
| ingest total s | 0.950 | 0.980 | 1.03 | 13% | same | (skeleton-size cell; gap mapped from the larger cell) |
| peak anon MiB (sampled) | 2,662 | 1,323 | 0.50 | 23% | better | (skeleton-size cell; gap mapped from the larger cell) |
Answer digests: 8 of 8 identical across both arms and all reps.

### Graph analytics (l2 olap, LDBC SF1 persons+knows, GAV on)

Cell `graph_olap_sf1_gav`: clean reps pin=3, new=3; container wall s pin 108.0, 105.2, 103.0 / new 166.4, 168.6, 167.5.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| average friend age p50 ms | 50.2 | 20.4 | 0.41 | 19% | better | 2/10, 0.1x med, 4.7x best (ours = ArcadeDB (embedded, GAV) 42.84) [Sept, pooled] |
| average friend age p99 ms | 65.5 | 44.5 | 0.68 | 89% | same | 2/10, 0.1x med, 5.2x best (ours = ArcadeDB (embedded, GAV) 53.85) [Sept, pooled] |
| friends in same city p50 ms | 48.1 | 15.4 | 0.32 | 25% | better | 2/10, 0.1x med, 4.1x best (ours = ArcadeDB (embedded, GAV) 40.6) [Sept, pooled] |
| friends in same city p99 ms | 79.0 | 21.7 | 0.27 | 18% | better | 2/10, 0.1x med, 4.5x best (ours = ArcadeDB (server, GAV) 48.73) [Sept, pooled] |
| most friends p50 ms | 8.42 | 5.31 | 0.63 | 53% | same | 3/10, 0.1x med, 9.6x best (ours = ArcadeDB (server, GAV) 8.22) [Sept, pooled] |
| most friends p99 ms | 25.1 | 14.2 | 0.56 | 30% | better | 3/10, 0.2x med, 11.8x best (ours = ArcadeDB (server, GAV) 17.06) [Sept, pooled] |
| degree distribution p50 ms | 31.9 | 23.4 | 0.74 | 14% | better |  |
| triangle count p50 ms | 86,615 | 2,561 | 0.03 | 8% | better |  |
| cold first query ms | 122.3 | 136.7 | 1.12 | 37% | same |  |
| ingest vertices+edges/s | 53,666 | 53,818 | 1.00 | 6% | same | 5/10, 0.5x med, 6.2x best (ours = ArcadeDB (embedded) 8.82e+04) [Sept, pooled] |
| ingest total s | 3.55 | 3.54 | 1.00 | 6% | same | 3/10, 0.2x med, 4.6x best (ours = ArcadeDB (embedded) 2.16) [Sept, pooled] |
| view build s | 1.07 | 1.08 | 1.00 | 5% | same |  |
| peak anon MiB (sampled) | 2,782 | 2,778 | 1.00 | 1% | same | 8/10, 4.7x med, 12.4x best (ours = ArcadeDB (embedded) 2.695) [Sept, pooled] |
Answer digests: 5 of 5 identical across both arms and all reps.

### Graph analytics (l2 olap, LDBC SF1 persons+knows, GAV off)

Cell `graph_olap_sf1_nogav`: clean reps pin=3, new=3; container wall s pin 213.2, 193.1, 206.1 / new 195.3, 186.4, 191.0.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| average friend age p50 ms | 115.5 | 86.7 | 0.75 | 15% | better | 2/10, 0.1x med, 4.7x best (ours = ArcadeDB (embedded, GAV) 42.84) [Sept, pooled] |
| average friend age p99 ms | 128.2 | 110.2 | 0.86 | 53% | same | 2/10, 0.1x med, 5.2x best (ours = ArcadeDB (embedded, GAV) 53.85) [Sept, pooled] |
| friends in same city p50 ms | 117.7 | 85.3 | 0.72 | 15% | better | 2/10, 0.1x med, 4.1x best (ours = ArcadeDB (embedded, GAV) 40.6) [Sept, pooled] |
| friends in same city p99 ms | 180.3 | 103.5 | 0.57 | 60% | same | 2/10, 0.1x med, 4.5x best (ours = ArcadeDB (server, GAV) 48.73) [Sept, pooled] |
| most friends p50 ms | 44.9 | 35.6 | 0.79 | 28% | same | 3/10, 0.1x med, 9.6x best (ours = ArcadeDB (server, GAV) 8.22) [Sept, pooled] |
| most friends p99 ms | 63.7 | 51.9 | 0.82 | 51% | same | 3/10, 0.2x med, 11.8x best (ours = ArcadeDB (server, GAV) 17.06) [Sept, pooled] |
| degree distribution p50 ms | 63.1 | 42.6 | 0.68 | 23% | better |  |
| triangle count p50 ms | 24,404 | 17,878 | 0.73 | 12% | better |  |
| cold first query ms | 196.1 | 216.7 | 1.11 | 15% | same |  |
| ingest vertices+edges/s | 82,119 | 78,080 | 0.95 | 16% | same | 5/10, 0.5x med, 6.2x best (ours = ArcadeDB (embedded) 8.82e+04) [Sept, pooled] |
| ingest total s | 2.32 | 2.44 | 1.05 | 16% | same | 3/10, 0.2x med, 4.6x best (ours = ArcadeDB (embedded) 2.16) [Sept, pooled] |
| view build s | 0.000 | 0.000 | n/a | 0% | n/a |  |
| peak anon MiB (sampled) | 2,830 | 2,787 | 0.98 | 0% | same | 8/10, 4.7x med, 12.4x best (ours = ArcadeDB (embedded) 2.695) [Sept, pooled] |
Answer digests: 5 of 5 identical across both arms and all reps.

### Time series (l4, native TIMESERIES type, ts100)

Cell `ts_native_ts100`: clean reps pin=3, new=3; container wall s pin 302.0, 299.0, 293.1 / new 294.2, 296.9, 283.9.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| newest reading p50 ms | 3.68 | 0.188 | 0.05 | 25% | better | 4/6, 1.1x med, 193.7x best (ours = ArcadeDB (embedded, native time series) 0.4261) [Sept, pooled] |
| newest reading p99 ms | 5.25 | 3.38 | 0.64 | 9% | better | 4/6, 2.0x med, 206.6x best (ours = ArcadeDB (embedded, native time series) 1.653) [Sept, pooled] |
| 12h aggregate p50 ms | 3.65 | 3.83 | 1.05 | 32% | same | 2/6, 0.3x med, 2.1x best (ours = ArcadeDB (server, native time series) 3.81) [Sept, pooled] |
| 12h aggregate p99 ms | 110.4 | 67.9 | 0.62 | 122% | same | 4/6, 4.0x med, 10.4x best (ours = ArcadeDB (embedded, native time series) 45.26) [Sept, pooled] |
| per-host hourly p50 ms | 367.6 | 331.0 | 0.90 | 13% | same |  |
| high-usage p50 ms | 661.7 | 657.6 | 0.99 | 13% | same |  |
| grouped, ordered, limited p50 ms | 3.78 | 3.69 | 0.98 | 51% | same |  |
| cold first query ms | 68.1 | 63.7 | 0.94 | 44% | same |  |
| ingest points/s | 1,679,431 | 1,603,799 | 0.95 | 14% | same |  |
| ingest total s | 1.54 | 1.62 | 1.05 | 12% | same |  |
| ingest s (load only) | 1.54 | 1.62 | 1.05 | 12% | same |  |
| index s | 0.000 | 0.000 | n/a | 0% | n/a |  |
| peak anon MiB (sampled) | 4,047 | 4,086 | 1.01 | 4% | same | 6/6, 4.1x med, 5.7x best (ours = ArcadeDB (server, native time series) 3.941) [Sept, pooled] |
Answer digests: 6 of 6 identical across both arms and all reps.

### Dense (l3d lane row, fp32, 100k SIFT)

Cell `dense_fp32_tiny`: clean reps pin=3, new=3; container wall s pin 25.1, 24.3, 26.3 / new 24.3, 26.0, 28.9.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| ingest+index vectors/s | 5,393 | 5,108 | 0.95 | 20% | same | 16/22, 1.7x med, 26.6x best (ours = ArcadeDB (embedded, fp32) 6447) [Sept, pooled] |
| ingest+index total s | 18.5 | 19.6 | 1.06 | 21% | same | 10/22, 0.9x med, 19.7x best (ours = ArcadeDB (embedded, fp32) 155.1) [Sept, pooled] |
| ingest s | 2.13 | 2.08 | 0.98 | 17% | same |  |
| index s | 16.3 | 17.2 | 1.06 | 22% | same |  |
| lane search p50 ms (one pass, cold) | 0.681 | 0.733 | 1.08 | 7% | same (sub-ms, unreliable) | 8/22, 0.7x med, 2.1x best (ours = ArcadeDB (embedded, int8) 1.35) [Sept, pooled] |
| lane search p99 ms (one pass, cold) | 2.6 | 2.52 | 0.97 | 14% | same | 10/22, 0.6x med, 2.8x best (ours = ArcadeDB (embedded, int8) 2.246) [Sept, pooled] |
| recall@10 | 0.999 | 0.999 | 1.00 | 0% | same |  |
| peak anon MiB (sampled) | 2,606 | 2,631 | 1.01 | 3% | same | 14/22, 2.0x med, 186.9x best (ours = ArcadeDB (embedded, fp32) 7.327) [Sept, pooled] |
Answer digests: none recorded by this lane.

### Dense (l3d lane row, int8, 100k SIFT)

Cell `dense_int8_tiny`: clean reps pin=3, new=3; container wall s pin 26.9, 25.4, 24.5 / new 26.5, 25.7, 24.6.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| ingest+index vectors/s | 5,008 | 5,090 | 1.02 | 12% | same | 16/22, 1.7x med, 26.6x best (ours = ArcadeDB (embedded, fp32) 6447) [Sept, pooled] |
| ingest+index total s | 20.0 | 19.6 | 0.98 | 12% | same | 10/22, 0.9x med, 19.7x best (ours = ArcadeDB (embedded, fp32) 155.1) [Sept, pooled] |
| ingest s | 2.62 | 2.11 | 0.81 | 11% | better |  |
| index s | 16.9 | 17.3 | 1.03 | 13% | same |  |
| lane search p50 ms (one pass, cold) | 0.775 | 0.735 | 0.95 | 20% | same (sub-ms, unreliable) | 8/22, 0.7x med, 2.1x best (ours = ArcadeDB (embedded, int8) 1.35) [Sept, pooled] |
| lane search p99 ms (one pass, cold) | 2.01 | 1.63 | 0.81 | 58% | same | 10/22, 0.6x med, 2.8x best (ours = ArcadeDB (embedded, int8) 2.246) [Sept, pooled] |
| recall@10 | 0.993 | 0.993 | 1.00 | 0% | same |  |
| peak anon MiB (sampled) | 2,589 | 2,683 | 1.04 | 5% | same | 14/22, 2.0x med, 186.9x best (ours = ArcadeDB (embedded, fp32) 7.327) [Sept, pooled] |
Answer digests: none recorded by this lane.

### Sparse (l3s multipass overlay, int8, BigANN 100k)

Cell `sparse_int8_tiny`: clean reps pin=3, new=3; container wall s pin 35.3, 39.2, 44.0 / new 37.9, 44.6, 35.2.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| cold p50 ms | 7.88 | 8.21 | 1.04 | 46% | same | 5/5, 3.5x med, 4.5x best (ours = ArcadeDB (embedded, int8) 3.941) [Oct tiny] |
| cold p99 ms | 22.9 | 25.5 | 1.11 | 43% | same | 5/5, 3.8x med, 8.0x best (ours = ArcadeDB (embedded, int8) 9.573) [Oct tiny] |
| warm p50 ms | 7.18 | 7.01 | 0.98 | 46% | same | 5/5, 3.4x med, 4.2x best (ours = ArcadeDB (embedded, int8) 3.635) [Oct tiny] |
| warm p99 ms | 24.7 | 22.0 | 0.89 | 37% | same | 5/5, 4.5x med, 6.9x best (ours = ArcadeDB (embedded, int8) 7.587) [Oct tiny] |
| recall@10 (warm) | 0.996 | 1 | 1.00 | 0% | same |  |
| ingest+index vectors/s | 8,418 | 8,511 | 1.01 | 11% | same | 2/5, 0.7x med, 1.1x best (ours = ArcadeDB (embedded, int8) 1.162e+04) [Oct tiny] |
| ingest+index total s | 11.9 | 11.8 | 0.99 | 12% | same | 2/5, 0.2x med, 1.1x best (ours = ArcadeDB (embedded, int8) 8.61) [Oct tiny] |
| peak anon MiB (sampled) | 3,275 | 3,108 | 0.95 | 1% | same | 4/5, 2.3x med, 21.6x best (ours = ArcadeDB (embedded, int8) 3.03) [Oct tiny] |
Answer digests: none recorded by this lane.

### Sparse (l3s multipass overlay, fp32, BigANN 100k)

Cell `sparse_fp32_tiny`: clean reps pin=3, new=3; container wall s pin 34.2, 34.7, 33.6 / new 32.1, 33.0, 28.5.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| cold p50 ms | 7.02 | 6.32 | 0.90 | 21% | same | 5/5, 3.5x med, 4.5x best (ours = ArcadeDB (embedded, int8) 3.941) [Oct tiny] |
| cold p99 ms | 24.5 | 20.3 | 0.83 | 25% | same | 5/5, 3.8x med, 8.0x best (ours = ArcadeDB (embedded, int8) 9.573) [Oct tiny] |
| warm p50 ms | 6.16 | 5.31 | 0.86 | 19% | same | 5/5, 3.4x med, 4.2x best (ours = ArcadeDB (embedded, int8) 3.635) [Oct tiny] |
| warm p99 ms | 19.6 | 15.0 | 0.77 | 25% | same | 5/5, 4.5x med, 6.9x best (ours = ArcadeDB (embedded, int8) 7.587) [Oct tiny] |
| recall@10 (warm) | 1 | 1 | 1.00 | 0% | same |  |
| ingest+index vectors/s | 8,897 | 8,953 | 1.01 | 12% | same | 2/5, 0.7x med, 1.1x best (ours = ArcadeDB (embedded, int8) 1.162e+04) [Oct tiny] |
| ingest+index total s | 11.2 | 11.2 | 0.99 | 12% | same | 2/5, 0.2x med, 1.1x best (ours = ArcadeDB (embedded, int8) 8.61) [Oct tiny] |
| peak anon MiB (sampled) | 3,468 | 3,411 | 0.98 | 16% | same | 4/5, 2.3x med, 21.6x best (ours = ArcadeDB (embedded, int8) 3.03) [Oct tiny] |
Answer digests: none recorded by this lane.

### Cross-model (e2 hybrid, 50k products)

Cell `e2_hybrid_50k`: clean reps pin=3, new=3; container wall s pin 16.3, 16.2, 17.5 / new 17.9, 16.9, 16.4.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| transaction p50 ms | 1.73 | 1.98 | 1.14 | 32% | same | 1/4, 0.3x med, 0.3x best (ours = ArcadeDB (one transaction) 1.707) [Oct e2] |
| transaction p99 ms | 2.52 | 2.7 | 1.07 | 96% | same | 1/4, 0.4x med, 0.4x best (ours = ArcadeDB (one transaction) 3.189) [Oct e2] |
| retrieval p50 ms | 2.81 | 3.1 | 1.11 | 12% | same | 2/5, 0.3x med, 1.1x best (ours = ArcadeDB (one transaction) 2.619) [Oct e2] |
| graph-filtered search p50 ms | 2.06 | 2.38 | 1.16 | 36% | same | 3/3, 1.0x med, 5.5x best (ours = ArcadeDB (one transaction) 6.814) [Oct e2] |
| retrieval recall@10 | 0.763 | 0.775 | 1.02 | 2% | same |  |
| filtered recall@10 | 1 | 1 | 1.00 | 0% | same |  |
| ingest+index vertices+edges/s | 16,807 | 17,241 | 1.03 | 14% | same | 2/5, 0.8x med, 1.2x best (ours = ArcadeDB (one transaction) 2.105e+04) [Oct e2] |
| ingest+index total s | 11.9 | 11.6 | 0.97 | 16% | same | 2/5, 0.3x med, 1.2x best (ours = ArcadeDB (one transaction) 9.5) [Oct e2] |
| ingest s | 2.58 | 2.6 | 1.01 | 16% | same |  |
| index s | 9.32 | 9 | 0.97 | 24% | same |  |
| peak anon MiB (sampled) | 1,872 | 2,283 | 1.22 | 19% | WORSE | 5/5, 2.7x med, 19.5x best (ours = ArcadeDB (one transaction) 2.411) [Oct e2] |
Answer digests: 3 of 3 identical across both arms and all reps.


#### Published gaps (behind the median engine) that newest main closed or narrowed

- docs_oltp_sf0.1 / peak anon MiB (sampled): published 5.2x behind the median; laptop new/pin 0.56 (spread 1%) -> projected 2.9x, narrowed
- docs_olap_tpch1 / cold first query ms: published 4.1x behind the median; laptop new/pin 0.19 (spread 12%) -> projected 0.8x, CLOSED (projected at or below the median)
- docs_olap_tpch1 / Q1 p50 ms: published 3.8x behind the median; laptop new/pin 0.15 (spread 29%) -> projected 0.6x, CLOSED (projected at or below the median)
- docs_olap_tpch1 / Q1 p99 ms (max of 5): published 3.8x behind the median; laptop new/pin 0.18 (spread 13%) -> projected 0.7x, CLOSED (projected at or below the median)
- docs_olap_tpch1 / top parts p50 ms: published 3.5x behind the median; laptop new/pin 0.26 (spread 18%) -> projected 0.9x, CLOSED (projected at or below the median)
- docs_olap_tpch1 / ship mode p50 ms: published 3.1x behind the median; laptop new/pin 0.11 (spread 40%) -> projected 0.3x, CLOSED (projected at or below the median)
- docs_olap_tpch1 / by month p50 ms: published 2.9x behind the median; laptop new/pin 0.15 (spread 10%) -> projected 0.4x, CLOSED (projected at or below the median)
- docs_oltp_sf0.1 / ingest s (load only): published 2.3x behind the median; laptop new/pin 0.46 (spread 13%) -> projected 1.1x, narrowed
- docs_olap_tpch1 / ingest s (load only): published 2.3x behind the median; laptop new/pin 0.41 (spread 11%) -> projected 0.9x, CLOSED (projected at or below the median)
- graph_oltp_sf1 / insert p50 ms: published 2.2x behind the median; laptop new/pin 0.75 (spread 4%) -> projected 1.6x, narrowed [sub-ms on the laptop, unreliable]
- docs_oltp_sf0.1 / ingest documents/s: published 2.1x behind the median; laptop new/pin 2.05 (spread 12%) -> projected 1.0x, narrowed
- docs_olap_tpch1 / ingest documents/s: published 2.1x behind the median; laptop new/pin 2.31 (spread 11%) -> projected 0.9x, CLOSED (projected at or below the median)
- docs_oltp_sf0.1 / ingest total s: published 2.1x behind the median; laptop new/pin 0.49 (spread 13%) -> projected 1.0x, narrowed
- docs_olap_tpch1 / ingest total s: published 2.1x behind the median; laptop new/pin 0.43 (spread 11%) -> projected 0.9x, CLOSED (projected at or below the median)
- ts_native_ts100 / newest reading p99 ms: published 2.0x behind the median; laptop new/pin 0.64 (spread 9%) -> projected 1.3x, narrowed
- graph_oltp_sf1 / update p50 ms: published 1.4x behind the median; laptop new/pin 0.81 (spread 14%) -> projected 1.1x, narrowed [sub-ms on the laptop, unreliable]
- docs_oltp_sf0.1 / insert p50 ms: published 1.3x behind the median; laptop new/pin 0.51 (spread 18%) -> projected 0.7x, CLOSED (projected at or below the median) [sub-ms on the laptop, unreliable]
- ts_native_ts100 / newest reading p50 ms: published 1.1x behind the median; laptop new/pin 0.05 (spread 25%) -> projected 0.1x, CLOSED (projected at or below the median)

#### Published gaps unchanged on newest main

- graph_oltp_sf1 / peak anon MiB (sampled): published 6.0x behind the median; laptop new/pin 0.98 (spread 2%)
- graph_olap_sf1_gav / peak anon MiB (sampled): published 4.7x behind the median; laptop new/pin 1.00 (spread 1%)
- graph_olap_sf1_nogav / peak anon MiB (sampled): published 4.7x behind the median; laptop new/pin 0.98 (spread 0%)
- sparse_int8_tiny / warm p99 ms: published 4.5x behind the median; laptop new/pin 0.89 (spread 37%)
- sparse_fp32_tiny / warm p99 ms: published 4.5x behind the median; laptop new/pin 0.77 (spread 25%)
- docs_oltp_sf0.1 / index s: published 4.3x behind the median; laptop new/pin 0.93 (spread 18%)
- docs_olap_tpch1 / index s: published 4.3x behind the median; laptop new/pin 0.93 (spread 23%)
- ts_native_ts100 / peak anon MiB (sampled): published 4.1x behind the median; laptop new/pin 1.01 (spread 4%)
- ts_native_ts100 / 12h aggregate p99 ms: published 4.0x behind the median; laptop new/pin 0.62 (spread 122%)
- sparse_int8_tiny / cold p99 ms: published 3.8x behind the median; laptop new/pin 1.11 (spread 43%)
- sparse_fp32_tiny / cold p99 ms: published 3.8x behind the median; laptop new/pin 0.83 (spread 25%)
- sparse_int8_tiny / cold p50 ms: published 3.5x behind the median; laptop new/pin 1.04 (spread 46%)
- sparse_fp32_tiny / cold p50 ms: published 3.5x behind the median; laptop new/pin 0.90 (spread 21%)
- sparse_int8_tiny / warm p50 ms: published 3.4x behind the median; laptop new/pin 0.98 (spread 46%)
- sparse_fp32_tiny / warm p50 ms: published 3.4x behind the median; laptop new/pin 0.86 (spread 19%)
- graph_oltp_sf1 / point p50 ms: published 3.2x behind the median; laptop new/pin 0.93 (spread 17%) [sub-ms on the laptop, unreliable]
- graph_oltp_sf1 / point p99 ms: published 2.6x behind the median; laptop new/pin 1.05 (spread 36%)
- docs_oltp_sf0.1 / OLTP ops/s: published 2.5x behind the median; laptop new/pin 0.99 (spread 17%)
- sparse_int8_tiny / peak anon MiB (sampled): published 2.3x behind the median; laptop new/pin 0.95 (spread 1%)
- sparse_fp32_tiny / peak anon MiB (sampled): published 2.3x behind the median; laptop new/pin 0.98 (spread 16%)
- dense_fp32_tiny / peak anon MiB (sampled): published 2.0x behind the median; laptop new/pin 1.01 (spread 3%)
- dense_int8_tiny / peak anon MiB (sampled): published 2.0x behind the median; laptop new/pin 1.04 (spread 5%)
- dense_fp32_tiny / ingest+index vectors/s: published 1.7x behind the median; laptop new/pin 0.95 (spread 20%)
- dense_int8_tiny / ingest+index vectors/s: published 1.7x behind the median; laptop new/pin 1.02 (spread 12%)
- docs_oltp_sf0.1 / delete p50 ms: published 1.6x behind the median; laptop new/pin 1.07 (spread 13%) [sub-ms on the laptop, unreliable]
- docs_oltp_sf0.1 / new-order p99 ms: published 1.1x behind the median; laptop new/pin 1.34 (spread 94%)
- e2_hybrid_50k / graph-filtered search p50 ms: published 1.0x behind the median; laptop new/pin 1.16 (spread 36%)

#### Metrics that got WORSE on newest main (any metric, > 10% and beyond the spread)

- e2_hybrid_50k / peak anon MiB (sampled): pin 1872 -> new 2283 (ratio 1.22, spread 19%; pin reps [1818.0, 2177.6, 1872.3], new reps [2516.9, 2283.0, 2139.1]) [published gap 2.7x]
- docs_olap_tpch1 / peak anon MiB (sampled): pin 4003 -> new 4667 (ratio 1.17, spread 1%; pin reps [4002.9, 4035.6, 3998.9], new reps [4693.5, 4653.8, 4666.9]) [published gap 5.2x]

### Pair conditions (load, P-core clock, power profile) and flags

| cell | rep | pin load1 start/end | new load1 start/end | pin clock MHz | new clock MHz | clock diff | foreign CPU on 0-3, cores (pin/new) | host mem stall some ms, swap-in pages, own-cgroup stall ms (pin / new) | pkg temp, cpu0-3 throttle events/s (pin / new) | profile | flags |
|---|---|---|---|---|---|---|---|---|---|---|---|
| docs_oltp_sf0.01 | 1 | 6.26/7.62 | 7.62/7.73 | 3975 | 3656 | 8% | 0.14/not recorded | 23, 200, 26 / 1, 65, 4 | not recorded / not recorded | balanced | load>6, mem stall, swap-in |
| docs_oltp_sf0.01 | 2 | 7.73/7.43 | 7.43/7.16 | 2978 | 3269 | 9% | 0.06/not recorded | 3, 90, 11 / 0, 1534, 0 | not recorded / not recorded | balanced | load>6, mem stall, swap-in |
| docs_oltp_sf0.01 | 3 | 7.16/6.99 | 6.99/6.83 | 3248 | 3644 | 11% | not recorded/not recorded | 0, 120, 2 / 1, 18, 3 | not recorded / not recorded | balanced | load>6, clock diff>10%, mem stall, swap-in |
| docs_oltp_sf0.1 | 1 | 8.91/8.25 | 8.25/8.35 | 2809 | 2965 | 5% | 0.19/0.10 | not recorded / not recorded | not recorded / not recorded | balanced | load>6 |
| docs_oltp_sf0.1 | 2 | 8.35/7.31 | 7.31/7.34 | 3200 | 3251 | 2% | 0.09/0.21 | not recorded / not recorded | not recorded / not recorded | balanced | load>6 |
| docs_oltp_sf0.1 | 3 | 7.34/7.37 | 7.37/7.15 | 3529 | 3106 | 12% | 0.13/0.16 | not recorded / not recorded | not recorded / not recorded | balanced | load>6, clock diff>10% |
| docs_olap_tpch1 | 1 | 7.07/6.38 | 6.38/7.66 | 3341 | 3219 | 4% | 0.20/0.12 | not recorded / not recorded | not recorded / not recorded | balanced | load>6 |
| docs_olap_tpch1 | 2 | 7.66/6.39 | 6.39/8.91 | 3286 | 2910 | 11% | 0.21/0.17 | not recorded / not recorded | not recorded / not recorded | balanced | load>6, clock diff>10% |
| docs_olap_tpch1 | 3 | 6.14/6.20 | 6.20/7.25 | 3593 | 3245 | 10% | 0.20/0.17 | not recorded / not recorded | not recorded / not recorded | balanced | load>6 |
| graph_oltp_sf1 | 1 | 7.15/7.55 | 7.67/7.65 | 3313 | 3511 | 6% | 0.20/0.21 | not recorded / not recorded | not recorded / not recorded | balanced | load>6 |
| graph_oltp_sf1 | 2 | 7.65/7.06 | 7.06/6.72 | 3209 | 3215 | 0% | 0.16/0.12 | not recorded / not recorded | not recorded / not recorded | balanced | load>6 |
| graph_oltp_sf1 | 3 | 6.72/7.15 | 7.15/7.10 | 3219 | 3146 | 2% | 0.20/0.10 | not recorded / not recorded | not recorded / not recorded | balanced | load>6 |
| graph_oltp_micro | 1 | 6.83/6.77 | 6.77/6.96 | 3094 | 2983 | 4% | 0.06/0.07 | 0, 75, 0 / 0, 51, 0 | not recorded / not recorded | balanced | load>6, mem stall, swap-in |
| graph_oltp_micro | 2 | 6.96/6.89 | 6.89/6.82 | 3012 | 3027 | 0% | 0.05/0.11 | 0, 31, 0 / 0, 275, 0 | not recorded / not recorded | balanced | load>6, mem stall, swap-in |
| graph_oltp_micro | 3 | 6.82/6.83 | 6.83/6.79 | 2763 | 2849 | 3% | 0.07/0.03 | 0, 135, 0 / 0, 957, 0 | not recorded / not recorded | balanced | load>6, mem stall, swap-in |
| graph_olap_sf1_gav | 1 | 6.82/4.62 | 4.62/3.69 | 3609 | 3353 | 7% | 0.10/0.12 | 3, 324, 0 / 1, 347, 0 | not recorded / not recorded | balanced | load>6, mem stall, swap-in |
| graph_olap_sf1_gav | 2 | 3.69/5.78 | 5.78/3.92 | 3662 | 3202 | 13% | 0.13/0.16 | 1, 394, 0 / 2, 2086, 0 | not recorded / not recorded | balanced | clock diff>10%, mem stall, swap-in |
| graph_olap_sf1_gav | 3 | 3.85/3.80 | 3.80/3.86 | 3709 | 3304 | 11% | 0.16/0.14 | 3, 19771, 0 / 11, 27254, 0 | not recorded / not recorded | balanced | clock diff>10%, mem stall, swap-in |
| graph_olap_sf1_nogav | 1 | 3.86/5.79 | 5.73/3.51 | 3450 | 3476 | 1% | 0.19/0.26 | 3, 1549, 0 / 6, 1401, 0 | not recorded / not recorded | balanced | mem stall, swap-in |
| graph_olap_sf1_nogav | 2 | 3.51/3.74 | 3.74/4.02 | 3640 | 3488 | 4% | 0.14/0.15 | 26, 1349, 0 / 14, 646, 0 | not recorded / not recorded | balanced | mem stall, swap-in |
| graph_olap_sf1_nogav | 3 | 4.02/6.27 | 6.27/6.26 | 3521 | 3188 | 9% | 0.22/0.26 | 423, 51054, 0 / 96, 13758, 0 | not recorded / not recorded | balanced | load>6, mem stall, swap-in |
| ts_native_ts100 | 1 | 6.61/5.77 | 5.77/4.52 | 3086 | 3183 | 3% | 0.18/0.18 | not recorded / not recorded | not recorded / not recorded | balanced | load>6 |
| ts_native_ts100 | 2 | 4.52/4.34 | 4.34/5.20 | 3266 | 3114 | 5% | 0.21/0.22 | not recorded / not recorded | not recorded / not recorded | balanced | clean |
| ts_native_ts100 | 3 | 5.20/3.86 | 3.86/3.70 | 3425 | 3556 | 4% | 0.19/0.15 | not recorded / not recorded | not recorded / not recorded | balanced | clean |
| dense_fp32_tiny | 1 | 3.70/3.87 | 3.87/3.91 | 4138 | 3953 | 4% | 0.10/0.09 | not recorded / not recorded | not recorded / not recorded | balanced | clean |
| dense_fp32_tiny | 2 | 3.91/4.15 | 4.15/5.25 | 3822 | 3695 | 3% | 0.12/0.10 | not recorded / not recorded | not recorded / not recorded | balanced | clean |
| dense_fp32_tiny | 3 | 5.25/5.36 | 5.36/6.10 | 3680 | 3612 | 2% | 0.10/0.10 | not recorded / not recorded | not recorded / not recorded | balanced | load>6 |
| dense_int8_tiny | 1 | 6.10/6.19 | 6.19/6.76 | 3487 | 3362 | 4% | 0.10/0.08 | 558, 264, 580 / 689, 78, 1689 | not recorded / not recorded | balanced | load>6, mem stall, swap-in |
| dense_int8_tiny | 2 | 6.76/6.73 | 6.73/6.57 | 3353 | 3590 | 7% | 0.06/0.07 | 536, 42, 1153 / 503, 166, 1940 | not recorded / not recorded | balanced | load>6, mem stall, swap-in |
| dense_int8_tiny | 3 | 6.57/6.39 | 6.39/6.03 | 3533 | 3481 | 1% | 0.05/0.06 | 295, 62, 1119 / 291, 304, 1378 | not recorded / not recorded | balanced | load>6, mem stall, swap-in |
| sparse_int8_tiny | 1 | 7.10/7.24 | 7.24/7.13 | 3278 | 3174 | 3% | 0.09/0.12 | not recorded / not recorded | not recorded / not recorded | balanced | load>6 |
| sparse_int8_tiny | 2 | 7.13/7.68 | 7.68/9.00 | 3316 | 3084 | 7% | 0.17/0.22 | not recorded / not recorded | not recorded / not recorded | balanced | load>6 |
| sparse_int8_tiny | 3 | 9.00/10.23 | 10.23/8.80 | 2980 | 3404 | 12% | 0.17/0.08 | not recorded / not recorded | not recorded / not recorded | balanced | load>6, clock diff>10% |
| sparse_fp32_tiny | 1 | 8.80/8.13 | 8.13/7.67 | 3476 | 3282 | 6% | 0.09/0.08 | not recorded / not recorded | not recorded / not recorded | balanced | load>6 |
| sparse_fp32_tiny | 2 | 7.67/8.04 | 8.04/7.43 | 3344 | 3183 | 5% | 0.10/0.09 | not recorded / not recorded | not recorded / not recorded | balanced | load>6 |
| sparse_fp32_tiny | 3 | 7.23/7.17 | 7.17/6.61 | 3287 | 3571 | 8% | 0.08/0.04 | not recorded / not recorded | not recorded / not recorded | balanced | load>6 |
| e2_hybrid_50k | 1 | 6.03/5.51 | 5.51/5.73 | 3393 | 3526 | 4% | 0.06/0.10 | 0, 50, 0 / 0, 18, 0 | not recorded / not recorded | balanced | load>6, mem stall, swap-in |
| e2_hybrid_50k | 2 | 5.59/5.64 | 5.64/6.08 | 3214 | 3167 | 1% | 0.11/0.13 | 0, 89, 0 / 0, 91, 0 | not recorded / not recorded | balanced | load>6, mem stall, swap-in |
| e2_hybrid_50k | 3 | 6.08/6.69 | 6.69/6.82 | 3087 | 3208 | 4% | 0.09/0.09 | 0, 20, 0 / 0, 25, 0 | not recorded / not recorded | balanced | load>6, mem stall, swap-in |

## Under the `power-saver` power profile (before 06:19Z; never compared with balanced rows)

### Documents OLTP (l1tpc oltp, TPC-H SF0.01 ingest)

Cell `docs_oltp_sf0.01`: clean reps pin=3, new=3; container wall s pin 11.8, 11.8, 11.5 / new 9.83, 10.6, 9.54.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| ingest documents/s | 14,527 | 17,564 | 1.21 | 7% | better | (skeleton-size cell; gap mapped from the larger cell) |
| ingest total s | 4.28 | 3.54 | 0.83 | 7% | better | (skeleton-size cell; gap mapped from the larger cell) |
| ingest s (load only) | 3.56 | 3.02 | 0.85 | 7% | better | (skeleton-size cell; gap mapped from the larger cell) |
| index s | 0.500 | 0.520 | 1.04 | 52% | same | (skeleton-size cell; gap mapped from the larger cell) |
| new-order p50 ms | 1.86 | 1.47 | 0.79 | 12% | better | (skeleton-size cell; gap mapped from the larger cell) |
| new-order p99 ms | 3.37 | 2.36 | 0.70 | 85% | same | (skeleton-size cell; gap mapped from the larger cell) |
| payment p50 ms | 0.531 | 0.454 | 0.85 | 9% | better (sub-ms, unreliable) | (skeleton-size cell; gap mapped from the larger cell) |
| insert p50 ms | 0.764 | 0.178 | 0.23 | 133% | same (sub-ms, unreliable) | (skeleton-size cell; gap mapped from the larger cell) |
| read p50 ms | 0.095 | 0.075 | 0.79 | 25% | same (sub-ms, unreliable) | (skeleton-size cell; gap mapped from the larger cell) |
| update p50 ms | 0.451 | 0.183 | 0.41 | 61% | same (sub-ms, unreliable) | (skeleton-size cell; gap mapped from the larger cell) |
| delete p50 ms | 0.610 | 0.628 | 1.03 | 51% | same (sub-ms, unreliable) | (skeleton-size cell; gap mapped from the larger cell) |
| OLTP ops/s | 804.4 | 1,002 | 1.25 | 19% | better | (skeleton-size cell; gap mapped from the larger cell) |
| cold first query ms | 228.2 | 195.7 | 0.86 | 20% | same |  |
| peak anon MiB (sampled) | 1,612 | 1,001 | 0.62 | 54% | same | (skeleton-size cell; gap mapped from the larger cell) |
Answer digests: 6 of 6 identical across both arms and all reps.

### Documents OLTP (l1tpc oltp, TPC-H SF0.1 ingest)

Cell `docs_oltp_sf0.1`: clean reps pin=3, new=3; container wall s pin 44.6, 44.3, 44.7 / new 25.1, 23.9, 24.5.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| ingest documents/s | 16,254 | 33,856 | 2.08 | 8% | better | 6/8, 2.1x med, 11.0x best (ours = ArcadeDB (embedded) 4.679e+04) [Oct tpch1] |
| ingest total s | 38.2 | 18.3 | 0.48 | 8% | better | 6/8, 2.1x med, 11.0x best (ours = ArcadeDB (embedded) 132.5) [Oct tpch1] |
| ingest s (load only) | 35.9 | 16.2 | 0.45 | 7% | better | 6/8, 2.3x med, 10.5x best (ours = ArcadeDB (embedded) 126.3) [Oct tpch1] |
| index s | 2.26 | 2.17 | 0.96 | 14% | same | 4/5, 4.3x med, 610.5x best (ours = ArcadeDB (embedded) 6.105) [Oct tpch1] |
| new-order p50 ms | 1.19 | 1.1 | 0.92 | 6% | same | 4/7, 0.9x med, 38.2x best (ours = ArcadeDB (embedded) 0.458) [Oct tpch1] |
| new-order p99 ms | 4.35 | 3.15 | 0.73 | 39% | same | 5/7, 1.1x med, 33.3x best (ours = ArcadeDB (embedded) 0.9) [Oct tpch1] |
| payment p50 ms | 0.508 | 0.470 | 0.93 | 30% | same (sub-ms, unreliable) | 4/7, 0.4x med, 19.6x best (ours = ArcadeDB (embedded) 0.196) [Oct tpch1] |
| insert p50 ms | 0.219 | 0.150 | 0.68 | 197% | same (sub-ms, unreliable) | 5/7, 1.3x med, 17.2x best (ours = ArcadeDB (embedded) 0.103) [Oct tpch1] |
| read p50 ms | 0.076 | 0.072 | 0.95 | 12% | same (sub-ms, unreliable) | 2/8, 0.3x med, 15.0x best (ours = ArcadeDB (embedded) 0.03) [Oct tpch1] |
| update p50 ms | 0.210 | 0.167 | 0.80 | 21% | same (sub-ms, unreliable) | 4/7, 0.8x med, 14.3x best (ours = ArcadeDB (embedded) 0.086) [Oct tpch1] |
| delete p50 ms | 0.541 | 0.506 | 0.94 | 3% | same (sub-ms, unreliable) | 5/7, 1.6x med, 37.2x best (ours = ArcadeDB (embedded) 0.186) [Oct tpch1] |
| OLTP ops/s | 1,070 | 1,213 | 1.13 | 8% | better | 4/7, 2.5x med, 8.2x best (ours = ArcadeDB (embedded) 2586) [Oct tpch1] |
| cold first query ms | 326.1 | 256.9 | 0.79 | 31% | same |  |
| peak anon MiB (sampled) | 3,044 | 1,976 | 0.65 | 24% | better | 7/8, 5.2x med, 15.0x best (ours = ArcadeDB (embedded) 6.368) [Oct tpch1] |
Answer digests: 6 of 6 identical across both arms and all reps.

### Documents analytics (l1tpc olap, TPC-H SF1 = published tpch1; 5 iterations per query)

Cell `docs_olap_tpch1`: clean reps pin=2, new=1; container wall s pin 818.5, 806.8 / new 229.8.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| Q1 p50 ms | 34,804 | 4,235 | 0.12 | n/a (n<2) | better (n<2 per arm, no spread) | 6/8, 3.8x med, 738.4x best (ours = ArcadeDB (embedded) 1.233e+04) [Oct tpch1] |
| Q1 p99 ms (max of 5) | 34,946 | 4,325 | 0.12 | n/a (n<2) | better (n<2 per arm, no spread) | 6/8, 3.8x med, 709.2x best (ours = ArcadeDB (embedded) 1.246e+04) [Oct tpch1] |
| Q6 p50 ms | 2,196 | 658.6 | 0.30 | n/a (n<2) | better (n<2 per arm, no spread) | 4/8, 0.6x med, 111.9x best (ours = ArcadeDB (embedded) 745.5) [Oct tpch1] |
| top parts p50 ms | 22,989 | 6,236 | 0.27 | n/a (n<2) | better (n<2 per arm, no spread) | 7/8, 3.5x med, 155.2x best (ours = ArcadeDB (embedded) 8138) [Oct tpch1] |
| ship mode p50 ms | 12,169 | 938.4 | 0.08 | n/a (n<2) | better (n<2 per arm, no spread) | 6/8, 3.1x med, 717.7x best (ours = ArcadeDB (embedded) 4041) [Oct tpch1] |
| by month p50 ms | 17,764 | 2,249 | 0.13 | n/a (n<2) | better (n<2 per arm, no spread) | 7/8, 2.9x med, 145.7x best (ours = ArcadeDB (embedded) 6299) [Oct tpch1] |
| cold first query ms | 38,502 | 6,063 | 0.16 | n/a (n<2) | better (n<2 per arm, no spread) | 6/8, 4.1x med, 528.0x best (ours = ArcadeDB (embedded) 6517) [Oct tpch1] |
| ingest documents/s | 17,391 | 40,555 | 2.33 | n/a (n<2) | better (n<2 per arm, no spread) | 6/8, 2.1x med, 11.0x best (ours = ArcadeDB (embedded) 4.679e+04) [Oct tpch1] |
| ingest total s | 356.6 | 152.9 | 0.43 | n/a (n<2) | better (n<2 per arm, no spread) | 6/8, 2.1x med, 11.0x best (ours = ArcadeDB (embedded) 132.5) [Oct tpch1] |
| ingest s (load only) | 339.7 | 137.6 | 0.41 | n/a (n<2) | better (n<2 per arm, no spread) | 6/8, 2.3x med, 10.5x best (ours = ArcadeDB (embedded) 126.3) [Oct tpch1] |
| index s | 16.8 | 15.3 | 0.91 | n/a (n<2) | same (n<2 per arm, no spread) | 4/5, 4.3x med, 610.5x best (ours = ArcadeDB (embedded) 6.105) [Oct tpch1] |
| peak anon MiB (sampled) | 4,016 | 4,737 | 1.18 | n/a (n<2) | WORSE (n<2 per arm, no spread) | 7/8, 5.2x med, 15.0x best (ours = ArcadeDB (embedded) 6.368) [Oct tpch1] |
Answer digests: 5 of 5 identical across both arms and all reps.

### Graph interactive (l2 oltp, LDBC SF1 persons+knows)

Cell `graph_oltp_sf1`: clean reps pin=3, new=3; container wall s pin 81.3, 81.6, 81.8 / new 44.0, 42.3, 43.6.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| point p50 ms | 1.04 | 1.15 | 1.11 | 18% | same | 7/9, 3.2x med, 11.0x best (ours = ArcadeDB (embedded) 0.485) [Oct sf1] |
| point p99 ms | 2.47 | 2.91 | 1.17 | 84% | same | 7/9, 2.6x med, 17.8x best (ours = ArcadeDB (embedded) 0.906) [Oct sf1] |
| 1-hop p50 ms | 1.17 | 1.14 | 0.97 | 7% | same | 5/9, 0.7x med, 2.9x best (ours = ArcadeDB (embedded) 0.454) [Oct sf1] |
| 1-hop p99 ms | 2.36 | 2.87 | 1.22 | 75% | same | no Oct l2 sf1 cell |
| 2-hop p50 ms | 2.25 | 1.4 | 0.62 | 19% | better | 4/9, 0.3x med, 3.4x best (ours = ArcadeDB (embedded) 0.711) [Oct sf1] |
| 2-hop p99 ms | 30.2 | 14.3 | 0.47 | 32% | better | no Oct l2 sf1 cell |
| 3-hop filtered p50 ms | 15.8 | 7.9 | 0.50 | 12% | better | 4/9, 0.3x med, 9.2x best (ours = ArcadeDB (embedded) 5.568) [Oct sf1] |
| 3-hop filtered p99 ms | 736.9 | 305.6 | 0.41 | 13% | better |  |
| warm point p50 ms | 0.358 | 0.334 | 0.93 | 33% | same (sub-ms, unreliable) |  |
| warm point p99 ms | 0.614 | 0.686 | 1.12 | 28% | same (sub-ms, unreliable) |  |
| warm 1-hop p50 ms | 0.618 | 0.546 | 0.88 | 6% | better (sub-ms, unreliable) |  |
| warm 2-hop p50 ms | 1.58 | 0.931 | 0.59 | 5% | better |  |
| warm 3-hop filtered p50 ms | 16.1 | 6.96 | 0.43 | 8% | better |  |
| OLTP phase total s | 73.1 | 35.0 | 0.48 | 4% | better |  |
| insert p50 ms | 1.35 | 1.1 | 0.82 | 10% | better | 5/8, 2.2x med, 3.2x best (ours = ArcadeDB (embedded) 0.492) [Oct sf1] |
| insert p99 ms | 2.26 | 3.03 | 1.34 | 119% | same |  |
| update p50 ms | 0.504 | 0.430 | 0.85 | 10% | better (sub-ms, unreliable) | 5/8, 1.4x med, 2.4x best (ours = ArcadeDB (embedded) 0.2) [Oct sf1] |
| delete p50 ms | 1.4 | 1.23 | 0.88 | 3% | better | 4/8, 0.6x med, 3.5x best (ours = ArcadeDB (embedded) 0.494) [Oct sf1] |
| ingest vertices+edges/s | 33,899 | 35,677 | 1.05 | 6% | same | 4/9, 0.8x med, 2.1x best (ours = ArcadeDB (embedded) 8.739e+04) [Oct sf1] |
| ingest total s | 5.62 | 5.34 | 0.95 | 6% | same | 4/9, 0.5x med, 2.1x best (ours = ArcadeDB (embedded) 2.18) [Oct sf1] |
| peak anon MiB (sampled) | 2,863 | 2,780 | 0.97 | 2% | same | 8/9, 6.0x med, 15.7x best (ours = ArcadeDB (embedded) 2.791) [Oct sf1] |
Answer digests: 8 of 8 identical across both arms and all reps.

### Graph interactive (l2 oltp, synthetic micro)

Cell `graph_oltp_micro`: clean reps pin=3, new=3; container wall s pin 15.4, 14.5, 15.7 / new 11.7, 12.4, 12.3.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| point p50 ms | 1.84 | 1.77 | 0.97 | 9% | same | (skeleton-size cell; gap mapped from the larger cell) |
| point p99 ms | 2.7 | 3.18 | 1.17 | 125% | same | (skeleton-size cell; gap mapped from the larger cell) |
| 1-hop p50 ms | 2.58 | 2.44 | 0.94 | 9% | same | (skeleton-size cell; gap mapped from the larger cell) |
| 1-hop p99 ms | 3.19 | 2.95 | 0.93 | 30% | same | (skeleton-size cell; gap mapped from the larger cell) |
| 2-hop p50 ms | 5.36 | 4.51 | 0.84 | 18% | same | (skeleton-size cell; gap mapped from the larger cell) |
| 2-hop p99 ms | 57.1 | 9.19 | 0.16 | 17% | better | (skeleton-size cell; gap mapped from the larger cell) |
| 3-hop filtered p50 ms | 32.5 | 21.1 | 0.65 | 18% | better | (skeleton-size cell; gap mapped from the larger cell) |
| 3-hop filtered p99 ms | 85.6 | 55.2 | 0.65 | 56% | same |  |
| warm point p50 ms | 0.179 | 0.184 | 1.03 | 96% | same (sub-ms, unreliable) |  |
| warm point p99 ms | 0.255 | 0.309 | 1.21 | 264% | same (sub-ms, unreliable) |  |
| warm 1-hop p50 ms | 0.291 | 0.380 | 1.31 | 44% | same (sub-ms, unreliable) |  |
| warm 2-hop p50 ms | 1.29 | 0.951 | 0.74 | 21% | better |  |
| warm 3-hop filtered p50 ms | 35.6 | 16.3 | 0.46 | 25% | better |  |
| OLTP phase total s | 11.0 | 8.01 | 0.73 | 10% | better |  |
| insert p50 ms | 2.6 | 1.94 | 0.75 | 36% | same | (skeleton-size cell; gap mapped from the larger cell) |
| insert p99 ms | 7.34 | 3.39 | 0.46 | 26% | better |  |
| update p50 ms | 0.641 | 0.693 | 1.08 | 26% | same (sub-ms, unreliable) | (skeleton-size cell; gap mapped from the larger cell) |
| delete p50 ms | 1.37 | 1.26 | 0.92 | 102% | same | (skeleton-size cell; gap mapped from the larger cell) |
| ingest vertices+edges/s | 24,759 | 25,496 | 1.03 | 5% | same | (skeleton-size cell; gap mapped from the larger cell) |
| ingest total s | 1.73 | 1.68 | 0.97 | 5% | same | (skeleton-size cell; gap mapped from the larger cell) |
| peak anon MiB (sampled) | 2,696 | 1,811 | 0.67 | 27% | better | (skeleton-size cell; gap mapped from the larger cell) |
Answer digests: 8 of 8 identical across both arms and all reps.

### Time series (l4, native TIMESERIES type, ts100)

Cell `ts_native_ts100`: clean reps pin=1, new=1; container wall s pin 472.2 / new 465.2.

| metric | pin median | new median | ratio new/pin | spread | verdict | published: rank, gap to median, gap to best (ours = arm value) [source] |
|---|---|---|---|---|---|---|
| newest reading p50 ms | 6.35 | 0.582 | 0.09 | n/a (n<2) | better (n<2 per arm, no spread) | 4/6, 1.1x med, 193.7x best (ours = ArcadeDB (embedded, native time series) 0.4261) [Sept, pooled] |
| newest reading p99 ms | 203.7 | 9.02 | 0.04 | n/a (n<2) | better (n<2 per arm, no spread) | 4/6, 2.0x med, 206.6x best (ours = ArcadeDB (embedded, native time series) 1.653) [Sept, pooled] |
| 12h aggregate p50 ms | 10.3 | 14.9 | 1.44 | n/a (n<2) | WORSE (n<2 per arm, no spread) | 2/6, 0.3x med, 2.1x best (ours = ArcadeDB (server, native time series) 3.81) [Sept, pooled] |
| 12h aggregate p99 ms | 143.3 | 132.8 | 0.93 | n/a (n<2) | same (n<2 per arm, no spread) | 4/6, 4.0x med, 10.4x best (ours = ArcadeDB (embedded, native time series) 45.26) [Sept, pooled] |
| per-host hourly p50 ms | 978.5 | 965.9 | 0.99 | n/a (n<2) | same (n<2 per arm, no spread) |  |
| high-usage p50 ms | 1,623 | 1,547 | 0.95 | n/a (n<2) | same (n<2 per arm, no spread) |  |
| grouped, ordered, limited p50 ms | 6.74 | 8.55 | 1.27 | n/a (n<2) | WORSE (n<2 per arm, no spread) |  |
| cold first query ms | 179.4 | 152.1 | 0.85 | n/a (n<2) | better (n<2 per arm, no spread) |  |
| ingest points/s | 730,635 | 731,236 | 1.00 | n/a (n<2) | same (n<2 per arm, no spread) |  |
| ingest total s | 3.55 | 3.54 | 1.00 | n/a (n<2) | same (n<2 per arm, no spread) |  |
| ingest s (load only) | 3.55 | 3.54 | 1.00 | n/a (n<2) | same (n<2 per arm, no spread) |  |
| index s | 0.000 | 0.000 | n/a | n/a (n<2) | n/a |  |
| peak anon MiB (sampled) | 4,120 | 4,116 | 1.00 | n/a (n<2) | same (n<2 per arm, no spread) | 6/6, 4.1x med, 5.7x best (ours = ArcadeDB (server, native time series) 3.941) [Sept, pooled] |
Answer digests: 6 of 6 identical across both arms and all reps.


#### Published gaps (behind the median engine) that newest main closed or narrowed

- docs_oltp_sf0.1 / peak anon MiB (sampled): published 5.2x behind the median; laptop new/pin 0.65 (spread 24%) -> projected 3.4x, narrowed
- docs_olap_tpch1 / cold first query ms: published 4.1x behind the median; laptop new/pin 0.16 (spread 2%) -> projected 0.6x, CLOSED (projected at or below the median) [n<2 per arm, no spread]
- docs_olap_tpch1 / Q1 p50 ms: published 3.8x behind the median; laptop new/pin 0.12 (spread 1%) -> projected 0.5x, CLOSED (projected at or below the median) [n<2 per arm, no spread]
- docs_olap_tpch1 / Q1 p99 ms (max of 5): published 3.8x behind the median; laptop new/pin 0.12 (spread 1%) -> projected 0.5x, CLOSED (projected at or below the median) [n<2 per arm, no spread]
- docs_olap_tpch1 / top parts p50 ms: published 3.5x behind the median; laptop new/pin 0.27 (spread 3%) -> projected 1.0x, CLOSED (projected at or below the median) [n<2 per arm, no spread]
- docs_olap_tpch1 / ship mode p50 ms: published 3.1x behind the median; laptop new/pin 0.08 (spread 4%) -> projected 0.2x, CLOSED (projected at or below the median) [n<2 per arm, no spread]
- docs_olap_tpch1 / by month p50 ms: published 2.9x behind the median; laptop new/pin 0.13 (spread 2%) -> projected 0.4x, CLOSED (projected at or below the median) [n<2 per arm, no spread]
- docs_oltp_sf0.1 / OLTP ops/s: published 2.5x behind the median; laptop new/pin 1.13 (spread 8%) -> projected 2.2x, narrowed
- docs_oltp_sf0.1 / ingest s (load only): published 2.3x behind the median; laptop new/pin 0.45 (spread 7%) -> projected 1.0x, narrowed
- docs_olap_tpch1 / ingest s (load only): published 2.3x behind the median; laptop new/pin 0.41 (spread 1%) -> projected 0.9x, CLOSED (projected at or below the median) [n<2 per arm, no spread]
- graph_oltp_sf1 / insert p50 ms: published 2.2x behind the median; laptop new/pin 0.82 (spread 10%) -> projected 1.8x, narrowed
- docs_oltp_sf0.1 / ingest documents/s: published 2.1x behind the median; laptop new/pin 2.08 (spread 8%) -> projected 1.0x, narrowed
- docs_olap_tpch1 / ingest documents/s: published 2.1x behind the median; laptop new/pin 2.33 (spread 1%) -> projected 0.9x, CLOSED (projected at or below the median) [n<2 per arm, no spread]
- docs_oltp_sf0.1 / ingest total s: published 2.1x behind the median; laptop new/pin 0.48 (spread 8%) -> projected 1.0x, narrowed
- docs_olap_tpch1 / ingest total s: published 2.1x behind the median; laptop new/pin 0.43 (spread 1%) -> projected 0.9x, CLOSED (projected at or below the median) [n<2 per arm, no spread]
- ts_native_ts100 / newest reading p99 ms: published 2.0x behind the median; laptop new/pin 0.04 (spread 0%) -> projected 0.1x, CLOSED (projected at or below the median) [n<2 per arm, no spread]
- graph_oltp_sf1 / update p50 ms: published 1.4x behind the median; laptop new/pin 0.85 (spread 10%) -> projected 1.2x, narrowed [sub-ms on the laptop, unreliable]
- ts_native_ts100 / newest reading p50 ms: published 1.1x behind the median; laptop new/pin 0.09 (spread 0%) -> projected 0.1x, CLOSED (projected at or below the median) [n<2 per arm, no spread]

#### Published gaps unchanged on newest main

- graph_oltp_sf1 / peak anon MiB (sampled): published 6.0x behind the median; laptop new/pin 0.97 (spread 2%)
- docs_oltp_sf0.1 / index s: published 4.3x behind the median; laptop new/pin 0.96 (spread 14%)
- docs_olap_tpch1 / index s: published 4.3x behind the median; laptop new/pin 0.91 (spread 1%) [n<2 per arm, no spread]
- ts_native_ts100 / peak anon MiB (sampled): published 4.1x behind the median; laptop new/pin 1.00 (spread 0%) [n<2 per arm, no spread]
- ts_native_ts100 / 12h aggregate p99 ms: published 4.0x behind the median; laptop new/pin 0.93 (spread 0%) [n<2 per arm, no spread]
- graph_oltp_sf1 / point p50 ms: published 3.2x behind the median; laptop new/pin 1.11 (spread 18%)
- graph_oltp_sf1 / point p99 ms: published 2.6x behind the median; laptop new/pin 1.17 (spread 84%)
- docs_oltp_sf0.1 / delete p50 ms: published 1.6x behind the median; laptop new/pin 0.94 (spread 3%) [sub-ms on the laptop, unreliable]
- docs_oltp_sf0.1 / insert p50 ms: published 1.3x behind the median; laptop new/pin 0.68 (spread 197%) [sub-ms on the laptop, unreliable]
- docs_oltp_sf0.1 / new-order p99 ms: published 1.1x behind the median; laptop new/pin 0.73 (spread 39%)

#### Metrics that got WORSE on newest main (any metric, > 10% and beyond the spread)

- ts_native_ts100 / 12h aggregate p50 ms: pin 10.32 -> new 14.85 (ratio 1.44, spread 0%; pin reps [10.3193], new reps [14.8502]) [n<2 per arm, no spread] [published gap 0.3x]
- ts_native_ts100 / grouped, ordered, limited p50 ms: pin 6.744 -> new 8.554 (ratio 1.27, spread 0%; pin reps [6.7438], new reps [8.5537]) [n<2 per arm, no spread]
- docs_olap_tpch1 / peak anon MiB (sampled): pin 4016 -> new 4737 (ratio 1.18, spread 0%; pin reps [4017.3, 4013.8], new reps [4736.8]) [n<2 per arm, no spread] [published gap 5.2x]

### Pair conditions (load, P-core clock, power profile) and flags

| cell | rep | pin load1 start/end | new load1 start/end | pin clock MHz | new clock MHz | clock diff | foreign CPU on 0-3, cores (pin/new) | host mem stall some ms, swap-in pages, own-cgroup stall ms (pin / new) | pkg temp, cpu0-3 throttle events/s (pin / new) | profile | flags |
|---|---|---|---|---|---|---|---|---|---|---|---|
| docs_oltp_sf0.01 | 1 | 8.27/9.01 | 9.01/13.51 | not recorded | not recorded | n/a | not recorded/not recorded | not recorded / not recorded | not recorded / not recorded | not recorded | load>6 |
| docs_oltp_sf0.01 | 2 | 11.69/11.28 | 11.28/11.11 | not recorded | not recorded | n/a | not recorded/not recorded | not recorded / not recorded | not recorded / not recorded | not recorded | load>6 |
| docs_oltp_sf0.01 | 3 | 11.11/10.33 | 10.33/9.73 | not recorded | not recorded | n/a | not recorded/not recorded | not recorded / not recorded | not recorded / not recorded | not recorded | load>6 |
| docs_oltp_sf0.1 | 1 | 9.73/8.37 | 8.37/8.50 | not recorded | not recorded | n/a | not recorded/not recorded | not recorded / not recorded | not recorded / not recorded | not recorded | load>6 |
| docs_oltp_sf0.1 | 2 | 8.50/8.29 | 8.29/8.52 | not recorded | not recorded | n/a | not recorded/not recorded | not recorded / not recorded | not recorded / not recorded | not recorded | load>6 |
| docs_oltp_sf0.1 | 3 | 8.52/9.76 | 9.76/10.33 | not recorded | not recorded | n/a | not recorded/not recorded | not recorded / not recorded | not recorded / not recorded | not recorded | load>6 |
| docs_olap_tpch1 | 1 | 5.68/6.58 | 6.58/6.87 | not recorded | not recorded | n/a | not recorded/not recorded | not recorded / not recorded | not recorded / not recorded | not recorded | load>6 |
| graph_oltp_sf1 | 1 | 10.33/8.70 | 8.70/8.70 | not recorded | not recorded | n/a | not recorded/not recorded | not recorded / not recorded | not recorded / not recorded | not recorded | load>6 |
| graph_oltp_sf1 | 2 | 8.70/8.49 | 8.49/10.33 | not recorded | not recorded | n/a | not recorded/not recorded | not recorded / not recorded | not recorded / not recorded | not recorded | load>6 |
| graph_oltp_sf1 | 3 | 10.33/10.25 | 10.25/9.86 | not recorded | not recorded | n/a | not recorded/not recorded | not recorded / not recorded | not recorded / not recorded | not recorded | load>6 |
| graph_oltp_micro | 1 | 9.86/10.85 | 10.85/10.95 | not recorded | not recorded | n/a | not recorded/not recorded | not recorded / not recorded | not recorded / not recorded | not recorded | load>6 |
| graph_oltp_micro | 2 | 10.95/10.19 | 10.19/9.29 | not recorded | not recorded | n/a | not recorded/not recorded | not recorded / not recorded | not recorded / not recorded | not recorded | load>6 |
| graph_oltp_micro | 3 | 9.29/9.06 | 9.06/8.60 | not recorded | not recorded | n/a | not recorded/not recorded | not recorded / not recorded | not recorded / not recorded | not recorded | load>6 |
| ts_native_ts100 | 1 | 8.60/9.16 | 9.16/5.56 | not recorded | not recorded | n/a | not recorded/not recorded | not recorded / not recorded | not recorded / not recorded | not recorded | load>6 |

## Runs excluded because the profile switched during them (06:19:14Z)

| cell | arm | rep | start (UTC) | end (UTC) | wall s |
|---|---|---|---|---|---|
| docs_olap_tpch1 | new | 2 | 06:18:38 | 06:20:25 | 106.43 |
