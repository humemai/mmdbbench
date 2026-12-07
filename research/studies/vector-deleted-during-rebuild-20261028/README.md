# vector-deleted-during-rebuild-20261028

Checks whether an `LSM_VECTOR` search can return a deleted record while an async graph rebuild runs, counting deleted RIDs returned through the Java API and SQL; untimed.

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; correctness check: the verdict does not depend on JVM flags.
