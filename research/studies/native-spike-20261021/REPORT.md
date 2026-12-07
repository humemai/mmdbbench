# Native shared library spike (2026-10-21)

Branch `native-spike` (humemai/arcadedb-embedded-python), workflow `.github/workflows/native-spike.yml`, push-triggered only. Nothing merged, no PR.
Last run (green): https://github.com/humemai/arcadedb-embedded-python/actions/runs/39595186078 (artifact `native-spike-linux-x86_64`, 14 days).
Earlier green runs: 39592246043 (first try), 39593328104.

## What was built
- ArcadeDB 26.10.2 from Maven Central, the wheel's module set (engine, server, network, integration, console, studio, postgresw, redisw, bolt, graphql, mcp) with the wheel's exclusions as Maven `<exclusions>`. The workflow checks the resolved jar names against `bindings/python/scripts/jar_exclusions.txt` (same globs) and fails on a match. Resolved set = 60 jars, identical to the wheel's jar set (versions pinned for jboss-threads 3.10.1 and smallrye-common 2.20.0 to match) except jniutils/xz (Truffle-only) and the python bridge.
- GraalVM CE 25.0.2 (`graalvm/setup-graalvm`, `java-version` as upstream), native-maven-plugin 1.1.14, metadata repository on, `--shared -Os --no-fallback`, `--add-modules=jdk.incubator.vector`, slf4j build-time init, wildfly `HostName` run-time init, upstream's `Substitutions` shadow class. No `-H:IncludeResources=.*`, no GraalJS, no Netty flags (no Netty in this jar set).
- `native-spike/src/main/java/org/humemai/nativelib/ArcadeLib.java`: `@CEntryPoint` functions `arcadedb_open`, `arcadedb_command(handle, language, text, paramsJson)` -> malloc'd JSON, `arcadedb_close`, `arcadedb_server_start/stop`, `arcadedb_last_error`, `arcadedb_free`. Isolate via the generated `graal_create_isolate`.
- Reachability metadata: upstream's `reachability-metadata.json` copied, plus listed resource globs (`META-INF/services/**`, `static/**`, `com/arcadedb/**/*.{properties,txt,json}`, Lucene `*.txt/.properties/.dict/.dat`, undertow/xnio/jboss `*.properties`).

## Sizes (GitHub runner, linux x86_64)
| | default (x86-64-v3) | `-march=compatibility` |
|---|---|---|
| .so | 106,956,904 B (102.0 MiB) | 106,825,832 B |
| gzip -9 | 37,630,691 B (35.9 MiB) | 37,595,728 B |
| zip -9 | 37,630,836 B | 37,595,873 B |
| code area | 46.25 MB (41%), 67,758 units | 46.10 MB |
| image heap | 56.43 MB (50%), 432k objects, 332 resources | 56.43 MB |
| other data | 9.88 MB | 9.90 MB |
| build time | ~4 min (229 s), builder peak RSS 5.2 GB | same |

