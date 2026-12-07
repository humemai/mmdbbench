# vector-record-bytes-20261028

Measures how many bytes a 1536-d `ARRAY_OF_FLOATS` row takes on disk and how many rows fit a bucket page; untimed (bytes).

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; recall, row counts and byte sizes do not depend on JVM flags; its ms figures are information only.
