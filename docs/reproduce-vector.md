# Reproduce the vector comparison

The next study uses Cohere Wikipedia and SIFT. To reproduce the Caselaw study, use the [26.12.1 kit](../research/studies/small-pass-20261227/README.txt) and its pinned harness. The [vector registration](../experiments/vector_lane/PREREG-vector-lane.md) records the changes by study.

For sustained updates at a fixed arrival rate, see the [Streaming Vector Bench protocol for databases](streaming-vector.md).

## Data

Cohere supplies 768-dimensional text embeddings. Use the original vectors and queries. The published answers use inner product, which ranks these vectors differently from cosine. The following command computes cosine similarities for all 5,000 queries against the full prefix, breaking ties by lower row ID. It runs once outside the benchmark and refuses to overwrite an existing answer file. The reader checks the dataset name, row count, and query vectors in each answer file and records its SHA-256. Verify the input hashes before the run.

For the small study, fetch the two datasets and build the cosine answers. SIFT1M comes with L2 answers in the HDF5 file.

```bash
export MMDB_DATA=$PWD/mmdb-data
bash datasets/fetch-small.sh wiki-cohere-768 sift1m
cd experiments
export PYTHONPATH=$PWD
uv run --no-project --with numpy python -m vector_lane.cosine_answers --data-root "$MMDB_DATA" --dataset cohere1m
uv run --no-project --with numpy python -m vector_lane.cosine_answers --data-root "$MMDB_DATA" --dataset cohere1m-tenant
uv run --no-project --with numpy python -m vector_lane.cosine_answers --data-root "$MMDB_DATA" --dataset cohere1m-filtered
uv run --no-project --with numpy python -m vector_lane check-data --data-root "$MMDB_DATA"
```

