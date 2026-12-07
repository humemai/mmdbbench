# search-10783-20261028

Runs ArcadeData/arcadedb PR #10783 (Cypher 25 `SEARCH`) at scale, untimed: rows returned and recall@10 per query shape and selectivity; the p50 ms column is information only.

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; recall, row counts and byte sizes do not depend on JVM flags; its ms figures are information only.
