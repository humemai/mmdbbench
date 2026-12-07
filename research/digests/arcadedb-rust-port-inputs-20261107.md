# ArcadeDB: size and dependency inputs for a Rust port

Facts only. Measured 2026-11-07 at ArcadeData/arcadedb commit `a3a5d124572608412aa187f9c4b290e071699473` (2026-11-04 15:35:13 -0500, subject: "chore: removed unused files", `git describe`: `untagged-3026f5635164cd300b5b-7125-ga3a5d12457`, root pom version `26.11.1-SNAPSHOT`). No effort estimate is given.

## Method and limits

- Source: the local clone `~/repos/humemai/arcadedb-embedded-python`, which holds `a3a5d12457` in its object store. Its checked-out HEAD is `e306ac4220`, a different commit, and `a3a5d12457` is not an ancestor of it, so I read the tree of `a3a5d12457` directly through `git ls-tree` and `git cat-file --batch` (read only, no checkout, no fetch, nothing written to the clone). Root-level names are those of that commit.
- Crude line count: a line counts when it is not blank after `strip()` and does not start with `//`, `/*` or `*`. This drops blank lines, line comments and Javadoc and block-comment bodies, but it keeps code lines that merely follow a `/* ... */` opener on the same line, counts string-continuation lines, and counts `#` comments in non-Java files. Treat it as a size order, not a SLOC tool. Generated code is not in the tree (ANTLR parsers are generated at build time).
- Java main = `src/main/java`, Java test = `src/test/java`, per top-level module. Test methods = lines starting with `@Test` (plus `@ParameterizedTest`, `@RepeatedTest`, `@TestFactory` counted separately); one parameterized method runs many cases and is counted once. Non-Java tests (Playwright, JS, pytest, Go, C#) are counted by simple line patterns and reported separately.
- Non-Java text files are counted with the same crude rule; binary files (png, jar, zip, fonts and similar) are counted by bytes only.
- Dependencies: parsed from the poms at the same commit (`git show`), properties resolved per module, scopes `compile` and `runtime`, excluding `com.arcadedb` artifacts and `optional` ones. Transitive dependencies are not enumerated. Import counts: files in `src/main/java` of that module with an `import` of the library package (`git grep`).
- Rust counterparts: crates.io API (version, release date, license field of the latest non-yanked version, downloads, repository) and the GitHub API (last push, archived flag), queried 2026-11-07; project pages and READMEs read for the claims quoted in the notes. `yes` = a maintained crate covers the used functionality at library level (the API still differs); `partial` = covers part of the used surface, or is young or unverified in parity; `none` = nothing found. The classification is my reading of that evidence, and parity of features was not tested.
- The roles (core, server runtime, adapter) are my assignment from module names and poms, not an upstream statement.

## Whole tree

| Measure | Value |
|---|---|
| Files in the tree | 9,302 |
| Bytes in the tree | 105,113,009 |
| Java main files / crude lines | 2,756 / 450,277 |
| Java test files / crude lines | 5,708 / 845,398 |
| `@Test` methods | 39,203 |
| `@ParameterizedTest`, `@RepeatedTest`, `@TestFactory` methods | 596 |
| Test lines per main line | 1.88 |
| Distinct third-party direct compile/runtime artifacts, all modules | 61 |
| Top-level directories (modules and others) | 42 |

Cross-check, GitHub language bytes of the current `main` of ArcadeData/arcadedb (not the pinned commit): Java 95.9%, JavaScript 1.5%, Gherkin 1.4%, TypeScript 0.2%, HTML 0.2%, Shell 0.2%.

## Per module (Java)

| Module | Role | Main files | Main lines | Test files | Test lines | `@Test` | Param. tests |
|---|---|---|---|---|---|---|---|
| `engine` | core: storage, transactions, WAL, LSM indexes, SQL and Cypher execution, schema, graph, vector, full text, geo, time series | 1,980 | 306,801 | 3,166 | 493,546 | 23,871 | 406 |
| `server` | server runtime: HTTP API (Undertow), users and security, HA glue, metrics | 241 | 40,451 | 738 | 99,548 | 4,278 | 20 |
| `ha-raft` | replication on Apache Ratis (Raft) | 112 | 29,103 | 661 | 90,845 | 3,802 | 28 |
| `postgresw` | adapter: PostgreSQL wire protocol | 23 | 12,701 | 158 | 27,573 | 1,358 | 24 |
| `integration` | tooling: importers and exporters | 60 | 11,943 | 166 | 24,970 | 688 | 66 |
| `graphql` | adapter: GraphQL | 80 | 7,925 | 43 | 5,501 | 268 | 0 |
| `network` | binary client/server protocol shared by the remote client and the server | 53 | 7,562 | 48 | 8,045 | 649 | 3 |
| `grpcw` | adapter: gRPC server | 20 | 7,560 | 162 | 23,254 | 868 | 4 |
| `gremlin` | adapter: Gremlin / TinkerPop | 56 | 7,192 | 127 | 12,264 | 585 | 7 |
| `bolt` | adapter: Bolt (Neo4j) protocol | 43 | 4,166 | 79 | 10,953 | 661 | 0 |
| `grpc-client` | client: gRPC client library | 14 | 3,880 | 89 | 11,578 | 525 | 32 |
| `mongodbw` | adapter: MongoDB wire protocol | 11 | 3,489 | 50 | 6,459 | 414 | 0 |
| `mcp` | adapter: MCP server | 32 | 3,012 | 45 | 8,275 | 449 | 0 |
| `redisw` | adapter: Redis wire protocol | 14 | 2,309 | 49 | 6,401 | 268 | 0 |
| `console` | client: command-line console (JLine) | 5 | 1,539 | 12 | 2,781 | 183 | 0 |
| `tracing` | observability: tracing | 2 | 226 | 7 | 513 | 21 | 0 |
| `metrics` | observability: metrics | 3 | 201 | 11 | 654 | 48 | 0 |
| `native` | build: GraalVM native-image support | 3 | 118 | 0 | 0 | 0 | 0 |
| `grpc` | build: generated gRPC/protobuf API | 4 | 99 | 0 | 0 | 0 | 0 |
| `studio` | UI: Studio web UI (static assets, JS/HTML/CSS) | 0 | 0 | 1 | 78 | 4 | 0 |
| `load-tests` | test or other | 0 | 0 | 12 | 2,359 | 7 | 5 |
| `gremlin-it` | test or other | 0 | 0 | 3 | 191 | 7 | 0 |
| `gremlin-consumer-it` | test or other | 0 | 0 | 1 | 30 | 2 | 0 |
| `e2e-ha` | test or other | 0 | 0 | 65 | 7,564 | 155 | 0 |
| `e2e` | test or other | 0 | 0 | 13 | 1,681 | 90 | 1 |
| `census` | test or other | 0 | 0 | 2 | 335 | 2 | 0 |
| **total** |  | 2,756 | 450,277 | 5,708 | 845,398 | 39,203 | 596 |

Top-level directories with no Java main or test sources: `(root)`, `.claude`, `.claude-plugin`, `.github`, `.mvn`, `LICENSES`, `claude-plugin`, `coverage`, `docs`, `e2e-csharp`, `e2e-go`, `e2e-js`, `e2e-python`, `e2e-studio`, `examples`, `k8s`, `package`.

### Database core versus adapters

| Group | Main files | Main lines | Share of main lines | Test lines | Test methods |
|---|---|---|---|---|---|
| database core (`engine`) | 1,980 | 306,801 | 68.1% | 493,546 | 24,277 |
| server runtime (`server`, `ha-raft`, `network`, `metrics`, `tracing`) | 411 | 77,543 | 17.2% | 199,605 | 8,849 |
| protocol adapters (`postgresw`, `graphql`, `grpcw`, `gremlin`, `bolt`, `mongodbw`, `mcp`, `redisw`) | 279 | 48,354 | 10.7% | 100,680 | 4,906 |
| clients and tooling (`grpc-client`, `console`, `integration`) | 79 | 17,362 | 3.9% | 39,329 | 1,494 |
| build modules (`native`, `grpc`) |  | 217 | 0.0% |  |  |

Inside `engine` (306,801 main lines): core packages 279,085, feature packages 14,186, support packages 13,522, unclassified 0. Query packages (SQL, Cypher, other) account for 141,799 lines.

### `engine` packages (`com.arcadedb.*`)

| Package | Role | Main files | Main lines | Test files | Test lines |
|---|---|---|---|---|---|
| `query/opencypher` | core: Cypher parser, planner, executor | 382 | 73,283 | 740 | 121,925 |
| `query/sql` | core: SQL parser, planner, executor | 503 | 63,690 | 550 | 73,407 |
| `graph` | core: graph records and edges | 89 | 25,741 | 215 | 42,326 |
| `function` | core: SQL functions | 436 | 25,069 | 182 | 25,782 |
| `schema` | core: schema and metadata | 69 | 17,185 | 201 | 30,565 |
| `database` | core: database, transactions, async | 97 | 16,603 | 197 | 22,885 |
| `index` | core: index API, full text, geospatial, others | 67 | 15,107 | 180 | 40,419 |
| `engine` | core: storage, pages, WAL, transactions, buckets | 44 | 14,290 | 178 | 23,140 |
| `engine/timeseries` | feature: time series engine (Line Protocol, PromQL) | 53 | 14,186 | 199 | 29,984 |
| `index/vector` | core: LSM_VECTOR index (uses jvector) | 36 | 12,668 | 187 | 35,494 |
| `utility` | support | 61 | 7,350 | 51 | 7,041 |
| `index/lsm` | core: LSM-tree index | 16 | 5,965 | 25 | 4,672 |
| `(root pkg)` | support: configuration and constants | 5 | 4,546 | 69 | 8,679 |
| `serializer` | core: record and JSON serialization | 13 | 4,500 | 49 | 6,262 |
| `query/select` | core: query (other languages and helpers) | 20 | 1,952 | 34 | 4,799 |
| `query/search` | core: query (other languages and helpers) | 5 | 1,003 | 7 | 627 |
| `log` | support | 6 | 827 | 15 | 1,193 |
| `query/polyglot` | core: query (other languages and helpers) | 4 | 745 | 5 | 482 |
| `exception` | support | 48 | 655 | 8 | 865 |
| `query` | core: query API | 7 | 613 | 20 | 3,868 |
| `query/literal` | core: query (other languages and helpers) | 2 | 328 | 0 | 0 |
| `query/java` | core: query (other languages and helpers) | 1 | 185 | 1 | 298 |
| `security` | core: security primitives | 4 | 158 | 0 | 0 |
| `compression` | support | 3 | 88 | 1 | 49 |
| `event` | support | 8 | 56 | 6 | 889 |
| `(other)` | other: outside com.arcadedb | 1 | 8 | 41 | 6,870 |
| `partitioning` | test only: no main package of this name | 0 | 0 | 5 | 1,025 |

### `server` packages (`com.arcadedb.server.*`)

| Package | Role | Main files | Main lines | Test files | Test lines |
|---|---|---|---|---|---|
| `server/http` | server runtime | 124 | 20,728 | 274 | 31,931 |
| `server` | server runtime | 25 | 5,358 | 222 | 31,099 |
| `server/support` | server runtime | 18 | 3,997 | 17 | 3,575 |
| `server/security` | server runtime | 20 | 3,443 | 78 | 11,923 |
| `server/ai` | server runtime | 15 | 2,262 | 16 | 3,504 |
| `server/monitor` | server runtime | 17 | 1,983 | 27 | 2,713 |
| `server/backup` | server runtime | 10 | 1,632 | 34 | 5,545 |
| `server/network` | server runtime | 4 | 399 | 3 | 311 |
| `server/plugin` | server runtime | 4 | 362 | 7 | 688 |
| `server/event` | server runtime | 2 | 154 | 3 | 134 |
| `server/info` | server runtime | 2 | 133 | 3 | 229 |
| `server/ws` | server runtime | 0 | 0 | 21 | 3,254 |

## Non-Java parts

| Category | Files | Crude lines | Bytes |
|---|---|---|---|
| docs | 125 | 52,162 | 3,322,161 |
| binary | 23 | n/a | 2,234,795 |
| build_config | 223 | 64,703 | 2,195,658 |
| other_text | 265 | 41,720 | 1,957,018 |
| js_ts | 122 | 32,745 | 1,817,648 |
| go_cs_py | 46 | 8,789 | 474,676 |
| html_css_svg | 25 | 7,723 | 306,795 |
| grammar | 7 | 6,092 | 182,898 |
| sql_cypher | 2 | 12 | 1,186 |

Largest non-Java file groups by bytes (module, extension):

| Module | Extension | Files | Crude lines | Bytes |
|---|---|---|---|---|
| `docs` | `.md` | 94 | 49,221 | 3,041,721 |
| `studio` | `.js` | 85 | 27,047 | 1,484,396 |
| `engine` | `.feature` | 220 | 35,823 | 1,471,104 |
| `integration` | `.json` | 9 | 10,022 | 282,950 |
| `.github` | `.yml` | 28 | 4,974 | 262,234 |
| `e2e-js` | `.json` | 2 | 6,335 | 225,965 |
| `e2e-studio` | `.ts` | 27 | 3,426 | 219,481 |
| `studio` | `.json` | 4 | 6,946 | 206,200 |
| `studio` | `.html` | 12 | 3,458 | 197,766 |
| `.github` | `.sarif` | 1 | 3,860 | 173,251 |
| `.github` | `.py` | 17 | 3,116 | 160,244 |
| `engine` | `.g4` | 4 | 4,717 | 147,854 |
| `engine` | `.fixture` | 1 | 261 | 140,624 |
| `.github` | `.sh` | 5 | 2,800 | 137,549 |
| `native` | `.json` | 1 | 5,980 | 135,215 |
| `server` | `.jks` | 2 | 597 | 105,740 |

Parser grammars in `engine/src/main/antlr4`: 4 `.g4` files, 4,717 crude lines, 147,854 bytes, plus a `.tokens` file. Counts of Java-specific hooks, by regex, crude (one block per file matched the inline-action pattern; I did not inspect it):

| Grammar file | `@members` | `@header` | `superClass` | Semantic predicates `{..}?` | Inline action blocks |
|---|---|---|---|---|---|
| `com/arcadedb/query/opencypher/grammar/Cypher25Lexer.g4` | 0 | 0 | 0 | 0 | 1 |
| `com/arcadedb/query/opencypher/grammar/Cypher25Parser.g4` | 0 | 0 | 0 | 0 | 1 |
| `com/arcadedb/query/sql/grammar/SQLLexer.g4` | 0 | 0 | 0 | 0 | 1 |
| `com/arcadedb/query/sql/grammar/SQLParser.g4` | 0 | 0 | 0 | 0 | 1 |

The 220 `.feature` files under `engine/src/test/resources/opencypher/tck/features` are Gherkin scenarios; the test sources have a `tck` package (`TCKValueParser`), so they are most likely the openCypher TCK, which I did not confirm. They are language-independent test input. Studio's JavaScript, the Playwright suites and the other e2e languages stay outside any engine port.

`engine/src/main/resources` holds 4 files (4,134 bytes): `com.arcadedb.query.QueryEngine$QueryEngineFactory`, `arcadedb-log.properties`, `arcadedb.properties`, `TokenManager.template`.

Studio JavaScript (`studio/src/main/resources/static/js`), largest files:

| File | Bytes | Note |
|---|---|---|
| `studio-database.js` | 264,943 | not marked minified |
| `studio-support.js` | 64,257 | not marked minified |
| `studio-ai.js` | 55,142 | not marked minified |
| `studio-server.js` | 53,752 | not marked minified |
| `studio-security.js` | 47,643 | not marked minified |
| `studio-cluster.js` | 46,747 | not marked minified |
| `studio-support-requests.js` | 42,719 | not marked minified |
| `studio-api.js` | 40,260 | not marked minified |
| `studio-graph-widget.js` | 37,467 | not marked minified |
| `studio-timeseries.js` | 35,482 | not marked minified |

Files in that directory with `.min.` in the name: 0 of 34; whether the others are vendored third-party libraries was not checked.

Non-Java test cases by simple pattern (not comparable with `@Test`):

| Module | Cases |
|---|---|
| `studio` | 596 |
| `e2e-studio` | 137 |
| `bolt` | 81 |
| `e2e-python` | 59 |
| `e2e-js` | 48 |
| `e2e-csharp` | 47 |
| `e2e-go` | 40 |

## Dependencies of `engine` and `server` (direct, compile scope)

| Artifact(s) | Version | Module | Used for | Main files importing | Rust counterpart | Class | Notes |
|---|---|---|---|---|---|---|---|
| `slf4j-api` | 2.0.20 | `engine` | logging facade (engine logs mostly through java.util.logging) | 1 | [log](https://crates.io/crates/log) 0.4.35 (MIT OR Apache-2.0, released 2026-10-30)<br>[tracing](https://crates.io/crates/tracing) 0.1.44 (MIT, released 2025-12-18) | **yes** | facade crates exist; log call sites are JDK logging, so the port replaces the logging layer, not SLF4J |
| `disruptor` | 1.2.21 | `engine` | ring-buffer queue | 2 | [disruptor](https://crates.io/crates/disruptor) 4.4.0 (MIT, released 2026-08-08)<br>[crossbeam](https://crates.io/crates/crossbeam) 0.8.5 (MIT OR Apache-2.0, released 2026-09-05) | **yes** | disruptor crate is a port of the LMAX design; crossbeam channels as the general alternative |
| `lz4-java` | 1.12.1 | `engine` | LZ4 compression | 1 | [lz4_flex](https://crates.io/crates/lz4_flex) 0.14.0 (MIT, released 2026-07-14) | **yes** | pure Rust LZ4 |
| `lucene-analysis-common, lucene-queryparser, lucene-spatial-extras` | 10.5.2 | `engine` | full-text analyzers and query parser; spatial prefix-tree cell covering | 7 | [tantivy](https://crates.io/crates/tantivy) 0.27.0 (MIT, released 2026-10-17)<br>[rstar](https://crates.io/crates/rstar) 0.14.0 (MIT OR Apache-2.0, released 2026-11-01) | **partial** | tantivy README: closer to Lucene than to Elasticsearch or Solr, with its own query syntax, tokenizers (17 Latin-script stemmers) and no geo or spatial indexing mentioned; Lucene analyzer set, classic QueryParser syntax and spatial-extras have no verified drop-in |
| `spatial4j` | 0.8 | `engine` | geo shapes and distance math | 26 | [geo](https://crates.io/crates/geo) 0.33.1 (MIT OR Apache-2.0, released 2026-04-20)<br>[rstar](https://crates.io/crates/rstar) 0.14.0 (MIT OR Apache-2.0, released 2026-11-01) | **partial** | geometry and R-tree crates exist; Spatial4j API and shape semantics parity not verified |
| `jts-core` | 1.20.0 | `engine` | geometry predicates and operations (WKT, buffer, relate) | 7 | [geo](https://crates.io/crates/geo) 0.33.1 (MIT OR Apache-2.0, released 2026-04-20)<br>[geos](https://crates.io/crates/geos) 11.3.1 (MIT, released 2026-09-30) | **partial** | geo implements many algorithms; geos wraps the native GEOS C library (a non-Rust dependency); JTS parity not verified |
| `gson` | 2.15.0 | `engine` | JSON parsing | 4 | [serde_json](https://crates.io/crates/serde_json) 1.0.154 (MIT OR Apache-2.0, released 2026-10-11) | **yes** | engine also has its own JSON classes under com.arcadedb.serializer |
| `jvector` | 4.0.2 | `engine` | graph ANN index for LSM_VECTOR (DiskANN family) | 24 | [diskann](https://crates.io/crates/diskann) 0.61.0 (MIT, released 2026-10-26)<br>[usearch](https://crates.io/crates/usearch) 2.26.6 (Apache-2.0, released 2026-10-31)<br>[hnsw_rs](https://crates.io/crates/hnsw_rs) 0.3.5 (MIT/Apache-2.0, released 2026-10-09) | **partial** | jvector README: multi-layer graph merging HNSW and Vamana, PQ, anisotropic PQ, BQ, fused PQ, NVQ, non-blocking concurrent build, on-disk two-pass search; the Microsoft diskann crate (MIT) is the same algorithm family; feature parity (NVQ, fused PQ, concurrent in-place build) not verified; usearch wraps a C++ library |
| `antlr4-runtime` | 4.13.2 | `engine` | runtime for the SQL and Cypher25 grammars | 14 | [antlr4rust](https://crates.io/crates/antlr4rust) 0.6.0 (BSD-3-Clause, released 2026-09-27)<br>[sqlparser](https://crates.io/crates/sqlparser) 0.63.0 (Apache-2.0, released 2026-09-13)<br>[lalrpop](https://crates.io/crates/lalrpop) 0.23.2 (Apache-2.0 OR MIT, released 2026-10-19) | **partial** | antlr4rust is a community fork of the ANTLR tool with a Rust target (prebuilt tool JAR from its releases, so Java is needed at build time); upstream ANTLR has no Rust target; the .g4 grammars show no `@members`, `@header`, `superClass` or predicate hooks by regex (table below), so they look target-neutral, but generating a Rust parser from them was not tried; sqlparser is a generic hand-written SQL parser, not this dialect |
| `graal-sdk, polyglot, js` | 25.4.4.1.1 | `engine` | JavaScript functions and scripting | 5 | [boa_engine](https://crates.io/crates/boa_engine) 0.22.0 (Unlicense OR MIT, released 2026-08-28)<br>[rquickjs](https://crates.io/crates/rquickjs) 0.14.0 (MIT, released 2026-09-18)<br>[deno_core](https://crates.io/crates/deno_core) 0.413.0 (MIT, released 2026-10-21) | **partial** | JS engines exist; polyglot host-object interop (Value, ProxyObject, ProxyArray, Engine) has no drop-in, and other polyglot languages are out of reach |
| `undertow-core` | 2.4.4.Final | `server` | HTTP server and handlers | 73 | [hyper](https://crates.io/crates/hyper) 1.12.0 (MIT, released 2026-10-06)<br>[axum](https://crates.io/crates/axum) 0.8.9 (MIT, released 2026-04-14) | **yes** | HTTP/1.1 and HTTP/2 server stack; handler API differs |
| `micrometer-core` | 1.17.2 | `server` | metrics registry | 29 | [metrics](https://crates.io/crates/metrics) 0.24.6 (MIT, released 2026-05-13)<br>[prometheus](https://crates.io/crates/prometheus) 0.14.0 (Apache-2.0, released 2025-03-27)<br>[opentelemetry](https://crates.io/crates/opentelemetry) 0.33.1 (Apache-2.0, released 2026-10-09) | **yes** | metrics facade plus exporters; the engine thread-pool metrics follow Micrometer naming |
| `swagger-core, swagger-annotations, swagger-models` | 2.2.55 | `server` | OpenAPI model for the HTTP API | 15 | [utoipa](https://crates.io/crates/utoipa) 6.0.0 (MIT OR Apache-2.0, released 2026-09-22) | **yes** | OpenAPI generation |
| `snappy-java` | 1.1.10.12 | `server` | Snappy compression | 2 | [snap](https://crates.io/crates/snap) 1.1.2 (BSD-3-Clause, released 2026-07-15) | **yes** | pure Rust Snappy |

Count: 14 engine artifacts and 6 server artifacts (20 total), grouped into 14 libraries. By library: 8 yes, 6 partial, 0 none. By artifact: 10 yes, 10 partial, 0 none.

Jackson is not a compile dependency of `engine` or `server` at this commit (no import of `com.fasterxml.jackson` in either module's main sources; it appears as a BOM, an optional dependency of `gremlin` and a provided dependency of `grpc-client`). Netty is not a dependency of `engine` or `server` either; it comes in through `gremlin`, `mongodbw` and the gRPC modules.

## Dependencies of the adapter and cluster modules

| Library | Module | Version(s) | Used for | Rust counterpart | Class | Notes |
|---|---|---|---|---|---|---|
| Apache Ratis (3 artifacts) | `ha-raft` | 3.3.1 | Raft consensus for replication | [openraft](https://crates.io/crates/openraft) 0.9.25 (MIT OR Apache-2.0, released 2026-10-10)<br>[raft](https://crates.io/crates/raft) 0.7.0 (Apache-2.0, released 2023-03-07) | **yes** | openraft is pre-1.0; raft-rs (TiKV) last released in 2023; Ratis state-machine and log integration would be rewritten |
| Apache TinkerPop and Groovy | `gremlin` | 3.8.2, 4.0.33 | Gremlin traversal engine and server | [gremlin-client](https://crates.io/crates/gremlin-client) 0.8.10 (Apache-2.0, released 2024-05-13) | **none** | gremlin-client is a driver for an existing Gremlin Server; no Rust traversal engine or server found in searches |
| Netty (netty-all, netty-transport/codec/handler, grpc-netty-shaded) | `gremlin` | 4.2.19.Final | network I/O for Gremlin, MongoDB adapter and gRPC | [tokio](https://crates.io/crates/tokio) 1.54.1 (MIT, released 2026-10-21)<br>[mio](https://crates.io/crates/mio) 1.2.4 (MIT, released 2026-10-03)<br>[bytes](https://crates.io/crates/bytes) 1.12.1 (MIT, released 2026-07-08)<br>[tokio-util](https://crates.io/crates/tokio-util) 0.7.20 (MIT, released 2026-10-09) | **yes** | async runtime and buffer crates |
| grpc-java + protobuf-java (grpc, grpc-client modules) | `grpc` | 1.84.0 | gRPC server and client | [tonic](https://crates.io/crates/tonic) 0.14.9 (MIT, released 2026-10-29)<br>[prost](https://crates.io/crates/prost) 0.14.4 (Apache-2.0, released 2026-06-07) | **yes** | xDS support in tonic not checked |
| mongo-java-server | `mongodbw` | 1.47.0 | MongoDB wire server framework and backend interface | [bson](https://crates.io/crates/bson) 3.1.0 (MIT, released 2025-11-20)<br>[mongodb](https://crates.io/crates/mongodb) 3.10.0 (Apache-2.0, released 2026-11-03) | **partial** | bson covers the data format and mongodb is a client driver; no maintained server-emulation framework found (closest found: [OxideDB](https://github.com/fcoury/oxidedb), stores in PostgreSQL) |
| univocity-parsers | `integration` | 2.10.2 | CSV import | [csv](https://crates.io/crates/csv) 1.4.0 (Unlicense/MIT, released 2025-10-17) | **yes** |  |
| PostgreSQL wire protocol (in-repo, no third-party library) | `postgresw` | n/a | server side of the PostgreSQL protocol | [pgwire](https://crates.io/crates/pgwire) 0.42.1 (MIT/Apache-2.0, released 2026-10-21) | **yes** | pgwire crate provides server-side protocol handling |
| Bolt protocol (in-repo, no third-party library) | `bolt` | n/a | server side of Bolt | [boltr](https://crates.io/crates/boltr) 0.3.0 (MIT OR Apache-2.0, released 2026-10-24)<br>[bolt-proto](https://crates.io/crates/bolt-proto) 0.12.0 (MIT, released 2022-12-28) | **partial** | boltr (server and client, Bolt 5.x per its docs) is young; bolt-proto and the bolt-rs repo are archived; Bolt versions ArcadeDB serves not checked |
| Redis wire protocol (in-repo, no third-party library) | `redisw` | n/a | RESP framing | [redis-protocol](https://crates.io/crates/redis-protocol) 6.0.0 (MIT, released 2024-11-15) | **partial** | RESP codec only, last release 2024-11-15; the command layer is in-repo |
| GraphQL (in-repo, no third-party library) | `graphql` | n/a | GraphQL schema and execution | [async-graphql](https://crates.io/crates/async-graphql) 7.2.1 (MIT OR Apache-2.0, released 2026-04-21)<br>[juniper](https://crates.io/crates/juniper) 0.18.0 (BSD-2-Clause, released 2026-10-30) | **yes** |  |
| MCP server (in-repo, no third-party library) | `mcp` | n/a | Model Context Protocol server | [rmcp](https://crates.io/crates/rmcp) 3.9.0 (Apache-2.0, released 2026-11-05) | **yes** | official Rust SDK of the MCP project |

Count: 11 entries; 7 yes, 3 partial, 1 none. Also present and not looked up for counterparts: `jline` (`console`), `commons-lang3`, `commons-configuration2`, `commons-beanutils`, `snakeyaml`, `ivy` (`gremlin` only), `javax.annotation-api`, `slf4j-jdk14`, `proto-google-common-protos`.

Combined, `engine`, `server` and the adapter table: 15 yes, 9 partial, 1 none across 25 entries.

## Counterpart evidence (crates.io and GitHub, 2026-11-07)

| Crate | Latest | Last release | License | Downloads | Last 90 days | Repository | Repo last push | Archived |
|---|---|---|---|---|---|---|---|---|
| [log](https://crates.io/crates/log) | 0.4.35 | 2026-10-30 | MIT OR Apache-2.0 | 1,492,863,353 | 376,759,837 | [rust-lang/log](https://github.com/rust-lang/log) | 2026-10-30 | False |
| [tracing](https://crates.io/crates/tracing) | 0.1.44 | 2025-12-18 | MIT | 1,020,660,579 | 261,372,477 | [tokio-rs/tracing](https://github.com/tokio-rs/tracing) | 2026-11-05 | False |
| [disruptor](https://crates.io/crates/disruptor) | 4.4.0 | 2026-08-08 | MIT | 164,536 | 38,699 | [nicholassm/disruptor-rs](https://github.com/nicholassm/disruptor-rs) | 2026-08-08 | False |
| [crossbeam](https://crates.io/crates/crossbeam) | 0.8.5 | 2026-09-05 | MIT OR Apache-2.0 | 157,753,010 | 31,255,069 | [crossbeam-rs/crossbeam](https://github.com/crossbeam-rs/crossbeam) | 2026-11-01 | False |
| [lz4_flex](https://crates.io/crates/lz4_flex) | 0.14.0 | 2026-07-14 | MIT | 168,886,802 | 47,870,472 | [pseitz/lz4_flex](https://github.com/pseitz/lz4_flex) | 2026-10-25 | False |
| [tantivy](https://crates.io/crates/tantivy) | 0.27.0 | 2026-10-17 | MIT | 21,775,895 | 5,344,015 | [quickwit-oss/tantivy](https://github.com/quickwit-oss/tantivy) | 2026-11-06 | False |
| [rstar](https://crates.io/crates/rstar) | 0.14.0 | 2026-11-01 | MIT OR Apache-2.0 | 54,528,951 | 16,614,198 | [georust/rstar](https://github.com/georust/rstar) | 2026-11-06 | False |
| [geo](https://crates.io/crates/geo) | 0.33.1 | 2026-04-20 | MIT OR Apache-2.0 | 25,785,197 | 5,287,889 | [georust/geo](https://github.com/georust/geo) | 2026-11-06 | False |
| [geos](https://crates.io/crates/geos) | 11.3.1 | 2026-09-30 | MIT | 778,598 | 114,457 | [georust/geos](https://github.com/georust/geos) | 2026-09-30 | False |
| [serde_json](https://crates.io/crates/serde_json) | 1.0.154 | 2026-10-11 | MIT OR Apache-2.0 | 1,569,980,885 | 416,367,645 | [serde-rs/json](https://github.com/serde-rs/json) | 2026-10-16 | False |
| [diskann](https://crates.io/crates/diskann) | 0.61.0 | 2026-10-26 | MIT | 641,796 | 470,476 | [microsoft/DiskANN](https://github.com/microsoft/DiskANN) | 2026-11-06 | False |
| [usearch](https://crates.io/crates/usearch) | 2.26.6 | 2026-10-31 | Apache-2.0 | 1,676,199 | 775,962 | [unum-cloud/USearch](https://github.com/unum-cloud/USearch) | 2026-10-31 | False |
| [hnsw_rs](https://crates.io/crates/hnsw_rs) | 0.3.5 | 2026-10-09 | MIT/Apache-2.0 | 1,335,034 | 576,314 | [jean-pierreBoth/hnswlib-rs](https://github.com/jean-pierreBoth/hnswlib-rs) | 2026-11-06 | False |
| [antlr4rust](https://crates.io/crates/antlr4rust) | 0.6.0 | 2026-09-27 | BSD-3-Clause | 5,895,265 | 4,782,211 | [antlr4rust/antlr4](https://github.com/antlr4rust/antlr4) | 2026-11-03 | False |
| [sqlparser](https://crates.io/crates/sqlparser) | 0.63.0 | 2026-09-13 | Apache-2.0 | 89,861,519 | 17,717,431 | [apache/datafusion-sqlparser-rs](https://github.com/apache/datafusion-sqlparser-rs) | 2026-11-07 | False |
| [lalrpop](https://crates.io/crates/lalrpop) | 0.23.2 | 2026-10-19 | Apache-2.0 OR MIT | 78,500,506 | 14,827,727 | [lalrpop/lalrpop](https://github.com/lalrpop/lalrpop) | 2026-10-19 | False |
| [boa_engine](https://crates.io/crates/boa_engine) | 0.22.0 | 2026-08-28 | Unlicense OR MIT | 6,197,406 | 2,005,734 | [boa-dev/boa](https://github.com/boa-dev/boa) | 2026-11-07 | False |
| [rquickjs](https://crates.io/crates/rquickjs) | 0.14.0 | 2026-09-18 | MIT | 6,820,140 | 3,463,147 | [DelSkayn/rquickjs](https://github.com/DelSkayn/rquickjs) | 2026-11-05 | False |
| [deno_core](https://crates.io/crates/deno_core) | 0.413.0 | 2026-10-21 | MIT | 9,988,662 | 3,045,842 | [denoland/deno](https://github.com/denoland/deno) | 2026-10-29 | False |
| [hyper](https://crates.io/crates/hyper) | 1.12.0 | 2026-10-06 | MIT | 1,099,201,560 | 273,808,256 | [hyperium/hyper](https://github.com/hyperium/hyper) | 2026-11-02 | False |
| [axum](https://crates.io/crates/axum) | 0.8.9 | 2026-04-14 | MIT | 574,443,616 | 156,873,783 | [tokio-rs/axum](https://github.com/tokio-rs/axum) | 2026-11-06 | False |
| [metrics](https://crates.io/crates/metrics) | 0.24.6 | 2026-05-13 | MIT | 125,462,085 | 27,298,628 | [metrics-rs/metrics](https://github.com/metrics-rs/metrics) | 2026-11-05 | False |
| [prometheus](https://crates.io/crates/prometheus) | 0.14.0 | 2025-03-27 | Apache-2.0 | 163,802,056 | 30,166,329 | [tikv/rust-prometheus](https://github.com/tikv/rust-prometheus) | 2025-12-31 | False |
| [opentelemetry](https://crates.io/crates/opentelemetry) | 0.33.1 | 2026-10-09 | Apache-2.0 | 321,879,326 | 85,485,432 | https://github.com/open-telemetry/opentelemetry-rust/tree/main/opentelemetry | n/a | n/a |
| [utoipa](https://crates.io/crates/utoipa) | 6.0.0 | 2026-09-22 | MIT OR Apache-2.0 | 61,211,948 | 21,775,099 | [juhaku/utoipa](https://github.com/juhaku/utoipa) | 2026-10-20 | False |
| [snap](https://crates.io/crates/snap) | 1.1.2 | 2026-07-15 | BSD-3-Clause | 136,373,145 | 30,815,899 | [BurntSushi/rust-snappy](https://github.com/BurntSushi/rust-snappy) | 2026-07-15 | False |
| [openraft](https://crates.io/crates/openraft) | 0.9.25 | 2026-10-10 | MIT OR Apache-2.0 | 2,245,004 | 1,005,057 | [databendlabs/openraft](https://github.com/databendlabs/openraft) | 2026-11-07 | False |
| [raft](https://crates.io/crates/raft) | 0.7.0 | 2023-03-07 | Apache-2.0 | 903,424 | 199,652 | [tikv/raft-rs](https://github.com/tikv/raft-rs) | 2026-05-13 | False |
| [gremlin-client](https://crates.io/crates/gremlin-client) | 0.8.10 | 2024-05-13 | Apache-2.0 | 119,265 | 7,371 | [wolf4ood/gremlin-rs](https://github.com/wolf4ood/gremlin-rs) | 2024-10-16 | False |
| [tokio](https://crates.io/crates/tokio) | 1.54.1 | 2026-10-21 | MIT | 1,161,703,194 | 297,537,375 | [tokio-rs/tokio](https://github.com/tokio-rs/tokio) | 2026-11-06 | False |
| [mio](https://crates.io/crates/mio) | 1.2.4 | 2026-10-03 | MIT | 1,233,155,307 | 313,080,828 | [tokio-rs/mio](https://github.com/tokio-rs/mio) | 2026-11-04 | False |
| [bytes](https://crates.io/crates/bytes) | 1.12.1 | 2026-07-08 | MIT | 1,245,006,322 | 321,200,345 | [tokio-rs/bytes](https://github.com/tokio-rs/bytes) | 2026-10-31 | False |
| [tokio-util](https://crates.io/crates/tokio-util) | 0.7.20 | 2026-10-09 | MIT | 929,391,077 | 228,610,614 | [tokio-rs/tokio](https://github.com/tokio-rs/tokio) | 2026-11-06 | False |
| [tonic](https://crates.io/crates/tonic) | 0.14.9 | 2026-10-29 | MIT | 463,274,423 | 111,158,715 | [grpc/grpc-rust](https://github.com/grpc/grpc-rust) | 2026-11-05 | False |
| [prost](https://crates.io/crates/prost) | 0.14.4 | 2026-06-07 | Apache-2.0 | 694,665,210 | 170,259,696 | [tokio-rs/prost](https://github.com/tokio-rs/prost) | 2026-10-27 | False |
| [bson](https://crates.io/crates/bson) | 3.1.0 | 2025-11-20 | MIT | 29,806,889 | 7,508,755 | [mongodb/bson-rust](https://github.com/mongodb/bson-rust) | 2026-11-02 | False |
| [mongodb](https://crates.io/crates/mongodb) | 3.10.0 | 2026-11-03 | Apache-2.0 | 20,547,572 | 5,184,386 | [mongodb/mongo-rust-driver](https://github.com/mongodb/mongo-rust-driver) | 2026-11-04 | False |
| [csv](https://crates.io/crates/csv) | 1.4.0 | 2025-10-17 | Unlicense/MIT | 286,224,201 | 63,839,004 | [BurntSushi/rust-csv](https://github.com/BurntSushi/rust-csv) | 2026-08-04 | False |
| [pgwire](https://crates.io/crates/pgwire) | 0.42.1 | 2026-10-21 | MIT/Apache-2.0 | 2,849,508 | 1,485,275 | [sunng87/pgwire](https://github.com/sunng87/pgwire) | 2026-11-07 | False |
| [boltr](https://crates.io/crates/boltr) | 0.3.0 | 2026-10-24 | MIT OR Apache-2.0 | 21,237 | 18,467 | [GrafeoDB/boltr](https://github.com/GrafeoDB/boltr) | 2026-11-07 | False |
| [bolt-proto](https://crates.io/crates/bolt-proto) | 0.12.0 | 2022-12-28 | MIT | 49,605 | 2,658 | [0xSiO/bolt-rs](https://github.com/0xSiO/bolt-rs) | 2026-10-22 | True |
| [redis-protocol](https://crates.io/crates/redis-protocol) | 6.0.0 | 2024-11-15 | MIT | 11,407,541 | 3,379,571 | [aembke/redis-protocol.rs](https://github.com/aembke/redis-protocol.rs) | 2025-02-13 | False |
| [async-graphql](https://crates.io/crates/async-graphql) | 7.2.1 | 2026-04-21 | MIT OR Apache-2.0 | 34,463,567 | 4,393,039 | [async-graphql/async-graphql](https://github.com/async-graphql/async-graphql) | 2026-04-21 | False |
| [juniper](https://crates.io/crates/juniper) | 0.18.0 | 2026-10-30 | BSD-2-Clause | 3,719,098 | 346,095 | [graphql-rust/juniper](https://github.com/graphql-rust/juniper) | 2026-11-06 | False |
| [rmcp](https://crates.io/crates/rmcp) | 3.9.0 | 2026-11-05 | Apache-2.0 | 46,120,248 | 26,707,263 | [modelcontextprotocol/rust-sdk](https://github.com/modelcontextprotocol/rust-sdk) | 2026-11-05 | False |

## JDK facilities used by the main sources

| Package | `engine` main files importing | `server` main files importing |
|---|---|---|
| `java.util.concurrent` | 177 | 62 |
| `java.nio` | 62 | 46 |
| `java.util.logging` | 216 | 84 |
| `java.lang.reflect and javax.script` | 33 | 4 |
| `java.net and javax.net` | 6 | 26 |
| `sun.misc, jdk.incubator, java.lang.foreign` | 2 | 0 |

Out of 1,980 engine and 241 server main files. The engine logs through `java.util.logging`, not SLF4J.

## Gaps found in the Rust ecosystem (facts)

1. Gremlin: no Rust traversal engine or server found. The `gremlin-client` crate is a driver (last release 2024-05-13, repo last push 2024-10-16). The `gremlin` module is 7,192 main lines on top of TinkerPop and Groovy.
2. Query language front ends: the SQL and Cypher25 parsers are ANTLR 4 grammars. ANTLR upstream has no Rust target; the community fork `antlr4rust` (crate 0.6.0, 4,782,211 downloads in 90 days) needs a forked tool JAR. Rust has no standalone openCypher parser crate that is not tied to one database (search found `uni-cypher` 5.0.0, 1,069 downloads in 90 days, tied to the Uni database). `sqlparser` is generic SQL, not the ArcadeDB dialect. The query execution code itself (141,799 main lines in `engine`) has no library counterpart.
3. Full text and spatial: `tantivy` is the Lucene-like library but its README mentions no geo or spatial indexing; Lucene's analyzer set, classic query syntax and spatial-extras prefix trees have no verified drop-in. Geometry has `geo`, `rstar` and `geos` (native GEOS), with JTS and Spatial4j parity unverified.
4. Vectors: jvector's feature set (HNSW+Vamana layers, PQ, anisotropic PQ, BQ, fused PQ, NVQ, non-blocking concurrent construction) is matched only in family by the Microsoft `diskann` crate (main branch of microsoft/DiskANN is Rust); parity of each feature is unverified.
5. JavaScript with host interop: JS engines exist (`boa_engine`, `rquickjs`, `deno_core`), but GraalVM polyglot host-object interop and multi-language support do not.
6. Wire protocols: Bolt has one server-capable crate (`boltr` 0.3.0, 21,237 downloads in total) and the repository of the older `bolt-proto` crate is archived on GitHub; MongoDB server emulation has no maintained framework found (only `bson` and the client driver); RESP has a codec only. PostgreSQL (`pgwire`), gRPC (`tonic`), GraphQL (`async-graphql`, `juniper`) and MCP (`rmcp`) have maintained crates.
7. Raft: `openraft` is maintained but pre-1.0; the `raft` (TiKV) crate's last release is 2023-03-07. Ratis' state-machine and log integration in `ha-raft` would be rewritten against either.
8. Storage and transactions, WAL, the LSM tree, page cache and record serialization are in-repo code in `engine` with no third-party library behind them; the Rust crates for memory mapping, checksums and locking exist (`memmap2`, `crc32fast`, `parking_lot`) but are building blocks, not counterparts.

## Sources

- [ArcadeData/arcadedb](https://github.com/ArcadeData/arcadedb)
- [crates.io API, per crate (linked in the tables)](https://crates.io/)
- [tantivy README](https://github.com/quickwit-oss/tantivy)
- [jvector README](https://github.com/datastax/jvector)
- [antlr4rust README (rust-target branch)](https://github.com/antlr4rust/antlr4)
- [microsoft/DiskANN (main is Rust)](https://github.com/microsoft/DiskANN)
- [sqlparser-rs README](https://github.com/apache/datafusion-sqlparser-rs)
- [gremlin-client (wolf4ood/gremlin-rs)](https://github.com/wolf4ood/gremlin-rs)
- [OxideDB (MongoDB wire server on PostgreSQL)](https://github.com/fcoury/oxidedb)
- [boltr documentation](https://docs.rs/crate/boltr/latest)
- [uni-cypher on docs.rs](https://docs.rs/crate/uni-cypher/latest)
- [cypher-rs (openCypher front end project)](https://github.com/erphq/cypher-rs)
- [Apache Ratis](https://github.com/apache/ratis)
