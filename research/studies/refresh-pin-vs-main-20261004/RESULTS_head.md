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
