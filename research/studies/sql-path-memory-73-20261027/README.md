# sql-path-memory-73-20261027

OPEN-ITEMS #73: whether the SQL path of a vector search fills the page cache with the documents' fp32 embeddings, reporting page cache, heap after GC and VmRSS for NONE and INT8 through the Java API and SQL; untimed.

JVM flags: measured with default object headers, without `-XX:+UseCompactObjectHeaders`; 2026-10-27, the day the compact-headers rule was written; all arms ran with the same JVM flags, so ratios and directions hold; absolute heap after GC would be lower with -XX:+UseCompactObjectHeaders (caveat added 2026-11-02).
