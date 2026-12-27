# What is tested, and what is not

Each column describes a part of the benchmark. A yes means the harness implements the workload. A dash means it does not apply. The [coverage list](https://github.com/humemai/mmdbbench/blob/main/experiments/coverage.tsv) names the source file behind each yes.

**Run 26.12.1 uses one client per test in every column.** The harness also supports concurrent clients for some workloads. They are excluded from this run. [#1065](https://github.com/humemai/mmdbbench/issues/1065) tracks a separate comparison across data models.

| | table OLTP | table OLAP | document OLTP | document OLAP | graph OLTP | graph OLAP | vector | text search | time series | key-value | cross-model | lifecycle |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| load all data | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| add | yes | - | yes | - | yes | - | yes | yes | yes | yes | yes | yes |
| read with the queries of the model | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| change | yes | - | yes | - | yes | - | yes | yes | - | yes | yes | yes |
| delete | yes | - | yes | - | yes | - | yes | yes | - | - | yes | yes |
| search with a filter, or within one user | yes | yes | yes | yes | yes | yes | yes | yes | yes | - | yes | yes |
| several clients at once | yes | no | yes | no | no | no | partly | yes | no | yes | no | no |
| searches while the data changes | no | - | no | - | no | - | yes | no | no | yes | no | no |
| undo a transaction | yes | - | no | - | no | - | - | - | - | - | no | no |
| lost writes after a killed process | partly | - | partly | - | partly | - | partly | partly | partly | partly | partly | yes |
| speed and disk use after many changes | no | - | no | - | no | - | partly | no | no | no | no | yes |
| first read after a restart | no | yes | no | no | no | no | no | no | no | no | no | yes |
| answers checked | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| data larger than memory | no | no | no | no | no | no | no | no | no | no | no | no |
| more cores, same work | no | no | no | no | no | no | no | no | no | no | no | no |
| backup and restore | no | no | no | no | no | no | no | no | no | no | no | no |
| change the schema of a full database | no | no | no | no | no | no | no | no | no | no | no | no |
| many small databases on one server | no | no | no | no | no | no | no | no | no | no | no | no |

## Not tested, or only in part

| Work | Where it is missing | Plan |
|---|---|---|
| several clients at once: ArcadeDB only in the separate vector crash study (Study B) | vector | [#1065](https://github.com/humemai/mmdbbench/issues/1065) |
| several clients at once | table OLAP, document OLAP, graph OLTP, graph OLAP, time series, cross-model, lifecycle | [#1065](https://github.com/humemai/mmdbbench/issues/1065) |
| searches while the data changes | text search | none |
| searches while the data changes | table OLTP, document OLTP, graph OLTP | none |
| searches while the data changes | time series, cross-model, lifecycle | none |
| undo a transaction | document OLTP, graph OLTP, cross-model, lifecycle | none |
| lost writes after a killed process: only in the lifecycle lane and the durability audit | table OLTP, document OLTP, graph OLTP, text search, time series, key-value, cross-model | none |
| lost writes after a killed process: ArcadeDB only, in a study of its own (`experiments/vector_crash`), not in the pass: #107 | vector | none |
| speed and disk use after many changes: search speed and accuracy after 25,000 changes; the long test is not built | vector | [#895](https://github.com/humemai/mmdbbench/issues/895) |
| speed and disk use after many changes | text search | none |
| speed and disk use after many changes | table OLTP, document OLTP, graph OLTP, time series, key-value, cross-model | none |
| first read after a restart | table OLTP, document OLTP, document OLAP, graph OLTP, graph OLAP, vector, text search, time series, key-value, cross-model | none |
| data larger than memory: the large size is about ten times the small one and still fits in 64 GB | everywhere | [#174](https://github.com/humemai/mmdbbench/issues/174) |
| more cores, same work | everywhere | none |
| backup and restore | everywhere | none |
| change the schema of a full database | everywhere | none |
| many small databases on one server | everywhere | none |

## Does not apply

| Work | Where | Why |
|---|---|---|
| add | table OLAP, document OLAP, graph OLAP | the analytical lanes only read; their writes are in the OLTP lane of the model |
| change | time series | measurements are added and never changed |
| change | table OLAP, document OLAP, graph OLAP | the analytical lanes only read; their writes are in the OLTP lane of the model |
| delete | time series | TSBS has no delete |
| delete | key-value | YCSB has no delete |
| delete | table OLAP, document OLAP, graph OLAP | the analytical lanes only read; their writes are in the OLTP lane of the model |
| search with a filter, or within one user | key-value | a key-value read is by key |
| searches while the data changes | table OLAP, document OLAP, graph OLAP | the analytical lanes only read; their writes are in the OLTP lane of the model |
| undo a transaction | vector, text search, time series, key-value | single writes only |
| undo a transaction | table OLAP, document OLAP, graph OLAP | the analytical lanes only read; their writes are in the OLTP lane of the model |
| lost writes after a killed process | table OLAP, document OLAP, graph OLAP | the analytical lanes only read; their writes are in the OLTP lane of the model |
| speed and disk use after many changes | table OLAP, document OLAP, graph OLAP | the analytical lanes only read; their writes are in the OLTP lane of the model |
