REMOVE WHEN: the many-databases findings are filed or dropped.

# Cost of open databases on an ArcadeDB server (discussion #1359)

Server: eclipse-temurin:25-jdk, -Xmx1g, docker -m 2g, cpus 14-15. Each database: `create database dN`, one document type T, one record. All numbers below come from `analyze.py` over `results-*.jsonl` (written by `run.py`). Heap is used heap after `jcmd GC.run`.

| version | N | heap MiB | threads | fds | RSS MiB | create ms/db | close ms | reopen ms |
|---|---|---|---|---|---|---|---|---|
| main ffc4de1c4c | 0 | 19.0 | 39 | 110 | 137 | 0 | 0 | 0.0 |
| main ffc4de1c4c | 100 | 38.7 | 143 | 612 | 201 | 76 | 39 | 13.3 |
| main ffc4de1c4c | 500 | 103.3 | 543 | 2612 | 344 | 68 | 42 | 3.4 |
| main ffc4de1c4c | 1000 | 183.9 | 1043 | 5112 | 474 | 68 | 22 | 3.0 |
| main ffc4de1c4c | 2000 | 343.2 | 2043 | 10112 | 765 | 66 | 33 | 2.6 |
| 26.10.2 e5040d0339 | 0 | 19.0 | 39 | 110 | 141 | 0 | 0 | 0.0 |
| 26.10.2 e5040d0339 | 100 | 38.8 | 143 | 612 | 206 | 75 | 19 | 11.4 |
| 26.10.2 e5040d0339 | 500 | 103.5 | 543 | 2612 | 345 | 66 | 35 | 3.3 |

## Linear fit per database (all points N=0..max)

| version | heap bytes/db | threads/db | fds/db | RSS bytes/db |
|---|---|---|---|---|
| main | 169151 | 1.001 | 5.001 | 319645 |
| 26.10.2 | 175051 | 1.006 | 5.003 | 410554 |

Disk: 257 KiB per tiny database (main, N=2000).

## Class histogram diff, main, N=100 to N=2000 (live objects, top 10 by bytes)

| class | +bytes | +instances |
|---|---|---|
| [B | 251028712 | 67733 |
| [Ljava.util.concurrent.ConcurrentHashMap$Node; | 20773112 | 17096 |
| [J | 4314208 | 16810 |
| [I | 4211872 | 15202 |
| java.util.concurrent.ConcurrentHashMap | 3769728 | 58902 |
| [Ljava.util.HashMap$Node; | 3390464 | 19000 |
| java.util.LinkedHashMap | 1915144 | 34199 |
| [Ljava.lang.Object; | 1713800 | 24613 |
| [Ljdk.internal.vm.FillerElement; | 1526424 | 5676 |
| java.util.HashMap | 1444280 | 36107 |

## Thread names at N=100 (main, grouped, digits as #)

```
    100 ArcadeDB TransactionManager d#
      5 HttpClient-#-SelectorManager
      4 Timer-#
      2 XNIO-# task-#
      2 XNIO-# I/O-#
      2 GC Thread##
      2 C# CompilerThread#
      1 arcadedb-ws-insert-session-sweep
      1 arcadedb-security-groups-watcher[/d/config/server-groups.json]
      1 arcadedb-ha-metrics-refresh
      1 XNIO-# Accept
      1 VM Thread
      1 VM Periodic Task Thread
      1 Signal Dispatcher
      1 Service Thread
```

## Restart with 2000 databases on disk (main)

| step | seconds / value |
|---|---|
| server ready | 38.5 s |
| after-restart-before-any-request | heap 62.8 MiB, threads 2041, fds 10110, RSS 323 MiB |
| idle-t0 | heap 65.3 MiB, threads 2043, fds 10112, RSS 343 MiB |
| idle-t180 | heap 64.8 MiB, threads 2043, fds 10112, RSS 382 MiB |
| cold start, no databases | 1.9 s |

## Findings (see tables for the numbers)

- Every open database costs one thread ("ArcadeDB TransactionManager dN", the WAL flush thread) and about five file descriptors. No change between 26.10.2 and main.
- The dominant heap term is byte[] (page-cache pages written during create); after a restart the same databases hold far less heap than after creation, so the fresh-open cost is the lower figure.
- Source (checkout ab06470e34): `ArcadeDBServer.loadDatabases()` opens every directory at start when `arcadedb.server.databaseLoadAtStartup` is true; the `databases` map is a ConcurrentHashMap with no eviction. GlobalConfiguration has no idle-timeout or max-open-databases setting. Explicit `close database` / `open database` server commands exist.
- Measured: after restart all databases were open before any request, and nothing closed after 180 s idle.
- Tracker: #1001 "Server should be able to manage thousands of databases" (closed; LRU / maxOpenDatabases / closeDatabaseTimeout proposed, closed without implementation, lvca: only limit is OS max open files); #2346 "Optimize RAM usage with many databases open" (open; lazy load of buckets/indexes); #5265 multi-tenant (open).
- Limits not reached: no OOM at 2000 databases with -Xmx1g; at 200K databases the thread and fd counts per the fit would be far past typical limits.

## databaseLoadAtStartup=false, 500 databases on disk (main; lazy.py, results-lazy.jsonl)

```
{"tag": "default-start-500", "heap_used": 32455680, "threads": 541, "fds": 2610, "ready_s": 9.693821907043457}
{"tag": "lazy-start-500-before-request", "heap_used": 19832832, "threads": 39, "fds": 110, "ready_s": 1.0616276264190674}
{"tag": "lazy-after-d7-query", "heap_used": 20116480, "threads": 40, "fds": 112, "first_request_s": 0.1800704002380371, "status": 404, "body": "{\"error\":\"Database not found\",\"requestId\":\"454e17884039ae7c-2\",\"exception\":\"com.arcadedb.exception.DatabaseNotAvailableException\",\"detail\":\"D
{"tag": "lazy-after-d7-second-query", "heap_used": 19869696, "threads": 40, "fds": 112, "second_request_s": 0.0043256282806396484, "status": 404}
{"tag": "lazy-after-missing-db", "heap_used": 19869696, "threads": 40, "fds": 112, "status": 404, "body": "{\"error\":\"Database not found\",\"requestId\":\"8dd6551edbbb0612-4\",\"exception\":\"com.arcadedb.exception.DatabaseNotAvailableException\",\"detail\":\"Database 'nosuchdb' is not available\"
```
