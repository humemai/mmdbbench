# Run it yourself

Every published number can be repeated on your own hardware. The benchmark runs each engine with published settings and pinned versions and writes one result row per measurement; the tables on the results page are generated from those rows. This page shows how to run one cell for one engine on a clean checkout, from the smallest cell of a lane to the filtered 3-hop read of the graph lane (`hop3f`). Nothing here needs a private file, a private image or the benchmark host. The commands in the blocks marked as runnable are checked twice: a test fails when a block names a script, backend, scale or variable that no longer exists, and a workflow ([`reproduce-smoke.yml`](https://github.com/humemai/mmdbbench/blob/main/.github/workflows/reproduce-smoke.yml)) runs the `e2` cell of this page every day and every other cell of the lanes below it every week, each on a clean runner, and fails when a command of the page fails. A cell that has a comparison with the published rows also fails when one of its answer digests is `DIFFERENT`.

The results page names the run each figure belongs to (`26.12` for the `2026-11` instrument); compare with the rows of one run only. A reproduction is comparable when it keeps the memory cap, the durability class and the corpus the same, and compares engines on the same machine. Absolute times on different hardware differ; the order of engines and the size of the gaps are what a reproduction should be compared on. The rest of the protocol is in [Methodology](methodology.md) and in [`experiments/PROTOCOL.md`](https://github.com/humemai/mmdbbench/blob/main/experiments/PROTOCOL.md).

A published run is reproduced from the commit it names: check out that commit to repeat a run's cells, including those of databases that later releases no longer run (the next run drops CrateDB, Memgraph, DuckPGQ, Apache AGE, QuestDB, LanceDB, Chroma and `sqlite-vec`, and keeps DuckDB in the table lane only; [#803](https://github.com/humemai/mmdbbench/issues/803) removes their code from the lane kits on `main`).

## What you need

- A Linux machine on x86-64 with `git`, `curl` and [`uv`](https://docs.astral.sh/uv/). `uv` fetches Python 3.12 (the repository pins it in `.python-version`) and every package, so you install nothing else. The graph cell also needs `zstd`, because the LDBC data is a `.tar.zst` file, and the time-series cell needs [Go](https://go.dev/dl/) to build the TSBS data generator. The `arcadedb-jvm` wheels for macOS arm64 and Linux arm64 exist too, but the benchmark was only run on Linux x86-64.
- No Java installation: the `arcadedb-jvm` package bundles its own runtime, and the `arcadedb` package is a native build with no JVM at all.
- Docker only for the engines that run as servers (the served ArcadeDB arm and most comparators), for the one served cell of this page ([`e2` against the release server image](#e2-served-arcadedb-as-a-server-from-the-release-image)), and for the two lanes that need a server container (`l6` and `e4`, see [their section](#l6-and-e4-the-lanes-that-need-a-server-container)). The other cells on this page run in one process and need no Docker.
- Root, only to hold the CPU idle states as the published rows did (see [CPU idle states](#cpu-idle-states)). Without it a cell runs, at the idle states of your machine.
- Memory and time as in the table below. The published rows ran inside the memory cap in its last column; a machine with less free memory than the peak column can fail with an out-of-memory error (the `sf1full` cell runs in less with a smaller heap, see its section). The database of a cell is built in `/tmp`: about 36 MB for `e2`, 706 MB for `tpch1`, 773 MB for the SIFT1M cell, 11 MB for `sf1`, 1.6 GiB for `sf1full`. Some Linux distributions mount `/tmp` in memory: set `BENCH_WORKDIR` to a directory on disk (see the cleaning step below), or check `df -h /tmp` first.

The table is generated from the published rows (`experiments/results/runs_paper.csv`, three repetitions per cell, `rc == 0`) by `tools/small_cell_cost.py` and is never typed; a test fails when it differs from the rows. The cell time is `build_s` plus `oltp_total_s` plus the elapsed time of the five analytics queries of `l1tpc`, a lower bound because the timed reads of the other lanes are not in it. The memory is the peak of the process the cell runs in, as the runner reads it from the container (`peak_mib_sum`, page cache included). These are the numbers of the benchmark host (12 performance cores, 61 GB of memory): a slower machine takes longer.

| lane | scale | backend id | workload | rows | cell time, median (s) | peak memory, median / max (GiB) | cap in the rows |
|---|---|---|---|---|---|---|---|
| `e2` | `e2` | `arcadedb_e2` | hybrid | 3 | 8 | 1.1 / 1.2 | 12g |
| `e2` | `e2` | `duckdb_e2` | hybrid | 3 | 3 | 0.4 / 0.4 | 12g |
| `l1tpc` | `tpch1` | `arcadedb_embedded` | olap | 3 | 513 | 6.1 / 6.7 | 16g |
| `l1tpc` | `tpch1` | `sqlite` | oltp | 3 | 53 | 0.9 / 0.9 | 16g |
| `l3d` | `small` | `arcadedb_dense_embedded` | all | 3 | 145 | 5.7 / 5.7 | 16g |
| `l3d` | `small` | `sqlite_vec_dense` | all | 3 | 12 | 0.6 / 0.6 | 16g |
| `l2` | `sf1` | `arcadedb_graph_embedded` | oltp | 3 | 575 | 0.7 / 0.7 | 8g |
| `l2` | `sf1full` | `arcadedb_graph_embedded` | olap | 3 | 118 | 16.9 / 17.0 | 32g |

## Set up

```bash
git clone https://github.com/humemai/mmdbbench.git
cd mmdbbench
```

Every command below runs from `experiments/` inside the clone. The repository's `.python-version` pins Python 3.12 and `uv` finds it from there; from another directory `uv` may pick a newer Python where JPype has no wheel and the build fails (seen 2026-11-21: `Could NOT find Java (missing: Java_JAVAC_EXECUTABLE ...)` while building `jpype1`).

<!-- runnable: enter -->
```bash
cd experiments
```

A cell builds its database at a fixed name under one directory, `BENCH_WORKDIR` (default `/tmp`; `export BENCH_WORKDIR=$HOME/bench-data/work` puts it on disk, and two cells that must run at once take two values). It stops with `Database '/tmp/e2_arcade' already exists` when the path is left over from an earlier run. Remove the paths before you run a cell again:

<!-- runnable: clean -->
```bash
W="${BENCH_WORKDIR:-/tmp}"
rm -rf "$W"/e2_arcade "$W"/e2_duck.db "$W"/tpc_arcade "$W"/tpc_sqlite.db "$W"/l3d_arcade "$W"/l3d_sqlitevec.db "$W"/l2_arcade
rm -rf "$W"/l3_arcade "$W"/l4_arcade "$W"/l4_duck.db
```

The packages are named on the command line, `uv run --no-project --with <package>==<version>`: nothing is installed into your system and nothing is added to the repository. The versions are the ones the published images carry (`experiments/build_images.sh`): `numpy==2.5.5`, `pandas==3.1.2`, `pyarrow==27.0.0`, `duckdb==2.0.1`, and the ArcadeDB wheel of the published rows, `arcadedb-jvm==26.11.1` (the Java engine through JPype) or `arcadedb==26.11.1` (the native build). A test fails when a version on this page differs from `build_images.sh`. A cell writes its result row next to the script, to the file you give with `--out`; delete the rows when you are done.

## The cells

| lane | what it measures | data | the cell |
|---|---|---|---|
| `e2` | one vector search, one graph hop and one record update in one transaction | none, generated | [e2](#e2-the-smallest-cell-about-10-seconds) |
| `e2` | the same cell against the ArcadeDB server, over HTTP | none, generated; the release server image, about 300 MB | [e2 served](#e2-served-arcadedb-as-a-server-from-the-release-image) |
| `l1tpc` | TPC-H SF1 analytics and a New-Order-style transaction mix on documents | generated with DuckDB, 214 MB | [tpch1](#l1tpc-tpc-h-sf1) |
| `table_olap`, `table_oltp` | the table lanes of the next run: TPC-H Q1 to Q22 and seven write cells on SQLite, DuckDB, PostgreSQL and ArcadeDB, in one mixed pass over all modalities, with a figure per cell and one A/A verdict for the pass | the official TPC-H 3.0.1 `dbgen` at SF1, about 1.1 GB | [table_lanes](#table_lanes-the-table-lanes-small-size-mixed-pass) |
| `l3d` | dense vector search on SIFT1M at a matched HNSW operating point | ann-benchmarks download, 525 MB | [small](#l3d-dense-vectors-sift1m) |
| `l2` | graph reads and writes on the LDBC persons and `KNOWS` graph | LDBC download, 211 MB | [sf1 and hop3f](#l2-graph-ldbc-sf1-and-the-filtered-3-hop-read) |
| `l2` | graph analytics on the persons, friendships, and messages of the same network | the same LDBC download | [sf1full](#l2-analytics-the-graph-questions-on-the-full-sf1-network) |
| `l3s` | sparse vector search on learned (SPLADE) vectors of MS MARCO passages | Big-ANN 2023 download, 70 MB | [tiny](#l3s-sparse-vectors-the-big-ann-splade-corpus) |
| `l4` | time-series ingest and five TSBS-style queries | generated with the TSBS generator, 893 MB | [ts100](#l4-time-series-tsbs-cpu-only-100-hosts) |
| `lifecycle` | what it costs to open and close a database, by what is in it | none, generated | [lc10k](#lifecycle-open-and-close-10000-rows) |
| `l6`, `e4` | a server restart, and the same engine embedded, over HTTP and in a container | the LDBC persons and friendships of the l2 cell (`l6`), generated rows (`e4`); the release server image | [l6 and e4](#l6-and-e4-the-lanes-that-need-a-server-container) |

Every command below starts a cell by hand, without the runner, so nothing holds the CPU idle states while it runs, and setting `BENCH_CPU_DMA_LATENCY_US` does not change that. The published rows were measured with the idle-exit latency held at 10 microseconds; [CPU idle states](#cpu-idle-states) shows how to hold it the same way around any of these commands.

### e2: the smallest cell, about 10 seconds

The `e2` lane runs 50,000 products with 64-dimensional vectors and about 150,000 edges, generated from a fixed seed, so every run and every engine sees the same catalog. There is no data to fetch. ArcadeDB embedded on the JVM:

<!-- runnable: e2-arcadedb -->
```bash
export ARCADEDB_HEAP=6g              # heap of the engine; the published cap of this cell is 12g
export BENCH_DURABILITY=relaxed      # the default class; strict also flushes the write-ahead log on every commit
uv run --no-project --with arcadedb-jvm==26.11.1 --with numpy==2.5.5 \
  python e2_hybrid.py --backend arcadedb_e2 --workload hybrid --scale e2 --out e2_arcadedb.json
```

The cell prints `PHASE` lines while it runs and ends with one `RESULT {...}` line; the row is also in `e2_arcadedb.json`. Put it next to the published rows of the same cell:

<!-- runnable: e2-compare -->
```bash
uv run --no-project --with pandas==3.1.2 python tools/compare_published.py e2_arcadedb.json \
  --lane e2 --backend arcadedb_e2 --scale e2 --workload hybrid
```

For every timing and recall field that your row shares with the published rows it prints your value, the median of the published repetitions and the ratio, and then whether your answers match theirs (`res_*_digest`: `same` means the published rows hold your digest). The native build is `--with arcadedb==26.11.1` in place of `--with arcadedb-jvm==26.11.1` and nothing else; the row says `engine_backend: native` and the comparison reads the published native rows.

A comparator that needs nothing but a package is DuckDB with its `vss` and `duckpgq` extensions. DuckDB downloads the two extensions from its extension servers on the first run, so the machine needs network access:

<!-- runnable: e2-duckdb -->
```bash
uv run --no-project --with duckdb==2.0.1 --with numpy==2.5.5 --with pyarrow==27.0.0 \
  python e2_hybrid.py --backend duckdb_e2 --workload hybrid --scale e2 --out e2_duckdb.json
```

`--workload atomicity` runs the failure-injection variant of the same lane. The other backends of the lane (`surrealdb_e2`, `ladybug_e2` and the servers) are in `BACKENDS` of `e2_hybrid.py` and pinned in [`COMPARATORS.md`](https://github.com/humemai/mmdbbench/blob/main/experiments/COMPARATORS.md); the server arms need Docker and their pinned images.

### e2 served: ArcadeDB as a server, from the release image

The cell above ran ArcadeDB inside the process. The same cell also runs against the ArcadeDB server over HTTP (`arcadedb_e2_server`), and for that you need Docker and nothing else of the benchmark host: the server is the release image of the same version as the wheel, pulled from Docker Hub by digest, and the client is the benchmark's own minimal HTTP client (`BENCH_ARCADEDB_HTTP_CLIENT=lean`, the client of the published served rows). The server gets the settings the runner gives the served arm for this cell: a 6 GB heap (half of the 12 GB cap of `e2`, as in the embedded block above), G1 as the garbage collector (the image's default ZGC is cleared, because the embedded engine runs G1), and the query limit `queryMaxHeapElementsAllowedPerOp`.

<!-- runnable: e2-served-start -->
```bash
export BENCH_SERVER_IMAGE=arcadedata/arcadedb:26.11.1@sha256:22a049898f34f01c256b56a1ba95fb01d32e5e14755d3c4367415c8e55ae5035
docker run -d --name arcadedb-served -p 127.0.0.1:2480:2480 \
  -e ARCADEDB_OPTS_MEMORY=-Xmx6g -e ARCADEDB_OPTS_GC= \
  -e JAVA_OPTS="-Darcadedb.server.rootPassword=dbbenchpass -Darcadedb.server.defaultDatabases=bench[root] -Darcadedb.queryMaxHeapElementsAllowedPerOp=5000000" \
  "$BENCH_SERVER_IMAGE"
timeout 120 sh -c 'until curl -sf http://127.0.0.1:2480/api/v1/ready; do sleep 1; done'
```

<!-- runnable: e2-served-arcadedb -->
```bash
export BENCH_SERVER_HOST=127.0.0.1 BENCH_SERVER_PORT=2480
export BENCH_ARCADEDB_HTTP_CLIENT=lean   # the benchmark's own HTTP client; the default is the vendor's driver, which needs more packages
export BENCH_DURABILITY=relaxed          # the engine default: no flush at commit; the server needs no flag for it
uv run --no-project --with numpy==2.5.5 \
  python e2_hybrid.py --backend arcadedb_e2_server --workload hybrid --scale e2 --out e2_served_arcadedb.json
```

The cell takes under a minute. The row says which engine answered (`engine_version` holds the build the server reports), but not that this server differs from the one of the published rows. Mark the row, so that it is never taken for a published one, then compare, then stop the container:

<!-- runnable: e2-served-mark -->
```bash
uv run --no-project python -c 'import json, os, sys; p = sys.argv[1]; r = json.load(open(p)); r.update(matched_pair=False, server_source="release image", server_image=os.environ["BENCH_SERVER_IMAGE"]); json.dump(r, open(p, "w"), indent=1)' e2_served_arcadedb.json
```

<!-- runnable: e2-served-compare -->
```bash
uv run --no-project --with pandas==3.1.2 python tools/compare_published.py e2_served_arcadedb.json \
  --lane e2 --backend arcadedb_e2_server --scale e2 --workload hybrid
```

<!-- runnable: e2-served-stop -->
```bash
docker rm -f arcadedb-served
```

The row has `matched_pair: false` because it is not a row of the published served pair: the published rows ran in a container that `runner.py` starts with a split of the cores and the memory between the server and the client container, from an image that `build_matched_pair.sh` assembled, which needs a checkout of the Python bindings. The release image holds the same engine commit as the wheel, so the answer digests of the comparison are `same`; the timings are not comparable with the published rows, and the comparison only shows how far this machine is from the benchmark host. The server image and its digest move with the engine version: a test fails until the tag in this block is the version of the wheel in the other blocks.

### l1tpc: TPC-H SF1

The lane reads `sf1_lineitem.parquet` and `sf1_part.parquet` from `$BENCH_TPC_DATA`. They come from DuckDB's own TPC-H generator, so there is no download and no checksum of a source file. `gen_tpch_parquet.py` writes the two tables in key order and prints their counts and two column sums. Compare them with these before you trust the data:

| table | rows | check |
|---|---|---|
| `lineitem` | 6,001,215 | `sum(l_quantity)` 153,078,795.00, `sum(l_extendedprice)` 229,577,310,901.20 |
| `part` | 200,000 | `sum(p_retailprice)` 299,899,200.00 |

<!-- runnable: tpch1-data -->
```bash
export BENCH_TPC_DATA=$HOME/bench-data/tpch
uv run --no-project --with duckdb==2.0.1 python gen_tpch_parquet.py --sf 1
```

This takes about 10 seconds. DuckDB installs its `tpch` extension on the first call, so the machine needs network access once. The analytics cell of ArcadeDB embedded (five queries, 100 timed runs each):

<!-- runnable: tpch1-arcadedb -->
```bash
export BENCH_TPC_DATA=$HOME/bench-data/tpch
export ARCADEDB_HEAP=8g              # the published cap of this cell is 16g
export BENCH_DURABILITY=relaxed
uv run --no-project --with arcadedb-jvm==26.11.1 --with numpy==2.5.5 --with pandas==3.1.2 --with pyarrow==27.0.0 \
  python l1_tpc.py --backend arcadedb_embedded --workload olap --scale tpch1 --out tpch1_olap_arcadedb.json
```

In the clean-room run on four efficiency cores of a laptop at the lowest priority this cell took 13.5 minutes (810 s) and exited with code 0, and all five answer digests matched the published rows. The rows of the benchmark host sum to 513 s. For a smoke run set `BENCH_OLAP_ITER=5`: the row then records the lower count and is not comparable with a published row.

SQLite runs through `sqlean.py`, the SQLite that HumemDB carries (`experiments/sqlite_pin.py`). Its transaction-mix cell:

<!-- runnable: tpch1-sqlite -->
```bash
export BENCH_TPC_DATA=$HOME/bench-data/tpch
uv run --no-project --with sqlean.py==3.54.1.0 --with numpy==2.5.5 --with pandas==3.1.2 --with pyarrow==27.0.0 \
  python l1_tpc.py --backend sqlite --workload oltp --scale tpch1 --out tpch1_oltp_sqlite.json
```

Compare a row the same way, for example `python tools/compare_published.py tpch1_olap_arcadedb.json --lane l1tpc --backend arcadedb_embedded --scale tpch1 --workload olap`.

### l3d: dense vectors, SIFT1M

The `small` size is the full SIFT1M corpus of ann-benchmarks: 1,000,000 vectors of 128 dimensions, and exact L2 ground truth for 10,000 queries.

| | |
|---|---|
| Source | <https://ann-benchmarks.com/sift-128-euclidean.hdf5> |
| Size | 525,128,288 bytes |
| SHA-256 of the file we used | `dd6f0a6ed6b7ebb8934680f861a33ed01ff33991eaee4fd60914d854a0ca5984` |

<!-- runnable: sift-data -->
```bash
export BENCH_PREP_DATA=$HOME/bench-data
mkdir -p "$BENCH_PREP_DATA/dense"
curl -4 -fL -C - --retry 5 -o "$BENCH_PREP_DATA/dense/sift-128-euclidean.hdf5" https://ann-benchmarks.com/sift-128-euclidean.hdf5
echo "dd6f0a6ed6b7ebb8934680f861a33ed01ff33991eaee4fd60914d854a0ca5984  $BENCH_PREP_DATA/dense/sift-128-euclidean.hdf5" | sha256sum -c -
uv run --no-project --with h5py --with numpy python gen_dense_npy.py sift
```

The last line turns the HDF5 file into the three `.npy` files the cell reads (`sift_train.npy`, `sift_test.npy` and `sift_neighbors.npy`, 512 MB, 5 MB and 8 MB in `$BENCH_PREP_DATA/dense`). Then ArcadeDB embedded, with the degree-matched index (`maxConnections` 32, which is `M` 16 of the other engines; the reason is at the top of `l3d_dense.py`):

<!-- runnable: l3d-arcadedb -->
```bash
export BENCH_DENSE_DATA=$HOME/bench-data/dense
export ARCADEDB_HEAP=8g              # the published cap of this cell is 16g
export BENCH_DURABILITY=relaxed
uv run --no-project --with arcadedb-jvm==26.11.1 --with numpy==2.5.5 \
  python l3d_dense.py --backend arcadedb_dense_embedded --workload search --scale small --out l3d_small_arcadedb.json
```

In the clean-room run on four efficiency cores at the lowest priority this cell took 9.2 minutes (554 s) and exited with code 0. Its recall at 10 was 0.988 against the published 0.989. The index build was 3.7 times slower than on the benchmark host (536 s against 145 s) and the queries 1.4 to 1.6 times slower, which is what four slow cores do to a graph build. SQLite with the `sqlite-vec` extension is the comparator with the least to install. It is an exact scan, so its recall is 1.0 by construction, and every query reads all 1,000,000 vectors: the cell took 9.5 minutes (567 s) in the clean-room run, so it is the comparator with the least to install and not the quickest.

<!-- runnable: l3d-sqlitevec -->
```bash
export BENCH_DENSE_DATA=$HOME/bench-data/dense
uv run --no-project --with sqlite-vec==0.1.9 --with numpy==2.5.5 \
  python l3d_dense.py --backend sqlite_vec_dense --workload search --scale small --out l3d_small_sqlitevec.json
```

### l2: graph, LDBC SF1, and the filtered 3-hop read

The graph lane reads the persons and `KNOWS` files of the pre-generated LDBC Social Network Benchmark, Interactive v1, scale factor 1, in the `CsvCompositeMergeForeign` layout with the `LongDateFormatter` serializer. It is published by the LDBC council.

| | |
|---|---|
| Source | <https://datasets.ldbcouncil.org/snb-interactive-v1/social_network-sf1-CsvCompositeMergeForeign-LongDateFormatter.tar.zst> |
| Size | 211,535,038 bytes |
| SHA-256 of the file we used | `0b2e240061e51098bc19e9d5ee535cc16d01da522c8aab3d6dfde6350cbe5bf6` |

<!-- runnable: sf1-data -->
```bash
export BENCH_GRAPH_DATA=$HOME/bench-data/ldbc
mkdir -p "$BENCH_GRAPH_DATA/sf1" && cd "$BENCH_GRAPH_DATA/sf1"
curl -4 -fLO -C - --retry 5 https://datasets.ldbcouncil.org/snb-interactive-v1/social_network-sf1-CsvCompositeMergeForeign-LongDateFormatter.tar.zst
echo "0b2e240061e51098bc19e9d5ee535cc16d01da522c8aab3d6dfde6350cbe5bf6  social_network-sf1-CsvCompositeMergeForeign-LongDateFormatter.tar.zst" | sha256sum -c -
tar --zstd -xf social_network-sf1-CsvCompositeMergeForeign-LongDateFormatter.tar.zst
cd - >/dev/null
```

The cell finds the data as `$BENCH_GRAPH_DATA/sf1/social_network-*/dynamic`. It loads only the persons and the friendships: 9,892 persons and 180,623 friendships. Each friendship is stored once, and the questions treat it as undirected. The result rows carry `n_persons` 10,995 for this scale. That number is a constant of the harness that names the scale; it is not a count of what was loaded. The loaded counts are in the row itself (`n_persons_ingested`, `n_edges_ingested`) and in the header of the per-start file described below.

<!-- runnable: hop3f-arcadedb -->
```bash
export BENCH_GRAPH_SOURCE=ldbc        # read the LDBC files; without it the synthetic generator runs
export BENCH_GRAPH_DATA=$HOME/bench-data/ldbc
export ARCADEDB_HEAP=4g               # heap of the engine; the published cap of this cell is 8g
export BENCH_DURABILITY=relaxed
export BENCH_GRAPH_SAMPLES_OUT=$PWD/samples.jsonl   # optional: one record per timed read, see below
uv run --no-project --with arcadedb-jvm==26.11.1 --with numpy==2.5.5 \
  python l2_graph.py --backend arcadedb_graph_embedded --workload oltp --scale sf1 --out hop3f_sf1.json
```

In the clean-room run on four efficiency cores of a laptop at the lowest priority the whole sequence of the blocks above (the download was already there, the cell, and the per-start report below) took 8.4 minutes (504 s) and exited with code 0. The row had `hop3f_p50_ms` 270 against the published 330, and the answer digests matched. There is no switch for one operation: the cell times the point read, the one-hop, two-hop and filtered three-hop reads in turn, and then the writes. The database is created fresh at `/tmp/l2_arcade` (about 11 MB) in every run; delete it when you are done.

The query of the filtered 3-hop read is in [`graph_common.py`](https://github.com/humemai/mmdbbench/blob/main/experiments/graph_common.py):

```
MATCH (p:Person)-[:KNOWS]-(:Person)-[:KNOWS]-(:Person)-[:KNOWS]-(x:Person)
WHERE p.id = $id AND x.age > 41 RETURN count(DISTINCT x) AS n
```

The 500 start persons are drawn with a fixed seed (777) from the persons file, so every run asks for the same starts. The timer covers planning, execution, the iteration of the result and its conversion to Python objects.

### l2 analytics: the graph questions on the full SF1 network

The analytics half of the graph lane (`--workload olap`) reads the same download as the cell above, but all of it that the questions touch: persons, friendships, and the messages around them (3,163,871 message-side vertices and 13,581,644 edges; the cell refuses a short load). The scale name is `sf1full`; it reads the `sf1` directory, so the `sf1-data` block above is all the data it needs. It asks five aggregates of this benchmark and seven of the nine LSQB pattern counts, each up to 100 times within 300 seconds per query. LSQB `q6` and `q9` do not run at this size: their first run alone is too long for the cell (`TIER_EXCLUDED` in `graph_common.py`).

<!-- runnable: l2olap-arcadedb -->
```bash
export BENCH_GRAPH_SOURCE=ldbc
export BENCH_GRAPH_DATA=$HOME/bench-data/ldbc
export ARCADEDB_HEAP=8g              # the published rows ran a 16g heap under a 32g cap
export BENCH_DURABILITY=relaxed
uv run --no-project --with arcadedb-jvm==26.11.1 --with numpy==2.5.5 \
  python l2_graph.py --backend arcadedb_graph_embedded --workload olap --scale sf1full --out sf1full_olap_arcadedb.json
```

Then compare it with the published rows of the same arm:

<!-- runnable: l2olap-compare -->
```bash
uv run --no-project --with pandas==3.1.2 python tools/compare_published.py sf1full_olap_arcadedb.json \
  --lane l2 --backend arcadedb_graph_embedded --scale sf1full --workload olap
```

In the clean-room run on a free GitHub runner (4 cores, 16 GB) with the 8 GB heap of the block, the download, the cell, and the comparison took 3 min 18 s together and exited with code 0. The largest process peaked at 8.4 GiB, the database was 1.6 GiB, and all twelve answer digests matched the published rows. A machine with 16 GB of memory is enough for this block, although the peak in the table above is higher.

The default arm builds ArcadeDB's graph analytical view before the questions, and its row says `gav: true`. `BENCH_GAV=0` runs the second published arm, without the view; the comparison reads the rows of the arm you ran. The cell time in the table above is the load alone for this cell, and the peak memory is that of the 16g heap, page cache included. `BENCH_GRAPH_OLAP_ITER` lowers the number of runs per query for a smoke run, and such a row is not comparable with a published one.

### The lanes without rows in the comparison file yet

The sections below (`l3s`, `l4`, `lifecycle`) give the data, the command and a clean-room run, but no line in the cost table and no comparison: the 26.11.1 pass measured only the four lanes above, so `runs_paper.csv` has no row of these lanes, and `tools/compare_published.py` has nothing to put next to yours. Their rows, their lines in the cost table and their comparison come with the 26.12.1 results. The times in these sections are those of the clean-room run, on four efficiency cores of a laptop at the lowest priority, and not of the benchmark host.

### l3s: sparse vectors, the Big-ANN SPLADE corpus

The sparse lane searches learned sparse vectors: the MS MARCO passages as SPLADE encodes them, published for the sparse track of the Big-ANN 2023 challenge, with the challenge's exact top-10 ground truth. The smallest size, `smoke`, is the challenge's base of 100,000 passages, searched with the first 1,000 of its 6,980 development queries. Without `BENCH_SPARSE_SOURCE=bigann` the lane generates a synthetic corpus of the same shape, which the published rows do not use.

| file | size (bytes) | SHA-256 |
|---|---|---|
| `base_small.csr.gz` | 67,426,902 | `49efa64ce8c20e5f7dec899c326255fff8869dc21ae3b6d2bea908d835556997` |
| `queries.dev.csr.gz` | 1,849,192 | `ee4d3f0e828f25d807339267359bb720f6a9b37c76dc2d74d61ddd7b0a27a0ea` |
| `base_small.dev.gt` | 558,408 | `84f707be1546806a8d6c8a68f4a2f1ec13bedf7b2494c30927f0a64ea3e7d321` |

The three files are in the challenge's public bucket, <https://storage.googleapis.com/ann-challenge-sparse-vectors/csr/>:

<!-- runnable: sparse-data -->
```bash
export BENCH_SPARSE_DATA=$HOME/bench-data/bigann
mkdir -p "$BENCH_SPARSE_DATA" && cd "$BENCH_SPARSE_DATA"
curl -4 -fLO -C - --retry 5 https://storage.googleapis.com/ann-challenge-sparse-vectors/csr/base_small.csr.gz
curl -4 -fLO -C - --retry 5 https://storage.googleapis.com/ann-challenge-sparse-vectors/csr/queries.dev.csr.gz
curl -4 -fLO -C - --retry 5 https://storage.googleapis.com/ann-challenge-sparse-vectors/csr/base_small.dev.gt
echo "49efa64ce8c20e5f7dec899c326255fff8869dc21ae3b6d2bea908d835556997  base_small.csr.gz" | sha256sum -c -
echo "ee4d3f0e828f25d807339267359bb720f6a9b37c76dc2d74d61ddd7b0a27a0ea  queries.dev.csr.gz" | sha256sum -c -
echo "84f707be1546806a8d6c8a68f4a2f1ec13bedf7b2494c30927f0a64ea3e7d321  base_small.dev.gt" | sha256sum -c -
gunzip -kf base_small.csr.gz queries.dev.csr.gz
cd - >/dev/null
```

The cell reads `base_small.csr`, `queries.dev.csr` and `base_small.dev.gt` from `$BENCH_SPARSE_DATA`. ArcadeDB embedded, with its `LSM_SPARSE_VECTOR` index:

<!-- runnable: l3s-arcadedb -->
```bash
export BENCH_SPARSE_SOURCE=bigann     # the Big-ANN files; without it the synthetic corpus runs
export BENCH_SPARSE_DATA=$HOME/bench-data/bigann
export ARCADEDB_HEAP=4g               # heap of the engine; the published cap of this cell is 8g
export BENCH_DURABILITY=relaxed
uv run --no-project --with arcadedb-jvm==26.11.1 --with numpy==2.5.5 \
  python l3_sparse.py --backend arcadedb_sparse_embedded --workload search --scale tiny --out ./l3s_tiny_arcadedb.json
```

Write `--out` with a directory (`./`): with a bare file name the cell runs and then stops before it writes the row ([#233](https://github.com/humemai/mmdbbench/issues/233)); the lifecycle cell below does the same. The cell builds the index, runs 1,000 untimed warm-up searches on queries outside the timed set, then times one pass over the 1,000 queries and reports the latency percentiles and the recall at 10 against the ground truth. In the clean-room run, with a 3 GB heap, the cell took 37 s and exited with code 0. The index build took 30 s, the median search 2.4 ms, and the recall at 10 was 1.0; the largest process peaked at 1.3 GiB, and the database in `/tmp/l3_arcade` was 170 MB.

The sparse table on the results page shows this row in its cold columns. Its warm columns come from `sparse_multipass_driver.py`, which builds the same index, times one pass over 500 of the queries and then five passes over the other 500, so the first pass after the build and the passes that follow it are apart. The same arm at the same size:

<!-- runnable: l3s-multipass -->
```bash
rm -rf "${BENCH_WORKDIR:-/tmp}"/l3_arcade
export BENCH_SPARSE_SOURCE=bigann
export BENCH_SPARSE_DATA=$HOME/bench-data/bigann
export ARCADEDB_HEAP=4g
export BENCH_MP_BACKEND=arcadedb_sparse_embedded BENCH_MP_SCALE=tiny PROBE_OUT=$PWD/l3s_tiny_multipass_arcadedb.json
uv run --no-project --with arcadedb-jvm==26.11.1 --with numpy==2.5.5 \
  python -u sparse_multipass_driver.py
```

In the clean-room run the driver took 41 s, exited with code 0, and its largest process peaked at 1.4 GiB. The comparators of this lane (Qdrant, Milvus, Elasticsearch and pgvector) all run as servers, so the lane has no comparator that runs by hand.

### l4: time series, TSBS cpu-only, 100 hosts

The time-series lane reads the `cpu-only` data of the Time Series Benchmark Suite (TSBS) in InfluxDB line protocol: 100 hosts, three days at ten-second intervals, 2,592,000 points of ten tags and ten fields each. There is no download. The TSBS generator writes the file from a fixed seed, and the same commit with the same arguments writes the same bytes, so the checksum below holds for your copy too.

| | |
|---|---|
| Generator | `tsbs_generate_data` of <https://github.com/timescale/tsbs>, commit `8323e59c74027b108f4ad5ec5d3e498b0101a02e` |
| File | `cpu_influx.lp`, 893,191,063 bytes |
| SHA-256 | `2cb09e82f28b0c2a421cec9d25dd3637417045a7ca5f98c6bcbc0a6fac9c6ac0` |

<!-- runnable: tsbs-data -->
```bash
export BENCH_TSBS_DIR=$HOME/bench-data/tsbs
mkdir -p "$BENCH_TSBS_DIR"
go install github.com/timescale/tsbs/cmd/tsbs_generate_data@8323e59c74027b108f4ad5ec5d3e498b0101a02e
"$(go env GOPATH)/bin/tsbs_generate_data" --use-case=cpu-only --seed=123 --scale=100 \
  --timestamp-start=2026-01-01T00:00:00Z --timestamp-end=2026-01-04T00:00:00Z \
  --log-interval=10s --format=influx > "$BENCH_TSBS_DIR/cpu_influx.lp"
echo "2cb09e82f28b0c2a421cec9d25dd3637417045a7ca5f98c6bcbc0a6fac9c6ac0  $BENCH_TSBS_DIR/cpu_influx.lp" | sha256sum -c -
```

In the clean-room run, with Go 1.23.4 and an empty module cache, the build of the generator and the file took 106 s together, and the checksum matched. `gen_tsbs_corpus.sh` runs the same generator with the same arguments and also checks the point count, but it names the file `cpu_influx_s100.lp`, and the cell reads `cpu_influx.lp` at this size. ArcadeDB embedded with its time-series type:

<!-- runnable: l4-arcadedb -->
```bash
export BENCH_TSBS_DIR=$HOME/bench-data/tsbs
export ARCADEDB_HEAP=8g               # heap of the engine; the published cap of this cell is 16g
export BENCH_DURABILITY=relaxed
export BENCH_TS_SETTLE_S=90           # the wait between the ingest and the first query, outside the timers, as the published rows ran
uv run --no-project --with arcadedb-jvm==26.11.1 --with numpy==2.5.5 \
  python l4_tsbs.py --backend arcadedb_ts_native --workload ingest --scale ts100 --out ts100_arcadedb.json
```

The cell times the ingest, waits, and then runs each query 100 times within 600 seconds: `q_last`, `q_range`, `q_global`, `q_groupby` and `q_high`, described at the top of `l4_tsbs.py`, and `q_orderlimit`. `--workload ingest` is the only workload: one cell reports both the ingest and the queries. `arcadedb_ts_doc` is the second ArcadeDB arm, the same data as plain documents with a `(host, ts)` index. In the clean-room run, with a 3 GB heap, the cell took 115 s, 90 of them the wait, and exited with code 0. The ingest took 2.17 s (1,192,008 points per second), the slowest query median was `q_high` at 57 ms, the largest process peaked at 1.2 GiB, and the database in `/tmp/l4_arcade` was 112 MB. DuckDB is the comparator that needs only a package:

<!-- runnable: l4-duckdb -->
```bash
export BENCH_TSBS_DIR=$HOME/bench-data/tsbs
export BENCH_TS_SETTLE_S=90
uv run --no-project --with duckdb==2.0.1 --with numpy==2.5.5 --with pyarrow==27.0.0 \
  python l4_tsbs.py --backend duckdb --workload ingest --scale ts100 --out ts100_duckdb.json
```

It took 104 s in the clean-room run, 90 of them the wait, with 4 threads (one per core of the cell) and exited with code 0; its ingest took 1.54 s. `sqlite` and `surrealdb_ts` (SurrealDB embedded) also run in one process; the other comparators of the lane run as servers.

### lifecycle: open and close, 10,000 rows

The lifecycle lane (`l5_lifecycle.py`; the runner calls the lane `lifecycle`) times what it costs to open and to close a database, by what is in it. Each situation is its own cell: `empty`, `doc`, `doc_idx10` (ten indexes), `graph`, `graph_gav` (with the graph analytical view), `vector`, `sparse` and `ts`. The smallest size, `lc10k`, is 10,000 records, generated, so there is no data to fetch. A cold open (after the database's pages are evicted from the page cache) cannot be measured on `tmpfs`, where the pages are memory, or on an overlay file system, so the cell refuses to start there. Put the database on a disk with `BENCH_LC_DB`, not in `/tmp`.

<!-- runnable: lc10k-arcadedb -->
```bash
export BENCH_LC_DB=$HOME/bench-data/lifecycle/lc   # on a disk: the cell refuses tmpfs and overlay file systems
export ARCADEDB_HEAP=4g                            # heap of the engine; the published cap of this cell is 8g
export BENCH_LC_ITERS=5 BENCH_LC_WARMUP=2          # the cycles of the published rows; the script's defaults are 3 and 1
mkdir -p "$HOME/bench-data/lifecycle"
uv run --no-project --with arcadedb-jvm==26.11.1 --with numpy==2.5.5 \
  python l5_lifecycle.py --backend arcadedb_embedded --workload vector --scale lc10k --out ./lc10k_vector_arcadedb.json
```

`vector` (the HNSW index) is the situation whose close was the slowest in earlier releases. Each cell builds its database first and removes the earlier one. In the clean-room run, with a 3 GB heap, the `vector` cell took 8 s and exited with code 0: the first open in the process took 353 ms, and an open and a close after the pages were evicted took 3.6 and 7.0 ms. The comparator `surrealdb_lifecycle` is SurrealDB embedded and needs `--with 'surrealdb[embedded]==3.0.0'` in place of the ArcadeDB wheel.

### table_lanes: the table lanes, small size, mixed pass

The harness of the table OLTP and table OLAP lanes of the next run ([#118](https://github.com/humemai/mmdbbench/issues/118), harness [#266](https://github.com/humemai/mmdbbench/issues/266)). Its rules are fixed in `experiments/table_lanes/PREREG-pass-1.md` before any timed run. The cross-modality mixed pass that gives the cells their mixed-load figures is the `mixed_pass.py` command of [Reproduce the next run's data](reproduce-next.md); the commands below are the table-lane study on its own (`table_cli.py parallel` runs the table-lane queue only, with table cells as the only co-runners). Every cell runs, until it has 3 valid runs (5 when the first 3 spread by more than 5 percent), and `analyze` prints one figure row per cell (the mixed-load figure from the cell's valid runs) and one A/A verdict for the pass, from the rows of the pass. A cell an engine cannot run is a row with the error and the forms that were tried, never a missing row. Every write cell runs in the class `bounded` (SQLite `synchronous=NORMAL`, PostgreSQL `synchronous_commit=off`, ArcadeDB `txWalFlush=0`, each read back onto the row with its loss window), and `read_modify_write` also runs once at `strict` as the check cell, solo and never in the parallel pass; DuckDB has no relaxed setting, so its rows carry the flag `stricter` and it has no check cell.

The data is not downloaded and not re-hosted. Download the TPC-H tools 3.0.1 from tpc.org (a registration form, TPC EULA: results must be labelled as not comparable to TPC Benchmark Results), build `dbgen` and `qgen` unmodified, and generate SF1 into one folder. `check-data` compares every file with its SHA-256 in `experiments/table_lanes/inputs_small.json` and stops on a difference.

```bash
export KIT=$HOME/tpch-kit/dbgen          # the built dbgen folder of the official kit
export OUT=$HOME/bench-data/tpch-official-3.0.1
mkdir -p "$OUT/data" "$OUT/updates" "$OUT/queries-validation" "$OUT/answers"
(cd "$KIT" && DSS_PATH="$OUT/data" ./dbgen -f -s 1 && DSS_PATH="$OUT/updates" ./dbgen -f -s 1 -U 150)
(cd "$KIT" && for n in $(seq 1 22); do DSS_QUERY="$KIT/queries" ./qgen -d -s 1 $n > "$OUT/queries-validation/q$n.sql"; done)
cp "$KIT"/answers/q*.out "$OUT/answers/"
```

The engines' packages go in one environment. DuckDB is 2.0.1, ArcadeDB is the pinned `arcadedb-jvm` release, and PostgreSQL 19 runs in a container started by digest (set `TABLELANES_PG_IMAGE` to use another reference).

```bash
cd experiments
export TL_WORK=$HOME/bench-data/table-lanes-study
TL="uv run --no-project --with duckdb==2.0.1 --with sqlean.py==3.54.1.0 --with arcadedb-jvm==26.11.1 --with psycopg[binary]==3.3.11 python table_lanes/table_cli.py"
ARGS="--data-root $OUT --work $TL_WORK"
$TL check-data $ARGS
$TL prepare $ARGS
for b in sqlite duckdb postgresql arcadedb_embedded; do $TL load $ARGS --backend $b; done
for b in sqlite duckdb postgresql arcadedb_embedded; do $TL qualify $ARGS --backend $b; done
```

`load` loads one engine once into a store under `$TL_WORK/store`; every run opens that store, never the source files. `qualify` is untimed: for each query it tries the suite's text first, then the engine's named rewrites in a fixed order, checks the answer against the kit's answer file (counts exact, other numbers within 0.0051; for q17 the specification's 348406.05 replaces the kit file's 348406.02, see #281), and writes `forms_<engine>.json` with the outcome, the form and every error. The timed steps read that file.

```bash
STUDY="--budget-gb 56 --margin-mb 512 --run-name YY.MM"
$TL solo $ARGS $STUDY            # the solo rows that plan reads for the queue's time prediction; no figure is taken from them
$TL plan $ARGS $STUDY            # classes, the peaks, the anchors, the A/A cells
$TL parallel $ARGS $STUDY        # the shared-queue pass (budget and margin have no default, the values here are an example; the workers follow from the machine, one per physical core: experiments/worker_sets.py)
$TL analyze $ARGS $STUDY         # verdicts.json and verdicts.md
```

The second pass (`experiments/table_lanes/PREREG-pass-2.md`) takes its baseline from the anchors of its own rounds and its bound from their spread (`analyze`), runs table OLTP cells 20 times per side, and reuses the solo rows of the first pass as a separate column: the `import-solo` command (`--source ROWS.jsonl --source-sha256 SHA`) copies the valid solo runs once, and `solo --only q17` runs the cells that the first pass could not answer. The filler gap gate stops the pass after round 1 when the empty time between two fillers is above 15 ms (median).

The rows are in `$TL_WORK/rows.jsonl`, one row per run, with the fields of [Result rows](results-schema.md#table-lane-rows). The study needs the benchmark host to itself: it pins the runs to the cpus it is given and voids a run when foreign load or a container of another user is present.

The smoke of every step, at scale factor 0.01 and in seconds, on the cpus you give it (it never produces a row of the study):

```bash
CPUS=12-15 experiments/table_lanes/smoke.sh "$HOME/bench-data/table-lanes-smoke" "$KIT"
```

A runner cannot fetch the official `dbgen` and `qgen` (the registration form at tpc.org, and the EULA says not to re-host them), so the adapter smoke in CI (`.github/workflows/adapter-smoke.yml`, lane `table`) uses a stand-in: `table_cli.py standin-data --data-root DIR` writes the SF 0.01 tables, two refresh sets and the 22 queries from DuckDB's own `tpch` extension (`table_standin.py`). The query files are in the text form of `qgen -d` (`date '1998-12-01' - interval '90' day (3)`, the `where rownum <= N;` line, Q15 as create view, select, drop view), so the rewrites of `apply_form` run on text of the form they were written for. Before it returns, the command runs every query through the lane's own `load_queries` and `apply_form` in DuckDB, in the first form and in the date-folding form, and stops unless each answer equals the expected answer that DuckDB ships for SF 0.01. The other engines are then qualified against DuckDB's answers, as in `smoke.sh`. By hand: `uv run --no-project python -I experiments/adapter_ci.py run --lane table --backend postgresql` (needs docker). The stand-in is never a study input. In this smoke the cap of one execution is 20 s (`TABLELANES_SMOKE_CAP_S`, set only by `adapter_ci.py`), and a query that passes it is listed as `over cap`, not as a failure.

The MongoDB class of the table lanes (`experiments/table_lanes/table_engine_mongodb.py`, job `table / mongodb`) is the first class whose engine does not take the lane's SQL. The 22 queries are aggregation pipelines (`table_mongo_queries.py`, form `mql`, outcome `rewrite`), the OLTP statements are the driver's own calls (`table_native.py` parses the lane's statements into seven operations), and one collection per TPC-H table holds the rows with the same ISO-text dates and double decimals as the other classes. All 22 queries have a form in the aggregation framework, so none is `cannot express`; an engine error is an `error` and a different answer is `wrong`. Durability is the write concern `{w: 1, j: false}` with `--journalCommitInterval 100` at `bounded` and `{w: 1, j: true}` at `strict`, both read back from the running server (`table_cli.py readback`). The server runs as a single-node replica set (`--replSet rs0`, one member, initiated at the start; since #547, 2026-12-08), because a multi-statement transaction needs one: the statements of one OLTP operation (`read_modify_write`, `tpch_rf1`, `tpch_rf2`) run in one session transaction, rolled back on a failure (`has_txn` is True; `table_cli.py txncheck` injects a failure into `read_modify_write` only and checks that it rolls back, so the rollback of `tpch_rf1` and `tpch_rf2` is not tested by it). The cost is an oplog entry written on every commit. The graph, text-search and time-series classes start the same server.

The ArangoDB class of the table lanes (`experiments/table_lanes/table_engine_arangodb.py`, job `table / arangodb`) takes the same route through `table_native.py`: the 22 queries are AQL texts (`table_arango_queries.py`, form `aql`, outcome `rewrite`), one collection per TPC-H table, the lane's index list as persistent indexes, the pinned image of the document lanes. All 22 have a form in AQL, so none is `cannot express`. Durability is `waitForSync=false` with `rocksdb.sync-interval` 100 ms at `bounded` and `waitForSync=true` at `strict`, both read back (the property from every collection, the interval from `/_admin/options`). The statements of `read_modify_write`, `tpch_rf1` and `tpch_rf2` run in one stream transaction (`has_txn` is True); the adapter job also runs `table_cli.py txncheck`, a `read_modify_write` whose second write fails, and checks that the first write is gone (humemai/mmdbbench#547).

The SurrealDB class of the table lanes (`experiments/table_lanes/table_engine_surrealdb.py`, job `table / surrealdb`, the served arm) takes the route of `table_native.py` too: the 22 queries are SurrealQL texts (`table_surreal_queries.py`, form `surrealql`, outcome `rewrite`). SurrealQL has no `JOIN`, so a related row is reached by record id (`type::record('orders', l_orderkey)`, the record id of a row is its primary key), a set by `LET` inside one `RETURN { ... }` expression, and a `LIKE` by the `string::` functions; all 22 have a form, so none is `cannot express`. The pinned image of the document lanes runs with the RocksDB path option `sync=1s` at `bounded` and `sync=every` at `strict`, both read back from the startup log (`table_cli.py readback`). The writes of `read_modify_write`, `tpch_rf1` and `tpch_rf2` are sent as one `BEGIN TRANSACTION; ...; COMMIT TRANSACTION;` query (`has_txn` is True for the served class and for the embedded class alike: the in-process client takes the same block through `query_raw`); the adapter job also runs `table_cli.py txncheck` (a failure of the second write on the client and on the server leaves no partial write, humemai/mmdbbench#547). The embedded arm needs a job path for in-process engines and is not in this class.

**TPC-C (off by default).** `experiments/table_lanes/table_tpcc.py` holds the five TPC-C transactions as cells of the table OLTP lane, for SQLite, HumemDB, DuckDB, PostgreSQL, and ArcadeDB (embedded and server). Load the TPC-C store of an engine once, then give `--tpcc 10` (the warehouses) to `solo`, `plan`, `parallel`, and `analyze`; without it the cell list is the one above.

```bash
$TL load --tpcc 10 --backend sqlite --data-root "$DATA" --work "$WORK"
$TL solo --tpcc 10 --only tpcc,tpcc.4clients,tpcc.16clients --backends sqlite --data-root "$DATA" --work "$WORK"
uv run --no-project python -I table_lanes/table_tpcc.py streams --warehouses 10   # the SHA-256 of the parameter stream
```

A cell runs 500 warm-up and 10,000 timed transactions of one seeded stream, each exactly once, with 1, 4, or 16 clients, at `bounded`, on its own copy of the store. New-Order is 45 percent of the mix, Payment 43, and Order-Status, Delivery, and Stock-Level 4 each. A transaction refused because another client was writing is sent again, at most 50 times, and retries and failures are on the row. After the cell has ended, the driver starts a second process that opens the store the cell left and checks the twelve consistency conditions of Clause 3.3.2: a cell that breaks one is `wrong`, and a check that fails or passes its own limit is an `error` that says so. The check is in no memory, CPU, or time figure of the cell. Condition 11 counts the cell's own deliveries on top of the 2,100 of the load. The cells have their own scale, `tpcc_small` (10 warehouses) or `tpcc_large` (100); any other number gets its own name (`tpcc_1w`), so its rows are never pooled with those. `load --tpcc` checks the SHA-256 of every data file, also of a folder made earlier, and at 10 and 100 warehouses against `datasets/manifest.json`. Throughput counts the transactions that went through, and a cell with a failed one says so in the table. Isolation: SQLite and HumemDB have one writer at a time (HumemDB's Order-Status and Stock-Level take the write lock too, [humemdb#1016](https://github.com/humemai/humemdb/issues/1016); SQLite's do not), DuckDB runs snapshot isolation, PostgreSQL `serializable`, ArcadeDB `repeatable read` (its highest level). ArcadeDB SQL has no `JOIN`, so its Stock-Level is two statements. There are no keying or think times and no terminals, and the results are not comparable to TPC Benchmark Results.

### table_lanes/openalex: the OpenAlex works as tables

This flattener is parked: it is not part of the first pass, whose table lanes run TPC-H and TPC-C, and it is revisited if a cross-model comparison on shared data is wanted. It flattens the canonical OpenAlex subset to tables, by our own program (`experiments/table_lanes/openalex`; the mapping, table by table, is `MAPPING.md` there, generated from the code). `flatten` writes one deterministic file per table and a manifest with the SHA-256 of every file, then runs the equivalence check against the JSON subset and fails on a mismatch. `smoke` loads the tables into SQLite, DuckDB, PostgreSQL and ArcadeDB embedded (its three forms: plain, links, edges), runs the check on each engine's own tables and every logical query once, and prints the outcome of each row on each engine. Nothing in it is timed. Without `--subset` it reads the 120-work fixture of the repository; give it the directory of a pool or of the small size to run on that.

```bash
nice -n 19 taskset -c 12-15 uv run --no-project --with duckdb==2.0.1 --with arcadedb-jvm==26.11.1 --with 'psycopg[binary]' \
    python -I experiments/table_lanes/openalex/oa_cli.py smoke --subset "$SUBSET_DIR"
uv run python -I experiments/table_lanes/openalex/oa_cli.py flatten --subset "$SUBSET_DIR" --out "$OUT_DIR"
```

### l6 and e4: the lanes that need a server container

These two lanes measure a server, so each needs one container. The guide gives one served cell of each, with the ArcadeDB release image of the wheel's version (the one the e2 served cell uses, pinned by digest) and Docker as the only extra: no image of this repository, no checkout of the Python bindings. The cell is the smallest one of the lane, and its row is marked as not one of the published rows, as the e2 served row is.

| lane | the served cell | what it loads | cap in the runner |
|---|---|---|---|
| `e4` | `arcadedb_e4`, scale `e2` | the probe's own 200,000 generated rows, read at limits of 1 to 100,000 rows, 15 repetitions, embedded, over HTTP to a server inside the process and over HTTP to the container | `12g` (the scale `e2`) |
| `l6` | `arcadedb_graph_server`, scale `sf1` | the 9,892 persons and 180,623 friendships of the LDBC download of the [l2 section](#l2-graph-ldbc-sf1-and-the-filtered-3-hop-read), then five stop and start cycles of the container | `8g` (sf1) |

The other models of `l6` (`tpch1` documents, `small` dense vectors, `ts100` time series) run the same script with another `--backend` and `--scale`, and need the data of their source lane and its larger memory cap (`16g`); the published runs of both lanes come with the 26.12.1 results.

#### e4: the same query embedded, over HTTP in the process, and over HTTP to a container

`e4_decomp.py` is given the server by `BENCH_SERVER_HOST` and `BENCH_SERVER_PORT`; the other two paths it starts itself. The container of the block below is the only server this cell needs; it is published on port 2481 because the probe's own in-process server uses 2489 and the e2 served cell uses 2480.

<!-- runnable: e4-start -->
```bash
export BENCH_SERVER_IMAGE=arcadedata/arcadedb:26.11.1@sha256:22a049898f34f01c256b56a1ba95fb01d32e5e14755d3c4367415c8e55ae5035
docker run -d --name arcadedb-e4 -p 127.0.0.1:2481:2480 \
  -e ARCADEDB_OPTS_MEMORY=-Xmx6g -e ARCADEDB_OPTS_GC= \
  -e JAVA_OPTS="-Darcadedb.server.rootPassword=dbbenchpass -Darcadedb.server.defaultDatabases=bench[root] -Darcadedb.queryMaxHeapElementsAllowedPerOp=5000000" \
  "$BENCH_SERVER_IMAGE"
timeout 120 sh -c 'until curl -sf http://127.0.0.1:2481/api/v1/ready; do sleep 1; done'
```

<!-- runnable: e4-arcadedb -->
```bash
export BENCH_SERVER_HOST=127.0.0.1 BENCH_SERVER_PORT=2481
export ARCADEDB_HEAP=6g              # heap of the engine in the process; the published cap of this cell is 12g
uv run --no-project --with arcadedb-jvm==26.11.1 --with requests==2.34.2 --with numpy==2.5.5 \
  python e4_decomp.py --backend arcadedb_e4 --workload decomp --scale e2 --out e4_arcadedb.json
```

<!-- runnable: e4-stop -->
```bash
docker rm -f arcadedb-e4
```

The cell prints each path's median time by the number of rows read, and the split of the HTTP time into the server's work and the transport. It exits with a failure when the three paths do not return the same rows. The row is written to `e4_arcadedb.json`; the artifact carries `meta.client_names` and the row's `arcadedb_http_clients` names the two HTTP clients it measured. The server is the release image, not the matched-pair image of the published rows, so compare the shape of the table (which path costs how much more than the embedded one), not the milliseconds.

#### l6: how long a server takes to stop, and to answer again after a start

`l6_restart.py` stops and starts the server's container through the Docker socket and times the clean shutdown, and the restart until the server gives the same answer as before. Run by hand, the container has its own name: `BENCH_SERVER_CONTAINER` names it, and `BENCH_SERVER_HOST` is where to call it. The cell loads the LDBC persons and friendships of the l2 section into the container, so the download block of that section runs first (`sf1-data`). The server of this block is given the same limit on the size of a request that the runner gives the graph arm, because the load is one streamed request.

<!-- runnable: l6-start -->
```bash
export BENCH_SERVER_IMAGE=arcadedata/arcadedb:26.11.1@sha256:22a049898f34f01c256b56a1ba95fb01d32e5e14755d3c4367415c8e55ae5035
docker run -d --name arcadedb-restart -p 127.0.0.1:2480:2480 \
  -e ARCADEDB_OPTS_MEMORY=-Xmx4g -e ARCADEDB_OPTS_GC= \
  -e JAVA_OPTS="-Darcadedb.server.rootPassword=dbbenchpass -Darcadedb.server.defaultDatabases=bench[root] -Darcadedb.server.httpBodyContentMaxSize=68719476736" \
  "$BENCH_SERVER_IMAGE"
timeout 120 sh -c 'until curl -sf http://127.0.0.1:2480/api/v1/ready; do sleep 1; done'
```

<!-- runnable: l6-arcadedb -->
```bash
export BENCH_SERVER_HOST=127.0.0.1 BENCH_SERVER_PORT=2480
export BENCH_SERVER_CONTAINER=arcadedb-restart   # the container the cell stops and starts
export BENCH_GRAPH_DATA=$HOME/bench-data/ldbc    # the download of the l2 section
export BENCH_ARCADEDB_HTTP_CLIENT=lean
export BENCH_RS_ITERS=3 BENCH_RS_WARMUP=1        # the cycles of a smoke run; the script's defaults are 5 and 1
uv run --no-project --with requests==2.34.2 --with numpy==2.5.5 \
  python l6_restart.py --backend arcadedb_graph_server --workload restart --scale sf1 --out l6_arcadedb.json
```

<!-- runnable: l6-stop -->
```bash
docker rm -f arcadedb-restart
```

The row (`l6_arcadedb.json`) holds the median of each step: `shutdown_idle_s` (the stop of an idle server), `shutdown_write_s` (the stop after 1,000 committed writes), `restart_start_s`, `restart_first_query_s` and `restart_total_s` (the start until the first right answer), and `restart_after_write_s`. `restart_writes_survived` is `true` only when every batch written before a stop was there after the restart; the cell exits with a failure otherwise. The page cache stays warm on purpose (the row says `restart_page_cache`): this is a process restart, not a host reboot. As for e4, the server is the release image and the row is not a published one.

## The same cell on another build or engine

- **Embedded, native build.** Replace `--with arcadedb-jvm==26.11.1` by `--with arcadedb==26.11.1` in any command above. The native package has no JVM: it reads `-Xmx` and the system properties from `ARCADEDB_NATIVE_ISOLATE_ARGS`, and the harness turns `ARCADEDB_HEAP` and the durability flag into that for you. The row says `engine_backend: native`.
- **Served ArcadeDB and the comparators that run as servers.** They run through `runner.py`, which starts the server in a container pinned by image digest, gives the server and the client container one cpuset and a split memory cap, and writes the row to `experiments/results/runs.jsonl`. All 18 images the runner pins by digest can be pulled by anyone (checked 2026-11-25). The runner needs Docker and the benchmark images that `build_images.sh` builds. For ArcadeDB it also needs a server image of the same engine commit as the wheel (`ARCADEDB_WHEEL` and `ARCADEDB_SERVER_IMAGE`, set together): the published 26.11.1 server rows ran from such a build, whose recipe `build_matched_pair.sh` needs a checkout of the Python bindings, which is not in this repository. Without it the runner uses the stock 26.8.1 server image, and the rows say so. Set `BENCH_CPU_DMA_LATENCY_US=10` for every runner command: the runner holds the CPU idle states at that target for each timed cell, and when the variable is unset it holds 0, which is another setting than the published rows (the row records it in `cpu_dma_latency_us`). For one served cell on public images, with no checkout of the bindings, see [e2 served](#e2-served-arcadedb-as-a-server-from-the-release-image): it runs `e2` from `e2_hybrid.py` against the release server image, and marks the row as not the published pair. The other served cells go through `runner.py`; their steps are in [`experiments/CAMPAIGN.md`](https://github.com/humemai/mmdbbench/blob/main/experiments/CAMPAIGN.md).
- **Other embedded comparators** (`duckdb`, `sqlite`, `ladybug_graph`, `surrealdb_*`) name their package in `experiments/build_images.sh` (the `PKGS` table) and take the same command line with `--with <package>==<version>` in place of the ArcadeDB wheel.

## Environment variables

The cells read these, and the row records what ran.

| variable | default | meaning |
|---|---|---|
| `ARCADEDB_HEAP` | `4g` | `-Xmx` of the engine; the runner sets it per scale (`HEAP_BY_SCALE` in `runner.py`) |
| `BENCH_DURABILITY` | `relaxed` | `relaxed` does not wait for the disk at commit; `strict` flushes the write-ahead log on every commit. Every engine has a relaxed and a strict setting that the row names |
| `BENCH_TPC_DATA` | `/data/tpch` | directory with `sf1_lineitem.parquet` and `sf1_part.parquet` (`l1tpc`); `gen_tpch_parquet.py` writes there too |
| `BENCH_DENSE_DATA` | `/data/dense` | directory with the three `sift_*.npy` files (`l3d`) |
| `BENCH_PREP_DATA` | `experiments/data` | root of `gen_dense_npy.py`: it reads and writes `$BENCH_PREP_DATA/dense` |
| `BENCH_GRAPH_SOURCE`, `BENCH_GRAPH_DATA` | synthetic, `/data/ldbc` | `ldbc` reads the LDBC files from `$BENCH_GRAPH_DATA/<scale>` |
| `BENCH_GRAPH_SAMPLES_OUT` | unset | writes one record per timed read of the graph cell |
| `BENCH_GRAPH_OLAP_ITER`, `BENCH_GRAPH_OLAP_BUDGET_S` | 100, 300 | runs per graph analytics query and the seconds each query may take |
| `BENCH_GAV` | `1` | `0` runs graph analytics on ArcadeDB without the graph analytical view |
| `BENCH_OLAP_ITER`, `E2_OPS` | 100, 300 | number of timed runs; lower them for a smoke run. The row records what ran (`olap_iters`), and a row with fewer runs is not comparable with a published one |
| `BENCH_DUCKDB_THREADS` | the size of the cpuset | DuckDB's thread count; the fairness rule holds it to the cores the cell has |
| `BENCH_SPARSE_SOURCE`, `BENCH_SPARSE_DATA` | synthetic, `/data/bigann` | `bigann` reads the Big-ANN files from `$BENCH_SPARSE_DATA` (`l3s`); unset, the lane generates a synthetic corpus |
| `BENCH_MP_BACKEND`, `BENCH_MP_SCALE`, `PROBE_OUT` | unset, `small`, unset | the arm, the size and the output file of `sparse_multipass_driver.py` |
| `BENCH_TSBS_DIR`, `BENCH_TSBS_LP` | `/data/tsbs`, unset | the directory with `cpu_influx.lp` (`l4`, `ts100`); `BENCH_TSBS_LP` names one file in its place |
| `BENCH_TS_SETTLE_S`, `BENCH_QITER` | 0, 100 | seconds between the time-series ingest and the first query (the published rows ran 90), and runs per time-series query |
| `BENCH_LC_DB`, `BENCH_LC_ITERS`, `BENCH_LC_WARMUP` | `/lcdb/lc`, 3, 1 | the lifecycle database, which must be on a disk, and the measured and warm-up cycles (the published rows ran 5 and 2) |
| `BENCH_CPU_DMA_LATENCY_US` | none (a paper-tier run refuses to start unset; a sweep-tier run holds 0) | `runner.py` only: the idle-exit latency in microseconds it holds for each timed cell; the published rows ran 10 ([CPU idle states](#cpu-idle-states)) |
| `BENCH_CPUSET`, `BENCH_DATA` | `0-11`, `experiments/data` | `runner.py` only: the cores of the containers and the corpus root it mounts as `/data` |

The complete list is the `bench_env` tuple in `experiments/runner.py`.

## What it writes

`--out` is the result row of the cell: a JSON object with one entry per measurement. For each timed read it holds the median, the 95th and the 99th percentile in milliseconds (for example `hop3f_p50_ms`, `retrieval_p99_ms`), the build, ingest and index times in seconds, the answer digests (`res_*_digest`), the engine and wheel versions, the heap and the durability class. [Result rows](results-schema.md) lists the fields. The runner writes the same rows to `experiments/results/runs.jsonl`; a cell run by hand writes `--out` and prints the `RESULT` line.

`samples.jsonl` exists only when `BENCH_GRAPH_SAMPLES_OUT` is set; it is written after the row, so it cannot change a measurement. The first line is a header with the run's identifying fields and the counts of persons and edges the cell loaded. Every further line is one timed read: `op`, `pass` (1 or 2), `position`, `start_id`, `latency_ms`, `answer` and `discarded` (the first reads of a pass are not counted in the percentiles). The percentiles in the row are over the reads that are not discarded.

## Compare with the published rows

`tools/compare_published.py` (shown in the e2 section) is the whole comparison: your value, the published median over the three repetitions, the ratio, and whether your answer digests match. Read it in this order.

- The answer digests first. A `DIFFERENT` digest means your engine, data or version returned another answer, and no timing is comparable until that is explained.
- Then the ratios between fields, not the absolute values. If your machine is 2 times slower, every timing is about 2 times larger and the shape stays: which query is the long one, the recall, the build time against the query time.
- The published rows were measured with the cell pinned to 12 performance cores and nothing else running. The page shows the same rows by table.

## Reading the latency per start

The work of a filtered 3-hop read grows with the number of three-relationship paths that start at the person, and in a social graph that number differs by orders of magnitude between persons, so one median hides a long tail of heavy starts. [`experiments/tools/walks_per_start.py`](https://github.com/humemai/mmdbbench/blob/main/experiments/tools/walks_per_start.py) counts those paths for every person from the two CSV files alone, without any engine, and compares them with the latencies of a run:

<!-- runnable: walks-per-start -->
```bash
uv run --no-project python tools/walks_per_start.py --data "$BENCH_GRAPH_DATA" --samples samples.jsonl
```

It prints the walks per person for the whole corpus, the latency and walks of the timed starts, the rank correlation of the two, and the microseconds per walk. This is the output of the clean-room run above, on four efficiency cores of a laptop at the lowest priority:

```
corpus: 9892 persons, 180623 friendships
3-hop walks per person: p50 331073  p95 1238493  p99 2219364  max 6577302
samples: 9892 persons and 180623 edges ingested by the cell, 990 timed hop3f reads
latency ms: p50 276.4  p95 840.3  p99 1297.0
walks per timed start: p50 339781  p95 1026327  p99 1792149
Spearman(latency, walks) = 0.996; microseconds per walk: median 0.79, p5 0.75, p95 0.94
```

The latency of every start was close to proportional to its walk count, at about 0.8 microseconds per walk on that machine; the walks per person (the first two lines) are a property of the data and are the same on every machine. This shows how the latency spreads over the starts. It does not explain why a walk costs what it does. If your graph is smaller or less connected than the LDBC SF1 persons graph, the walks per start are fewer and the latencies are lower for that reason alone, so compare the walks per start before comparing the latencies.

## Settings that matter for a fair comparison

Keep these the same for every engine you compare, and the same as the published rows when you compare with them. The full list, with what enforces each rule, is [`experiments/PROTOCOL.md`](https://github.com/humemai/mmdbbench/blob/main/experiments/PROTOCOL.md), and what "the same thing" means is [`experiments/FAIRNESS.md`](https://github.com/humemai/mmdbbench/blob/main/experiments/FAIRNESS.md).

- **Memory.** The heap is half of the memory cap of the cell (`HEAP_BY_SCALE` and `MEM_BY_SCALE` in `runner.py`; the caps are in the last column of the table above). Give every JVM engine the same heap, and run each engine inside the same cap. A heap near the cap makes the kernel kill the process instead of raising an out-of-memory error.
- **Cores.** The published cells run on a fixed set of cores, one cell at a time, with nothing else running. Pin your run (for example `taskset -c 0-7 uv run ...`) and do not run two cells at once. DuckDB's thread count follows the cores of the cell.
- **Durability.** One class for every engine (`BENCH_DURABILITY`). The default `relaxed` is a commit that does not wait for the disk; compare relaxed with relaxed.
- **SQLite and DuckDB versions.** `sqlite` is the library inside your Python build and DuckDB is the pinned package, so read `engine_version` of your row: the published SQLite rows ran 3.46.1 (the `python:3.12-slim` image) and the Python that `uv` fetches can carry another one. The comparison tool prints both versions.
- **Engine version.** The published rows name the wheel (`engine_version`, `engine_backend`) and the commit it was built from. Use the same version, and read both fields of your row before you compare. A different version is a different measurement.
- **Defaults.** Engines run at their documented defaults with a few declared exceptions; the page lists each one. Do not add a tuning flag to one engine.
- **Data.** The same corpus (the checksums above) and the same scale. The row carries the counts of what was loaded.
- **Repetitions.** The published rows are three repetitions of each cell, one fresh process per repetition. Run it three times and take the median; one run is a smoke test.
- **CPU idle states.** Hold the idle-exit latency at 10 microseconds for every timed cell, as below.

### CPU idle states

Every published row was measured with the CPU idle-exit latency held at 10 microseconds: the runner opens `/dev/cpu_dma_latency`, writes 10 and keeps the file open for the length of the timed cell, and the row records the target and whether the hold was taken (`cpu_dma_latency_us` 10 and `cpu_dma_latency_held` true on every row of `runs_paper.csv`). The kernel then lets no core enter an idle state that takes longer than 10 microseconds to leave: on the benchmark host the shallow C1E state (2 microseconds) is allowed and C6 to C10 (170 to 230 microseconds) are not. Without a hold, a core that went to sleep between two operations takes its wake-up time into any timed read shorter than a millisecond, so the short reads measure other figures than the published ones. The target is not 0, because 0 keeps every core in a busy-wait loop: the reasons and the measurements are in [`experiments/PROTOCOL.md`](https://github.com/humemai/mmdbbench/blob/main/experiments/PROTOCOL.md).

`runner.py` takes the hold for you when `BENCH_CPU_DMA_LATENCY_US=10` is set. A cell started by hand, as every command on this page is, takes none. To hold it around such a command, run this in a second terminal before you start the cell, and stop it with Ctrl-C after the cell ends (writing to the file needs root, and the hold lasts while the file is open):

```bash
sudo sh -c 'exec 3>/dev/cpu_dma_latency && printf "\012\000\000\000" >&3 && exec sleep infinity'
```

The four bytes are 10 as a 32-bit integer, the value the runner writes.

## What needs the benchmark host

The cells above run on a laptop with 16 GB of memory. These do not:

- The large sizes (`tpch10`, the `sf10` graph, the ten-million-vector dense cells, the 8.84-million sparse corpus, the 1,000-host time series) need 24 to 48 GB of memory in one cap and hours of run time. Their rows on the results page come from the benchmark host.
- The served ArcadeDB arms and the comparators that run as servers, as the published rows ran them, need Docker, the images that `build_images.sh` builds, and for ArcadeDB a server image built from the engine commit of the wheel; that build needs a checkout of the Python bindings, which is not in this repository. The one served cell of [e2 served](#e2-served-arcadedb-as-a-server-from-the-release-image) is the exception: it runs from the release image.
- Published numbers come from one host at a time with the cores pinned and no other load. The helper in `experiments/host/` installs a root-owned file and only matters for the memory peaks per phase, which the row marks as absent when it is not installed.

## Known issue: the native server at 10 million vectors

The two dense-vector cells with ten million vectors on the native ArcadeDB server end with an out-of-memory error during the index build, with the default settings. The published rows show that failure. A server flag made the same cells finish in our tests, but it is a workaround whose cause is not known, so the published rows do not use it. The report is [ArcadeData/arcadedb#12639](https://github.com/ArcadeData/arcadedb/issues/12639), closed on 2026-11-21; the fix in flight is [ArcadeData/arcadedb#12675](https://github.com/ArcadeData/arcadedb/pull/12675), still open. The tracking issue is [#99](https://github.com/humemai/mmdbbench/issues/99): the two cells are rerun with the large sizes.

## Questions about a result

If your numbers differ from a published row, or this page is wrong or unclear, open an issue in this repository with the command you ran, the engine version, and the row or samples file. The aim is that a reader never needs to ask anyone for the command, the data or the settings.
