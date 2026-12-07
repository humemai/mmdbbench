# Lookup regression screen (2026-10-24)

**UNTIMED SCREEN, not a finding.** Nothing here is a timing claim; it only decides where to aim a timed ab.py bisect.

## Question
The regression-watch sweep (`../regression-sweep-d9faba8ca3-laptop-20261024/SUMMARY.md`, jdk25, B = d9faba8ca3 vs A = e5040d0339) found indexed point lookups slower: SQL p50 1.279 [1.196, 1.749], SQL total 1.178, Cypher total 1.148 (11 clean pairs, watch-lookup). Which commit between them makes the step? (The Cypher traversal regression is #10658: out of scope.)

## Method
- `WatchProbe.java` (copy of the sweep's probe), mode `lookup 200000`: 200000 vertices, UNIQUE index on id, 3000 lookups in SQL and openCypher.
- Jar sets already on disk, ordered by `git rev-list --topo-order --reverse e5040d0339..d9faba8ca3` (`shas.txt`). ad9ebddead (position 371) has no jar set and is not screened.
- Run on the host JRE 25 (`/usr/lib/jvm/java-25-openjdk-amd64`; compiled in the eclipse-temurin:25-jdk container, the host has no javac), `-Xmx2g -XX:+UseCompactObjectHeaders`, `taskset -c 14,15`, inside `tools/quiet_build.sh`. Same heap and sizes as the sweep's lookup unit. Differences from the sweep: host JDK instead of the temurin container, niced by quiet_build, no night lock, other jobs may share the laptop.
- Round 0 = smoke (1 run per sha, fails the script before the rounds if a sha gives no RESULT line). Then 5 rounds, each over all shas in topological order (round-robin, never all runs of one sha in a row). Round 0 is not used by the summary.
- The jar set of 564fcc964f also holds an ha-raft shaded jar (the others do not): it is left off the classpath (explicit jar list, `cpof` in screen.sh).
- Stops nonzero after 3 runs in a row without RESULT lines; stderr is kept unfiltered in `out/<sha>.<k>.stderr`.
- `summarize.py`: per sha the median of runs 1..5 for SQL p50/total and Cypher p50/total, ratio to e5040d0339, SQL p50 min-max as a spread hint. Written to `out/summary.txt` at the end of `screen.sh`.

## Use
Start (one job): `NEED_GB=4 JOB_MEM_GB=5 HEAVY_CPUS=14,15 setsid nohup bash .notes/bench/tools/quiet_build.sh bash <this folder>/screen.sh > <this folder>/out/screen.log 2>&1 < /dev/null &`. The last log line is `SCREEN-DONE rc=<n>`.
Re-summarize: `bash .notes/bench/tools/quiet_build.sh python3 <this folder>/summarize.py`.
A step between neighbours in `out/summary.txt` names the candidate commit range; confirm with a timed ab.py A/B on the two neighbours before calling anything a finding.
