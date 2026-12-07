I am writing the rules of this study down before any timed run.

**Question.** On the same vectors and at the same recall, is a search of the tiervec graph tier (float32 or SQ8) faster than one of JVector `4.1.0-rc.1` (float32 or int8, native or Vector API provider)? I run 100,000 vectors first and 999,000 vectors second. 10,000,000 vectors are not part of this study.

**Pins.**

| What | Pin |
| --- | --- |
| tiervec | commit `f8ca82985b3481390fab306033c46d3a75cff70f` (head of #133, the harness of #118) |
| JVector | `io.github.jbellis:jvector:4.1.0-rc.1` from Maven Central, jar sha256 `16d609b5eec7864bf5d984c0e03d0e3ba1ec0d77c159b46d9bb4400e0b898528` |
| JDK | Temurin `25.0.5+8-LTS`, compiles and runs both |
| Data | the real DBpedia embeddings of #106 (first 768 dimensions renormalised, cosine), 100,000 and 999,000 vectors, 1,000 held-out queries, exact answers. I record the sha256 of every file at the rehearsal and add them here before the first timed run |
| Host | i9-12900HK, turbo off, governor `powersave`. 100k: a compare lane with cores 0 and 2, claimed as memory-bound. 999k: the solo lane, cores 0 to 11 |

**Graph and run settings.** `efConstruction` 200 for both. The base degree is matched: JVector `M` 32 (its maximum degree) against tiervec `M` 16 (32 links on the base layer). Each library keeps its own pruning: JVector `alpha` 1.2 and overflow 1.2, tiervec `alpha` 1.0. tiervec is built with `rebuildFrom` (one segment). Both build with 2 threads at 100k and 6 at 999k. Same JVM flags in every run (`-Xmx6g` at 100k, `-Xmx24g` at 999k, Vector API module, native access), plus the provider property in the Vector API runs. One search thread, `k` 10, one warm-up pass and 5 timed passes over the queries (3 at 999k).

**1. Arms.** Every run is a fresh JVM that loads the files, builds the index and measures it, so build-to-build variation is inside the intervals. Each round runs every arm once, with the order rotated by 3 per round and reversed on odd rounds.

| Arm | What | Role |
| --- | --- | --- |
| `J32n` | JVector float32, native provider (the jar's default) | baseline |
| `J32n-aa` | `J32n` again | A/A control |
| `J8n` | JVector int8, native, searched without and with a float32 rerank of the `ef` candidates | JVector |
| `J32p` | JVector float32, Vector API provider forced | JVector |
| `J8p` | JVector int8, Vector API provider forced, both search modes | JVector |
| `T32` | tiervec float32 | tier |
| `T8` | tiervec SQ8 (always reranks in float32) | tier |
| `T32add` | tiervec float32 built by `add` with its seals and merges, 100k only | information |

**2. Figures by role.** Gating: p50 latency at matched recall@10 of 0.95 and of 0.99, as the per-round ratio tier over JVector (below 1 the tier is faster), for 2 tier configurations against 6 JVector configurations. Matched recall: in each run the harness tries beam widths from a fixed grid (10 to 1000), times the first width that reaches the target and the one before it, and interpolates p50 linearly in recall. Control: the same figure for `J32n-aa` over `J32n`. Information, reported and never deciding: p99 and queries per second at matched recall, recall and latency at fixed beam widths (20, 50, 100, 200, and 400 at 100k), build seconds and their ratios, heap and resident memory, the bytes the index needs to search, bytes on disk, `T32add`, and, in one run each after the timed rounds, filtered search at the allowed shares 0.5, 0.1, 0.01, and 0.001 (the tier with and without scan-first, JVector through its `Bits`) and the checks that a write is in the answer of the next search, that a deleted id is not returned, and that a reused id never answers with its old vector (tier only).

**3. Verdict rule.** For each pair and target: the median of the per-round ratios and its 95% percentile bootstrap interval (10,000 resamples, seed 1). At 100k a pair is FASTER (the tier) if the upper end is below 0.95, SLOWER if the lower end is above 1.05, SAME if the whole interval lies in [0.95, 1.05], and GRAY otherwise. At 999k I use 1/1.3 and 1.3 for FASTER and SLOWER, because 5 to 7 rounds are not meant to resolve smaller effects, and SAME needs [0.90, 1.10]. A configuration is eligible at a target if it reaches it in at least half of its clean runs (int8 without rerank may not reach 0.99). A pair of eligible configurations with too few rounds in which both reached the target is UNRESOLVED. Decision per target: TIERVEC-FASTER if one tier configuration is FASTER than every eligible JVector configuration; JVECTOR-FASTER if one eligible JVector configuration is faster than every eligible tier configuration (each of those pairs SLOWER); GRAY otherwise. The first rule lets either tier configuration win, which I accept and state; it has to beat all JVector configurations.

**What the result is read for.** It informs whether #78 is worth taking further. TIERVEC-FASTER at both targets (at 100k, and at 999k if that runs) supports it on search speed; JVECTOR-FASTER at any target does not; anything else is mixed. Nothing is adopted by this study, and nothing goes to ArcadeData/arcadedb: that hold stands.

**4. Validity before verdict.** The job refuses to start if a source, jar, script, or data file differs from its sha256. A timed run that fails a harness check, ran another SIMD provider, ran without the vector kernels, or ran outside the lane's cores stops the job. A run is clean if it also had no thermal throttling on the lane's cores. INVALID: the A/A median at either target lies outside [0.95, 1.05] (999k: [0.90, 1.10]). WEAK: fewer than 10 clean pairs (999k: 5) for the A/A or for any gating pair of arms at the round cap. INVALID and WEAK report nothing. The A/A band is wider than the 3% I use elsewhere because every run builds its own graph with several threads, and the FASTER and SLOWER bounds sit at the edges of the band.

**5. Stopping rule.** 100k: rounds 0 to 11 (round 0 is not read), then one more round at a time until every pair has 10 clean pairs, cap round 15. 999k: rounds 0 to 5, cap round 7, minimum 5. No round is added because a result looks close.

**6. Confirmatory rerun.** A cell with a GRAY decision at a target where at least one gating pair is GRAY gets exactly one rerun with identical arms, pins, and rules. It is final, and I report both runs. Every other outcome is final. A rerun after INVALID or WEAK replaces a run that reported nothing.

**7. Non-speed adoption.** Not applicable. Memory, disk, build time, filter, and write figures are information.

**8. Changes after a run.** Any change of arms, cells, settings, thresholds, or pins after a timed run is a new study with a new section written first.

**9. Reporting.** Every number I post is printed by the report script from the result files. Intervals, never a single percentage. INVALID and WEAK runs stay on disk with their reason.

**10. Precedent.** The interleaved A/A control and the rerun clause written up front follow my int8 study on #117.

**Limits.** One real data set at 768 dimensions with cosine similarity, one search thread, the indexes in memory inside this harness. It does not measure ArcadeDB, JVector's on-disk search, concurrent writes, or the tier while it holds several segments (except the information arm). The int8 arm uses one scale factor for the whole set, as in my study on #117. No separate resource sampler runs beside the timed runs: memory comes from the harness's own readings.
