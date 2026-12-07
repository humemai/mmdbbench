# verify-10707-20261028

Verification of ArcadeData/arcadedb#10707 (fixed by #10812): a stopped embedded server must not reopen or create a database from a late thread; one CHECK line per expectation, exit 1 on any FAIL, run on JDK 21 and 25 by `run.sh`.

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; correctness check: the verdict does not depend on JVM flags.
