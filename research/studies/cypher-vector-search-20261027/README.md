# cypher-vector-search-20261027

Probes what ArcadeDB's openCypher does with Neo4j's vector syntax (`db.index.vector.queryNodes`, the Cypher 25 `SEARCH` clause, `CREATE VECTOR INDEX`); prints one CHECK or INFO line per case and does not exit nonzero on an unsupported feature.

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; correctness check: the verdict does not depend on JVM flags.
