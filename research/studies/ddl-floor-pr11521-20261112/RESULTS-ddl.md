# DDL floor, PR 11521 head vs merge base

Pass rule (fixed before any run, README.md):
 1. per schema write after the first of an open, the schema-file flushes (fsync of schema.prev.json + schema.json + the directory) are 2 on the head and 3 on the base, in every strace run (both JDKs);
 2. on the head the first schema write of a REOPENED database flushes the copy as before (3), the writes after it 2;
 3. every kill of the crash probe on the head ends in a complete reopen (open ok, CHECK DATABASE without error, completed statements present, no fallback to schema.prev.json): 100 percent, and the same for the base;
 4. after a simulated power failure of the copy (emptied, zero-filled, cut in half, deleted) the head rebuilds a whole schema.prev.json at the reopen (100 percent);
 5. timings are reported with their spread (median, and min to max over the JVMs, per JVM pair head/base), never compared by eye.

Timed runs per arm and JDK: base-jdk25: 5, head-jdk25: 5, base-jdk21: 5, head-jdk21: 5. ERR lines: 0

Arms (env.txt):
```
arm head: commit: 064dee386b70c1b9a4b87a3d5164bde7ff389d97
arm head engine jar sha256: bc2cf31eeefab3892cdefe4f30b7ff249d7f7bf51dfde0bbee6e4ea76f1d345d  $BUILD_SCRATCH/jars-064dee386b/arcadedb-lib/arcadedb-engine-26.12.1-SNAPSHOT.jar
arm head engine jar buildNumber: buildNumber = 064dee386b70c1b9a4b87a3d5164bde7ff389d97
arm base: commit: 77dc93d5b3ef595bca172b51274b4b0c3938ca37
arm base engine jar sha256: e970d5c141a7d506b4ab4a30897795c5047f6a1dbfa38439136d566c910fb2e5  $BUILD_SCRATCH/jars-77dc93d5b3/arcadedb-lib/arcadedb-engine-26.12.1-SNAPSHOT.jar
arm base engine jar buildNumber: buildNumber = 77dc93d5b3ef595bca172b51274b4b0c3938ca37
```

## Time per statement, variant `perstmt` (ms; median over the JVM medians, min to max over the JVMs)

| JDK | arm | all 10 statements | first statement of the round | statements 2 to 10 | JVMs | ratio head/base per JVM pair (median, min to max) |
|---|---|---|---|---|---|---|
| jdk25 | base | 16.7 (16.6 to 16.9) | 16.1 (15.9 to 16.2) | 16.8 (16.7 to 17.0) | 5 |  |
| jdk25 | head | 11.4 (11.3 to 11.6) | 11.4 (11.3 to 11.5) | 11.4 (11.3 to 11.7) | 5 | 0.68 (0.68 to 0.69), n=5 |
| jdk21 | base | 16.7 (16.6 to 16.8) | 16.1 (15.7 to 16.3) | 16.7 (16.6 to 16.8) | 5 |  |
| jdk21 | head | 11.6 (11.4 to 11.6) | 11.4 (11.3 to 11.5) | 11.6 (11.5 to 11.7) | 5 | 0.69 (0.69 to 0.70), n=5 |

## Time per statement, variant `reopen` (ms; median over the JVM medians, min to max over the JVMs)

| JDK | arm | all 10 statements | first statement of the round | statements 2 to 10 | JVMs | ratio head/base per JVM pair (median, min to max) |
|---|---|---|---|---|---|---|
| jdk25 | base | 16.2 (16.1 to 16.4) | 17.5 (17.4 to 17.6) | 16.1 (16.1 to 16.3) | 5 |  |
| jdk25 | head | 11.1 (11.0 to 11.1) | 17.3 (16.4 to 17.7) | 11.0 (11.0 to 11.1) | 5 | 0.69 (0.68 to 0.69), n=5 |
| jdk21 | base | 16.1 (16.0 to 16.2) | 16.3 (15.5 to 16.7) | 16.1 (16.0 to 16.2) | 5 |  |
| jdk21 | head | 11.0 (11.0 to 11.1) | 15.3 (15.2 to 16.4) | 10.9 (10.9 to 11.0) | 5 | 0.68 (0.68 to 0.69), n=5 |

## Schema writes per statement and the other events

