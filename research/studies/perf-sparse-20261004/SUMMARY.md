# perf-sparse-20261004: SUMMARY

(Saved by the coordinating session from the agent's final report; the agent could not write it. Full detail: `out/` summaries, `src/`, the drafts.)

**Gap.** October l3s (pin `417314c18`), int8 embedded: 100k warm p50 / p99 3.64 / 7.59 ms against Milvus 1.06 / 1.40 (median), Qdrant 0.87 / 1.11 (best), Elasticsearch 2.83 / 5.41; 8.84M warm p99 306 ms against Milvus 53. Refresh: main `98a1fd8134` "same". Laptop cores 4-5 (E), balanced, package 91-99 C and throttling throughout, ratios only, JDK 25 (compact headers) and 21.

**Answer.** Per-posting scorer work: not a fixed cost (a 1-term query 0.017 ms), not the split, not GC, and only partly our harness. One thread, main: Block-Max MaxScore resolves 32% of the query dims' posting weights and decodes 66% of their blocks, at 97-118 ns per resolved weight (fit 0.07-0.20 ms + that, R^2 0.99); decoding every posting through the same cursors costs 17-20 ns each, plain arrays 0.7-0.8 ns. So the scorer is 1.8x (p50) and 3.2-3.4x (p99) slower than decoding the whole query. JFR (serial, stack depth 64, timed loop): essential-heap upkeep 29-31% (`siftDownFromFloyd` 21-27% self), candidate scoring with non-essential probes 30-44%, essential advances 7-17%, block-max skips 6.5%, payload decode 15-16%, rescoring 1-1.9%. One 9.6% `ConcurrentHashMap.get` under `readPage` is a JIT attribution artifact (64 page fetches per query; other recordings 0.4%).

**Tail.** The widest queries: the slowest 1% have ~95 dims against 49 and 1.8x the posting mass, but MaxScore resolves 59% of their weights against 29% for the middle half, so cost grows 6.8x where postings grow 3.1x (latency follows resolved weights, Spearman 0.99). Not the split (split queries at 0.59-0.61 of serial, slowest 1% 0.55-0.58), not GC (145-234 ms per 60 op-rounds), not memory (container stall 0 in every kept run).

**Harness.** In Java the SQL layer adds 3-10% over `topK()`. Through Python the lane returns whole records twice (46,162 JSON chars for query 0) where every comparator returns ids (Qdrant `with_payload=False`, ES `_source=False`, Milvus no output fields, pgvector `SELECT id`; the dense lane already projects ArcadeDB to its id). `SELECT id, score FROM (SELECT expand(...))`: same answers on 50/50, 1.16x p50 on main, 1.22-1.23x at the pin, within 0.1-0.2 ms of a direct `topK()`. At the pin `compact()` left 422,190 postings (3.3%) in the memtable (#8576, fixed by #8582), a two-source merge per posting.

**Java ops (main, A1 JDK 25, p50 / p99 ms):** idx (defaults, 756/1,000 split 2-way) 6.29 / 18.63; serial (maxPartitions 1) 9.26 / 31.10; bmw (own cursors, k 10, no rescoring) 8.30 / 28.84; taatcur 6.86 / 12.41; walk (decode all) 5.21 / 9.58; count (countDim) 4.36 / 8.03; taat (plain arrays) 0.27 / 0.46; fixed (1-term) 0.017 / 0.020. Ratios JDK 25 / 21: serial/taatcur 1.38/1.47 p50, 2.46/2.57 p99; serial/walk 1.81/1.87, 3.23/3.42; serial/idx 1.51/1.50, 1.75/1.82. Rescoring (#8582) 9-12% of serial and adaptive p50.

**Window sketch** (`src/SparseWindow.java` `wmax`; repro `SparseScorerCost.java`): against bmw same top-10 on 1,000/1,000, 1.88x/1.84x p50, 2.60x/2.46x p99; in the repro against `topK` serial, both rescoring 2k candidates, 1.82x/1.83x p50 and 2.51x/2.39x p99, same ids in the same order on 998/1,000, recall 1.0000 both. An 8,192-position window is slower (1.64x/1.85x).

**Yardstick** (cores 4-5, one arm at a time, sparse_multipass_driver, median of five warm passes), rep 1 warm p50 / p99 ms: pin 7.49 / 21.13 (recall 0.9958), main 7.78 / 23.16 (1.0), Milvus 1.75 / 2.67 (0.9992), Qdrant 1.76 / 2.48 (1.0). Pin/Milvus 4.29x / 7.92x (published 3.42x / 5.43x); pin/Qdrant 4.26x / 8.54x (published 4.16x / 6.86x); main/Qdrant 4.43x / 9.36x (rep 2 4.58x / 8.96x). Reps 2-3 stopped at 12:00Z (Milvus rep 2 waited 35 min for memory).

**Pin vs main:** same. Serial main/pin 1.02 (JDK 21) and 0.98 (25) at p50; idx 1.04 and 0.96; engine-free taat drifts 1.11 and 0.92 across those JVM pairs. Main pays #8582's rescoring and gains #8586's packed key; the pin pays the unflushed memtable.

**Drafts:**
1. `draft-1-upstream-window-maxscore.md`: upstream issue, repro embedded byte-identical (sha256 c00628f4 / f7b75e20), window MaxScore (Lucene 10.5.1 `MaxScoreBulkScorer` shape, permalinks pinned to `64ce863a2b`), 1.82x/1.83x p50, 2.51x/2.39x p99, controls as above.
2. `draft-2-upstream-8553-reply.md`: comment on closed #8553 after draft 1, answering Luca's question 2 (the tail is wide flat queries; the split was balanced).
3. `draft-3-own-sparse-lane-returns-ids.md`: own repo, project the sparse arms to ids like every comparator; needs the user's fairness call.
4. `draft-4-own-sparse-mp-version-overwrite.md`: own repo, provenance: the sparse multipass driver lets `run_conditions()` overwrite each comparator's `engine_version` with the ArcadeDB wheel's (October Milvus, Qdrant, Elasticsearch, pgvector passes read `26.10.1.dev0`); the dense driver was fixed, the sparse one was not.

**Not drafted:** `TransactionContext.getPage` 7.9% self on the split path's worker (one recording); rescoring cost (upstream chose it for recall on #8553); `sparseVectorScoringMinPostingsForPartitioning` 200,000 (244/1,000 stay serial on two cores; a 12-core question); the pin's unflushed memtable (fixed, #8582).

**Conditions.** Per run: profile, clocks, load, host PSI and pswpin; from 08:10Z package temperature and throttle deltas; from 09:21Z BOOTTIME-MONOTONIC (217,727.461 s across 482 samples, no sleep). Host-wide stall and swap-in were nonzero in every run (swap full, other jobs), so the rule was applied per container cgroup: 0 in every kept run; two JDK 25 runs with a container stall are in `out/excluded-memstall/` and were re-taken as A3. Open for P cores or mini: split balance and the window's gain at 12 cores, the 8.84M tail.

**Files:** `src/`, run scripts, `out/` (A*, B* rescoring off, C* JFR, P* Python boundary, R* repro, W*, X*, A3*, `yardstick/`, `excluded-memstall/`). Scratch `~/hunt-work/sparse-20261004` (12 MB). Worktree `~/wt-sparse` (detached at `fea27c5f1a`, untracked runner results): remove when done.
