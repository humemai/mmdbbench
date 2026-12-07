**Verified on the merge commit `14ce29fb67` of #10303: fixed.** CI-built jars, embedded, eclipse-temurin 25 (`-XX:+UseCompactObjectHeaders`) and 21.

- `EdgeListCrossDelete.java` from this issue, seeds 1 to 40: 0 runs with a wrong edge list on JDK 25 and 0 on JDK 21 (main before the fix: 4 and 1).
- The same workload at 40 vertices with vertex updates and a Graph Analytical View, both update modes: 0 of 180 runs with an adjacency problem. The view came up short of the records in 8 of them, which is #10305, not this issue.
