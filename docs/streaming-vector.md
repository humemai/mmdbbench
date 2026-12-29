# Sustained vector updates in databases

[Study #895](https://github.com/humemai/mmdbbench/issues/895) asks which databases can sustain an ordered stream of searches and writes while returning the correct live rows. Use the [paired SVB protocol at `bc4ca891`](https://github.com/humemai/streaming-vector-bench/blob/bc4ca8912239d2560fc3d565ef389d217f448554/docs/paired.md) and its [separately pinned driver at `9dae2df1`](https://github.com/humemai/streaming-vector-bench/blob/9dae2df157ba6e02f3f6c6ef98dccc354614b80f/driver/src/driver.rs). The kit revision alone does not select that driver. Record both revisions, the database adapter revision, settings, and binary hashes. Exclude all earlier pilots, pools, answers, and decisions about passing or failing, including earlier 500/s attempts.

Cite [Streaming Vector Bench 26.12.0](https://doi.org/10.5281/zenodo.25678801) for the original Cohere study. The [short mixed test](reproduce-vector.md#changes-between-searches) and [registered 26.12.1 study](../research/studies/small-pass-20261227/README.txt) retain their own rules.

## The common test

Start each workload with a fresh index over one million rows. Use one client, no filter, and the original float32 inputs. Run both workloads on Cohere Wikipedia (768 dimensions, cosine) and BIGANN SIFT (128 dimensions, squared L2). SIFT1M has different inputs. Compare within a dataset, size, workload, and deployment class. Label the database API, durability, and index maintenance policy. Include commits and network round trips. Mark unsupported operations explicitly.

| Driver mix | Search | Add | Same-ID update | Delete |
| --- | ---: | ---: | ---: | ---: |
| `growth` | 20% | 40% | 20% | 20% |
| `window` | 20% | 30% | 20% | 30% |

[VStream §6.1.4](https://www.vldb.org/pvldb/vol18/p1593-gao.pdf#page=8) uses one query, three inserts, and one deletion per five operations. [IP-DiskANN §4](https://arxiv.org/pdf/2502.13826#page=4) tests window turnover. SVB adds same-ID edits and chooses the mixes above. Its 500 mixed operations/s differ from [VectorDBBench's 500 inserts/s](https://zilliz.com/vdbbench-leaderboard) with separate queries.

These are synthetic targets for the whole trace, including burst deletes. The kit uses `write` and `aging` as labels with `KIT_MATCHED=1`. Pass `growth` and `window` to the driver, including `--mix window` when generating the pool. The legacy driver mix names produce different traces.

Growth replaces a random live vector with a fresh vector and deletes random live IDs. Stop generating the trace at the first multiple of ten where updates plus deletes reach a quarter of the initial rows plus adds plus updates. This models obsolete versions without cleanup. The window expires the oldest IDs first. Each update moves a random live vector 10% to 30% toward a fresh vector without changing its place in the queue. Halfway through, delete the oldest tenth in a separate unpaced burst. Score the first refill and continue through one full turnover, ending at a multiple of ten with the original live count restored.

## Search and scoring

- Preserve database defaults for rescoring. Record candidate count, index precision, any original vectors retained or reread, and reranking cost where observable. Mark unknowns. The [direct precision comparison](https://github.com/humemai/streaming-vector-bench/blob/bc1c1dbf6bb6517369de9e87c47b40f56261a9cd/docs/paired.md#precision-and-rescoring) applies to libraries.
- Use seed 3. Tune after each build on zero-based query rows 500 through 1,499. Choose the lowest tested effort reaching recall@10 of 0.97, following the driver's refinement and fallback. Freeze effort and record the grid, achieved recall, vector precision, and rescoring.
- Warm up with query rows 3,000 through 3,999. Time each of those 1,000 queries once on the next pass for initial p99 and use the same answers for initial recall. The remaining rows among the first 5,000 supply stream searches. At each checkpoint, verify the acknowledged live IDs and versions before comparing with the exact top ten. Count stale, deleted, repeated, and missing hits separately.
- Use `--rate 500 --threads 2 --search-p99-limit-us 100000`. Schedule one mixed operation every 2 ms, preserving backlog. Pause the schedule for checkpoints and the delete burst. Report call latency and scheduled arrival through completion separately. Only scheduled stream search p99 must be at most 100 ms. Recall guides tuning. There is no separate lag or slowest-operation cutoff.
- For N planned searches, stop on the first irreversible miss, when the number strictly above 100 ms reaches N minus the zero-based rank `round(0.99 × (N − 1))`, rounding ties up. A slow prefix can recover.
- Require three valid repetitions of each workload for that deployment, dataset, and size. Replace only documented infrastructure exclusions. Check interference before counting an early stop. A crash, hitting the assigned memory limit, or returning a repeated, invalid, or deleted ID in the stream is a failure. Stop that pair on its first valid failure, retain the attempt, and mark remaining labels skipped. Only publish paired performance when all six pass. Show the median and range for each workload. Apply this rule only to this paired study.

## Generate the reference files

From the MMDBBench root, use Bash, Rust 1.101.0, a local SVB clone in `svb`, and a fresh directory name in `build`. The [offline build](../experiments/build_stream_reference.sh) uses the driver's exact block search for scoring as well as tuning. It preserves ascending ID order and avoids copying all live vectors at once. The ID map and mapped input still use memory. Keep this executable separate from the unmodified timing driver.

```bash
set -euo pipefail
bash experiments/build_stream_reference.sh "$svb" "$build"
"$build/trace-counts" > "$build/counts.tsv"
```

The [counter](../experiments/streaming_vector/trace_counts.rs) replays the pinned crate without vectors. It checks the [paired settings](https://github.com/humemai/streaming-vector-bench/blob/bc4ca8912239d2560fc3d565ef389d217f448554/kit/paired.py) at 100K and 1M before deriving 10M. The 100K case is an upstream control only. Refill counts operations after the burst. The stop column counts searches strictly over budget.

| Size | Mix | Operations | Searches | Stop | Refill |
| --- | --- | ---: | ---: | ---: | ---: |
| 1M | growth | 999,380 | 198,973 | 1,991 | N/A |
| 1M | window | 3,333,280 | 666,343 | 6,664 | 233,934 |
| 10M | growth | 9,999,290 | 1,999,541 | 19,996 | N/A |
| 10M | window | 33,334,980 | 6,665,283 | 66,654 | 2,335,309 |

Use the original 10M float32 prefix for the 1M test, starting at row 5,000,000. Set `base` and `queries` to the corresponding files, `metric` to `cos` or `l2`, `n` to `1000000`, and `out` to a new directory per dataset and size. The 10M extension uses a longer base from row zero.

```bash
set -euo pipefail
case "$n" in
    1000000) first=5000000 ;;
    10000000) first=0 ;;
    *) exit 2 ;;
esac
d="$build/reference-generator"
read -r ops settle < <(awk -v n="$n" '$1 == n && $2 == "window" {print $3, $8}' "$build/counts.tsv")
mkdir -- "$out"
common=(--n "$n" --seed 3 --metric "$metric" --queries "$queries"
        --first-tune-query 500 --tune-queries 1000
        --first-scored-query 3000 --scored-queries 1000)
"$d" gen "${common[@]}" --mix growth --pool "$base" --first-row "$first" --out "$out/growth.truth"
"$d" aging-pool --mix window --pool "$base" --out "$out/window.bin" --first-row "$first" \
    --n "$n" --ops "$ops" --settle-ops "$settle" --seed 3
"$d" gen "${common[@]}" --mix window --pool "$out/window.bin" --first-row 0 \
    --ops "$ops" --settle-ops "$settle" --out "$out/window.truth"
```

Validate the [truth headers](https://github.com/humemai/streaming-vector-bench/blob/9dae2df157ba6e02f3f6c6ef98dccc354614b80f/driver/src/truth.rs) including the mix, seed, size, query ranges, pool length, and checkpoints. Hash inputs, derived pools, and both answer files per workload, including `.tune`. Regenerate tuning files at the destination if the absolute pool path changes. A longer input changes the fingerprint even when its prefix matches.

## Check a matched 1M run

Use the [protocol check](../experiments/check_paired_vector.py) on each 1M answer file before starting the driver. Supply `cohere` or `sift`, the mix, and the path to the scoring answers. Keep the corresponding `.tune` file beside it. After each attempt that produced a JSON record, repeat the check with `--result` pointing to that single record.

```bash
set -euo pipefail
uv run --no-project python experiments/check_paired_vector.py sift window "$out/window.truth"
uv run --no-project python experiments/check_paired_vector.py sift window "$out/window.truth" \
    --result "$result" --replay "$build/check-live-ids"
```

With `--result` alone, the check compares the answer headers and lengths with the frozen settings and checks the driver's recorded truth header, pacing, absence of a per-operation cutoff, worker request, initial timing count, and presence of scheduled and call p99. For example, 300 operations per second or a 30-second cutoff rejects the record.

For the [outcome check](https://github.com/humemai/mmdbbench/issues/1149), use both flags as above. Build the current replay helper before checking older files. It checks the live IDs in the answer files and replays the seeded operations through the reported stopping point. The checker compares operation counts, live population, checkpoint order, and minimum recall. The window's unpaced delete burst counts toward completed operations but has no entries in the paced delete timings. A stop on a checkpoint operation occurs before the driver scores that checkpoint.

The checker uses the planned search count to decide when the scheduled p99 can no longer recover. It checks the reported slow count against the completed searches, their p99 and maximum, and whether the stopping operation was a search. The aggregate record cannot identify the latency of every individual search. A consistent record exits successfully and prints JSON. Keep attempts with `passed: false` and their failure reasons. A nonzero exit indicates a problem checking the record or inputs. The driver combines invalid, duplicate, and deleted returns in one counter. Separate counts need adapter evidence.

The driver verifies input fingerprints against the actual data. Check file hashes separately. A settings check cannot establish which binary ran, validate the resource limits, or qualify a deployment. Preserve crashes and incomplete records for adjudication. This check is specific to the single-client 1M stream.

## Preparing the 10M extension

Reserve the first **30M source rows** of both BIGANN SIFT and Cohere Wikipedia. Each workload starts independently at row zero with **10M live IDs**. An add or update consumes a fresh input. A blended update also creates a row in the derived window pool. The spare source rows need no answers.

Use an existing larger file in place after verifying its checksum and the available byte range. Keep the original header. Read Cohere float32 vectors directly from the 35M file. For BIGANN, verify the original byte vectors and convert the required rows to float32. Reuse an existing verified conversion covering the consumed rows. A separate 30M file is unnecessary.

| Size | Mix | Adds | Updates | Deletes | Source rows | Pool rows |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1M | growth | 400,402 | 199,608 | 200,397 | 1,600,010 | 1,600,010 |
| 1M | window | 1,000,001 | 666,935 | 1,000,001 | 2,666,936 | 3,333,871 |
| 10M | growth | 3,999,533 | 2,001,315 | 1,998,901 | 16,000,848 | 16,000,848 |
| 10M | window | 10,000,001 | 6,669,695 | 10,000,001 | 26,669,696 | 33,339,391 |

The driver fingerprints the physical pool, including its byte length. Keep each answer pair with the input it was generated against. For 10M growth, set `base` to that float32 pool. The checker accepts the existing 26,669,696-row conversion, a 30M float32 prefix, or the full 35M Cohere file. It checks the header, file length, and canonical path against the tuning record. Verify content hashes and driver fingerprints separately. An unchanged prefix alone cannot establish reusability.

Generate the window from the same logical source range. Its derived pool includes the blends and must have exactly the listed pool size. The window reorders the source for drift, so its initial neighbors can differ from growth. Do not reuse the former partial window or scale the 1M operation count.

### Check live neighbor IDs

Use the generator build above. Set `dataset` to `sift` or `cohere` and `size` to `1m` or `10m`. The two answer pairs in `out` must belong to that dataset and size.

```bash
set -euo pipefail
for mix in growth window; do
    flags=(--size "$size" --replay "$build/check-live-ids")
    if [[ "$size" == 10m && "$mix" == growth ]]; then
        flags+=(--growth-pool "$base")
    fi
    uv run --no-project python experiments/check_paired_vector.py "$dataset" "$mix" "$out/$mix.truth" \
        "${flags[@]}"
done
```

The check reads the headers and sends the ID payloads to the pinned stream implementation. It checks each tuning list against the initial live set and each scoring list against the live set at that checkpoint, including the burst and refill. Every top ten must contain ten distinct live IDs. This cannot detect a stale vector under a still-live ID or establish distance order. Check exact neighbors separately. Only the matched 1M test accepts `--result`.

## Resources and database extensions

SVB shares the eight performance cores on EX63 across at most four two-CPU jobs. The library comparison uses 8 GiB per whole job at 100K and 22 GiB at 1M for both workloads. The respective JVM ceilings are 2 and 12 GiB with `-Xms` unset. Keep the two-worker request where supported, leave internal pools at defaults, and disclose exceptions. SVB uses 200 ms of CPU time per 100 ms period. MMDBBench uses 20 ms per 10 ms period for small tests. The period can affect latency.

For databases, use the [database heap policy](methodology.md#jvm-heap-policy-for-new-runs) and record actual flags, native memory, and the whole deployment limit. Verify one shared CPU and memory budget for client and services before an equal-budget comparison. The [key-value pilot](multi-client.md#single-container-key-value-pilot) checks this for its own deployments only. Check placement, quota, throttling, swap, simultaneous memory, and disk growth. Calibrate concurrency on the target host with solo and overlapping controls. Do not transfer library admission limits or compare absolute latency across different budgets.

Report 10M, filters, and [multiple clients](multi-client.md) separately. For filters, compute exact neighbors among eligible IDs. Concurrent writers require an explicit committed snapshot at each checkpoint. Preserve separate visibility checks for updates and deletes.
