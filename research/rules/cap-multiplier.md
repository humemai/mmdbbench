# Cap-rule multiplier: what tightening it would save on the 2026-11 subset campaign, and who it would censor

Analysis only (no code or config changed). Generated 2026-10-22 from a read-only copy of mini's STATUS.txt (pass-1 chain qP01..qP35, cell lines from line 45558, 1375 cell-runs), `cap_rule.py` (the rule and its median definition), `cap_rule_2610.json`, `runner.TIMEOUT_BY_SCALE` (tier caps), `make_2611_stages.subset_specs/stage_cells` (the subset's cell list: 238 comparator arm-cells in the core lanes graph, cross-model, documents, dense and the second list lifecycle, sparse, time series) and SUBSET-RERUN-ESTIMATE.md (cost model). The generator is not committed: `subset_rerun_estimate.py` is broken since #431, so the sweep script lived in the session scratchpad.

## Method

- Rule under test: cap = min(tier cap, max(floor, K x ref)), ref = max(slowest ArcadeDB arm's median, median over all engines' medians) for the cell (lane, scale, workload, class), pass-1 medians exactly as `cap_rule.compute` takes them (median of every printed ok run of the arm-cell, so the dense lane's multipass overlay runs are pooled with the lane runs). An arm is censored when its pass-1 median exceeds the cap, or when it timed out at rep 1; an arm censored at a smaller scale of its lane chain is skipped at every larger one (`SCALE_CHAINS`).
- Check of the pipeline: at K=10, floor 1800 the recomputed caps equal all 64 entries of `cap_rule_2610.json` (0 differences), and the no-rule cost reproduces SUBSET-RERUN-ESTIMATE.md within 0.1 h (core 209.1 h, second 42.7 h at N=3, raw, before its 0.3% failure allowance that gives 209.8 / 42.9).
- Cost of an arm-cell: N x its pass-1 per-rep time (md model, repair estimates kept: Memgraph dense fp32 deep10m and the three sf1full OLAP arms at 7,200 s per rep). A censored arm-cell costs ONE attempt cut at the cap (rep 1 times out, the stage skips the rest); a skipped larger-scale cell costs 0; a pass-1 non-timeout failure costs its one failed attempt, shortened to the cap if longer. Overhead is under 1% and is ignored.
- IMPORTANT: SUBSET-RERUN-ESTIMATE.md applies no cap rule at all, so today's rule (K=10, floor 1800) already removes hours from its 209.8 / 42.9 h. Both columns are given: saved against that estimate, and saved beyond today's rule (the real answer to "what does tightening buy").

## Result (N=3, raw hours, subset comparators only)

| setting (K, floor) | core h | second h | saved vs estimate core / second | extra saved vs today core / second | N=5 extra vs today core / second | arm-cells censored (own timeouts+over / skipped by chain) | newly censored vs today |
|---|---:|---:|---:|---:|---:|---:|---|
| no rule (the estimate) | 209.1 | 42.7 | 0.0 / 0.0 | - | - | 0 / 0 | - |
| K=10, 1800 s (today) | 173.7 | 29.7 | 35.4 / 13.0 | 0.0 / 0.0 | 0.0 / 0.0 | 17 / 9 | none |
| K=5, 1800 s | 160.1 | 29.7 | 48.9 / 13.0 | 13.6 / 0.0 | 22.5 / 0.0 | 20 / 10 | surrealdb 4 |
| K=3, 1800 s | 134.4 | 29.6 | 74.7 / 13.1 | 39.3 / 0.1 | 66.6 / 0.1 | 25 / 10 | memgraph 2, surrealdb 7 |
| K=10, 900 s | 169.8 | 28.2 | 39.2 / 14.5 | 3.9 / 1.4 | 6.4 / 2.4 | 21 / 10 | surrealdb 5 |
| K=5, 900 s | 155.5 | 26.0 | 53.6 / 16.7 | 18.2 / 3.6 | 29.7 / 5.4 | 25 / 12 | surrealdb 11 |
| K=3, 900 s | 123.5 | 26.0 | 85.6 / 16.7 | 50.3 / 3.7 | 83.0 / 5.4 | 34 / 16 | memgraph 2, surrealdb 18 |

The last column counts arm-cells (a strict-class row and a relaxed row of one arm are two). Details per setting below.

### Where the extra hours come from (N=3, extra vs today, core + second)

| setting | finished-in-pass-1 cells newly cut or skipped (the censoring cost) | timed-out / repair-upper-bound cells cut shorter (no new DNF) |
|---|---:|---:|
| K=5, 1800 s | 11.0 | 2.6 |
| K=3, 1800 s | 33.7 | 5.6 |
| K=10, 900 s | 4.5 | 0.8 |
| K=5, 900 s | 16.9 | 5.0 |
| K=3, 900 s | 45.6 | 8.3 |

The second column is hours that today's cap still spends on arms that already DNF'd at the tier cap in pass 1 (SurrealDB e2_500k, ArangoDB/MongoDB/Memgraph sf1full OLAP at 7,200 s per rep in the estimate's upper-bound convention, PG+AGE); cutting them shorter changes no result. Note that the three sf1full OLAP arms are counted by the estimate at 3 x 7,200 s, though one attempt would stop the stage; against one attempt (2.0 h each) the baseline is 12 h lower, so read their share as an upper bound.

## Newly censored beyond today's rule (K=10, floor 1800)

Median is the pass-1 median wall time of the arm-cell in seconds. `% of today cap` is how far below today's cap it finished; every row here finished in pass 1, so each is a DNF that does not exist today. Rows with `chain` are skipped at a larger scale because the arm is censored at a smaller one, although pass 1 measured them (median shown).

### K=5, floor 1800 s

| engine arm | lane / scale / workload / class | pass-1 median s | new cap s | today cap s | tier cap s | median as % of today cap | N=3 h cost now to new |
|---|---|---:|---:|---:|---:|---:|---:|
| surrealdb_graph | l2 / sf10 / oltp | 5184 | 4342 | 8685 | 28800 | 60% | 4.36 to 1.21 |
| surrealdb_graph | l2 / sf10 / oltp / strict | 5238 | 4516 | 9031 | 28800 | 58% | 4.40 to 1.25 |
| surrealdb_tpc_server | l1tpc / tpch1 / olap | 5611 | 3663 | 7326 | 10800 | 77% | 4.68 to 1.02 |
| surrealdb_tpc_server | l1tpc / tpch10 / olap | failed in pass 1, not a timeout (skipped by chain from tpch1) | 7200 | 7200 | 7200 | - | 0.95 to 0.00 |

### K=3, floor 1800 s

| engine arm | lane / scale / workload / class | pass-1 median s | new cap s | today cap s | tier cap s | median as % of today cap | N=3 h cost now to new |
|---|---|---:|---:|---:|---:|---:|---:|
| memgraph_dense | l3d / deep10m / search | 10677 (estimate) | 7119 | 23730 | 28800 | 45%** | 8.90 to 1.98 |
| memgraph_dense_int8 | l3d / deep10m / search | 9587 | 7119 | 23730 | 28800 | 40%** | 7.99 to 1.98 |
| surrealdb_graph | l2 / sf10 / oltp | 5184 | 2606 | 8685 | 28800 | 60% | 4.36 to 0.72 |
| surrealdb_graph | l2 / sf10 / oltp / strict | 5238 | 2709 | 9031 | 28800 | 58% | 4.40 to 0.75 |
| surrealdb_graph_server | l2 / sf10 / oltp | 4187 | 2606 | 8685 | 28800 | 48%** | 3.48 to 0.72 |
| surrealdb_graph_server | l2 / sf10 / oltp / strict | 4296 | 2709 | 9031 | 28800 | 48%** | 3.57 to 0.75 |
| surrealdb_graph_server | l2 / sf1full / olap | 4243 | 3927 | 7200 | 7200 | 59% | 3.53 to 1.09 |
| surrealdb_tpc_server | l1tpc / tpch1 / olap | 5611 | 2198 | 7326 | 10800 | 77% | 4.68 to 0.61 |
| surrealdb_tpc_server | l1tpc / tpch10 / olap | failed in pass 1, not a timeout (skipped by chain from tpch1) | 7200 | 7200 | 7200 | - | 0.95 to 0.00 |

### K=10, floor 900 s

| engine arm | lane / scale / workload / class | pass-1 median s | new cap s | today cap s | tier cap s | median as % of today cap | N=3 h cost now to new |
|---|---|---:|---:|---:|---:|---:|---:|
| surrealdb_e2_server | e2 / e2_500k / atomicity | 1597 | 900 | 1800 | 7200 | 89% | 1.33 to 0.25 |
| surrealdb_e2_server | e2 / e2_500k / hybrid | 1504 | 1028 | 1800 | 7200 | 84% | 1.25 to 0.29 |
| surrealdb_e2_server | e2 / e2_500k / hybrid / strict | 1537 | 1053 | 1800 | 7200 | 85% | 1.28 to 0.29 |
| surrealdb_lifecycle | lifecycle / lc10m / doc_idx10 | deferred, no pass-1 row (skipped by chain from lc1m) | 3425 | 3425 | 172800 | - | 0.00 to 0.00 |
| surrealdb_lifecycle | lifecycle / lc1m / doc_idx10 | 1640 | 900 | 1800 | 28800 | 91% | 1.37 to 0.25 |

### K=5, floor 900 s

| engine arm | lane / scale / workload / class | pass-1 median s | new cap s | today cap s | tier cap s | median as % of today cap | N=3 h cost now to new |
|---|---|---:|---:|---:|---:|---:|---:|
| surrealdb_e2_server | e2 / e2_500k / atomicity | 1597 | 900 | 1800 | 7200 | 89% | 1.33 to 0.25 |
| surrealdb_e2_server | e2 / e2_500k / hybrid | 1504 | 900 | 1800 | 7200 | 84% | 1.25 to 0.25 |
| surrealdb_e2_server | e2 / e2_500k / hybrid / strict | 1537 | 900 | 1800 | 7200 | 85% | 1.28 to 0.25 |
| surrealdb_graph | l2 / sf10 / oltp | 5184 | 4342 | 8685 | 28800 | 60% | 4.36 to 1.21 |
| surrealdb_graph | l2 / sf10 / oltp / strict | 5238 | 4516 | 9031 | 28800 | 58% | 4.40 to 1.25 |
| surrealdb_lifecycle | lifecycle / lc10m / doc_idx10 | deferred, no pass-1 row (skipped by chain from lc1m) | 1712 | 3425 | 172800 | - | 0.00 to 0.00 |
| surrealdb_lifecycle | lifecycle / lc1m / doc_idx10 | 1640 | 900 | 1800 | 28800 | 91% | 1.37 to 0.25 |
| surrealdb_tpc_server | l1tpc / tpch1 / olap | 5611 | 3663 | 7326 | 10800 | 77% | 4.68 to 1.02 |
| surrealdb_tpc_server | l1tpc / tpch10 / olap | failed in pass 1, not a timeout (skipped by chain from tpch1) | 7200 | 7200 | 7200 | - | 0.95 to 0.00 |
| surrealdb_ts | l4 / ts100 / ingest | 1474 | 1038 | 2076 | 3600 | 71% | 1.22 to 0.29 |
| surrealdb_ts | l4 / ts1000 / ingest | failed in pass 1, not a timeout (skipped by chain from ts100) | 6254 | 10800 | 10800 | - | 1.09 to 0.00 |

### K=3, floor 900 s

| engine arm | lane / scale / workload / class | pass-1 median s | new cap s | today cap s | tier cap s | median as % of today cap | N=3 h cost now to new |
|---|---|---:|---:|---:|---:|---:|---:|
| memgraph_dense | l3d / deep10m / search | 10677 (estimate) | 7119 | 23730 | 28800 | 45%** | 8.90 to 1.98 |
| memgraph_dense_int8 | l3d / deep10m / search | 9587 | 7119 | 23730 | 28800 | 40%** | 7.99 to 1.98 |
| surrealdb_e2_server | e2 / e2_500k / atomicity | 1597 | 900 | 1800 | 7200 | 89% | 1.33 to 0.25 |
| surrealdb_e2_server | e2 / e2_500k / hybrid | 1504 | 900 | 1800 | 7200 | 84% | 1.25 to 0.25 |
| surrealdb_e2_server | e2 / e2_500k / hybrid / strict | 1537 | 900 | 1800 | 7200 | 85% | 1.28 to 0.25 |
| surrealdb_graph | l2 / sf1 / oltp | 1364 | 1102 | 3600 | 3600 | 38%** | 1.14 to 0.31 |
| surrealdb_graph | l2 / sf1 / oltp / strict | 1392 | 1193 | 3600 | 3600 | 39%** | 1.16 to 0.33 |
| surrealdb_graph | l2 / sf10 / oltp | 5184 (skipped by chain from sf1) | 2606 | 8685 | 28800 | 60% | 4.36 to 0.00 |
| surrealdb_graph | l2 / sf10 / oltp / strict | 5238 (skipped by chain from sf1) | 2709 | 9031 | 28800 | 58% | 4.40 to 0.00 |
| surrealdb_graph_server | l2 / sf1 / oltp | 1198 | 1102 | 3600 | 3600 | 33%** | 1.00 to 0.31 |
| surrealdb_graph_server | l2 / sf1 / oltp / strict | 1222 | 1193 | 3600 | 3600 | 34%** | 1.02 to 0.33 |
| surrealdb_graph_server | l2 / sf10 / oltp | 4187 (skipped by chain from sf1) | 2606 | 8685 | 28800 | 48%** | 3.48 to 0.00 |
| surrealdb_graph_server | l2 / sf10 / oltp / strict | 4296 (skipped by chain from sf1) | 2709 | 9031 | 28800 | 48%** | 3.57 to 0.00 |
| surrealdb_graph_server | l2 / sf1full / olap | 4243 | 3927 | 7200 | 7200 | 59% | 3.53 to 1.09 |
| surrealdb_lifecycle | lifecycle / lc10m / doc_idx10 | deferred, no pass-1 row (skipped by chain from lc1m) | 1028 | 3425 | 172800 | - | 0.00 to 0.00 |
| surrealdb_lifecycle | lifecycle / lc1m / doc_idx10 | 1640 | 900 | 1800 | 28800 | 91% | 1.37 to 0.25 |
| surrealdb_tpc_server | l1tpc / tpch1 / olap | 5611 | 2198 | 7326 | 10800 | 77% | 4.68 to 0.61 |
| surrealdb_tpc_server | l1tpc / tpch10 / olap | failed in pass 1, not a timeout (skipped by chain from tpch1) | 7200 | 7200 | 7200 | - | 0.95 to 0.00 |
| surrealdb_ts | l4 / ts100 / ingest | 1474 | 900 | 2076 | 3600 | 71% | 1.22 to 0.25 |
| surrealdb_ts | l4 / ts1000 / ingest | failed in pass 1, not a timeout (skipped by chain from ts100) | 3752 | 10800 | 10800 | - | 1.09 to 0.00 |

`**` marks a median under half of today's cap: an engine that finished comfortably inside the old cap and would show a DNF that is not there now.

### Near misses (survive, but within 15% of the cap) at K=3

K=3, floor 1800 s:
- arangodb_graph l2/sf10/oltp: median 2575 s vs cap 2606 s (99%)
- arangodb_graph l2/sf10/oltp/strict: median 2590 s vs cap 2709 s (96%)
- ladybug_dense l3d/deep10m/search: median 6886 s vs cap 7119 s (97%)
- mongodb l1tpc/tpch1/olap: median 2064 s vs cap 2198 s (94%)
- mongodb_graph l2/sf10/oltp: median 2257 s vs cap 2606 s (87%)
- mongodb_graph l2/sf10/oltp/strict: median 2311 s vs cap 2709 s (85%)
- surrealdb_e2_server e2/e2_500k/atomicity: median 1597 s vs cap 1800 s (89%)
- surrealdb_e2_server e2/e2_500k/hybrid/strict: median 1537 s vs cap 1800 s (85%)
- surrealdb_lifecycle lifecycle/lc1m/doc_idx10: median 1640 s vs cap 1800 s (91%)
- surrealdb_tpc_server l1tpc/tpch10/oltp: median 3350 s vs cap 3742 s (90%)
- surrealdb_ts_server l4/ts1000/ingest: median 3494 s vs cap 3752 s (93%)

K=3, floor 900 s:
- arangodb_graph l2/sf10/oltp: median 2575 s vs cap 2606 s (99%)
- arangodb_graph l2/sf10/oltp/strict: median 2590 s vs cap 2709 s (96%)
- ladybug_dense l3d/deep10m/search: median 6886 s vs cap 7119 s (97%)
- memgraph_e2 e2/e2_500k/hybrid: median 822 s vs cap 900 s (91%)
- memgraph_e2 e2/e2_500k/hybrid/strict: median 825 s vs cap 900 s (92%)
- mongodb l1tpc/tpch1/olap: median 2064 s vs cap 2198 s (94%)
- mongodb_graph l2/sf10/oltp: median 2257 s vs cap 2606 s (87%)
- mongodb_graph l2/sf10/oltp/strict: median 2311 s vs cap 2709 s (85%)
- surrealdb_tpc l1tpc/tpch1/oltp/strict: median 820 s vs cap 900 s (91%)
- surrealdb_tpc_server l1tpc/tpch10/oltp: median 3350 s vs cap 3742 s (90%)
- surrealdb_ts_server l4/ts1000/ingest: median 3494 s vs cap 3752 s (93%)

## ArcadeDB check

- From `cap_rule_2610.json` alone (64 cells with an ArcadeDB reference, all lanes): the slowest ArcadeDB median is under the cap in every cell at every setting (0 violations). By construction cap >= K x ref >= K x slowest ArcadeDB median, K >= 3, and tier caps never bind below an ArcadeDB median.
- Re-checked per ArcadeDB arm on the current STATUS.txt, subset lanes, 55 cells x 6 settings: 0 violations. Every setting leaves ArcadeDB headroom, but the tightest margin (cap / slowest ArcadeDB arm median) shrinks with K:

| setting | tightest margin | cell | ArcadeDB arm, median s, cap s |
|---|---:|---|---|
| K=10, 1800 s | 4.9x | l1tpc/tpch10/oltp/strict | arcadedb_server, 1481, 7200 |
| K=5, 1800 s | 4.9x | l1tpc/tpch10/oltp/strict | arcadedb_server, 1481, 7200 |
| K=3, 1800 s | 3.0x | l2/sf10/oltp/strict | arcadedb_graph_embedded, 903, 2709 |
| K=10, 900 s | 4.9x | l1tpc/tpch10/oltp/strict | arcadedb_server, 1481, 7200 |
| K=5, 900 s | 4.9x | l1tpc/tpch10/oltp/strict | arcadedb_server, 1481, 7200 |
| K=3, 900 s | 3.0x | l2/sf1/oltp | arcadedb_graph_server, 368, 1102 |

- Caveat: ref is the FROZEN pass-1 ArcadeDB (26.10.x) timing. The 2026-11 campaign re-runs ArcadeDB 26.11.1, so the ArcadeDB-safe guarantee holds against the new run only while 26.11.1 stays within K x of the old median in each cell (and within the floor, where the floor binds). With K=3 and floor 900 s, short cells (ref under 300 s) can absorb a 3x slowdown or a total of 900 s, whichever is larger; any ArcadeDB regression larger than that would censor ArcadeDB itself. At K=10 the margin is 10x.

## Cap per subset cell (seconds, min of tier cap and rule)

Cells with an ArcadeDB pass-1 reference (the rule applies); a cell without one keeps its tier cap. Columns: ArcadeDB slowest median, median over engines, tier cap, then caps at K10/1800, K5/1800, K3/1800, K10/900, K5/900, K3/900.

| lane / scale / workload / class | arcadedb max med | engine med | tier | 10/1800 | 5/1800 | 3/1800 | 10/900 | 5/900 | 3/900 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| e2 / e2 / atomicity | 16 | 20 | 3600 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| e2 / e2 / hybrid | 18 | 29 | 3600 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| e2 / e2 / hybrid / strict | 22 | 30 | 3600 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| e2 / e2_500k / atomicity | 86 | 86 | 7200 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| e2 / e2_500k / hybrid | 103 | 99 | 7200 | 1800 | 1800 | 1800 | 1028 | 900 | 900 |
| e2 / e2_500k / hybrid / strict | 105 | 102 | 7200 | 1800 | 1800 | 1800 | 1053 | 900 | 900 |
| l1tpc / tpch1 / olap | 713 | 733 | 10800 | 7326 | 3663 | 2198 | 7326 | 3663 | 2198 |
| l1tpc / tpch1 / oltp | 100 | 90 | 10800 | 1800 | 1800 | 1800 | 1004 | 900 | 900 |
| l1tpc / tpch1 / oltp / strict | 281 | 202 | 10800 | 2809 | 1800 | 1800 | 2809 | 1404 | 900 |
| l1tpc / tpch10 / oltp | 1247 | 507 | 7200 | 7200 | 6236 | 3742 | 7200 | 6236 | 3742 |
| l1tpc / tpch10 / oltp / strict | 1481 | 589 | 7200 | 7200 | 7200 | 4443 | 7200 | 7200 | 4443 |
| l2 / sf1 / oltp | 368 | 365 | 3600 | 3600 | 1838 | 1800 | 3600 | 1838 | 1102 |
| l2 / sf1 / oltp / strict | 398 | 393 | 3600 | 3600 | 1988 | 1800 | 3600 | 1988 | 1193 |
| l2 / sf10 / oltp | 868 | 860 | 28800 | 8685 | 4342 | 2606 | 8685 | 4342 | 2606 |
| l2 / sf10 / oltp / strict | 903 | 897 | 28800 | 9031 | 4516 | 2709 | 9031 | 4516 | 2709 |
| l2 / sf1full / olap | 1309 | 1309 | 7200 | 7200 | 6545 | 3927 | 7200 | 6545 | 3927 |
| l3d / deep10m / search | 2373 | 1807 | 28800 | 23730 | 11865 | 7119 | 23730 | 11865 | 7119 |
| l3d / small / search | 159 | 157 | 7200 | 1800 | 1800 | 1800 | 1592 | 900 | 900 |
| l3s / medium / search | 2460 | 1995 | 21600 | 21600 | 12300 | 7380 | 21600 | 12300 | 7380 |
| l3s / small / search | 234 | 137 | 7200 | 2344 | 1800 | 1800 | 2344 | 1172 | 900 |
| l3s / tiny / search | 33 | 23 | 1800 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| l4 / ts100 / ingest | 208 | 192 | 3600 | 2076 | 1800 | 1800 | 2076 | 1038 | 900 |
| l4 / ts1000 / ingest | 1251 | 954 | 10800 | 10800 | 6254 | 3752 | 10800 | 6254 | 3752 |
| lifecycle / lc100k / doc | 8 | 8 | 7200 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc100k / doc_idx10 | 11 | 11 | 7200 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc100k / empty | 7 | 3 | 7200 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc100k / graph | 20 | 20 | 7200 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc100k / graph_gav | 22 | 21 | 7200 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc100k / sparse | 22 | 16 | 7200 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc100k / ts | 11 | 11 | 7200 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc100k / vector | 26 | 26 | 7200 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc10k / doc | 7 | 3 | 1800 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc10k / doc_idx10 | 9 | 9 | 1800 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc10k / empty | 7 | 2 | 1800 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc10k / graph | 10 | 10 | 1800 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc10k / graph_gav | 11 | 7 | 1800 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc10k / sparse | 10 | 6 | 1800 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc10k / ts | 8 | 4 | 1800 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc10k / vector | 10 | 10 | 1800 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc10m / doc | 99 | 77 | 172800 | 1800 | 1800 | 1800 | 987 | 900 | 900 |
| lifecycle / lc10m / doc_idx10 | 342 | 326 | 172800 | 3425 | 1800 | 1800 | 3425 | 1712 | 1028 |
| lifecycle / lc10m / empty | 7 | 5 | 172800 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc10m / graph | 1829 | 1646 | 172800 | 18293 | 9146 | 5488 | 18293 | 9146 | 5488 |
| lifecycle / lc10m / graph_gav | 1812 | 1670 | 172800 | 18117 | 9058 | 5435 | 18117 | 9058 | 5435 |
| lifecycle / lc10m / sparse | 1272 | 1224 | 172800 | 12724 | 6362 | 3817 | 12724 | 6362 | 3817 |
| lifecycle / lc10m / ts | 314 | 300 | 172800 | 3136 | 1800 | 1800 | 3136 | 1568 | 941 |
| lifecycle / lc10m / vector | 2850 | 2814 | 172800 | 28497 | 14248 | 8549 | 28497 | 14248 | 8549 |
| lifecycle / lc1m / doc | 13 | 13 | 28800 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc1m / doc_idx10 | 37 | 37 | 28800 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc1m / empty | 7 | 3 | 28800 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc1m / graph | 154 | 154 | 28800 | 1800 | 1800 | 1800 | 1539 | 900 | 900 |
| lifecycle / lc1m / graph_gav | 162 | 143 | 28800 | 1800 | 1800 | 1800 | 1622 | 900 | 900 |
| lifecycle / lc1m / sparse | 132 | 127 | 28800 | 1800 | 1800 | 1800 | 1317 | 900 | 900 |
| lifecycle / lc1m / ts | 39 | 38 | 28800 | 1800 | 1800 | 1800 | 900 | 900 | 900 |
| lifecycle / lc1m / vector | 222 | 219 | 28800 | 2216 | 1800 | 1800 | 2216 | 1108 | 900 |

Subset cells with no ArcadeDB pass-1 reference (keep the tier cap): l1tpc/tpch10/olap.

## Reading

- Today's rule is already worth 35.4 h core and 13.0 h second at N=3 against the estimate's 209.1 / 42.7 h (SurrealDB at its small-scale timeouts skipping deep10m and lc1m, SurrealDB tpch1 OLAP cut at 7,326 s, and the three sf1full OLAP arms counted once instead of three times: 12.0 h of the 35.4 h is that last convention, not the rule).
- Tightening to K=5 (floor 1800) buys 13.6 h core, 0 second, at N=3 (6.5% of the core list). It newly censors four SurrealDB arm-cells: surrealdb_graph sf10 OLTP (both classes, median 5.2 ks, 6x ArcadeDB's 0.87 ks) and surrealdb_tpc_server tpch1 OLAP (5.6 ks vs ArcadeDB 0.71 ks), plus the tpch10 OLAP cell that chain-skips (it failed in pass 1 anyway).
- Tightening to K=3 (floor 1800) buys 39.3 h core, 0.1 h second. Beyond the SurrealDB cells it censors Memgraph's two deep10m dense arms (int8 measured at 9.6 ks, fp32 estimated at 10.7 ks, against a 7.1 ks cap and a tier cap of 28.8 ks) and SurrealDB graph_server at sf10 and sf1full, all of which finished in pass 1 well inside the tier cap. Ladybug deep10m (11.5 h) survives by 3% (6,886 s vs 7,119 s) and ArangoDB graph sf10 by 1% (2,575 s vs 2,606 s): a K=3 rule sits on the edge of three more DNFs, and any change of the frozen ref moves it.
- Floor 900 s: alone (K=10) it buys 3.9 h core and 1.4 h second beyond today; on top of K=5 it adds 4.6 / 3.6 h, on top of K=3 it adds 11.0 / 3.6 h (the K=3 core part is mostly SurrealDB graph at sf1, censored at 1.1 to 1.2 ks instead of 1.8 ks, which chain-skips its sf10 cells). It also adds SurrealDB e2_500k server, lifecycle lc1m doc_idx10 and ts100 DNFs, cells that ran 1,470 to 1,640 s: runs of a quarter hour that the 1800 s floor keeps.
- Who gets censored: at K=5 all four newly censored arm-cells are SurrealDB; at K=3 seven of nine are SurrealDB and two are Memgraph (deep10m dense). A threshold lowered after pass 1 is chosen knowing who it hits (SurrealDB runs 6 to 8 times the median engine in those cells), and the page must say so: the rule stays uniform and ArcadeDB-safe, but it should be declared as a campaign setting, not tuned per engine. Today's K=10 has the same provenance (DECISIONS #188, 2026-10-18, after the first tiers) and is already declared.
- The change has to be declared before the pass it applies to: PROTOCOL.md paragraph, `cap_rule.K`/`FLOOR_S`, `cap_rule_2610.json` regenerated (the `over_rule` list moves with K), `make_2611_stages.py` re-run, and `export_web.py` applies it to every report row, so a K that changes after the campaign starts changes which pass-1 rows are shown censored.
