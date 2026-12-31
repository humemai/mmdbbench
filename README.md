# MMDBBench

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.23481288.svg)](https://doi.org/10.5281/zenodo.23481288)

MMDBBench compares multi-model databases with specialized databases on the same data and queries. It covers tables, documents, graphs, vectors, text search, time series, and key-value access.

[Results](https://humem.ai/research/mmdbbench) · [Releases and data](https://github.com/humemai/mmdbbench/releases) · [Methodology](docs/methodology.md) · [Reproduce a run](docs/reproduce-next.md)

## What it measures

How much does it cost to combine several models in one database? Alongside individual workloads, MMDBBench tests operations such as finding a similar vector, following a graph edge, and updating a record. It also checks [when writes reach disk](docs/durability-audit.md) and what survives a crash.

The [coverage table](docs/coverage.md) shows the operations tested in each workload. The multi-model group includes ArcadeDB, ArangoDB, HumemDB, and SurrealDB. Compare results within the same workload, scale, deployment class, and [resource budget](docs/methodology.md#memory-and-cores). Embedded and server results are reported separately. See [what the driver check covers](docs/results-schema.md#shared-cgroup-accounting).

## Run the benchmark

1. Choose a [workload and database](docs/next-design.md#61-roster-per-lane) and check the [setup CPU budget](docs/methodology.md#memory-and-cores), [engine settings](experiments/COMPARATORS.md), [heap limits](docs/methodology.md#jvm-heap-policy-for-new-runs), and [table load limits](docs/multi-client.md#concurrent-table-analytics).
2. Follow the [reproduction guide](docs/reproduce-next.md) to [verify the datasets](experiments/tools/CHECKS.md) and [start or resume calibration](docs/reproduce-next.md#mixed-parallel-pass-one-queue-over-several-lanes). See the [harness and adapters](experiments/), [adapter smoke checks](.github/workflows/adapter-smoke.yml), and [small pgvector budgets](docs/reproduce-vector.md#small-pgvector-budgets).
3. Use the [result schema](docs/results-schema.md) to check answers, latency, memory, and disk use. Check [the driver budget after setup and which processes share it](docs/results-schema.md#shared-cgroup-accounting). Verify [native query inputs](docs/multi-client.md#native-table-requests), [table answers, and connection placement](docs/multi-client.md#single-client-cold-query) before timing. Check [vector index readiness](docs/reproduce-vector.md#surrealdb-index-readiness), [operation and stream limits](docs/reproduce-vector.md#changes-between-searches), and [cell timeouts](docs/reproduce-vector.md#reading-the-result).

The [fresh comparison](experiments/COMPARATORS.md#fresh-comparison) starts with all models at the small size, then repeats the same [one-, two-, and four-client tests](docs/multi-client.md) at large. See [concurrent checks by workload](docs/multi-client.md#concurrent-workload-coverage), including [key-value conflicts](docs/multi-client.md#arcadedb-key-value-checks), [transaction conflicts and retries](docs/multi-client.md#transaction-mix), [embedded and served lifecycle checks](docs/multi-client.md#lifecycle-reads-during-writes), [document updates](docs/multi-client.md#document-oltp), [SNB answers](docs/multi-client.md#snb-bi-reads), [time-series checks, server restarts, and append guarantees](docs/multi-client.md#time-series-queries-and-appends), and visibility after [text](docs/multi-client.md#text-search) and [vector](docs/multi-client.md#vector-visibility-after-writes) writes. The [26.12.1 kit](research/studies/small-pass-20261227/README.txt) reproduces the one-client setup. [Changes between searches](docs/reproduce-vector.md#changes-between-searches) and [sustained vector updates](docs/streaming-vector.md) use separate protocols.

For a new cross-model study, check [concurrent reads](docs/multi-client.md#cross-model-reads), [linked changes](docs/multi-client.md#linked-inserts-updates-and-deletes), and [rollback controls](docs/multi-client.md#overlapping-updates-and-rollbacks). [Prepare separate tuning queries](docs/reproduce-next.md#disjoint-cross-model-tuning) before choosing a search setting.

## Cite and contribute

Cite the version you used with its DOI from [Zenodo](https://doi.org/10.5281/zenodo.23481288). See [citation metadata](CITATION.cff), [how to report a correction](docs/contribute.md), and the [Apache 2.0 license](LICENSE).

The maintainer develops HumemDB and contributes to ArcadeDB. HumemDB was developed with these benchmark queries in view.
