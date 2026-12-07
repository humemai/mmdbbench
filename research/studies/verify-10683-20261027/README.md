# verify-10683-20261027

Verification of ArcadeData/arcadedb#10683 (fixed by #10716): openCypher CREATE and MERGE with a dynamic label give the node that label; one CHECK line per expectation, exit 1 on any FAIL, run on JDK 21 and 25 by `run.sh`.

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; correctness check: the verdict does not depend on JVM flags.
