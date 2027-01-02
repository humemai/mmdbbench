# Result rows

One published measurement is one row. A row says what ran, on what, and how it went. The fields below are the ones every row carries; lanes add their own metrics.

| field | meaning |
|---|---|
| `backend` | the engine and arm that ran, for example an in-process arm or a server arm |
| `lane` | the lane (table, document, graph, vector, text search, time series, key-value, cross-model, lifecycle) |
| `scale` / `tier` | the corpus size |
| `workload` | the task within the lane |
| `rep` | the repetition number |
| `engine_version` | the exact engine version; container runs also record the image digest |
| `harness_commit` | rows of the next run: the commit of the harness that wrote the row: the environment variable `MMDB_HARNESS_COMMIT` if it is set, else the checked-out commit of the harness's own folder, else `unknown` (a timed run is then refused) |
| `image`, `container_image` | rows of the next run: the image, by digest, of a served engine (`container_image` in the vector lane). A resume or an analysis over rows of two harness commits, or of two versions or images of one engine, is refused |
| `durability_class` | the durability class the run used, where the engine offers more than one |
| `mem_cap` | the memory cap the run had |
| `heap` | the heap setting the cell asked for (`ARCADEDB_HEAP`, for example `4g`) |
| `jvm_input_args` / `jvm_java_version` | on an embedded ArcadeDB run on the JVM build: the command-line arguments the running JVM received (`ManagementFactory.getRuntimeMXBean().getInputArguments()`, space-joined: the `-D` settings, `-X` flags, `--add-modules` and `--add-opens` options) and its `java.version`. Read from the JVM after the cell ran, not restated from what the harness meant to pass. Empty for every arm that runs no JVM in its own process, including the native build, whose counterpart is `native_isolate_args` (the arguments its isolate was created with) |
| `io_*_mib` | the bytes the cell's containers read from and wrote to disk, per phase and in total, from the container's `io.stat`. Rows written on the benchmark machine before the fix for [issue #555 of the archived humemai/arcadedb-embedded-python](https://github.com/humemai/arcadedb-embedded-python/issues/555) counted a stacked block device (an NVMe disk and the device-mapper device on top of it) twice, so those figures are about twice their value. The fixed harness counts the device once and stamps `io_stat_dedup: 1` into the row; the frozen table halves the io figures of the earlier rows, which lack the stamp, and lists each corrected row with its raw values in `generated/io_stat_correction.json` |
| `error` / `oom_killed` | what went wrong, if anything; a failure is a result |
| metric fields | latencies (median and percentiles), throughput, peak memory and the like, per lane |
| `*_censored` / `*_budget_s` | whether a query hit its time budget, and the budget |

Rows are never edited. A correction adds a row; the history keeps both. The one correction made after the fact is the io figures above, which is applied in the frozen copy the tables are built from, never in the recorded rows.

## Table lane rows

The table lanes of the next run (`table_olap`, `table_oltp`; `experiments/table_lanes`) write the fields above and these. One row is one run, and rows are never edited.

| field | meaning |
|---|---|
| `lane`, `scale`, `workload` | `table_olap` or `table_oltp`; the dataset and scale (`tpch_small`); the query (`q01` to `q22`) or the write cell (`point_read`, `insert`, `update`, `delete`, `read_modify_write`, `tpch_rf1`, `tpch_rf2`) |
| `stored_types` | how the database stores money, rates, dates, and time stamps in this run ([methodology](methodology.md#money-and-dates)) |
| `outcome` | `answered`, `rewrite`, `cannot express`, `error`, `wrong`, `over cap` or `not run`; for a cell that did not run, `error` holds the engine's error and `tried` the forms that were tried |
| `form` | `suite` (the text of the suite), or the rewrite rules applied, joined by `+` |
| `mode` | `solo`, `parallel`, `anchor`, `drift`, `calibration` (a calibration run, never data) or `static` (a cell with no timed run; `not_run_after` names the failed test without a client count that a client test was not run after) |
| `role`, `cell_class` | parallel runs: `data` (`calibration` in the calibration block); the class of the run's own cell |
| `overlaps` | parallel runs: the runs that overlapped this one, each with its `cell` (`<lane>\|<cell id>` in a mixed pass) and how long they overlapped; they are counted over the timed section (`exec_t0` to `exec_t1`) when the row has one, and over the whole process otherwise |
| `neighbour`, `neighbour_class`, `filler` role | historical: the cell beside a run, its class, and the filler runs of the two-slot design; old result files carry them, new rows do not |
| `slot`, `round` | historical: the slot (`A` or `B`) and the round of the two-slot Latin square of [#195](https://github.com/humemai/mmdbbench/issues/195), dropped; old result files carry them, new ones do not |
| `valid`, `invalid_reason` | whether the run is read; the reason it is not (no row, foreign CPU, foreign container, settings differ; the old "neighbour present less than 90 percent" rule ended on 2026-12-12 for the shared queue, #378) |
| `modality`, `mixed_pass` | rows of a mixed parallel pass (`experiments/mixed_pass.py`): the lane the run belongs to, and the id of the mixed pass (its lanes and run names; resume and `mixed_pass.py analyze` read only the rows of their own pass, and the per-lane pass reads the rows that have none); the `cell` of each entry of `overlaps` is then `<lane>\|<cell id>`, so a run names its neighbours of other modalities too. The row sits in its own lane's `rows.jsonl` |
| `metrics`, `median_ms`, `p95_ms`, `p99_ms` (null under 1,000 timed operations), `ops_per_s`, `total_s`, `cold_ms` | the decision metrics of the run and the other figures it prints |
| `timed_wall_s`, `ops_per_s_wall`, `latency_is` | key-value rows: the wall clock of the timed phase and the operations over it (`ops_per_s` divides by the longest active time of a client), and what the latency is (service time in a closed loop, no queueing) |
| `docker_kill_s`, `docker_start_s`, `docker_s`, `kill_clock` | lifecycle kill rows: the Docker commands of one kill (kill and wait for the exit, start), kept out of `recovery_s`, and where the moment of the fault comes from; restart rows carry `docker_start_s` |
| `start_lead_s`, `worker_start_s` | lifecycle kill and restart rows: how far the container's own start time lies before the return of `docker start` (served engines), and the seconds from the kill (restart: from the spawn) to the start of the worker's `open` (embedded engines); both are outside `recovery_s`, `open_s` and `first_answer_s`, which follow the rule "from the start of the database's own process (a served engine: the container's own start time, `State.StartedAt`), or of the open call when it runs inside the worker (an embedded engine), to the first answer" |
| `answer_ok`, `answer_digest`, `answer_note`, `reference` | the answer check against the kit's file (`kit`) or the DuckDB result (`duckdb`, smoke scales), taken from the timed run's own rows |
| `settings`, `settings_ok` | the settings read back from the running engine and whether they equal the registered ones |
| `wall_s`, `cpu_s`, `maxrss_mib`, `io_blocks`, `server_*` | covariates of the whole run: time, CPU seconds, the process's maximum resident size (not published: it misses children and containers) and 512-byte blocks moved (`io_blocks`, not bytes) of the client process and of a server container |
| `cgroup_peak_mib`, `container_peak_mib` (table lanes: `server_mem_peak_mib`) | peak memory of the run's cgroup scope (client, children, all threads) and of its server container: the calibration block of the parallel pass learns a cell's peak as their sum (`experiments/memory_peak.py`, both drivers) |
| `cgroup_anon_mib`, `cgroup_file_mib`, `cgroup_shmem_mib` | calibration runs of the table driver's lanes: the highest anonymous memory, file cache and shared memory of the run's cgroup, each by itself, sampled every 0.5 s. The peak above counts all of them; the kernel can give file cache back, not anonymous memory |
| `server_end_anon_mib`, `server_end_file_mib`, `server_end_shmem_mib` | the same split of the server container, read once at the end of the run, before it stops |
| `mem_owned_mib`, `mem_file_mib`, `mem_source`, `mem_sampler_*` | The sampler adds anonymous and shared memory across the client and every server at each tick. It records the highest total and tracks file cache separately. It reads at the reset after setup, once per second, and just before close. `mem_sampler_samples` counts complete readings in that window. Since [#1108](https://github.com/humemai/mmdbbench/issues/1108), a reading that starts before reset cannot change the count or either peak. Older counts included setup and an overlapping read could affect a peak. `mem_sampler_cost_s` includes the sampler’s work during setup. `mem_source` is `cgroup` for a client scope or `proc` for the process alone. Pages use these sampled peaks. Calibration uses `cgroup_peak_mib`, which includes cache. |
| `load_mem_owned_mib`, `load_stages`, `load_mem_unread_s`, `load_mem_trace` | the memory of a load, in its `load.json` (vector lane: the store's metadata, or the row where the cell builds its own store): the peak of owned memory of the database's own work, and for each stage its seconds, its peak of owned memory, and its peak of file cache. The stages of the database are `data`, `index` (with the segment merge of a text index), and `finish` (`ANALYZE`, `VACUUM`, a checkpoint); `prepare` and `check` are the harness's work before and after (input files, counts, reading back) and do not count in `load_mem_owned_mib`. A stage can come more than once. A stage in which the server could not be read has null and not the memory of the client alone; `load_mem_unread_s` is the time of such stages. Indexes that a database keeps while the data goes in are part of `data`, and so is our client that reads the input and sends it in batches. The trace is one reading per second, `[seconds, owned MiB, file MiB]` (fewer for a long load). `load_mem_peak_mib` and `load_server_mem_peak_mib` count file cache too and are the figures of the limits |
| `min_limit_mib`, `store_bytes`, `store_apparent_bytes`, `disk_bytes` | the learned peak the cell's limit came from; what the engine left on disk after a clean stop or close of the build, as allocated blocks (`st_blocks` x 512, each inode once) over its whole store folder and volumes, the harness's own files left out, preallocated space included (`disk_bytes` in a vector store record and a served vector row); `not recorded` where it cannot be measured, never 0; and in `store_apparent_bytes` the length or the size the engine reports, where one was read |
| `cpu_window_client_s`, `cpu_window_server_s`, `cpu_window_s`, `cpu_window_wall_s`, `cores_used`, `cpu_ms_per_op`, `cpu_source` | CPU seconds summed over marked parts only. State scans, warm-up, and answer checks stay outside. Divide by the timed operations for `cpu_ms_per_op`. See [shared groups](#shared-cgroup-accounting) for a single total. With separate accounting, a missing, replaced, or decreasing server counter leaves only client seconds, wall time, and source. The client clock is the scope’s `cpu.stat` (`cgroup`, children included) for parts averaging at least 0.1 s or live children, otherwise `getrusage` (`rusage`) to resolve short calls between scheduler ticks. Key-value, lifecycle, and time series and text search ingest cells have no marked window. |
| `cpu_nr_periods`, `cpu_nr_throttled`, `cpu_throttled_ms`, `cpu_cores_used_mean` | From 2026-12-24 (#975), over the same timed parts: the 10 ms periods of the CPU quota, how many of them held the cell back, and for how long, summed over the client scope and the server containers; and the mean number of cores that client and server used together, null when a server could not be read. Information only: no row is invalid for them. |
| `foreign_cores_mean`, `temp_start_c`, `temp_max_c`, `throttle_ms`, `foreign_containers` | covariates of the host during the run |
| `foreign_load` | calibration runs only: the foreign load that would have voided a timed run |

### Shared cgroup accounting

In scoped table and vector runs, `driver_budget` records the driver’s cgroup path (`group`), CPU mask (`cpus`), and live limits (`limits`) before engine open. CPU quota and period use microseconds. Memory and swap use bytes or `max`. The driver verifies its scope, placement, limits, and ancestors before opening the database or loading vectors. A `driver budget` failure contributes neither a calibration peak nor a completed repetition. Missing evidence cannot confirm the allocation.

The shared cell executor rechecks the scheduled driver’s allocation after engine setup, before running the workload. This includes adapters outside the table lanes and wrappers around a database. Vector runs check after the index opens or restarts, before tuning or using a saved search setting. A match sets `driver_budget_rechecked` to true. A mismatch stops the run, even if cleanup exceeds the deadline. With a separate Docker server, this flag covers only the driver. Each process group still has its own allowance.

SQLite, DuckDB, HumemDB, and embedded SurrealDB report one CPU total. For parts averaging under 0.1 s without client processes, `cpu_source: rusage` preserves the resolution of the process clock. The meter still verifies the group counters and reads throttling and memory from the group.

A separate service or helper needs its own [membership check](multi-client.md#one-budget-for-the-whole-test). Only after verifying every process can a caller pass `shared_group` to `table_cells.execute` or `memory_peak.start_meter`. The driver must run directly in that limited parent. Use its path in the driver’s namespace (`/` for a single container with a private cgroup namespace). The meter rejects separate server containers.

For HumemDB HTTP, the scoped table executor records the server PID, start ticks, group, and CPU mask in `scoped_server` at open. After reading settings, it checks both processes and the shared limits again. A match sets `driver_budget_rechecked=true`. A placement mismatch or an unreadable or incorrect limit stops the workload with `valid=false` and `invalid_reason="driver budget"`. A missing server remains an execution error. The driver’s peak includes the server. The separate [container pilot](multi-client.md#single-client-cold-query) checks membership on the host and aborts on rejection without producing a query row.

With `cpu_source: shared_cgroup`, each marked part reads the group's `cpu.stat` once at each boundary, including short calls. The meter adds only the deltas inside the marked parts. `cpu_window_s` includes all processes in the group. The row omits `cpu_window_client_s` and `cpu_window_server_s`. The group total supplies `cpu_ms_per_op` when operations were counted and `cores_used` over `cpu_window_wall_s`. The quota fields use the same boundaries. A short call can show zero until the kernel updates its counters. The sampler reads the group's memory once per tick.

Missing or malformed counters, a changed group, decreasing counters, or an unfinished window discard the entire CPU measurement. The table cell reports `cpu_meter_error` and invalidates an otherwise successful answer. An interrupted window preserves the underlying database failure, including a wrong answer or an allocation error. A cell with no marked part has no timed CPU figure. The untimed pilot's `shared_cpu` covers a different interval. Queue admission, calibration, and Worker attribution require separate checks before a shared-budget study ([#1112](https://github.com/humemai/mmdbbench/issues/1112)).

## Verdict figures

A lane's verdict (`verdicts.json`, and `verdict.json` for the vector lane) has one entry per cell. The page reads these fields; it computes none of them.

| field | meaning |
|---|---|
| `<metric>.median`, `.min`, `.max` | over the counted runs: the figure the page prints and its range |
| `<metric>.geomean`, `.sd_log` | the geometric mean and the spread of the log, for the statistics (the A/A control, the run index) |
| `outcome` | `answered`, or why the cell has no speed |
| `spread_over_limit` | diagnostic for variability among counted runs. Only historical adaptive schedules used this flag to request more runs |
| `resources` | median, minimum, and maximum over the counted runs of `mem_owned_mib`, `cpu_window_s`, and, for a built vector store, `disk_bytes`, where the rows hold them |
| `recall10` (vector) | minimum, mean, median, and maximum of the measured recall |
| `loads` (top level, not vector) | per store, the `build_s` (load with the index build), `index_s`, and `store_bytes` of its `load.json`: one load, not repeated |
| `changes` (vector, top level) | the figures of `changing_top10` per cell, with `range` as the lowest and highest run of each |
