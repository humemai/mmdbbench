# Light literature check: is a DBBench paper novel? (2026-10-20, six web searches, not exhaustive)

REMOVE WHEN: the user decides about a DBBench paper (then fold the useful part into that draft's related work).

Closest academic work, all narrower than DBBench:
- UniBench (Zhang, Lu, Xu, Chen; Distributed and Parallel Databases 2019, "Holistic Evaluation in Multi-Model Databases Benchmarking"): one social-commerce mixed model (JSON, XML, key-value, tabular, graph; RDF in 2.0); ArangoDB, OrientDB, AgensGraph, Spark SQL. https://link.springer.com/article/10.1007/s10619-019-07279-6
- M2Bench (Kim, Koo, Enkhbat, Kim, Kim, Moon; PVLDB 16(4), 747-759): relational, document, property graph, array; each task spans at least two models; polyglot vs multi-model systems. https://www.vldb.org/pvldb/vol16/p747-moon.pdf
- MMSBench-Net (Basel, 2023): relational, document, graph; Polypheny vs SurrealDB. https://dbis.cs.unibas.ch/publications/2023/mmsbench-net-GvDB23
- Single-domain, recent: BigVectorBench (PVLDB 18, vectors with compound queries), VecBench (SIGMOD 2026, Experiments & Analysis, filtered vector search), GRBench (arXiv 2608.31027, graph-relational), SciTS (time series).
- Continuous public benchmarks, not papers: ClickBench (analytical, reproducible, versions benchmark, no paper found), vendor dashboards (SurrealDB 3.0's same-harness comparison, ArcadeDB's live LDBC dashboard), Zilliz's VDBBench.

Gap that looks open: no peer-reviewed benchmark found that puts vectors and time series next to graph, documents and tables, compares each lane's specialists with multi-model engines on one machine with equal caps, checks answers by digest, and keeps a versioned history with vendor corrections. Venue fit: PVLDB or SIGMOD Experiments & Analysis tracks; TPCTC as a lighter option. Risks for reviewers: independence (HumemAI builds on ArcadeDB), one machine, one operator.
