# Names

One scheme for the next run, on the page, in the docs and in the kits. A name should make sense to someone who has not seen the project. The 26.12 run keeps the names it was measured under.

## Lanes

The twelve lanes are table OLTP, table OLAP, document OLTP, document OLAP, graph OLTP, graph OLAP, vector, text search, time series, key-value, cross-model and lifecycle. OLTP is many small operations, measured as latency and throughput. OLAP is few large queries, measured as time to answer. A lane id is the lane name in lowercase with underscores (`table_oltp`, `text_search`, `key_value`). It is the `lane` field of a result row. A lane that has a load or ingest part adds it as a suffix (`text_search_load`, `time_series_load`).

The code of a lane is in `experiments/<lane id>_lane/`, or `experiments/<shape>_lanes/` where one kit holds the OLTP and the OLAP lane of one shape (`table_lanes`, `document_lanes`, `graph_lanes`). Its registration is `PREREG-<lane name>.md` in the same directory, and its test is `experiments/test_<lane id>_lane.py`.

## Sizes

A size is `small` or `large`. The vector lane also has a `medium` size of 3,000,000 vectors, our own derivation of the published sets, which is the size the tiervec gate runs at. The `scale` field of a row is `<dataset>_<size>`, for example `tpch_small`, `openalex_small`, `devops_small`, `beir_hotpotqa_large`. The manifest lists what each size is for every dataset.

## Queries

- A query of a published suite keeps its own id and is always written with the suite name: TPC-H Q1, TPC-C New-Order, LDBC SNB IS3, LSQB Q4, YCSB workload A, TSBS `lastpoint`.
- A query of ours has a readable name first and a short id second. Ids are sequential inside a lane and never interleaved: `D01` to `D07` are document OLTP and `D08` to `D19` are document OLAP, `T01` to `T11` are text search, `CM01` to `CM10` are cross-model, and `INV1` to `INV8` are the lifecycle invariants.
- The graph ids are `G01` to `G14`: `G01` to `G05` (reads) and `G10` to `G14` (writes) are graph OLTP, and `G06` to `G09` are graph OLAP.
- A workload that runs with 8 clients at once carries the suffix `.8clients` (`point_read.8clients`, `D01.8clients`, `T02.aligned.8clients`, and `A.8clients` for the key-value lane, where every workload names its client count).
- A cell is written `engine/lane/scale/workload@durability`, for example `sqlite/table_oltp/tpch_small/read_modify_write@bounded`. A read-only cell has no durability class.

## Evidence

Each query table says what stands behind a query: `measured` (a published production mix), `code` (what memory frameworks and their stores issue), `survey` (counts from user surveys or code search) and `designed` (the mix of a designed suite). Only `measured` is shown as a share.

## Other words

- `bounded` is the durability class of every write cell: no sync at commit, the engine or the operating system flushes in the background (a flush interval of 1 s or less where the engine has one), so a crash of the machine may lose the commits since the last flush. It is set explicitly for each engine, and each engine's loss window is disclosed. The class is comparable, not identical.
- `strict` is the check class: an acknowledged commit is on stable storage before the acknowledgement.
- A **strict check cell** is the cell `engine/lane/scale/workload@strict` that runs the smallest write workload of a lane family a second time beside its `engine/lane/scale/workload@bounded` twin, at the small size only, inside the same pass as every other cell. The page shows the two figures and their ratio as "What strict costs".
- An engine that has no relaxed setting is flagged `stricter` in the row and `stricter than the class` on the page. An engine whose class cannot be reached is flagged `class unreachable`.
- "Durability as configured" is the table of every page that has a write cell: engine, setting, loss window, within 1 s, flag.
- An outcome of a cell is `answered`, `rewrite`, `cannot express`, `error`, `wrong`, `over cap` or `not run`.
- The form of a cross-model cell is `one` (one statement or pipeline), `txn` (several statements in one transaction), `glue` (the client joins several calls) or `cannot`.
- A deployment class is `in-process` or `served`, and the two are ranked apart.
