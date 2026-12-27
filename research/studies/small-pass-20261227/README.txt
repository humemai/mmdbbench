small-pass-20261227: the kit of the small-size run of MMDBBench (humemai/mmdbbench#794, every suite of #993). This text holds the rules of the run.

Amendment before calibration and timing. This pass uses one client per cell throughout. The earlier smoke, thread audit, and initial dry run also covered configurations with several clients. They supply no measured figures. The underlying lane planners still list those configurations for other studies.

Amendment after partial calibration and before timing (#1081). Each cell and its A/A copy independently target three valid runs. Keep the observed variation. No spread threshold changes the sample size. Older studies retain their recorded rules. The harness pin in config.env is the fixed-count revision based on the registered inputs. Main also changed the vector datasets for a later study.

WHAT IT RUNS
One mixed parallel pass (experiments/mixed_pass.py, docs/reproduce-next.md "Mixed parallel pass") at the small size, over these lanes:
  table         the 22 TPC-H queries, the point and write cells on the TPC-H tables, and the five TPC-C transactions (10 warehouses, one client)
  document      the document queries and writes, D01 to D21
  kv            YCSB 0.17.0, workloads A to F, with one client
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
  one exception: the table lane does not measure ArcadeDB (docs/decisions.md, 2026-12-26). Its SQL is used here for documents. It has no join between two tables that were not linked in advance, so 2 of the 22 TPC-H queries run as published and the other 20 would need links stored at load time and a rewrite by hand. The benchmark therefore shows no table result for ArcadeDB.
  references: table PostgreSQL, DuckDB, SQLite | document MongoDB, PostgreSQL, SQLite | graph Neo4j, LadybugDB | vector SQLite vec1, Qdrant, PostgreSQL pgvector | text search SQLite FTS5, Elasticsearch | time series SQLite, DuckDB, TimescaleDB | key-value SQLite, Redis | lifecycle PostgreSQL, SQLite | cross-model PostgreSQL with pgvector, and Qdrant + Neo4j + SQLite as one stack
The graph lane also runs ArcadeDB embedded JVM without the Graph Analytical View. The two SNB suites have no such arm.
A roster engine that a lane has no class for is listed in the dry run, never skipped silently; what a database cannot express is a `cannot express` row, shown on the page.

TPC-C: WHAT A READER MUST KNOW
Text columns that TPC-C declares as char(n) are VARCHAR, or the engine's own text type without a length, in every database.
A read of a row that must exist and comes back empty, and a failed consistency check, are the database's own fault: that one run ends the cell as `wrong` (rule 1).

ONE HOST
The whole pass runs on one host, so every published figure comes from one machine: every lane and suite shares one WORK_ROOT, one pair of environments, one set of peaks, and one queue, and every row names the host. The host of this run has an Intel Core Ultra 7 265 (8 fast and 12 slow cores, no hyper-threading) and 62 GB of memory.

DISK
The run needs up to about 450 GB under WORK_ROOT and room for the volumes of the served databases under docker's data root. `setup` asks for MIN_FREE_GB (450) and MIN_FREE_DOCKER_GB (100), their sum when both are on one filesystem, and says which place is short; a data label checks both again. WORK_ROOT is a setting: without it, the kit takes a folder below the first directory of WORK_DISKS with room for both figures, else below HOME, and keeps the folder that `setup` passed.

RULES (nothing below changes after the first timed row)
1. Repetitions: every cell runs until it has 3 valid runs. No solo pass. One permuted shared queue; each lane keeps its A/A copy, so the noise floor is measured per lane. A run is void only for a cause outside the harness (foreign load, heat, a failed cache drop), and a void run is repeated. A wrong answer or a failed consistency check found in a timed run is the database's own fault and never noise: one such run ends the cell as `wrong`, with no figure, it is not started again, and the cell records how many runs were right before it (`right_before_wrong`). Calibration runs are not data: a wrong one counts as a finished calibration, and the timed run decides the outcome.
2. Up to four workers share all eight performance cores on EX63. Each worker gets two cores of CPU time per 10 ms period. The client process group and each separately served database container have their own quota. Embedded engines share the client quota. No cell is pinned to a particular core. Nothing else runs beside the timed pass.
3. Calibration, planning, balance checks, and timing use only the one-client part of the mixed queue (`--part one`). Several independent cells can run at once. The limit of one client applies within each cell.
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
11. Every store is loaded by this kit, at its own harness commit or at one of the two preparation commits named in config.env (`LOADS_SHA` and `RECHECK_SHA`). No store, peak, calibration row, or vector schedule of an earlier work folder is used.
12. Pins are exact: every image by digest, every package by version, every input file by SHA-256. Every database runs at its latest release that its lane works with (docs/decisions.md, experiments/pin_freshness.py). SQLite runs the version inside HumemDB. The HumemDB version of this kit is 0.8.1, the one of the pinned harness commit; in the harness it is one setting, experiments/humemdb.env, so a later run of the HumemDB cells changes that line and HARNESS_SHA. Python is not pinned to a patch version: the cells start with the Python of the two environments (`envs`), the vector cells with VEC_PYTHON, and env.txt of every label names them.
13. The thread audit compares a two-core quota on two and on all eight performance cores. It checks query pool sizes separately from the total number of threads. Keep the existing pool settings for engines that otherwise size workers from the host. Only this diagnostic uses a smaller CPU set and a short concurrent load to expose worker pools. Its queries contribute no benchmark rows.
14. A smoke asserts scored rows above 0 for every engine (label `smoke`; `smoke-vector` runs its last lane again after a failure there and asserts the rows of all lanes). A smoke is never a result and carries no timing.
15. The timed part takes at most 48 hours on the machine. When the dry run or the balance says more, tests or versions are cut before the first timed row; the pass does not get longer. The ArcadeDB native server is the first version to drop.
16. There is one release, after the runs, with the code, the rules, the scripts, and the results together. The rows carry the run name 26.12.1 (`RUN`), and every row names the harness commit.
17. The page says that its author works on ArcadeDB and maintains HumemDB, and that both are on the list for that reason; every row says whether the database used a built-in type for the model or a plain table or collection.

ORDER AND CLAIMS
claims.tsv has one claim per label, with its cores, memory, estimated hours, and the labels that must have ended before it. The Worker starts `bash ./run_ab.sh` with OUT=<label>; first `sha256sum -c SHA256SUMS`.
The steps, in order:
  1. setup, pull (only when setup says an image is missing; it also builds the image of the composed stack and the helper image), envs; then smoke, which may run beside the untimed steps 2 to 5 and must have passed before mixed-calibrate
  2. graph-inputs, and the prep labels table, document, text, and cross_model
  3. the data labels, which can run side by side: one per lane, and one per engine group for the long lanes. An engine that has ended in a label is not loaded again when the label is queued again.
  4. sample-check (after text-data-rest; hours long), answers (after the data labels; commit ANSWERS.sha256)
  5. audit, confirm-capped (all fast cores, after the data labels)
  6. vector-plan, dry-run (every cell with estimated hours and memory), mixed-calibrate, mixed-plan, mixed-balance (the operator reads it), then mixed-par (whole host)
The switch to two cores happened before calibration. For the repetition amendment, verify that there are no timed rows. Keep the completed loads, answer checks, and two-core calibration peaks. Repeat setup, envs, and audit at the new revision. Run vector-plan once for schedule-three.json alongside the earlier schedule. Repeat dry-run and resume mixed-calibrate for missing peaks. Run mixed-plan and mixed-balance again before mixed-par. The earlier balance check cannot authorize timing with a different queue.
`mixed-calibrate` plans every lane again after the calibration, so the queue order and the estimate of `mixed-balance` read measured wall times; `mixed-balance` fails while a queued cell still has the placeholder wall of a first plan, and `mixed-par` runs only the queue it passed. `dry-run` takes its hours from the rows of the run stopped on 2026-12-17 (`OLD_ROWS_ROOT`), read only and never data; it fails when they are missing. That run had none of the suites' cells, so for them (and for every lane but table, document, and kv) its estimate is rough; `mixed-balance` gives the hours from the calibration.
The memory budget of the queue (QUEUE_BUDGET_GB) is the host's memory in whole GiB less 5; config.env works it out from the host's memory.

INPUTS
`graph-inputs` takes the LDBC and LSQB archives from LDBC_DL when their SHA-256 equals datasets/manifest.json, else downloads them from the manifest's URL, checks them, and unpacks them under WORK_ROOT. The TPC-C data is generated by `table-prep` and compared with the manifest. `ts-data` builds the pinned TSBS generator (network: go.dev, github.com, proxy.golang.org) and writes `append/` beside the adopted data: the next 1,020 time steps, for the `append` cell.

Everything else is read from the host, outside WORK_ROOT: copy it there before the first label. The paths are the defaults of config.env (`~` is the home of the user that runs the kit), each with the setting that moves it. Sizes are what the repository records; "manifest" is datasets/manifest.json.

  path (setting)                                                                   what is read, size                                                  checksums
  ~/bench-data/tpch-official-3.0.1-tl20261203 (TL_DATA)                            TPC-H SF1: data/, updates/, answers/, queries-validation/; 1.3 GB  experiments/table_lanes/inputs_small.json
  ~/humem-drill/repros/openalex-small-20261204/results/main (DL_KIT_SRC)           small/ (500,000 works, 0.76 GB), pool/ (holds the next ranks, for the inserts; the large size is 5.9 GB), pool_ids.tsv.gz (66 MB)  manifest, openalex-works and openalex-works-large
  ~/bench-data/tsbs-devops/small-s100-20261204 (TS_ADOPT)                          load/devops_s100.lp.gz (about 0.35 GB) and queries/                the record below; manifest, tsbs-devops-s100
  ~/humem-drill/repros/data-tpc-tsbs-20261204/results/tsbs-small2/tsbs_result.json (TS_ADOPT_RECORD)  one JSON file                             it is the record of the data above
  ~/build-scratch/mmdb-data/text/beir/nq/nq (TX_BEIR_NQ)                           corpus.jsonl, queries.jsonl, qrels/; unpacked from nq.zip (0.5 GB)  manifest, beir-nq (the zip)
  ~/build-scratch/mmdb-data/text/beir/nq/nq-bge-base-en-v1.5/vectors (TX_NQ_VECTORS)  corpus.f32 (2,681,468 x 768 float32, 8.2 GB) and queries.f32     TX_NQ_*_F32_SHA256 in config.env
  ~/build-scratch/mmdb-data/vectors (MMDB_DATA)                                    manifest.json; caselaw-1536/ base prefix (6.1 GB), queries (0.55 GB), ground truth (72 MB); sift1m/ (0.53 GB)  manifest, caselaw-1536 and sift1m
  ~/build-scratch/cross-model-small-data-20261222 (CM_SOURCE_ROOT)                 data/, the data root and oracle of the kit of that name; its vector file may be a hard link to the Caselaw prefix above, 6.1 GB otherwise  data/inputs.json; the kit's results/build/digest.sha256
  ~/build-scratch/mixed-2612-20261217-results (OLD_ROWS_ROOT)                      table, document, and kv work/rows.jsonl; for the hours of `dry-run` only  none: never data
  ~/bench-data/ldbc-next/dl (LDBC_DL)                                              optional: the LDBC and LSQB archives, about 1 GB; else downloaded    manifest, ldbc-snb-sf1 and lsqb-sf1

Last line of results/$OUT/run.log: FINAL PASS or FINAL FAIL. Exit 0 PASS, 1 a step failed, 2 usage or SHA256SUMS differ, 4 a precondition (disk, docker, missing data, a label run before the one it needs).
REMOVE WHEN: the run of this kit is analysed and its results landed (#794).
