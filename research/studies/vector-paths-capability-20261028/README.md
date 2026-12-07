# vector-paths-capability-20261028

Probes vector capabilities that source reading does not settle: SQL `ALTER DATABASE` of a vector setting, SQL `REBUILD INDEX` on an `LSM_VECTOR` index, Cypher `CREATE VECTOR INDEX` in Neo4j syntax and `SHOW VECTOR INDEXES`; prints INFO or CHECK per step.

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; correctness check: the verdict does not depend on JVM flags.
