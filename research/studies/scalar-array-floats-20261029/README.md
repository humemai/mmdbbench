# scalar-array-floats-20261029

Checks whether the engine accepts a scalar for an `ARRAY_OF_FLOATS` property and what an `LSM_VECTOR` index does with such a row (OPEN-ITEMS #84 follow-up); prints RESULT lines, no assertions.

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; correctness check: the verdict does not depend on JVM flags.
