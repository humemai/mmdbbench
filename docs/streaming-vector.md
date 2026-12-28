# Sustained vector updates in databases

[Study #895](https://github.com/humemai/mmdbbench/issues/895) asks whether a database can keep up with the same stream as an embedded search library. This is the protocol for a future database test. The [short mixed test](reproduce-vector.md#changes-between-searches) and the [registered 26.12.1 study](../research/studies/small-pass-20261227/README.txt) keep their own rules.

Cite Taewoon Kim, [Streaming Vector Bench, release 26.12.0](https://doi.org/10.5281/zenodo.25678801), for the original Cohere study.

Use the fresh [SVB study #900](https://github.com/humemai/streaming-vector-bench/issues/900) for the two-dataset comparison. It starts both workloads from fresh builds on performance cores under [#907](https://github.com/humemai/streaming-vector-bench/pull/907). Exclude the earlier split-core pilot and the release runs. The [paired guide at `9bbf7327`](https://github.com/humemai/streaming-vector-bench/blob/9bbf73277240fb2927e40c6502fc571342f9d583/docs/paired.md) pins the method proposed in [#910](https://github.com/humemai/streaming-vector-bench/pull/910). The library adapters come from `52bb8df2`, `1e8c63a4`, and `0702dc71`.

## The common test

Start each test with a fresh index over 1M rows. Use one client, no filter, and the original float32 inputs. Run both tests on Cohere Wikipedia (768 dimensions, cosine) and BIGANN SIFT (128 dimensions, squared L2). Compare within each dataset. SIFT1M has different inputs.

| Test | Operations | Rows read from pool | Checkpoints including the load |
| --- | ---: | ---: | ---: |
| Write-heavy | 939,920 | 1,669,009 | 11 |
| Sliding window | 1,500,000 | 1,694,933 | 13 |

Use the [common driver at `e36b2fee`](https://github.com/humemai/streaming-vector-bench/blob/e36b2fee0974f78d297cd7dff72723a460eaec65/driver/src/driver.rs) from [#908](https://github.com/humemai/streaming-vector-bench/pull/908) for operation order, IDs, query selection, pacing, and scoring. Record the driver and adapter revisions separately. The driver subtracts the baseline once from total RSS at peak and end. Implement database calls behind its adapter interface. Keep commits, index maintenance, and any network round trips in the measured path. A database that cannot implement an operation with the required semantics gets a capability note.

- After each build, tune on query rows 500 through 1,499. Choose the lowest effort reaching recall@10 of 0.97, using the driver's fallback if none qualifies. Record the grid, achieved recall, vector precision, and rescoring. Freeze effort through the stream.
- Score query rows 3,000 through 3,999 at the upstream checkpoints. Use the remaining rows among the first 5,000 queries for stream searches. Verify acknowledged changes against the expected live IDs before using the exact answers. Record stale, deleted, duplicate, and missing hits separately.
- Pass `--rate 300 --threads 2` for both tests. The driver's write-heavy default is 200 operations per second. Count searches in the total and preserve backlog. Recall checkpoints pause the schedule. Time the sliding window's unpaced delete burst separately. Report call time and time from scheduled arrival to completion. Stop when a paced operation finishes more than 30 seconds late. Keep the failed attempt.
- Use three valid repetitions per test. Replace only documented interference. Show completion for both tests and identify incomplete pairs. SVB requires all six completions for its paired table. Keep the MMDBBench failure record and aggregation rules separate.

## Generate the reference files

Use a fresh directory, Bash, and a local SVB clone at `$svb`. The generator at `d046872e` uses the same pool, query, and truth code as the common driver. Extract only the pinned source. Prepare the [Cohere files](https://github.com/humemai/streaming-vector-bench/blob/d046872e36a8a79c8cf125d98b21d08c60701ac8/docs/method.md#get-the-vectors) or use [the SIFT converter](https://github.com/humemai/streaming-vector-bench/blob/d046872e36a8a79c8cf125d98b21d08c60701ac8/kit/sift.py) on the original 10M prefix and public queries.

```bash
set -eo pipefail
rev=d046872e36a8a79c8cf125d98b21d08c60701ac8
git -C "$svb" archive "$rev" driver kit | tar -xf -
cargo build --locked --release --manifest-path driver/Cargo.toml
```

Set `base` and `queries` to the corresponding float32 files. Set `metric=cos` for Cohere or `metric=l2` for SIFT. Choose a new directory name in `out` for each dataset. The write-heavy generator derives the operation count from the dead-row fraction. The sliding window starts at row zero of its own derived pool.

```bash
set -eu
d=driver/target/release/streaming-bench
mkdir "$out"
common=(--n 1000000 --seed 3 --metric "$metric" --queries "$queries"
        --first-tune-query 500 --tune-queries 1000
        --first-scored-query 3000 --scored-queries 1000)
"$d" gen "${common[@]}" --mix write --pool "$base" --first-row 5000000 \
    --out "$out/write.truth"
"$d" aging-pool --pool "$base" --out "$out/aging.bin" --first-row 5000000 \
    --n 1000000 --ops 1500000 --settle-ops 65000 --seed 3
"$d" gen "${common[@]}" --mix aging --pool "$out/aging.bin" --first-row 0 \
    --ops 1500000 --settle-ops 65000 --out "$out/aging.truth"
```

Before timing, compare the [truth headers](https://github.com/humemai/streaming-vector-bench/blob/d046872e36a8a79c8cf125d98b21d08c60701ac8/driver/src/truth.rs) with the [paired settings](https://github.com/humemai/streaming-vector-bench/blob/9bbf73277240fb2927e40c6502fc571342f9d583/kit/paired.py) and the table above. Save SHA-256 hashes of the inputs, the derived pool, and the answer files, including the `.tune` files. The upstream fingerprints sample rows and include file length. The tuning header also records the absolute pool path. Regenerate the tuning files at the destination if the path changes. A longer source with an identical prefix changes the fingerprint. Keep the original 10M prefix for this test.

## Preparing the 10M extension

The database starts with 10 million live IDs in each workload. The sliding window replaces old IDs and updates existing ones. The write-heavy workload can grow beyond its initial size. Both use the same source prefix starting at row zero. These are separate preparations from the 1M comparison.

| Workload at seed 3 | Operations | Initial rows | Inserts | Update inputs | Source rows |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sliding window | 15,000,000 | 10,000,000 | 5,684,385 | 631,000 | 16,315,385 |
| Write-heavy | 9,374,370 | 10,000,000 | 4,166,672 | 2,501,204 | 16,667,876 |

The sliding-window generator appends 631,000 blended vectors to the ordered inputs, for 16,946,385 rows in its derived file. The write-heavy trace peaks at 12,500,907 live IDs. Keep the original downloads intact and use at least 16,667,876 source rows for each dataset. Convert BIGANN SIFT bytes to float32 before using the driver.

The scoring step would otherwise copy every live vector into a single buffer. The [offline build script](../experiments/build_stream_reference.sh) uses the pinned driver's exact tuning search for scoring as well. It reads blocks of 1,000 live rows in ascending ID order, preserving distance arithmetic and tie order. The ID map and the mapped input still use memory. The script builds in a new directory and leaves the timing driver unchanged.

From the MMDBBench root, run `bash experiments/build_stream_reference.sh "$svb" "$build"` with a local SVB clone and a new build path. In the generation commands above, set `d="$build/reference-generator"`, use a fresh output directory, and change both occurrences of `--n` to `10000000`. Set every `--first-row` to `0`. Use `--ops 15000000 --settle-ops 650000` for both sliding-window commands. Keep the tuning and scoring query ranges separate and unchanged.

## Resources

Both workloads share all eight performance cores on EX63 (CPUs 0–7). Give each adapter a two-worker request where supported. Leave internal pools at their defaults and record exceptions. Use one scheduler across datasets and workloads, with at most four two-CPU jobs and fewer as memory requires. Keep attempts for the same engine, dataset, and size separate.

SVB gives the whole job 200 ms of CPU time per 100 ms period. MMDBBench uses 20 ms per 10 ms period. Both quotas allow bursts across the full mask. Check effective affinity, `cpu.max`, memory and swap limits, and changes in `cpu.stat` for each scope. Retain throttling within quota. The different periods can affect latency.

At 1M, SVB caps the whole job at 20 GiB for write-heavy and 22 GiB for sliding window, with swap disabled. Its Lucene and JVector bridges use `-Xmx12g -XX:ActiveProcessorCount=2 -XX:+UseG1GC` with `-Xms` unset. Record each database's JVM settings separately. Include native memory and runtime overhead in the job budget.

MMDBBench follows the [paired study](https://github.com/humemai/streaming-vector-bench/blob/cbd305c313481763d05acec2782c59f6d50a1470/docs/paired.md) in matching the heap ceiling across JVM engines within a comparison. Use the [MMDBBench cell budget](methodology.md#jvm-heap-policy-for-new-runs) for database deployments. The numerical SVB ceilings belong to its library runs. Report any difference in total budgets and initial heaps alongside the results.

An embedded database shares the client scope. The [current MMDBBench harness](methodology.md#memory-and-cores) gives the client and each server separate quotas. Count every scope against admission and report the limits, simultaneous memory peak, and durability. A served run with separate two-CPU quotas can use more CPU than one SVB job. Compare timings within each study.

## Database extensions

Report 10M live rows, filters, and [multiple clients](multi-client.md) separately. At 10M reserve additional source rows for inserts and same-ID updates. With filters, compute exact neighbours only among eligible rows. With concurrent writers, use a defined committed snapshot at each checkpoint. Neither case can reuse the unfiltered single-client answers without verifying the eligible live set and vector versions.
