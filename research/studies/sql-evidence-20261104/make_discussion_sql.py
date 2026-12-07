#!/usr/bin/env python3
"""make_discussion_sql.py (2026-11-05): the ArcadeData/arcadedb Discussion text on a standard SQL core, every measured number read from the
result files (score.py table in score-1.log, scored.jsonl, the two tool matrices, portability.md), never typed. Prints markdown on stdout."""
import collections
import json
import re

R = "$BUILD_SCRATCH/sql-evidence"
COMMIT = "ce4ed5e9327f"
TREE = f"https://github.com/humemai/arcadedb-embedded-python/tree/{COMMIT}/benchmarks/experiments/sql-evidence"

# 1. score.py table: model | arm | category | n | parse ok | exec ok | correct (95% Wilson) | questions | pass@3
score = {}
for ln in open(f"{R}/score-1.log"):
    m = re.match(r"^\| (claude-[\w-]+) \| (\w+) \| (\w+) \| (\d+) \| (\d+)% \| (\d+)% \| (\d+)/(\d+) = ([\d.]+)% \[([\d.]+), ([\d.]+)\] \|", ln)
    if m:
        score[(m.group(1), m.group(2), m.group(3))] = {"parse": m.group(5), "pct": m.group(9), "lo": m.group(10), "hi": m.group(11), "k": m.group(7), "n": m.group(8)}
MODELS = ("claude-sonnet-5-5", "claude-haiku-5-5")
MNAME = {"claude-sonnet-5-5": "Sonnet 5.5", "claude-haiku-5-5": "Haiku 5.5"}
ARMS = (("sql", "ANSI SQL (run on DuckDB)"), ("cypher", "Cypher (ArcadeDB)"), ("arcadedb_sql", "ArcadeDB SQL (ArcadeDB)"),
        ("arcadedb_sql_docs", "ArcadeDB SQL with a one-page reference card"), ("pgq", "SQL/PGQ (DuckDB with DuckPGQ)"))
CATS = (("single", "one type"), ("join", "one join"), ("multi_join", "several joins"), ("graph", "graph pattern"))
cell = lambda m, a, c="all": "{pct}% [{lo}, {hi}]".format(**score[(m, a, c)])

# 2. answers that are not a single query (prose and/or several fenced blocks)
hedge = collections.Counter(); tot = collections.Counter()
for ln in open(f"{R}/score-1/scored.jsonl"):
    r = json.loads(ln); q = (r.get("query") or "").strip(); k = (r["model"], r["arm"]); tot[k] += 1
    f = q.count("```")
    if f and (f > 2 or not q.startswith("```") or not q.endswith("```")):
        hedge[k] += 1

# 3. tool matrices
def matrix(p):
    t, steps = collections.defaultdict(dict), []
    for ln in open(p):
        if ln.strip():
            r = json.loads(ln); t[r["client"]][r["step"]] = r["ok"]
            if r["step"] not in steps:
                steps.append(r["step"])
    return t, steps
m1, steps = matrix(f"{R}/matrix-1/matrix.jsonl")
m2, _ = matrix(f"{R}/matrix-snap/matrix.jsonl")
STEP = {"connect": "connect", "list_tables": "list tables", "list_columns": "list columns", "select": "SELECT", "select_param": "parameter", "join": "JOIN", "group_by": "GROUP BY"}
sym = lambda ok: "yes" if ok else "**no**"

# 4. portability (all models, all)
port = None
for ln in open(f"{R}/portability/portability.md"):
    m = re.match(r"^\| all models \| all \| (\d+) \| (\d+)/(\d+) = ([\d.]+)% \[([\d.]+), ([\d.]+)\] \| (\d+)/(\d+) = ([\d.]+)% \[([\d.]+), ([\d.]+)\] \|", ln)
    if m:
        port = m.groups()
assert port and score and m1 and m2