For the large study, use the same Cohere query file. Save bytes 0 through 30,720,000,007 (inclusive) of [the original base](https://comp21storage.z5.web.core.windows.net/wiki-cohere-35M/wikipedia_base.bin) as `wiki-cohere-768/wikipedia_base_prefix10M.bin` under the data root. Repeat all three answer commands with `cohere10m`, `cohere10m-tenant`, and `cohere10m-filtered`. Preserve the original eight-byte header. The reader counts rows from the file length.

For BIGANN, save the following files under `bigann-128/` in the same data root. Keep the published squared L2 scores. The reader maps uint8 vectors and the adapters convert them to float32 in batches. SIFT1M is a different sample.

| Source | Local file |
| --- | --- |
| [First 1,280,000,008 bytes including header](https://dl.fbaipublicfiles.com/billion-scale-ann-benchmarks/bigann/base.1B.u8bin) | `base_prefix10M.u8bin` |
| [Queries](https://dl.fbaipublicfiles.com/billion-scale-ann-benchmarks/bigann/query.public.10K.u8bin) | `query.public.10K.u8bin` |
| [Answers for 10M](https://dl.fbaipublicfiles.com/billion-scale-ann-benchmarks/GT_10M/bigann-10M) | `bigann-10M-gt100` |

Record and verify the input hashes before timing. `check-data` lists binary base sizes, including any absent older datasets. It does not certify the answers. Use `plan --size large` for the large study and a separate output directory for each size, and pass `--mem-gib 48` to every command that takes it (the default, 24, is the [small size's cap](decisions.md#a-large-test-may-use-up-to-48-gib-2027-01-01)). Give it a new `--store-root` and `--workdir` too, so that nothing built or refused under another cap is reused. The `study/run_ab.sh` wrapper runs the small size only. Each needs its own calibration and resource checks.

For the 10M tenant load only, pgvector sets `max_locks_per_transaction=1024` to cover the 10,000 partitions and their indexes. Check the partitioned load and the cost of computing exact filtered answers before timing. Use `"vector_size": "large"` in the run metadata for large vector tables. This selects only the vector inputs and leaves other lanes at their registered sizes.

## Engines

| Arm | Engine | Metric of the Cohere cells | Metric of the SIFT cell | Search breadth |
|---|---|---|---|---|
| `arcadedb_native`, `arcadedb_jvm`, `arcadedb_server`, `arcadedb_server_native` | ArcadeDB, embedded and server, native and JVM build, JVector | `COSINE` | `EUCLIDEAN` | `efSearch` of `vectorNeighbors` |
| `arangodb` | ArangoDB, vector index | `cosine` | `l2` | `nProbe` |
| `surrealdb`, `surrealdb_server` | SurrealDB, embedded and server, HNSW | `COSINE` | `EUCLIDEAN` | `ef` |
| `humemdb` | HumemDB embedded, DiskANN graph index | `cosine` | `euclidean` | none: the index has no setting, recall is read as measured |
| `pgvector` | PostgreSQL with pgvector, HNSW | `vector_cosine_ops` | `vector_l2_ops` | `hnsw.ef_search` |
| `qdrant` | Qdrant, HNSW (PiPNN for segments of 30,000 points or more, at the engine's defaults) | `Cosine` | `Euclid` | `hnsw_ef` |
| `sqlite_vec1` | SQLite with its own `vec1` extension (built from the pinned release, run in `apsw`), flat index, exact scan | `cos` | `l2` | none, recall is read as measured on a fixed random subset of 200 queries (20 warm-up) |

The versions are on [the comparator list](https://github.com/humemai/mmdbbench/blob/main/experiments/COMPARATORS.md).

Every index uses the engine's defaults ([registration, section 11](https://github.com/humemai/mmdbbench/blob/main/experiments/vector_lane/PREREG-vector-lane.md)). The only parameter beyond the dimensions and the metric is resource fitting, the same rule for all engines (memory settings from the cell's memory cap, threads from the cpus of the slot). The one tuning knob family is the search breadth, taken from one fixed ladder. `vec1` runs flat only: its approximate (IVF) mode has no documented defaults to take, so it is not registered ([registration, section 15](https://github.com/humemai/mmdbbench/blob/main/experiments/vector_lane/PREREG-vector-lane.md)).

## Search within a scope

Two more cells per arm use the Cohere files. The `-tenant` test searches within a seeded tenant. The `-filtered` test uses a condition that keeps 1% of the rows. Each has a separate store. The preparation commands store the exact cutoff and eligible count for each query in `own-answers/`. Only a smoke computes them inside the test.

## Changes between searches

If an operation raises an exception, `ops_run` counts prior successful calls. The error row gives the one-based `failed_op`, its `failed_kind`, and either the write’s `failed_id` or the zero-based `failed_query` in the held-out set. A failed reply does not establish whether the write committed. The harness stops the stream and reports no recall for it.

A call that fails after the per-operation deadline counts as `over cap`, even during the supervisor’s grace period. This suppresses speed figures for the change stream. The stream’s time limit is separate. It stops the next call from starting and allows scoring of the completed prefix.

After the unfiltered Cohere cell writes its row, one client adds, replaces, and deletes vectors between searches on the same store. The test cycles through the 4,000 held-out queries and scores against the live rows after each change. The `changing_top10` row goes to `changes_rows.jsonl` beside `rows.jsonl` (`smoke_changes_rows.jsonl` in a smoke).

## Smoke: 10,000 vectors, seconds

The smoke runs every arm on the first 10,000 base rows and the first 100 queries, with exact answers by brute force (the rows say `bruteforce-smoke`, and no result comes from it). It needs Docker for `pgvector` and `qdrant`.

A `pgvector` or `qdrant` cell runs in [one container](multi-client.md): the command starts itself again in the database's image, and the server is a child of the cell, so both share one CPU quota and one memory limit (`experiments/vector_lane/contained.py`). The server's data is a directory in the work folder, and the row's `cgroup_peak_mib` covers the whole test. The other served arms start a container for the server alone. Either kind of container has the label `vector_lane=1` and the pid of the process that started it. That process removes it when it ends, also when the driver stops it with SIGTERM, and every cell and every phase sweeps the labelled containers whose cell process is gone (`experiments/vector_lane/containers.py`). A container without the label is never touched. After a killed run, `docker ps -a --filter label=vector_lane=1` lists what is left.

```bash
cd experiments
export PYTHONPATH=$PWD
uv run --no-project --with numpy --with apsw==3.55.0.0 --with h5py \
  python -m vector_lane smoke --data-root "$MMDB_DATA" --workdir "${BENCH_WORKDIR:-/tmp}/vector_lane" --out-dir /tmp/vector_lane-smoke --arms sqlite_vec1
uv run --no-project --with numpy --with 'psycopg[binary]' --with pgvector \
  python -m vector_lane smoke --data-root "$MMDB_DATA" --workdir "${BENCH_WORKDIR:-/tmp}/vector_lane" --out-dir /tmp/vector_lane-smoke --arms pgvector --mem-gib 6
uv run --no-project --with numpy --with arcadedb \
  python -m vector_lane smoke --data-root "$MMDB_DATA" --workdir "${BENCH_WORKDIR:-/tmp}/vector_lane" --out-dir /tmp/vector_lane-smoke --arms arcadedb_native --heap 4g
uv run --no-project --with numpy --with arcadedb-jvm \
  python -m vector_lane smoke --data-root "$MMDB_DATA" --workdir "${BENCH_WORKDIR:-/tmp}/vector_lane" --out-dir /tmp/vector_lane-smoke --arms arcadedb_jvm --heap 4g
```

### Small pgvector budgets

For a smoke test with `--mem-gib 2`, PostgreSQL gets `shared_buffers=512MB`. The adapter uses MiB for a setting only when rounding its share down to whole GiB would give zero. This also covers `maintenance_work_mem` and `effective_cache_size` at 1 GiB. The container cap stays unchanged.

## The study

There is one study: the whole-host parallel pass (section 12 of `experiments/vector_lane/PREREG-vector-lane.md`, decided 2026-12-08). There are no solo or anchor runs. `plan` writes the schedule from a fixed seed (the 44 cells and the A/A control). The study is one shared queue (`experiments/shared_queue.py`): every cell runs until it has 3 valid runs (a cell that fails on its own 3 times is reported broken), N equal workers share one memory budget, and the order is a seeded shuffle chosen by a neighbour-balance score. The cells are started through `uv run` with the dependencies of their arm. Pass the version of the ArcadeDB wheels with `--arcadedb`.

```bash
cd experiments
export PYTHONPATH=$PWD
uv run --no-project --with numpy python -m vector_lane plan --out /data/vector_lane/schedule.json
# the budget and the margin have no default; the values below only show the form. The workers follow from the cores (HUMEM_HOST_CPUS, else the affinity): one per physical core of one kind (../worker_sets.py).
# `--phase calibrate` runs only the calibration block; `--phase queue` runs it first for the cells that have no learned peak, then the timed queue
uv run --no-project --with numpy python -m vector_lane run-plan --schedule /data/vector_lane/schedule.json --out-dir /data/vector_lane/run --data-root "$MMDB_DATA" --phase queue --dry-run --budget-gb 56 --margin-mb 512
uv run --no-project --with numpy python -m vector_lane run-plan --schedule /data/vector_lane/schedule.json --out-dir /data/vector_lane/run --data-root "$MMDB_DATA" --phase queue --budget-gb 56 --margin-mb 512 --arcadedb 26.12.1
uv run --no-project --with numpy python -m vector_lane verdict --out-dir /data/vector_lane/run
```

`--dry-run` builds the queue, writes `queue.json` and prints the first 10 starts with their cores and memory, then stops: no engine runs.

For an index with adjustable search breadth, use every fifth query to choose the first tested breadth that reaches recall@10 of 0.955. Save it in `oppoints.json` and reuse it for the cell and its A/A copy. The remaining queries measure speed and recall. The scored recall floor is 0.95.

Memory calibration starts with a smaller budget and retries at the lane cap if the first step reaches its limit or yields no usable peak. Calibration rows stay separate from timed runs. The queue budgets 1.2 times the measured peak up to the cap, plus a scheduling margin. Check `queue.jsonl` for the reservation, enforced limit, CPU placement, overlap, temperature, throttling, and peak memory. See [result rows](results-schema.md).

The load including index construction and the whole query cell each have a separate limit of 3,600 seconds at small scale and 14,400 at large scale. The queue watchdog allows extra time for shutdown. These limits apply to the static comparison. The [sustained workloads](streaming-vector.md) use their own stopping rule.

The folder `experiments/vector_lane/study/` holds `run_ab.sh`, which runs one phase per `OUT` (`plan`, `build`, `smoke`, `queue`, `dryrun`, `verdict`) with the same commands, for a host whose job runner starts a study as `bash ./run_ab.sh` with `OUT` set.

When changing HumemDB releases, choose fresh `--store-root` and `--workdir` directories (`VECLANE_STORES` and `VECLANE_WORKDIR` in the study script). Start with an empty output directory too. This keeps old resource failures, calibration records, and rows out of the new pass. Build, mixed-pass planning, and measurement check the version in `store.json` against `experiments/humemdb.env`. A missing or different version blocks reuse. Keep the earlier directory with its original study.

Build once, measure on a copy ([#326](https://github.com/humemai/mmdbbench/issues/326)): load and index build need no quiet host, so they can run as their own claim and the timed claims only measure. Under `run-plan` and the mixed pass, `--store-root` applies to the tests with a client count only; a test without one builds inside each run, because its load and build are results. `cell --store-root` measures on a copy whatever the client count. Set `VECLANE_STORES` (a folder of built stores) in the study's environment, run `OUT=build` as a `bulk` claim, and queue the timed claims with `after` set to that build claim (the Tower queue's `after` is how a claim declares the store it needs; a `bulk` claim does not hold the solo lane). The build writes `<VECLANE_STORES>/<arm>/<dataset>/{db,store.json}`; each timed claim copies it to a fresh path, checks the copy against the SHA-256 in `store.json`, and its row records the build's times under `store_build`, apart from the timed figures. The same by hand for one cell:

```
uv run --no-project --with numpy --with apsw==3.55.0.0 --with h5py python -m vector_lane build --one --arm sqlite_vec1 --dataset sift1m --store-root stores --data-root DATA --workdir work
uv run --no-project --with numpy --with apsw==3.55.0.0 --with h5py python -m vector_lane cell --arm sqlite_vec1 --dataset sift1m --store-root stores --data-root DATA --workdir work --calibrate --oppoints op.json --out rows.jsonl
```

A served engine's store is its server's data directory, and its build runs in the same one container as its cells. Put a memory limit around `build` (a systemd scope): it is the limit of the embedded builds. An engine with no copy keeps building inside its own claim, and the build phase says so. Rules: section 10 of `PREREG-vector-lane.md`. The other lane kits (key-value, document, time series, text search) already load once into a store and copy it per run; what this pattern adds, and they take over, is the two SHA-256 of the store, the build time on the row and the `after` ordering.

## SurrealDB index readiness

For new runs, the build timer includes both the KNN latency probes and a check of `INFO FOR INDEX` on the vector index. The engine can [report ready during compaction](https://github.com/humemai/mmdbbench/issues/1220). Require no active, compacting, or queued work and zero armed shards and pending rows before calibrating. An unrecognized response fails the check. The vector lane checks `ix` on `items` and cross-model search checks `ix_emb` on `records`. The settle record includes the number of catalog checks. Rebuild older embedded vector stores in a fresh directory for this check. Use the original kit to reproduce older studies.

## Reading the result

A cell has its mixed-load figure: the geometric mean of the median latency, the throughput and the load time over its first 3 valid runs, with the spread of the run index. There is no solo figure and no PASS or FAIL per cell. The A/A control (`sqlite_vec1/sift1m` against its copy in the same queue) is PASS when the 90 percent interval of the ratio lies inside its bound `max(3 percent, exp(3.2 s) - 1)`, FAIL when the 95 percent interval lies wholly outside it, NOT-DECIDABLE when the bound is above 10 percent, and UNDECIDED otherwise. A cell that does not reach recall 0.95 or fails has no speed to show.

A valid run over a step limit (`over cap`), stopped by the watchdog (`did not finish`), or killed for memory at the full cap (`out of memory`) settles the cell without a figure. A memory kill below the cap triggers a retry at the cap. A Java server whose heap ran out counts the same as a memory kill, though the kernel did not kill it: its log says `java.lang.OutOfMemoryError`.

A watchdog stop with more than 0.5 busy core outside the pass or more than 3% package throttling during a timed run counts as an attempt only. The queue saves `invalid_reason` before the next start. A restart and the verdict use that decision. See the [registration](../experiments/vector_lane/PREREG-vector-lane.md).
