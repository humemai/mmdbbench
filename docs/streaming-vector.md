# Sustained vector updates in databases

[Study #895](https://github.com/humemai/mmdbbench/issues/895) asks whether a database can keep up with the same stream as an embedded search library. This is the protocol for a future database test. The [short mixed test](reproduce-vector.md#changes-between-searches) and the [registered 26.12.1 study](../research/studies/small-pass-20261227/README.txt) keep their own rules.

Cite Taewoon Kim, [Streaming Vector Bench, release 26.12.0](https://doi.org/10.5281/zenodo.25678801), for the original Cohere study. For the two datasets, cite the [paired protocol at `d046872e`](https://github.com/humemai/streaming-vector-bench/blob/d046872e36a8a79c8cf125d98b21d08c60701ac8/docs/paired.md) as well. That protocol lists the library builds. The revision below pins the input generator for MMDBBench.

## The common test

Start each test with a fresh index over 1M rows. Use one client, no filter, and the original float32 inputs. Run both tests on Cohere Wikipedia (768 dimensions, cosine) and BIGANN SIFT (128 dimensions, squared L2). Compare within each dataset. SIFT1M has different inputs.

| Test | Operations | Rows read from pool | Checkpoints including the load |
| --- | ---: | ---: | ---: |
| Write-heavy | 939,920 | 1,669,009 | 11 |
| Sliding window | 1,500,000 | 1,694,933 | 13 |

Use the [upstream driver](https://github.com/humemai/streaming-vector-bench/blob/d046872e36a8a79c8cf125d98b21d08c60701ac8/driver/src/driver.rs) for operation order, IDs, query selection, pacing, and scoring. Implement database calls behind its adapter interface. Keep commits, index maintenance, and any network round trips in the measured path. A database that cannot implement an operation with the required semantics gets a capability note.

- After each build, tune on query rows 500 through 1,499. Choose the lowest effort reaching recall@10 of 0.97, using the driver's fallback if none qualifies. Record the grid, achieved recall, vector precision, and rescoring. Freeze effort through the stream.
- Score query rows 3,000 through 3,999 at the upstream checkpoints. Use the other query rows for stream searches. Verify acknowledged changes against the expected live IDs before using the exact answers. Record stale, deleted, duplicate, and missing hits separately.
- Schedule 300 operations per second including searches. Preserve backlog. Report call time and time from scheduled arrival to completion. Stop when a paced operation finishes more than 30 seconds late. Keep the failed attempt.
- Use three valid repetitions per test. Replace only documented interference. Show completion for both tests and identify incomplete pairs. SVB requires all six completions for its paired table. Keep the MMDBBench failure record and aggregation rules separate.

## Generate the reference files

Use a fresh directory, Bash, and a local SVB clone at `$svb`. Extract only the pinned source. Prepare the [Cohere files](https://github.com/humemai/streaming-vector-bench/blob/d046872e36a8a79c8cf125d98b21d08c60701ac8/docs/method.md#get-the-vectors) or use [the SIFT converter](https://github.com/humemai/streaming-vector-bench/blob/d046872e36a8a79c8cf125d98b21d08c60701ac8/kit/sift.py) on the original 10M prefix and public queries.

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

Before timing, compare the [truth headers](https://github.com/humemai/streaming-vector-bench/blob/d046872e36a8a79c8cf125d98b21d08c60701ac8/driver/src/truth.rs) with the [paired settings](https://github.com/humemai/streaming-vector-bench/blob/d046872e36a8a79c8cf125d98b21d08c60701ac8/kit/paired.py) and the table above. Save SHA-256 hashes of the inputs, the derived pool, and the answer files, including the `.tune` files. The upstream fingerprints sample rows and include file length. A longer source with an identical prefix changes the fingerprint. Keep the original 10M prefix for this test.

## Database extensions

Report CPU type and budget, durability, and simultaneous client and server memory. SVB runs the sliding window on efficiency cores. MMDBBench uses performance cores on EX63. Matching the stream does not make the timings interchangeable.

Report 10M live rows, filters, and [multiple clients](multi-client.md) separately. At 10M reserve additional source rows for inserts and same-ID updates. With filters, compute exact neighbours only among eligible rows. With concurrent writers, use a defined committed snapshot at each checkpoint. Neither case can reuse the unfiltered single-client answers without verifying the eligible live set and vector versions.