o = []
o.append("We ran two small experiments on a question for after 26.11.1, not for this release: should ArcadeDB's SQL get a standard core (ANSI joins and a real catalog) next to Cypher? "
         "More and more databases are created and queried by AI agents (Databricks reported that [over 80% of the databases provisioned on Neon are created by AI agents](https://www.databricks.com/blog/databricks-neon)), "
         "and agents, like BI tools and drivers, speak standard SQL and Cypher. We wanted numbers on what that means for ArcadeDB, not opinions.")
o.append("")
o.append(f"Everything is reproducible from one commit: [harness, pre-registered rules and scripts]({TREE}). The rules were written before any run; nothing below was tuned after seeing results.")
o.append("")
o.append("## 1. Which query languages LLMs write correctly")
o.append("")
o.append("40 questions over a slice of the LDBC social network (SF1: 9,892 persons, 180,623 friendships, forums, tags and places), ten each of: one type, one join, several joins, and a graph pattern. "
         "Each question was asked in five languages, zero-shot, schema plus question, \"answer with the query only\". Claude Sonnet 5.5 and Claude Haiku 5.5, three samples each, 1,200 generations. "
         "Every generated query was executed and its result compared with a reference answer that was itself checked on every engine. ArcadeDB 26.10.2 (latest stable); DuckDB 1.5.6 stands in for an ANSI SQL engine.")
o.append("")
o.append("Correct answers (95% Wilson interval):")
o.append("")
o.append("| language | " + " | ".join(MNAME[m] for m in MODELS) + " |")
o.append("|---|" + "---|" * len(MODELS))
for a, lab in ARMS:
    o.append(f"| {lab} | " + " | ".join(cell(m, a) for m in MODELS) + " |")
o.append("")
o.append("Where ArcadeDB SQL loses its answers, by question group:")
o.append("")
o.append("| ArcadeDB SQL | " + " | ".join(lab for _, lab in CATS) + " |")
o.append("|---|" + "---|" * len(CATS))
for m in MODELS:
    for a, suffix in (("arcadedb_sql", ""), ("arcadedb_sql_docs", " with the card")):
        o.append(f"| {MNAME[m]}{suffix} | " + " | ".join(cell(m, a, c) for c, _ in CATS) + " |")
o.append("")
o.append(f"The reference card answers the \"agents can read the docs\" objection only in part: it lifts Haiku from {score[(MODELS[1], 'arcadedb_sql', 'all')]['pct']}% to {score[(MODELS[1], 'arcadedb_sql_docs', 'all')]['pct']}%, close to standard SQL, and Sonnet from {score[(MODELS[0], 'arcadedb_sql', 'all')]['pct']}% to {score[(MODELS[0], 'arcadedb_sql_docs', 'all')]['pct']}%, and it has to be in every prompt.")
o.append("")
hs = MODELS[0]
o.append(f"An observation the rules did not score, but worth reporting: on languages it is unsure of, Sonnet stops following \"query only\" and answers with prose and several candidate queries, often saying it is not sure the syntax is valid. "
         f"Answers that are not a single query: ANSI SQL {hedge[(hs, 'sql')]}/{tot[(hs, 'sql')]}, Cypher {hedge[(hs, 'cypher')]}/{tot[(hs, 'cypher')]}, "
         f"ArcadeDB SQL {hedge[(hs, 'arcadedb_sql')]}/{tot[(hs, 'arcadedb_sql')]}, ArcadeDB SQL with the card {hedge[(hs, 'arcadedb_sql_docs')]}/{tot[(hs, 'arcadedb_sql_docs')]}, SQL/PGQ {hedge[(hs, 'pgq')]}/{tot[(hs, 'pgq')]}. "
         "Those count as failures (the extraction rule takes one query), which is largely why Sonnet scores below Haiku on ArcadeDB SQL; Haiku answers with a single query nearly always, right or wrong.")