| JDK | arm | schema writes per statement (set of values) | `script` ms | `bulk` ms | `tx` ms | `close` ms | `reopen` ms | `first_insert` ms |
|---|---|---|---|---|---|---|---|---|
| jdk25 | base | {1: 1000} | 21.4 (19.8 to 29.7) | 21.5 (19.9 to 29.9) | 21.3 (19.6 to 26.4) | 34.2 (32.8 to 35.4) | 3.1 (2.6 to 7.1) | 0.9 (0.8 to 1.9) |
| jdk25 | head | {1: 1000} | 15.8 (14.9 to 21.2) | 15.9 (14.6 to 17.4) | 16.1 (14.8 to 19.7) | 39.6 (37.3 to 44.9) | 3.2 (2.6 to 7.8) | 0.9 (0.7 to 2.8) |
| jdk21 | base | {1: 1000} | 21.8 (19.2 to 30.9) | 21.2 (19.6 to 23.6) | 21.2 (19.4 to 23.8) | 34.2 (32.8 to 35.5) | 3.1 (2.6 to 6.5) | 0.9 (0.7 to 3.8) |
| jdk21 | head | {1: 1000} | 16.3 (14.7 to 19.1) | 15.8 (15.1 to 18.5) | 16.1 (14.7 to 18.6) | 39.9 (38.3 to 79.5) | 3.1 (2.6 to 7.8) | 0.9 (0.7 to 5.1) |

## Flushes per statement (strace -f -y -ttt, joined to the statements by time)

`schema flushes` = fsync of schema.prev.json (copy) + schema.json (primary) + the database directory; `other fsync` = every other file; `renames` = rename of the two schema files.

| JDK | arm | variant | statements | schema flushes (set of values) | copy / primary / dir fsync of the modal statement | other fsync (set) | renames copy / primary (modal) |
|---|---|---|---|---|---|---|---|
| jdk25 | base | perstmt, stmt 1 of the round | 2 | {3: 2} | 1 / 1 / 1 | [0] | 1 / 1 |
| jdk25 | base | perstmt, stmts 2 to 10 | 18 | {3: 18} | 1 / 1 / 1 | [0] | 1 / 1 |
| jdk25 | base | reopen, stmt 1 of the round | 2 | {3: 2} | 1 / 1 / 1 | [0] | 1 / 1 |
| jdk25 | base | reopen, stmts 2 to 10 | 18 | {3: 18} | 1 / 1 / 1 | [0] | 1 / 1 |
| jdk25 | head | perstmt, stmt 1 of the round | 2 | {2: 2} | 0 / 1 / 1 | [0] | 1 / 1 |
| jdk25 | head | perstmt, stmts 2 to 10 | 18 | {2: 18} | 0 / 1 / 1 | [0] | 1 / 1 |
| jdk25 | head | reopen, stmt 1 of the round | 2 | {3: 2} | 1 / 1 / 1 | [0] | 1 / 1 |
| jdk25 | head | reopen, stmts 2 to 10 | 18 | {2: 18} | 0 / 1 / 1 | [0] | 1 / 1 |
| jdk21 | base | perstmt, stmt 1 of the round | 2 | {3: 2} | 1 / 1 / 1 | [0] | 1 / 1 |
| jdk21 | base | perstmt, stmts 2 to 10 | 18 | {3: 18} | 1 / 1 / 1 | [0] | 1 / 1 |
| jdk21 | base | reopen, stmt 1 of the round | 2 | {3: 2} | 1 / 1 / 1 | [0] | 1 / 1 |
| jdk21 | base | reopen, stmts 2 to 10 | 18 | {3: 18} | 1 / 1 / 1 | [0] | 1 / 1 |
| jdk21 | head | perstmt, stmt 1 of the round | 2 | {2: 2} | 0 / 1 / 1 | [0] | 1 / 1 |
| jdk21 | head | perstmt, stmts 2 to 10 | 18 | {2: 18} | 0 / 1 / 1 | [0] | 1 / 1 |
| jdk21 | head | reopen, stmt 1 of the round | 2 | {3: 2} | 1 / 1 / 1 | [0] | 1 / 1 |
| jdk21 | head | reopen, stmts 2 to 10 | 18 | {2: 18} | 0 / 1 / 1 | [0] | 1 / 1 |

## Flush rule (1 and 2 of the pass rule)

- base jdk25: PASS
- head jdk25: PASS
- base jdk21: PASS
- head jdk21: PASS
