"""The lanes of the MMDBBench page: what each one measures, said once, in the order the page shows them (docs/next-design.md, section 2).

A lane is a shape of data plus a kind of workload. Lanes are never ranked against each other. NO NUMBER IS TYPED HERE: the sentences say what a lane
measures; every figure on the page comes from a run's payload (page_build.py).
"""

from __future__ import annotations

LANES: list[dict] = [
    {
        "slug": "table-oltp",
        "title": "Table OLTP",
        "measures": "Point lookups, inserts, updates and small transactions on relational tables, with concurrent clients. Latency and throughput.",
        "data": "TPC-H tables and TPC-C",
        "queries": "TPC-C and the TPC-H refresh functions",
    },
    {
        "slug": "table-olap",
        "title": "Table OLAP",
        "measures": "Scans, aggregates and joins over relational tables. Time to answer.",
        "data": "TPC-H",
        "queries": "TPC-H Q1 to Q22, whole",
    },
    {
        "slug": "document-oltp",
        "title": "Document OLTP",
        "measures": "Read by key, insert, partial update of a nested value, upsert and delete on documents, with concurrent clients. Latency and throughput.",
        "data": "OpenAlex works, a seeded subset",
        "queries": "D01 to D07 of the next design",
    },
    {
        "slug": "document-olap",
        "title": "Document OLAP",
        "measures": "Filtered scans, ranges, nested and array filters, group and aggregate over documents. Time to answer.",
        "data": "OpenAlex works, a seeded subset",
        "queries": "D08 to D13 of the next design",
    },
    {
        "slug": "graph-oltp",
        "title": "Graph OLTP",
        "measures": "Point reads, short multi-hop reads and inserts on a social network graph, with concurrent clients. Latency and throughput.",
        "data": "LDBC Social Network Benchmark",
        "queries": "LDBC SNB Interactive, whole",
    },
    {
        "slug": "graph-olap",
        "title": "Graph OLAP",
        "measures": "Multi-hop and pattern queries over the whole graph. Time to answer.",
        "data": "LDBC Social Network Benchmark and LSQB",
        "queries": "LDBC SNB BI and LSQB, whole",
    },
    {
        "slug": "vector",
        "title": "Vector",
        "measures": "Nearest-neighbour search with recall printed beside every latency, because an index can be made fast by returning worse answers.",
        "data": "public embedding sets",
        "queries": "logical vector queries, recall against an exact answer",
    },
    {
        "slug": "text-search",
        "title": "Text search",
        "measures": "BM25 retrieval, Boolean classes and hybrid search. Relevance and latency.",
        "data": "BEIR",
        "queries": "the BEIR queries and classes from search benchmarks",
    },
    {
        "slug": "time-series",
        "title": "Time series",
        "measures": "Ingest rate and the queries a monitoring stack asks over host metrics. Time to answer.",
        "data": "TSBS devops",
        "queries": "the TSBS devops query types, whole",
    },
    {
        "slug": "key-value",
        "title": "Key-value",
        "measures": "Point get, update, insert, scan and read-modify-write. Latency and throughput.",
        "data": "YCSB records",
        "queries": "YCSB workloads A to F, whole",
    },
    {
        "slug": "cross-model",
        "title": "Cross-model",
        "measures": "One operation across a vector, a graph edge and a record, with and without a transaction, and what survives a crash mid-operation.",
        "data": "Semantic Scholar or Caselaw",
        "queries": "CM01 to CM09",
    },
    {
        "slug": "lifecycle",
        "title": "Lifecycle",
        "measures": "Opening and closing, process boundaries, restart, recovery after a kill, and what waiting for the disk costs.",
        "data": "Caselaw vectors with attributes",
        "queries": "a designed mix of steps",
    },
]
