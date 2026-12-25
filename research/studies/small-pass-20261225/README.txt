small-pass-20261225: the kit of the small-size run of MMDBBench (humemai/mmdbbench#794, every suite of #993). This text holds the rules of the run. No row of this kit exists when it is sealed.

WHAT IT RUNS
One mixed parallel pass (experiments/mixed_pass.py, docs/reproduce-next.md "Mixed parallel pass") at the small size, over these lanes:
  table         the 22 TPC-H queries, the point and write cells on the TPC-H tables, and the five TPC-C transactions (10 warehouses, at 1, 4, and 16 clients)
  document      the document queries and writes, D01 to D21
  kv            YCSB 0.17.0, workloads A to F, at 1 and 8 clients
  lifecycle     open, close, growth, and kill cells
  ts            TSBS devops, 100 hosts, and the append cell
  text          BEIR NQ: the text queries and the hybrid class T08
  graph         the graph lane's own queries and writes, on the LDBC SNB SF1 graph
  graph_lsqb    LSQB Q1 to Q9, SF1
  graph_snb     LDBC SNB Interactive v1, SF1: IC1 to IC14, IS1 to IS7, INS1 to INS8
  graph_snb_bi  LDBC SNB BI, SF1: BI1 to BI20
  cross_model   CM01 to CM12, on the first 1,000,000 Caselaw cases joined to the CourtListener citation map; its data and exact answers are made by the kit cross-model-small-data-20261222 (labels build, check), read only here
  vector        caselaw1536 (cosine, main) and sift1m (L2); its cells come from `vector-plan` (vector_lane/schedule.py), never from a list in this kit
graph_lsqb, graph_snb, and graph_snb_bi are the graph lane on the schema and data of a suite, each with its own data root and work folder.
Every suite is run whole. Figures from TPC, LDBC, and YCSB derived workloads are not comparable to published results of those benchmarks.

DATABASES
The engines are passed explicitly per lane in config.env; experiments/small_pass.py is the roster as data and experiments/test_small_pass_kit.py checks config.env against it.
  multi-model, on every model: ArcadeDB (four versions), ArangoDB, SurrealDB (embedded and server), HumemDB
  references: table PostgreSQL, DuckDB, SQLite | document MongoDB, PostgreSQL, SQLite | graph Neo4j, LadybugDB | vector SQLite vec1, Qdrant, PostgreSQL pgvector | text search SQLite FTS5, Elasticsearch | time series SQLite, TimescaleDB | key-value SQLite, Redis | lifecycle PostgreSQL, SQLite | cross-model PostgreSQL with pgvector, and Qdrant + Neo4j + SQLite as one stack
The graph lane also runs ArcadeDB embedded JVM without the Graph Analytical View. The two SNB suites have no such arm.
A roster engine that a lane has no class for is listed in the dry run, never skipped silently; what a database cannot express is a `cannot express` row, shown on the page.

TPC-C: WHAT A READER MUST KNOW
Text columns that TPC-C declares as char(n) are VARCHAR, or the engine's own text type without a length, in every database.
ArcadeDB 26.12.1 can return the wrong record from an index lookup under REPEATABLE_READ, after a deleted record's slot was reused (https://github.com/ArcadeData/arcadedb/issues/15998). In TPC-C with 4 clients this was seen in Delivery: wrong reads, and runs that ended with an IndexError. No wrong delivery was committed. A read of a row that must exist and comes back empty, and a failed consistency check, are the database's own fault: that one run ends the cell as `wrong` (rule 1).
TWO HOST GROUPS
The pass is split over two hosts, by lane (config.env, LANES_GRAPH):
  graph   graph, graph_lsqb, graph_snb, graph_snb_bi
  rest    every other lane
Each lane runs whole on one host, every row names its host, and databases are compared only inside a lane. Lanes of different groups are never compared: not their figures, not their ratios, not their memory. The steps that work on many lanes are labels of a group (`setup.graph`, `mixed-par.rest`); every other label names its lane. Each host has its own WORK_ROOT, environments, peaks, and queue. The `rest` host needs the input files below; the `graph` host needs none beforehand. Workers follow each host's cores, so a one-client cell may have one thread on one host and two on the other.

RULES (nothing below changes after the first timed row)
1. Repetitions: every cell runs until it has 3 valid runs, 5 when its first 3 spread by more than 5 percent. No solo pass. One permuted shared queue; each lane keeps its A/A copy, so the noise floor is measured per lane. A run is void only for a cause outside the harness (foreign load, heat, a failed cache drop), and a void run is repeated. A wrong answer or a failed consistency check found in a timed run is the database's own fault and never noise: one such run ends the cell as `wrong`, with no figure, it is not started again, and the cell records how many runs were right before it (`right_before_wrong`). Calibration runs are not data: a wrong one counts as a finished calibration, and the timed run decides the outcome.
2. Cores: no cell is pinned to chosen cores. A claim asks for a core type (core_type) or nothing. Workers are whole physical cores of one kind (experiments/worker_sets.py): one core for a one-client cell, three for a several-client cell. Nothing runs beside a timed pass.
3. The pass has two parts, one queue rule. `mixed-par` runs every one-client cell. `mixed-par-clients` runs the several-client cells only (8 clients; TPC-C at 4 and 16). A database is compared with other databases at the same client count.
4. Memory: every cell and every untimed step that starts a database (load with its index build, check, capabilities, integrity, durability) runs under 24 GB (MEM_GB_CELL). A served database's container has it as `--memory`; the step's own process runs in a user scope with the same `MemoryMax` and no swap. A data label refuses to start where no such scope can be made, and its claim is at least 26 GB.
5. Time limits: one load with its index build 3,600 s, one cell 3,600 s, one query of a check 300 s, the same for every database. A key-value test ends after 2 minutes or 1,000,000 operations, whichever comes first.
6. A load or a query check that passed its limit while other jobs shared the machine is run once more with all fast cores to itself, and the second outcome counts (label `confirm-capped`). Only `over cap` is repeated, never `out of memory`, `error`, or `wrong`. The first outcome is kept beside the second.
7. Answers are checked before anything is timed: every data label loads a database and checks its answers. The expected answers are made before the runs; their checksums (label `answers`) are committed as ANSWERS.sha256 beside this kit before the first timed run. TPC-C has no check before a cell: every TPC-C cell ends with the twelve consistency conditions on the database, the smoke runs one TPC-C cell per engine on one warehouse, and the calibration runs every TPC-C cell before the pass.
8. Embedded and server databases are ranked apart. ArcadeDB runs in four versions, all from engine 26.12.1 with the published packages as they are (experiments/arcadedb_build.py):
     embedded JVM     PyPI arcadedb-jvm 26.12.1.post1 (brings its own Java 25)
     embedded native  PyPI arcadedb 26.12.1.post1
     server JVM       Docker arcadedata/arcadedb:26.12.1, by digest
     server native    Docker arcadedata/arcadedb:26.12.1-native, by digest
   Native is compared with JVM inside "embedded" and inside "server". The two native ones are not compared with each other: they are compiled for different CPU levels. The native server takes no -XX flags (the row names the dropped flags), runs the serial garbage collector, and computes vector distances in a plain loop, which makes its vector index build slower. The warm-up of the native and JVM arms is recorded on their rows as on every other (the warm-up operation count, and for key-value also its limit and how it ended; not every lane records a warm-up duration). The main tables show the default of each form (native package embedded, JVM image as the server); the four-version table is its own.
9. Two Python environments. The wheels `arcadedb` (native) and `arcadedb-jvm` install the same module and cannot share an environment. Label `envs` builds one persistent environment per wheel; the driver and every other cell run in the JVM one, and `MMDB_CHILD_PYTHON` starts the cells of the embedded native arms in the native one. `envs` asserts the engine behind each.
10. Every cell starts from its own copy of its store, after the settle step, with a restart and a drop of the database's own files from the page cache. The instrument `2026-12` stays off.
11. Every store is loaded by this kit at its own harness commit. No store, peak, calibration row, or vector schedule of an earlier work folder is used.
12. Pins are exact: every image by digest, every package by version, every input file by SHA-256. Every database runs at its latest release that its lane works with (docs/decisions.md, experiments/pin_freshness.py). SQLite runs the version inside HumemDB. The HumemDB version of this kit is 0.6.0, the one of the pinned harness commit; in the harness it is one setting, experiments/humemdb.env, from the next commit on, so a later run of the HumemDB cells changes that line and HARNESS_SHA.
13. Thread pools: the label `audit` reads the threads every database starts under its CPU quota on a small and on the whole placement, before any timed step. A database that sizes a pool from the machine gets the setting from the harness.
14. A smoke asserts scored rows above 0 for every engine (label `smoke`). A smoke is never a result and carries no timing.
15. The timed part takes at most 48 hours on each machine. When the dry run or the balance says more, tests or versions are cut before the first timed row; the pass does not get longer. The ArcadeDB native server is the first version to drop.
16. There is one release, after the runs, with the code, the rules, the scripts, and the results together. The rows carry the run name 26.12.1 (`RUN`), and every row names the harness commit.
17. The page says that its author works on ArcadeDB and maintains HumemDB, and that both are on the list for that reason; every row says whether the database used a built-in type for the model or a plain table or collection.

ORDER AND CLAIMS
claims.tsv has one claim per label, with its cores, memory, estimated hours, and the labels that must have ended before it. The Worker starts `bash ./run_ab.sh` with OUT=<label>; first `sha256sum -c SHA256SUMS`.
Each group goes through its own steps, and the two groups do not wait for each other:
  1. setup, pull (only when setup says an image is missing), envs, smoke (each `.graph` or `.rest`)
  2. graph-inputs (graph); the prep labels table, document, text, and cross_model (rest)
  3. the data labels, which can run side by side: one per lane, and one per engine group for the long lanes. An engine that has ended in a label is not loaded again when the label is queued again.
  4. sample-check (rest, after text-data-rest; hours long), answers (after the group's data labels; commit both ANSWERS.sha256 files as one)
  5. audit, confirm-capped (all fast cores, after the group's data labels)
  6. vector-plan (rest), dry-run (every cell with estimated hours and memory), mixed-calibrate, mixed-plan, mixed-balance (the operator reads it), mixed-par (each the whole host), and mixed-par-clients (rest; the graph lanes have no several-client cell)
`mixed-calibrate` plans every lane again after the calibration, so the queue order and the estimate of `mixed-balance` read measured wall times; `mixed-balance` fails while a queued cell still has the placeholder wall of a first plan, and `mixed-par` and `mixed-par-clients` run only the queues it passed. The several-client cells are calibrated on their own bigger workers, the ones they are timed on. `dry-run` takes its hours from the rows of the run stopped on 2026-12-17 (`OLD_ROWS_ROOT`), read only and never data; it fails when they are missing. That run had none of the suites' cells, so for them its estimate is rough. The graph group reads no old rows: its dry run gives memory only, and `mixed-balance` gives its hours.
The memory budget of the queue (QUEUE_BUDGET_GB) is the host's memory in whole GiB less 5; config.env works it out on each host.

INPUTS
`graph-inputs` takes the LDBC and LSQB archives from LDBC_DL when their SHA-256 equals datasets/manifest.json, else downloads them from the manifest's URL, checks them, and unpacks them under WORK_ROOT. The TPC-C data is generated by `table-prep` and compared with the manifest. `ts-data` builds the pinned TSBS generator (network: go.dev, github.com, proxy.golang.org) and writes `append/` beside the adopted data: the next 1,020 time steps, for the `append` cell. TPC-H, TSBS, BEIR NQ, its vectors, the OpenAlex works, SIFT1M, Caselaw, and the cross-model data root are read from the host (paths in config.env).

Last line of results/$OUT/run.log: FINAL PASS or FINAL FAIL. Exit 0 PASS, 1 a step failed, 2 usage or SHA256SUMS differ, 4 a precondition (disk, docker, missing data, a label run before the one it needs).
REMOVE WHEN: the run of this kit is analysed and its results landed (#794).
