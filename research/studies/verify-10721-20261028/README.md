# verify-10721-20261028

Verification of ArcadeData/arcadedb#10721 (fixed by #10798): SQL checks positional values against the `?` placeholders before running; one CHECK line per expectation, exit 1 on any FAIL, run on JDK 21 and 25 by `run.sh`.

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; correctness check: the verdict does not depend on JVM flags.
