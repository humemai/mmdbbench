"""The lanes of the MMDBBench page: what each one measures, said once, in the order the page shows them (docs/next-design.md, section 2).

A lane is a shape of data plus a kind of workload. Lanes are never ranked against each other. NO NUMBER IS TYPED HERE: the sentences say what a lane
measures; every figure on the page comes from a run's payload (page_build.py).
"""

from __future__ import annotations

LANES: list[dict] = [
    {
        "slug": "table-oltp",
        "title": "Table OLTP",
        "measures": "Point lookups, inserts, updates, deletes, and small transactions on relational tables, with one client and with several at the same time. Latency and throughput.",
        "data": "TPC-H tables and TPC-C with 10 warehouses",
        "queries": "short operations of this benchmark on the TPC-H tables, the TPC-H refresh functions, and the five TPC-C transactions (not TPC results)",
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
        "measures": "Read by key, insert, partial update of a nested value, upsert, replace, update by filter, and delete on documents, with one client and with eight at the same time. Latency and throughput.",
        "data": "OpenAlex works, a seeded subset",
        "queries": "D01 to D07, D20, and D21 of the next design",
    },
    {
        "slug": "document-olap",
        "title": "Document OLAP",
        "measures": "Filtered scans, ranges, nested and array filters, unnesting, a join, distinct counts, group and aggregate over documents. Time to answer.",
        "data": "OpenAlex works, a seeded subset",
        "queries": "D08 to D19 of the next design",
    },
    {
        "slug": "graph-oltp",
        "title": "Graph OLTP",
        "measures": "Neighbours, short paths, and reachability on a social network graph, and adding, changing, and deleting people, messages, and friendships. Latency.",
        "data": "LDBC Social Network Benchmark",
        "queries": "G01 to G05 and G10 to G14 of this benchmark, and LDBC SNB Interactive v1, whole; not LDBC results",
    },
    {
        "slug": "graph-olap",
        "title": "Graph OLAP",
        "measures": "Triangles, two-hop paths, and grouped counts over the whole graph. Time to answer.",
        "data": "LDBC Social Network Benchmark",
        "queries": "G06 to G09 of this benchmark, LSQB, and BI1 to BI20 of LDBC SNB BI on its first snapshot, without the daily updates; not LDBC results",
    },
    {
        "slug": "vector",
        "title": "Vector",
        "measures": "Nearest-neighbour search over a whole collection, within one user, and with a filter, and searches while vectors are added, changed, and deleted. Recall is printed beside every latency, because an index can be made fast by returning worse answers.",
        "data": "Caselaw embeddings and SIFT",
        "queries": "logical vector queries, recall against an exact answer",
    },
    {
        "slug": "text-search",
        "title": "Text search",
        "measures": "BM25 retrieval, Boolean classes, and hybrid search, and adding, changing, and deleting documents. Relevance and latency.",
        "data": "BEIR NQ",
        "queries": "the BEIR queries and classes from search benchmarks",
    },
    {
        "slug": "time-series",
        "title": "Time series",
        "measures": "Loading host metrics, the queries a monitoring stack asks over them, and new readings added in small steps. Time to answer.",
        "data": "TSBS devops",
        "queries": "the TSBS devops query types, whole, and appends of the next time steps",
    },
    {
        "slug": "key-value",
        "title": "Key-value",
        "measures": "Point get, update, insert, and short scan, with one client and with eight at the same time. Latency and throughput.",
        "data": "YCSB records",
        "queries": "YCSB workloads A to F",
    },
    {
        "slug": "cross-model",
        "title": "Cross-model",
        "measures": "One operation across a vector, a graph edge and a record, with and without a transaction, and what survives a crash mid-operation.",
        "data": "Caselaw vectors with the CourtListener citation map",
        "queries": "CM01 to CM12 of this benchmark (there is no CM05); the recall of CM12 is at 100 neighbours, of the others at 10",
    },
    {
        "slug": "lifecycle",
        "title": "Lifecycle",
        "measures": "Growth with updates and deletes, maintenance, a clean restart, and recovery after a kill.",
        "data": "Caselaw vectors with attributes",
        "queries": "a designed mix of steps",
    },
]
