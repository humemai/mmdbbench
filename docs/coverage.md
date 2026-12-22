# What is tested, and what is not

Each column is a part of the benchmark, each row a kind of work that people expect of a database. A dash means that the work does not apply. This page is made from [`coverage.tsv`](https://github.com/humemai/mmdbbench/blob/main/experiments/coverage.tsv), which names the file behind every yes; a check in CI keeps the two the same.

| | table OLTP | table OLAP | document OLTP | document OLAP | graph OLTP | graph OLAP | vector | text search | time series | key-value | cross-model | lifecycle |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| load all data | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| add | yes | - | yes | - | no | - | no | yes | yes | yes | yes | yes |
| read with the queries of the model | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| change | yes | - | yes | - | no | - | no | no | - | yes | yes | yes |
| delete | yes | - | yes | - | no | - | no | no | - | - | yes | yes |
| search with a filter, or within one user | yes | yes | yes | yes | yes | yes | no | yes | yes | - | yes | yes |
| several clients at once | no | - | no | - | no | - | no | no | no | yes | no | no |
| searches while the data changes | no | - | no | - | no | - | no | no | no | yes | no | no |
| undo a transaction | yes | - | no | - | no | - | - | - | - | - | no | no |
| lost writes after a killed process | partly | - | partly | - | partly | - | no | partly | partly | partly | partly | yes |
| speed and disk use after many changes | no | - | no | - | no | - | no | no | no | no | no | yes |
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
| add | graph OLTP | [#896](https://github.com/humemai/mmdbbench/issues/896) |
| add | vector | [#895](https://github.com/humemai/mmdbbench/issues/895) |
| change | graph OLTP | [#896](https://github.com/humemai/mmdbbench/issues/896) |
| change | vector | [#895](https://github.com/humemai/mmdbbench/issues/895) |
| change | text search | [#897](https://github.com/humemai/mmdbbench/issues/897) |
| delete | graph OLTP | [#896](https://github.com/humemai/mmdbbench/issues/896) |
| delete | vector | [#895](https://github.com/humemai/mmdbbench/issues/895) |
| delete | text search | [#897](https://github.com/humemai/mmdbbench/issues/897) |
| search with a filter, or within one user | vector | [#899](https://github.com/humemai/mmdbbench/issues/899) |
| several clients at once | table OLTP, document OLTP, graph OLTP, vector, text search, time series, cross-model, lifecycle | [#898](https://github.com/humemai/mmdbbench/issues/898) |
| searches while the data changes | vector | [#895](https://github.com/humemai/mmdbbench/issues/895) |
| searches while the data changes | text search | [#897](https://github.com/humemai/mmdbbench/issues/897) |
| searches while the data changes | table OLTP, document OLTP, graph OLTP | [#898](https://github.com/humemai/mmdbbench/issues/898) |
| searches while the data changes | time series, cross-model, lifecycle | none |
| undo a transaction | document OLTP, graph OLTP, cross-model, lifecycle | none |
| lost writes after a killed process: only in the lifecycle lane and the durability audit | table OLTP, document OLTP, graph OLTP, text search, time series, key-value, cross-model | none |
| lost writes after a killed process | vector | [#107](https://github.com/humemai/mmdbbench/issues/107) |
| speed and disk use after many changes | vector | [#895](https://github.com/humemai/mmdbbench/issues/895) |
| speed and disk use after many changes | text search | [#897](https://github.com/humemai/mmdbbench/issues/897) |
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
| several clients at once | table OLAP, document OLAP, graph OLAP | one analytical query at a time uses all cores of the run |
| searches while the data changes | table OLAP, document OLAP, graph OLAP | the analytical lanes only read; their writes are in the OLTP lane of the model |
| undo a transaction | vector, text search, time series, key-value | single writes only |
| undo a transaction | table OLAP, document OLAP, graph OLAP | the analytical lanes only read; their writes are in the OLTP lane of the model |
| lost writes after a killed process | table OLAP, document OLAP, graph OLAP | the analytical lanes only read; their writes are in the OLTP lane of the model |
| speed and disk use after many changes | table OLAP, document OLAP, graph OLAP | the analytical lanes only read; their writes are in the OLTP lane of the model |
