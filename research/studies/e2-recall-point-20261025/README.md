# e2/e2atom vector step: one recall operating point (2026-10-25)

Decision, then the evidence. PR: humemai/arcadedb-embedded-python#516 (draft). Sweep: `sweep_arcade.py` (run through `run_sweep.sh`, quiet_build, cores 12-15), rows in `arcade-sweep.jsonl`, log in `arcade-sweep.log`. Untimed: latencies are information, not a speed claim.

## What `recall_retrieval` measures, and why 500k is low for every arm

The vector step ALONE: `_vec_topk` top 10 against `brute_topk` over every vector of the catalog (uniform random unit vectors, 64-d, 200 queries). No filter, no hop, no hybrid step; `recall_filtered` is a different, exact pre-filter (1.0). The loss is the graph search: on uniform random 64-d there is no cluster structure, so a beam of 100 over 500k vectors finds 0.4 of the true top 10 on every M 16 / ef_construction 100 HNSW (ArcadeDB 0.407 here, Neo4j 0.40, pgvector 0.41 in October's rows, BUGS F145). Qdrant reads 0.65 at the same nominal setting, an implementation difference, not a different step. The ArcadeDB curve below, one fixed graph with only the beam changed, shows recall is set by the beam.

CORRECTION to the 2026-10-25 01:47 note: the dry run's 0.77 / 0.405 were NOT the engine's default beam. The arm has always passed an explicit `vectorNeighbors(..., 100)`. The default beam (no fourth argument) reads 0.36-0.38 at e2 and 0.13 at e2_500k, so #10704 is a larger effect than the table showed.

## Sweep (ArcadeDB embedded, wheel 26.10.2.post1, the lane's DDL, 200 queries)

| ef | recall e2 (2 builds) | recall e2_500k (1 build) | vector-step p50 e2 / 500k |
|---|---|---|---|
| default (no 4th arg) | 0.358 / 0.378 | 0.131 | 0.7 / 0.9 ms |
| 100 (what every arm used) | 0.787 / 0.786 | 0.407 | 1.3 / 1.9 ms |
| 200 | 0.921 / 0.921 | 0.594 | 1.7 / 3.4 ms |
| 300 | 0.962 / 0.966 | 0.711 | 2.3 / 4.6 ms |
| 400 | 0.984 / 0.982 | 0.784 | 3.0 / 5.9 ms |
| 800 | 0.998 / 0.998 | 0.917 | 4.9 / 10.5 ms |
| 1200 | 1.000 / 1.000 | 0.957 | 6.5 / 15.6 ms |
| 1600 | 1.000 / 1.000 | 0.982 | 8.0 / 19.9 ms |
| 2400 | 1.000 / 1.000 | 0.992 | 10.7 / 28.5 ms |

The second independent 500k build (`run_sweep_rep.sh`, rows `"rep": 2` in `arcade-sweep.jsonl`) finished 2026-10-25: ef 800 reads 0.915 (rep 1: 0.9165), **ef 1200 reads 0.955 (rep 1: 0.957)**, ef 1600 reads 0.970 (rep 1: 0.982). Both builds are at or above 0.95 at 1200, so the 500k rung stays at 1200; no change to the PR.

## The rule

Build fixed (M 16, ef_construction 100; ArcadeDB's default maxConnections 32 is its 2 x M). Target recall@10 >= 0.95 at both tiers, the dense lane's headline target (FAIRNESS "matched recall is the fair dense headline"). The knob is the search breadth. Basis, in order: (1) vendor guidance: every engine documents its breadth as the recall dial and none gives a universal value; ArcadeDB's docs since #499 say exactly that (pass the beam explicitly, check recall against an exact search on your own data, no recommended number), so the value is read off that check; MongoDB's guidance (numCandidates well above limit, 20x from memory) and pgvector's `hnsw.ef_search` range (1 to 1000, from memory) were not re-fetched. (2) F7 matching by effect: the reference arm is ArcadeDB's embedded arm, the smallest rung of 100, 150, 200, 300, 400, 600, 800, 1200, 1600, 2400 that reaches the target: **ef 300 at e2, ef 1200 at e2_500k**. Every graph-index arm searches at that ef; engines with no comparable breadth are calibrated in the cell to the same 0.95. Gate: a row more than 0.02 below target (recall_retrieval < 0.93) is marked, not shown as matched. Cost: the vector step is +1 ms at 50k and +14 ms at 500k; hybrid p50 at 500k becomes vector-dominated.

## Arms against the rule (all other settings as in e2_hybrid.py; "now" = ef 100 unless stated)

| arm | knob | now | recall now (e2 / 500k) | meets 0.95? | under the PR |
|---|---|---|---|---|---|
| arcadedb_e2, arcadedb_e2_server | vectorNeighbors 4th arg | 100 | 0.79 / 0.41 | no | 300 / 1200 |
| composed_qdrant_neo4j (Qdrant vector step) | hnsw_ef | 100 | 1.0 / 0.651 | e2 yes, 500k no | 300 / 1200 |
| neo4j_e2 (not in any qC stage) | SEARCH ... LIMIT | 100 | 0.96 / 0.40 | e2 yes (margin 0.01), 500k no | 300 / 1200 |
| pg_age_e2 (pgvector) | hnsw.ef_search | 100 | 0.41 at 500k (Oct) | no | 300 / 1000 (its maximum; may stay below target, marked) |
| surrealdb_e2, surrealdb_e2_server | `<\|k,ef\|>` | 100 | not measured here | unknown | 300 / 1200 |
| mongodb_e2 | numCandidates | 100 | not measured here | unknown | 300 / 1200 |
| memgraph_e2 | vector_search.search count | 100 | not measured here | unknown | 300 / 1200 |
| ladybug_e2 | QUERY_VECTOR_INDEX efs | 100 | 0.785 at e2 | no | 300 / 1200 |
| duckdb_e2 | hnsw_ef_search | 100 | 0.70 at e2 | no | 300 / 1200 |
| arangodb_e2 (IVF) | nProbe | fixed from nLists | 0.80 at 500k (Oct) | no | calibrated to 0.95 in the cell |
| composed_embedded (LanceDB) | ef | calibrated to 0.77 / 0.405 | 0.76-0.80 / 0.43-0.44 | no | calibrated to 0.95 (ladder to 3200) |

Live-checked 2026-10-25 (table below): every arm except two ran at both sizes. The two exceptions are not defects of the PR: `ladybug_e2` fails on any ladybug 0.21.2 install since the vendor overwrote its `vector` extension, and `surrealdb_e2` (embedded) at e2_500k is build-bound past the 3600 s cell timeout the check allowed (see the findings after the table).

## Live cells (laptop, 2026-10-25, untimed, `runner.py --lanes e2 --workloads hybrid --tier paper --reps 1`, BENCH_CPUSET=8-15, wheel-less pinned dbbench images)

One cell per arm and size from the PR head. `recall_retrieval` is the vector step alone against the exact top 10 over the catalog; `vector step p50` is `retrieval_p50_ms` (information, not a speed claim: laptop, shared, 8 cores, 500k cells with `--mem 16g --heap 8g`). `marked` = recall below target - 0.02. `index s` is the row's `index_s`.

| arm | scale | ran | recall_retrieval | search breadth applied | target | marked | vector step p50 ms | index s |
|---|---|---|---|---|---|---|---|---|
| surrealdb_e2 | e2 | ok | 0.9335 | ef 300 | 0.95 | no | 32.835 | 0.0 |
| surrealdb_e2 | e2_500k | ERROR: timeout_after_3600s | | | | | | |
| surrealdb_e2_server | e2 | ok | 0.9315 | ef 300 | 0.95 | no | 14.841 | 204.42 |
| surrealdb_e2_server | e2_500k | ok | 0.9145 | ef 1200 | 0.95 | MARKED | 25.077 | 1434.32 |
| arangodb_e2 | e2 | ok | 0.949 | nProbe 351 | 0.95 | no | 12.097 | 2.2 |
| arangodb_e2 | e2_500k | ok | 0.95 | nProbe 918 | 0.95 | no | 29.81 | 14.08 |
| pg_age_e2 | e2 | ok | 0.966 | ef 300 | 0.95 | no | 6.855 | 6.98 |
| pg_age_e2 | e2_500k | ok | 0.9445 | ef 1000 (lane 1200) | 0.95 | no | 27.374 | 88.63 |
| mongodb_e2 | e2 | ok | 0.987 | ef 300 | 0.95 | no | 18.21 | 0.64 |
| mongodb_e2 | e2_500k | ok | 0.996 | ef 1200 | 0.95 | no | 22.027 | 1.59 |
| composed_qdrant_neo4j | e2 | ok | 1.0 | ef 300 | 0.95 | no | 20.31 | 0.83 |
| composed_qdrant_neo4j | e2_500k | ok | 0.995 | ef 1200 | 0.95 | no | 10.041 | 1.37 |
| composed_embedded_sqlite_lance_ladybug | e2 | ok | 0.9625 | ef 400 (lane 300) | 0.95 | no | 7.55 | 9.81 |
| composed_embedded_sqlite_lance_ladybug | e2_500k | ok | 0.9495 | ef 1600 (lane 1200) | 0.95 | no | 11.527 | 66.08 |
| duckdb_e2 | e2 | ok | 0.924 | ef 300 | 0.95 | MARKED | 7.372 | 3.22 |
| duckdb_e2 | e2_500k | ok | 0.9085 | ef 1200 | 0.95 | MARKED | 32.993 | 51.35 |
| ladybug_e2 (ladybug 0.21.2, as pinned) | e2 | ERROR: Error: /root/.lbdb/extension/0.21.0/linux_amd64/vector/libvector.lbug_extension: undefined | | | | | | |
| ladybug_e2 (ladybug 0.22.0, probe) | e2 | ok | 0.962 | ef 300 | 0.95 | no | 7.053 | 10.32 |
| ladybug_e2 (ladybug 0.21.2, as pinned) | e2_500k | ERROR: Error: /root/.lbdb/extension/0.21.0/linux_amd64/vector/libvector.lbug_extension: undefined | | | | | | |
| ladybug_e2 (ladybug 0.22.0, probe) | e2_500k | ok | 0.959 | ef 1200 | 0.95 | no | 250.727 | 93.03 |
| memgraph_e2 | e2 | ok | 0.931 | ef 300 | 0.95 | no | 89.356 | 16.53 |
| memgraph_e2 | e2_500k | ok | 0.9455 | ef 1200 | 0.95 | no | 668.346 | 195.09 |
| neo4j_e2 | e2 | ok | 0.9935 | ef 300 | 0.95 | no | 24.627 | 0.0 |
| neo4j_e2 | e2_500k | ok | 0.9485 | ef 1200 | 0.95 | no | 12.963 | 0.0 |

FINDINGS FROM THE LIVE CELLS (laptop, 2026-10-25)

1. LadybugDB: `ladybug_e2` cannot run on the pinned `ladybug==0.21.2` today. `LOAD vector` fails with `undefined symbol ...Transaction::getMinUncommittedNodeOffset`: extension.ladybugdb.com serves the `vector` extension for 0.21.x from `v0.21.0/linux_amd64/vector/libvector.lbug_extension`, and that file was overwritten on 2026-10-25 04:28:49 UTC (Last-Modified; the `v0.22.0` copy is stamped 04:29:24 and has the same size, 1164248 bytes; ladybug 0.22.0 reached PyPI at 04:45 UTC) with a build that matches the 0.22 core. The same cell passed at 04:22 UTC. `INSTALL vector` still succeeds; `LOAD vector` fails, in a plain container with no harness. With `ladybug==0.22.0` added to a copy of `dbbench:client` (tag restored afterwards), the arm runs at both sizes (0.962 at ef 300, 0.959 at ef 1200). The pin lives in `build_images.sh` (client and dense), runner.py's comments, COMPARATORS, CAMPAIGN, tests; moving it is a campaign decision (the 0.20.4 to 0.21.2 move was made for a dense-lane mutation crash, DECISIONS #129, and 0.22.0 has not been run on the dense or graph lanes). It hits every mini cell that loads the `vector` extension: `ladybug_e2` in qC02, qC10, qC18, qC50, qC66 and the dense lane's ladybug arm.
2. `surrealdb_e2` (embedded, SurrealKV core 2.3.10) at e2_500k: the HNSW build alone ran past 3033 s and the cell hit the 3600 s timeout (the check used 3600 s, the stage uses 1800 s). Not caused by the PR (the build is unchanged). Its served twin took 1434 s to index and 1650 s in all.
3. Marked (recall_retrieval below 0.93): duckdb_e2 (0.924 at e2, 0.9085 at e2_500k: the vss HNSW does not reach 0.95 at ef 300 or 1200) and surrealdb_e2_server at e2_500k (0.9145 at ef 1200). Close to the gate: surrealdb_e2 and surrealdb_e2_server at e2 (0.9335, 0.9315), memgraph_e2 at e2 (0.931). pg_age_e2 at e2_500k reads 0.9445 at 1000, pgvector's maximum, so it is inside the gate and not marked.
4. Cost: Memgraph's vector step is 89 ms (e2) and 668 ms (e2_500k) at p50 at the new breadth, and its cell took 13.5 minutes at 500k; LadybugDB (0.22.0) 251 ms at 500k. Information only (laptop, untimed).
5. Calibrated arms: ArangoDB nProbe 351 (e2, held-out 0.9505, timed 0.949) and 918 (e2_500k, 0.95); LanceDB ef 400 (e2, 0.9625) and 1600 (e2_500k, 0.9495).
6. Stale image: `dbbench:dense` on the laptop had no `ladybug` (built before the composed embedded arm); `composed_embedded_sqlite_lance_ladybug` failed with `No module named 'ladybug'` until `build_images.sh dense` was run. Mini rebuilds `dense` at each stage start, so this is a laptop-only finding.
7. Changes the live cells caused in the PR: `vector_ef` now records what the arm applied (pgvector's clamp, LanceDB's calibrated ef, none for ArangoDB) and `vector_ef_lane` the lane's value; `test_e2_recall_point.py` pins the rule.
8. Not run: arcadedb_e2 and arcadedb_e2_server (their e2 breadth is the sweep's own arm; no mini stage runs them).

## Mini impact (read-only, `ssh mini`, 2026-10-25)

`~/stages-2611c/qC01..qC80`; qC01 STARTED 03:58 UTC (STATUS.txt), the rest wait on the chain. The e2 and e2atom cells (hybrid, hybrid strict, atomicity, both sizes) are in the cross-model stages only:

- Tier 1, passes 1-5: **qC02, qC10, qC18, qC50, qC66**. Arms: surrealdb_e2, surrealdb_e2_server, arangodb_e2, pg_age_e2, mongodb_e2, composed_qdrant_neo4j, composed_embedded_sqlite_lance_ladybug, duckdb_e2, ladybug_e2.
- Tier 2, passes 1-5: **qC26, qC34, qC42, qC58, qC74**. Arm: memgraph_e2 only.
- The N=3 prefix is qC02, qC10, qC18, qC26, qC34, qC42. No qC stage has an ArcadeDB e2 arm or a standalone neo4j_e2 (ArcadeDB rows come from its own chain at 26.11.1).

Every one of those arms changes under the PR (all at ef 100 or a fixed nProbe or the old LanceDB target today). The stage scripts read `e2_hybrid.py` from mini's checkout at cell time (92c6691b2d now), so the rule reaches a stage only if #516 is merged and mini fast-forwarded before that stage's first e2 cell; qC02 follows qC01. Nothing on mini was touched.
