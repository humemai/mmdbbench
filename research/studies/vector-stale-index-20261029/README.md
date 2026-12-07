# vector-stale-index-20261029

Checks what an index object obtained before SQL `REBUILD INDEX` does afterwards (answers with 0 rows or throws), for `LSM_VECTOR` and `LSM_TREE`; correctness only, no timings.

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; correctness check: the verdict does not depend on JVM flags.