Reference: the JPype wheel is 73.6 MB (jars + jlink JRE). Code area top origins: engine jar 14.9 MB, java.base 9.8 MB, jdk.incubator.vector 6.2 MB (!), server 2.3 MB, java.xml 1.8 MB, lucene-analysis-common 1.4 MB, undertow 1.1 MB. Heap: 15.5 MB code metadata, 11.8 MB general byte[], 12.2 MB strings. 5,582 types registered for reflection (largely upstream's list). `--emit build-report` was not offered by this CE builder (flag absent from `--help-extra`); the log breakdown above is what exists.
Dependencies: `ldd` shows only libz.so.1 + libc. The builder also emits `libjsvml.so` (866 KB) and `libmanagement_ext.so` (33 KB); smoke passes with the .so alone in an empty directory, so they were not needed by this workload (Vector API SIMD intrinsics may fall back to scalar without jsvml; not measured).
Default target is x86-64-v3 (AVX2): not portable to older CPUs. `-march=compatibility` costs ~0.1 MB and is the right default for a wheel.

## Smoke (GitHub shared runner: untimed for claims, 3 fresh processes)
All green: open, `SELECT FROM schema:types`, create type + indexes, 10k INSERTs via sqlscript, `count(*)` = 10000, openCypher CREATE/MATCH, SQL MATCH, `CREATE INDEX ... LSM_VECTOR` + `vectorNeighbors` (top hit = query vector, distance 0), close/reopen/count, UPDATE/DELETE in a tx, `math_abs`, aggregates, FULL_TEXT create + `SEARCH_INDEX`, `:param` binding, `schema:indexes`, and the in-process HTTP server (`/api/v1/ready` 204, Studio `/` 200 with real HTML, authenticated `POST /api/v1/query/smoke` count). No MissingReflection/ClassNotFound in any run's log.
- dlopen: 2.0-2.2 ms; `graal_create_isolate`: 3.1-3.7 ms; RSS after isolate 39 MB (python alone 21 MB).
- first command after open (`SELECT FROM schema:types`): 13.1-13.7 ms; open+create DB 8.7-13.6 ms.
- steady point query (indexed `WHERE id = x`, median of 100): 0.061-0.063 ms round trip through ctypes+JSON (an earlier run of the same code: 0.044 ms).
- 10k inserts (10 sqlscript batches): 0.83-0.86 s; vector index create (10k x 8 dims): 1.63-1.65 s; first vector query 3.3-4.9 ms; reopen+count 2.3 ms; server start 88-90 ms (136 ms in the compat run).
- Process peak RSS (python + engine + 10k docs + vector index + server): 310-356 MB.

## Problems and fixes
1. No local `javac` (JRE only) and the run is the only native build: compiled locally with a Temurin 21 from another worktree, resolved the jar set with `dependency:list` against the wheel's file list. Maven's resolution differed from the Docker image lib in: jackson dataformat/datatype (different groupIds than `jackson-core`), `org.graalvm.polyglot:js`, jboss-threads and smallrye-common versions: fixed with extra exclusions and pins.
2. Smoke results were lost: `os._exit(0)` after a piped (block-buffered) print. Fixed with `flush=True`; the results line is on the same line as trailing log noise, parse with a regex.
3. The `UPDATE`/`DELETE` probe failed with "Transaction not begun" when sent as plain `sql` commands through the wrapper (not a native issue: embedded needs an explicit tx); wrap in `sqlscript BEGIN;...COMMIT;`. A wrapper API should expose begin/commit.
4. The first CI run built and passed on the first try; no reflection or resource config had to be added beyond upstream's file plus resource globs. The vector graph "left N vectors unreachable" warning in run 1 was my degenerate synthetic vectors (modular pattern), gone with seeded random vectors.

## Gaps and risks not exercised
- Postgres/Redis/Bolt/GraphQL wire plugins, Studio beyond `/`, MCP endpoint (plugin started and registered `/api/v1/mcp`), auto-backup, time series, geo, all 45 Lucene analyzers (only the default FULL_TEXT analyzer ran), `sql` scripts calling JS (GraalJS absent by design: log shows "GraalPolyglotEngine: no languages found" warning; JS functions will fail), SQL functions registered by class beyond a handful, Thai analyzer (known upstream failure). Upstream's metadata lists classes absent here (Ratis, gRPC, Truffle); the builder ignored them without errors.
- JVector: log warns "cannot correctly calculate object sizes on non-Hotspot JVMs" (RamUsageEstimator); vector SIMD performance in native vs JIT unmeasured.
- Server `GarbageCollectorMXBean` metrics unavailable ("GC notifications will not be available").
- Concurrency: entry points are called from one thread; calling from several Python threads needs `graal_attach_thread` per thread.
- Memory: Serial GC, max heap 80% of RAM by default; embedders would want `-XX:MaxHeapSize` via isolate params. Not tuned.

## macOS arm64 and Windows
Native Image cannot cross-compile: needs a macOS arm64 build (upstream says free `macos-15` runner with ~7 GB RAM would thrash on its GraalJS image; ours is smaller, builder peak was 5.2 GB here so it may fit, untested) and a `windows-latest` job. Changes needed: `.dylib`/`.dll` names and ctypes loading (`ctypes.CDLL`/`WinDLL`), x64 Windows needs MSVC (setup-graalvm sets up the toolchain), the `lz4-java` darwin/aarch64 native library already appears in upstream's resource list, Windows exports use the generated `.h`/`.dll` (isolate API names identical), `ru_maxrss` units differ (bytes on macOS) and `/proc` RSS is Linux-only in the smoke. Linux aarch64: `ubuntu-24.04-arm` runner. Wheel packaging: one wheel per platform tag, no JRE, no JPype; .so ~36 MB compressed vs 73.6 MB for the current wheel.
