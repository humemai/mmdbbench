# vector-plain-list-20261028

Checks whether a vector given as a `List<Double>` (what the Python bindings send for a plain list of floats) reaches an `LSM_VECTOR` index over an `ARRAY_OF_FLOATS` property, against a `float[]` control; untimed.

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; correctness check: the verdict does not depend on JVM flags.
