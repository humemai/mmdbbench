# SQ8 on the graph tier (humemai/tiervec#72): rules, written before any run

Written 2026-11-27. Nothing has run on the benchmark host, and nothing is queued. The text posted on the issue is `PREREG-comment-72.md`.

## Question

Where does `sq8=true` on the graph tier pay off against float32: query speed at equal recall, bytes held, or resident memory, on which of two data sets, at which size, on which of two runtimes?

## Pins

| What | Pin |
| --- | --- |
| tiervec | commit `9b9ce7904e0b09dec2cb78af3b5811af11695776` (`src/` of this kit is `git archive` of it); harness `ai.humem.tiervec.Bench` |
| JVM runtime | Temurin `25.0.5+8-LTS` (it also compiles the classes for both runtimes), `-Xms` = `-Xmx` (6g at 100k, 16g at 1M), `-XX:+UseG1GC`, Vector API module on |
| native image runtime | GraalVM Community `25.0.2` (the tarball sha256 is in `config.env`), built with the flags of the repository's vector image job (`--no-fallback`, `-H:+VectorAPISupport`), same `-Xms` and `-Xmx` at run time; its collector is the image's default, not G1 |
| dbpedia768 | the real DBpedia embeddings of #106, first 768 dimensions renormalised, cosine: `real100k` (a uniform random subset, seed 42) and `real1m` (999,000 vectors), 1,000 held-out queries (`data.sha256`) |
| sift128 | `sift-128-euclidean` of ann-benchmarks (`data.sha256`), **scaled to unit length and scored by the cosine**, because the harness `Bench` refuses an L2 set. `prep.py` writes the 1,000,000 set and a uniform random 100,000 subset (seed 42) and computes their exact top 10 |
| Host | i9-12900HK, turbo off, governor `powersave`, the solo lane (cpus 0 to 11), nothing else running |
| Graph and search | one sealed graph (`--load rebuild`), `M` 16, `efConstruction` 200, 4 build threads, `k` 10, one search thread, 1,000 queries, one warm-up pass and 5 timed passes |

## Cells and arms

A cell is (data set, size, runtime): 2 x 2 x 2 = 8 cells. Each cell has two arms, `fp32` (`--quant none`) and `sq8` (`--quant sq8`). Each run is a fresh process. A round runs both arms of every cell of the label, one after the other; the cells rotate by one place per round and the first arm alternates. A pair is the two runs of one cell in one round.

## Figures

Recall at 10 and p50 and p99 at `ef` 100; p50 and p99 at matched recall@10 of 0.95 and 0.99 (the harness finds the first beam width of its grid that reaches the target, times it and the one below, and interpolates linearly in recall); bytes held (`MEMORY-INDEX searchBytes`, the tier's `bytesHeld`); resident memory after the build and peak resident memory (`VmRSS`, `VmHWM`, MiB); build seconds.

## Decision rule

1. **A speed claim is made only at matched recall.** Per cell and target, over the first 5 clean pairs in which **both** arms have status `ok` (interpolated at the target), the ratio is p50 of `sq8` over p50 of `fp32`, paired by round, reported as the median with its 95% percentile bootstrap interval (10,000 resamples, seed 1).
2. `SQ8 FASTER`: median ratio 0.90 or lower **and** the interval excludes 1.00 (upper end below 1.00).
3. `SQ8 SLOWER`: the same bar the other way, p50 of `fp32` over p50 of `sq8` 0.90 or lower **and** the interval excludes 1.00 (lower end of the `sq8` over `fp32` interval above 1.00).
4. Otherwise `NO SPEED CLAIM`.
5. A target with fewer than 5 such pairs (an arm does not reach it, or the narrowest beam width is already above it, status `floor`) is `NOT JUDGED`; the report says how many pairs had which status. Recall and latency at a fixed beam width are reported and never judged.
6. **Memory has no verdict.** Bytes held and resident memory are reported per arm as medians. Resident memory is of the whole process, which also holds the harness's own copy of the vectors and the exact answers (the same in both arms).
7. p99 and build seconds are reported without a verdict.

A result is stated per cell and target. Nothing is pooled over cells, data sets, sizes, or runtimes, and the two runtimes are not compared with each other (they differ in JDK build and collector).

## Validity

The job refuses to start if a file differs from `SHA256SUMS`, a data file from `data.sha256`, the GraalVM tarball from its sha256, or on another JDK, lane, turbo, or governor setting. A run stops the job (exit 4) when a harness check fails, when it did not run on the lane's cpus, without the vector kernels, with other options, with another row count, or (JVM) without its flags, or when the two arms of a pair did not see the same rows. A run is unclean when the core throttle time of any cpu of the lane, or the package throttle time, rose by more than 1 percent of the run's wall time, or cannot be read. An unclean run is not read and not repeated by hand. A run starts when the package is at most 70 C, after at most 600 s of waiting.

## Stopping rule and reruns

Rounds 1 to 5, then one more round at a time, only for the cells that have fewer than 5 clean pairs, cap 8 rounds. No round is added because a result looks close. A cell with fewer than 5 clean pairs at the cap is `WEAK` and reports no speed verdict (exit 3). No rerun after a verdict. After `WEAK` or a harness fault, one unchanged rerun of that label (`main100k-r2`, `main1m-r2`) is allowed and declared; both runs are reported.

## Smoke

Label `smoke`, once, before anything: every 100k cell once per arm with one timed pass, and one pair of the native image on dbpedia768 at 1M. It checks the image build, the kernels, the heap, and the cost per run. It is never read as a result. The 1M claim is queued only after the smoke's analysis was read; if a cost or the heap makes a change necessary, the change is written here and on the issue before the first timed run.

## Changes and reporting

Any change of arms, cells, settings, thresholds, or pins after a timed run is a new study. Every number posted is printed by `report.py` from the result files. Done means what the issue says: scored by script, the result in `docs/EVIDENCE.md`, and the README says when to turn `sq8` on.

## Limits

One host, one graph (no segments, tail, filter, or writes), 128 and 768 dimensions, cosine only (so the sift result says nothing about L2), no scalar-kernel path, no A/A control: the 0.90 bar and the interval are the only guard against run-to-run spread. The native image of this harness has not been built before; the smoke is its first build.