o.append("")
o.append(f"The standard SQL the models write is portable: of the {port[0]} answers correct on DuckDB, {port[1]}/{port[2]} = {port[3]}% [{port[4]}, {port[5]}] are also correct unchanged on PostgreSQL 18 and {port[6]}/{port[7]} = {port[8]}% [{port[9]}, {port[10]}] on SQLite. "
         "So the result is about standard SQL, not about DuckDB's dialect.")
o.append("")
o.append("## 2. What Postgres-wire tools can do today")
o.append("")
o.append("Six common clients against the Postgres wire, each step a pass or fail. Each cell reads 26.10.2 / the 26.11.1 snapshot (which has the catalog fixes made after #10228):")
o.append("")
o.append("| client | " + " | ".join(STEP[s] for s in steps) + " |")
o.append("|---|" + "---|" * len(steps))
for c in m1:
    o.append(f"| {c} | " + " | ".join(f"{sym(m1[c].get(s))} / {sym(m2.get(c, {}).get(s))}" for s in steps) + " |")
o.append("")
o.append("What fails, from the server's errors: every JOIN (\"mismatched input 'JOIN'\"); the catalog queries psycopg, Grafana and Metabase send return no tables (psql's `\\dt` works on the snapshot); "
         "SQLAlchemy's `LIMIT $1::INTEGER` is a parse error on 26.10.2 and its reflection query is refused on the snapshot (\"This catalog query has a shape this server does not support\"); Grafana's health check `-- ping` is rejected as an empty statement. "
         "The catalog emulation improves release by release, but every client sends its own catalog queries, and every client's JOIN fails.")
o.append("")
o.append("## 3. What others do, and the counterpoints")
o.append("")
o.append("- Document and multi-model databases keep a join: [Couchbase SQL++](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/join.html), [CrateDB](https://cratedb.com/docs/crate/reference/en/latest/general/dql/joins.html), MongoDB's [`$lookup`](https://www.mongodb.com/docs/manual/reference/operator/aggregation/lookup/), [ArangoDB AQL](https://docs.arango.ai/arangodb/stable/aql/examples-and-query-patterns/joins/), [SurrealQL](https://surrealdb.com/docs/surrealql/statements/select).")
o.append("- Graph querying converges on Cypher-style patterns: Neo4j's [GQL conformance](https://neo4j.com/docs/cypher-manual/current/appendix/gql-conformance/), Oracle's [SQL/PGQ](https://blogs.oracle.com/database/property-graphs-in-oracle-database-23ai-the-sql-pgq-standard), [DuckPGQ](https://duckpgq.org/). Our numbers say SQL/PGQ is the hardest of the five for LLMs today, and DuckPGQ segfaulted on one correct reference query at this size.")
o.append("- Counterpoints we take seriously: the guidance in #4472 is Cypher for traversals and SQL mainly for OrientDB users, and the data above agrees on the graph side. OrientDB decided against joins ([orientdb#7888](https://github.com/orientechnologies/orientdb/issues/7888)). We found no issue here that asks for JOIN directly; the demand shows up through tools (#10228, #6888) and agents.")
o.append("")
o.append("## 4. A suggestion, for after 26.11.1")
o.append("")
o.append("1. Keep Cypher as the graph language, moving toward GQL. Nothing to change there.")
o.append("2. Add a standard core to ArcadeDB SQL for document types: `INNER` and `LEFT JOIN` on equality using indexes, standard casts (`::` and `CAST`), empty and comment-only statements, and catalog queries (`pg_catalog`, `information_schema`) answered by the engine over its schema instead of shape by shape. The existing dialect stays as it is.")
o.append("3. Leave SQL/PGQ for later.")
o.append("")
o.append("The 40 questions and the tool matrix could become acceptance tests: the matrix runs against a snapshot in a few minutes and shows which clients a change unblocks. We are happy to help: turn them into a CI job, test branches, or send PRs for parts of the core where that is useful to you.")
o.append("")
o.append("Limits: one schema; Claude models only; DuckDB stands in for an ANSI core ArcadeDB does not have yet; the LLM figures use ArcadeDB 26.10.2.")
print("\n".join(o))
