# Crash probe, PR 11521 head vs merge base

Pass rule (fixed before any run, README.md):
 1. per schema write after the first of an open, the schema-file flushes (fsync of schema.prev.json + schema.json + the directory) are 2 on the head and 3 on the base, in every strace run (both JDKs);
 2. on the head the first schema write of a REOPENED database flushes the copy as before (3), the writes after it 2;
 3. every kill of the crash probe on the head ends in a complete reopen (open ok, CHECK DATABASE without error, completed statements present, no fallback to schema.prev.json): 100 percent, and the same for the base;
 4. after a simulated power failure of the copy (emptied, zero-filled, cut in half, deleted) the head rebuilds a whole schema.prev.json at the reopen (100 percent);
 5. timings are reported with their spread (median, and min to max over the JVMs, per JVM pair head/base), never compared by eye.

A kill -9 leaves the page cache intact, so a process kill alone cannot tear a file; the `-pl` modes damage schema.prev.json of a copy of the killed database (length 0, zeros, half, deleted) before the reopen, which is the state a power failure can leave an unflushed copy in.

`complete` = open ok, completed statements present (schemaVersion and signature), CHECK DATABASE without an error field, no fallback to schema.prev.json.

## Reopen after the kill

| JDK | arm | mode | runs | killed | complete | not complete | copy after the kill (whole/empty/torn/missing) | copy after reopen | copy after clean close |
|---|---|---|---|---|---|---|---|---|---|
| jdk25 | base | control | 1 | 0 | 1 | 0 | {'whole': 1} | {'whole': 1} | {'whole': 1} |
| jdk25 | base | fsyncK | 41 | 41 | 41 | 0 | {'whole': 41} | {'whole': 41} | {'whole': 41} |
| jdk25 | base | barrier | 20 | 20 | 20 | 0 | {'whole': 20} | {'whole': 20} | {'whole': 20} |
| jdk25 | base | close | 20 | 12 | 20 | 0 | {'whole': 20} | {'whole': 20} | {'whole': 20} |
| jdk25 | base | barrier-pl | 20 | 20 | 20 | 0 | {'empty': 5, 'torn': 10, 'missing': 5} | {'empty': 5, 'torn': 10, 'missing': 5} | {'empty': 5, 'torn': 10, 'missing': 5} |
| jdk25 | base | close-pl | 20 | 12 | 20 | 0 | {'empty': 5, 'torn': 10, 'missing': 5} | {'empty': 5, 'torn': 10, 'missing': 5} | {'empty': 5, 'torn': 10, 'missing': 5} |
| jdk25 | head | control | 1 | 0 | 1 | 0 | {'whole': 1} | {'whole': 1} | {'whole': 1} |
| jdk25 | head | fsyncK | 34 | 34 | 34 | 0 | {'whole': 34} | {'whole': 34} | {'whole': 34} |
| jdk25 | head | barrier | 20 | 20 | 20 | 0 | {'whole': 20} | {'whole': 20} | {'whole': 20} |
| jdk25 | head | close | 20 | 16 | 20 | 0 | {'whole': 20} | {'whole': 20} | {'whole': 20} |
| jdk25 | head | barrier-pl | 20 | 20 | 20 | 0 | {'empty': 5, 'torn': 10, 'missing': 5} | {'whole': 20} | {'whole': 20} |
| jdk25 | head | close-pl | 20 | 16 | 20 | 0 | {'empty': 5, 'torn': 10, 'missing': 5} | {'empty': 1, 'torn': 3, 'whole': 13, 'missing': 3} | {'empty': 1, 'torn': 3, 'whole': 13, 'missing': 3} |
| jdk21 | base | control | 1 | 0 | 1 | 0 | {'whole': 1} | {'whole': 1} | {'whole': 1} |
| jdk21 | base | fsyncK | 14 | 14 | 14 | 0 | {'whole': 14} | {'whole': 14} | {'whole': 14} |
| jdk21 | base | barrier | 20 | 20 | 20 | 0 | {'whole': 20} | {'whole': 20} | {'whole': 20} |
| jdk21 | base | close | 20 | 17 | 20 | 0 | {'whole': 20} | {'whole': 20} | {'whole': 20} |
| jdk21 | base | barrier-pl | 20 | 20 | 20 | 0 | {'empty': 5, 'torn': 10, 'missing': 5} | {'empty': 5, 'torn': 10, 'missing': 5} | {'empty': 5, 'torn': 10, 'missing': 5} |
| jdk21 | base | close-pl | 20 | 17 | 20 | 0 | {'empty': 5, 'torn': 10, 'missing': 5} | {'empty': 5, 'torn': 10, 'missing': 5} | {'empty': 5, 'torn': 10, 'missing': 5} |
| jdk21 | head | control | 1 | 0 | 1 | 0 | {'whole': 1} | {'whole': 1} | {'whole': 1} |
| jdk21 | head | fsyncK | 12 | 12 | 12 | 0 | {'whole': 12} | {'whole': 12} | {'whole': 12} |
| jdk21 | head | barrier | 20 | 20 | 20 | 0 | {'whole': 20} | {'whole': 20} | {'whole': 20} |
| jdk21 | head | close | 20 | 10 | 20 | 0 | {'whole': 20} | {'whole': 20} | {'whole': 20} |
| jdk21 | head | barrier-pl | 20 | 20 | 20 | 0 | {'empty': 5, 'torn': 10, 'missing': 5} | {'whole': 20} | {'whole': 20} |
| jdk21 | head | close-pl | 20 | 10 | 20 | 0 | {'empty': 5, 'torn': 10, 'missing': 5} | {'empty': 3, 'torn': 5, 'missing': 3, 'whole': 9} | {'empty': 3, 'torn': 5, 'missing': 3, 'whole': 9} |

