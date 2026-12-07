# verify-10894-20261029

Verification of ArcadeData/arcadedb PR #10894 (Cypher CREATE VECTOR INDEX options): six claims of the PR body checked on the PR head and on main, no timings; see `run.sh`.

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; correctness check: the verdict does not depend on JVM flags.