## Where the fsyncK kills landed (phase of the last line the burst printed) and which file's flush it was

| JDK | arm | phase | kills | complete | kill target of the last fsync (counts) |
|---|---|---|---|---|---|
| jdk25 | base | close | 11 of 11 | 11 | {'B_0_out_edges.10.65536.v0.bucket': 1, 'A_0_399736985276194.8.262144.v1.numtidx': 1, 'B_0_399739502400121.13.262144.v1.numtidx': 1, 'A_0_in_edges.6.65536.v0.bucket': 1, 'B_0_in_edges.11.65536.v0.bucket': 2, 'B_0.9.65536.v0.bucket': 1, 'B_0_399751430539840.12.262144.v1.umtidx': 1, 'A_0_399753695517123.7.262144.v1.umtidx': 1, 'B_0_399756265952945.13.262144.v1.numtidx': 1, 'run': 1} |
| jdk25 | base | in-stmt-N | 30 of 30 | 30 | {'schema.prev.json': 10, 'schema.json': 10, 'run': 10} |
| jdk25 | head | close | 13 of 13 | 13 | {'B_0_out_edges.10.65536.v0.bucket': 1, 'A_0_399528256251503.7.262144.v1.umtidx': 1, 'A_0_out_edges.5.65536.v0.bucket': 3, 'A_0.4.65536.v0.bucket': 1, 'B_0_in_edges.11.65536.v0.bucket': 1, 'B_0.9.65536.v0.bucket': 2, 'A_0_399545207137408.7.262144.v1.umtidx': 1, 'run': 2, 'schema.prev.json': 1} |
| jdk25 | head | in-stmt-N | 21 of 21 | 21 | {'schema.prev.json': 1, 'schema.json': 10, 'run': 10} |
| jdk21 | base | close | 4 of 4 | 4 | {'B_0_out_edges.10.65536.v0.bucket': 1, 'A_0_in_edges.6.65536.v0.bucket': 1, 'A_0.4.65536.v0.bucket': 1, 'B_0_400053223407301.13.262144.v1.numtidx': 1} |
| jdk21 | base | in-stmt-N | 10 of 10 | 10 | {'schema.prev.json': 10} |
| jdk21 | head | close | 5 of 5 | 5 | {'B_0_out_edges.10.65536.v0.bucket': 1, 'A_0_out_edges.5.65536.v0.bucket': 1, 'B_0_in_edges.11.65536.v0.bucket': 1, 'B_0.9.65536.v0.bucket': 1, 'run': 1} |
| jdk21 | head | in-stmt-N | 7 of 7 | 7 | {'schema.prev.json': 1, 'schema.json': 3, 'run': 3} |

## Open of a big schema (ms; median, min to max)

| JDK | arm | schema.json bytes | open after clean close | open after kill -9 (recovery) | runs | rebuilt-copy warning in the crash opens |
|---|---|---|---|---|---|---|
| jdk25 | base | 3940389 | 556.3 (537.4 to 605.4) | 629.7 (589.1 to 667.8) | 5 / 5 | 0 |
| jdk25 | head | 3940389 | 580.6 (550.2 to 616.6) | 718.5 (702.6 to 754.4) | 5 / 5 | 0 |
| jdk21 | base | 3940389 | 612.1 (584.4 to 640.8) | 667.0 (655.7 to 698.2) | 5 / 5 | 0 |
| jdk21 | head | 3940389 | 620.7 (585.5 to 654.3) | 735.3 (731.1 to 748.8) | 5 / 5 | 0 |

## Crash rule (3 and 4 of the pass rule)

- base jdk25: PASS
- head jdk25: FAIL close-pl: the copy was not rebuilt whole at the reopen
- base jdk21: PASS
- head jdk21: FAIL close-pl: the copy was not rebuilt whole at the reopen
