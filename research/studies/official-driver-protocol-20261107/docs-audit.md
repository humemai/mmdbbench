# Docs audit: how ArcadeDB documents its Python drivers and bindings (2026-11-07)

Scope: ArcadeData/arcadedb-docs at main `dba2536` (2026-11-06), `src/main/asciidoc/`, plus the README of ArcadeData/arcadedb.
Facts checked against: PyPI `arcadedb` 26.11.1 (native, >=3.11, 3.15 yes), `arcadedb-jvm` 26.11.1 (<3.15), `arcadedb-embedded` 26.11.1 (shim, requires `arcadedb==26.11.1`), `arcadedb-driver` and `arcadedb-driver-grpc` 0.4.0 (>=3.10); `ArcadeData/arcadedb-drivers` tag `v0.4.0` (READMEs, `__init__.py`, `facade/*.py`, `contracts/arcadedb-server-26.11.1.proto`, release notes); the bindings source (`create_database`, `open_database(read_only=)`, `db.query/command(language, command, *args)`).
Method: every page fetched in full; every http(s) link curled (46 targets, all 200); every `xref:` target checked against the docs tree (none missing); `[[python-example]]`-style anchors resolve because the playbook sets `idprefix: ''`, `idseparator: '-'`.
Not run: any example (no server, no workload). Examples were compared with the real signatures and proto fields only.

PR: https://github.com/ArcadeData/arcadedb-docs/pull/527 (docs, one commit, fork humemai/arcadedb-docs, branch `fix/python-driver-docs-26111`).
README: the stale `arcadedb-python-bindings` link is already fixed by our open PR https://github.com/ArcadeData/arcadedb/pull/11348 (tae898, branch `chore/python-bindings-pointers`, README line 136 plus one javadoc path). No second PR opened. Its CI shows 5 FAILURE (claude-review, two unit-test shards, coverage-report, CI Status) on a text-only change: unrelated, not investigated.

## Findings

Severity: H = wrong or cannot work, M = stale, L = style or consistency. Lines are in the main-branch files before the PR.

| # | Page : line | Claim | Fact (evidence) | Sev | Action |
| --- | --- | --- | --- | --- | --- |
| 1 | how-to/connectivity/python-embedded.adoc:26 | "first release under these names is 26.11.1. Until it ships, PyPI holds pre-releases ... A last `arcadedb-embedded` release will install `arcadedb`" | All three 26.11.1 packages are on PyPI (pypi.org JSON). `arcadedb-embedded` 26.11.1 requires `arcadedb==26.11.1`: it installs the native build, not `arcadedb-jvm` | M | PR #527 |
| 2 | reference/chapter.adoc:19, api-reference/chapter.adoc:16 | "Python (embedded)" -> `humemai/arcadedb-embedded-python` | That repo's description: bindings moved to `ArcadeData/arcadedb-python` | M | PR #527 |
| 3 | drivers/native-drivers.adoc:68-96 | Compatibility table ends at 0.3.0 / 26.10.2; no upgrade note for 0.4.0 | `v0.4.0` released 2026-11-05 against 26.11.1; both package READMEs list 0.4.0 / 26.11.1; release notes give the upgrade items | M | PR #527 (row plus short upgrade section from the release notes) |
| 4 | drivers/python-http.adoc:326-327, js-http.adoc:330-331, go-http.adoc:416-417 | "A commit after terminate transaction still reports success (204)" (#10164) | Fixed 2026-10-16; 26.11.1 answers 404 (`how-to/operations/upgrade.adoc:494-498`, driver 0.4.0 release notes, driver README lines 881-884) | M | PR #527 |
| 5 | drivers/python-http.adoc:60-61 | "The driver's own README shows `{"1": 21}`" | README uses `{"0": 21}` since v0.3.0 (v0.2.0 had `"1"`) | M | PR #527 |
| 6 | drivers/python-http.adoc (Transactions) | no mention of `isolation_level` | `db.transaction(isolation_level=...)` since 0.4.0, needs server 26.11.1 (README, `__init__.py:395-410`) | L | PR #527 (one paragraph) |
| 7 | drivers/python-grpc.adoc:102-137 | admin service has 9 RPCs, `raw` has 14, 3 wrappers, "build that stub yourself" via private `_generated` import | proto 26.11.1: 21 data-plane RPCs, 46 admin RPCs (67 total, matching `grpc-api.adoc:4`); five wrappers (`stream_query`, `insert_stream`, `time_series_query`, `time_series_write_stream`, `transaction`); `client.raw_admin` exists since 0.2.0 and raises `InsecureChannelError` without TLS or `insecure=True` | H | PR #527 |
| 8 | drivers/python-grpc.adoc:181, 323, 347 | "three methods cover only five of 14 RPCs"; handle method list; `BulkInsert` and `GraphBatchLoad` not on handle | 7 of 21; handle also has `vector_search`, `hybrid_search`, `full_text_search`, `time_series_query`, `time_series_latest`; `InsertBidirectional` and `TimeSeriesWrite` are not on the handle either | M | PR #527 |
| 9 | drivers/python-grpc.adoc (Transactions) | no `isolation_level` | `client.transaction(db, isolation_level=)` since 0.4.0 | L | PR #527 |
| 10 | reference/grpc-api.adoc:574-596 | Python example: `ExecuteQueryRequest(credentials=DatabaseCredentials(database=..), command=..)`, `response.records` | proto: `DatabaseCredentials{username,password}` only; request has `database`, `query`, `language`; response is `results[].records`. The example raises on construction | H | PR #527 |
| 11 | reference/grpc-api.adoc:598-620 | Node.js example: `.arcadedb` package, `command:`, `response.records` | proto package is `com.arcadedb.grpc`; field is `query`; response is `results[].records` | H | leave: JS is outside what I verified end to end (could be a second small PR) |
| 12 | python-grpc.adoc:32, js-grpc.adoc:23, go-grpc.adoc:28, grpc-api.adoc:17 | Plugin registered as `GRPC:`, `GRPC:`, `GRPC:`, `gRPC:`; brief says `Grpc:` | The part before the colon is only a label (`<pluginName>:<pluginFullClass>`, `grpc-api.adoc:20`); the class name is the same everywhere. Not verified that the server ignores case | L | leave; mention in issue draft A |
| 13 | drivers/python-http.adoc:330-398 "Choosing a protocol from Python" | HTTP via `requests`, Bolt via `neo4j`, gRPC via raw `grpcio` plus self-generated stubs; "add the `GRPC` plugin"; times from "26.10.2-SNAPSHOT image"; recommends "gRPC streaming" | The page sits in the page of the official driver, yet the table never uses `arcadedb-driver` or `arcadedb-driver-grpc`. 0.4.0 notes say sync `query()` got about 1.5x faster, so the HTTP column no longer describes the driver. Install lines use `pip` (style) | M | issue draft B (maintainers own the measurement; do not edit) |
| 14 | how-to/connectivity/bolt.adoc:23-37 | "community measurement (26.10.1)": PG wire 0.5x, HTTP 1x, gRPC 1.1x, Bolt 1.6x, `requests.Session` 4x | A measurement of third-party clients; no source link in the text; the gRPC row is raw gRPC, not the driver | L | issue draft B |
| 15 | tutorials/python-quickstart.adoc:11-15 and the chooser in native-drivers.adoc:4-19 | Route advice: HTTP driver "start here for most applications", gRPC "for streaming and bulk inserts", embedded listed last | Consistent with each other and with the facts, but spread over four pages; `python-embedded.adoc` has its own embedded-vs-HTTP table that never mentions gRPC, Bolt or PostgreSQL | L | issue draft C |
| 16 | languages-drivers.adoc:137-141, 195 | Python card links `native-drivers` and lists embedded bindings; embedded gets one line at the bottom | Correct, but the card sends embedded users to a page that does not mention embedded | L | issue draft C |
| 17 | README of ArcadeData/arcadedb:136-141 | "Embedded from Python via bindings: arcadedb-python-bindings" | Stale name (fixed in #11348). The "can be used as" list also omits Bolt, gRPC and the native drivers (only HTTP/JSON, Postgres, Redis, MongoDB, MCP are listed) although the README badge row advertises Bolt | M (link) / L (omission) | link: already in #11348; omission: issue draft D |
| 18 | tutorials/python-quickstart.adoc:24,46,188; many pages | Root password `arcadedb` here, `playwithdata` on the driver pages | The root password is chosen at first start; harmless but inconsistent | L | leave |
| 19 | Mongo and Redis | no connectivity pages exist under `how-to/connectivity/`; only `reference/mongodb-ql/` and `reference/redis-ql/` | none contain Python client examples or versions (grep `pymongo|redis-py|import redis`: no hits) | - | nothing to fix |
| 20 | benchmarks | The docs mention no benchmark of ours (no `dbbench`, no `humem.ai`, no `humemai.`). Existing measurement sections are upstream's own (items 13, 14, `graph-olap`, `sql-triggers`, `transactions`, `java-batch-importer`) | - | - | answer to the question: no |

Checked and correct (no action): `python-http.adoc` method names and arguments (`ArcadeDBServer(base_url, auth, timeout)`, `basic_auth`, `bearer_auth`, `srv.db`, `query/command(language, command, params, query_tag)`, `transaction()`, `insert_session(target_type=)`, admin methods, `login_as`, `with_token`, `create_api_token`, `delete_api_token(token_hash)`, `list_queries(tag=)`, `terminate_queries_by_tag(tag, wait=)`, `terminate_query`, `list_transactions`, `terminate_transaction`, `progress()`, `ArcadeDBError` fields, `is_query_terminated`, `TimeSeriesWriteError`, default `timeout=None`); `python-grpc.adoc` `create_client`, `password_auth`, `bearer_auth`, `InsecureChannelError` text (matches the source string), `stream_query`, `insert_stream`, `client.transaction`, `tx.execute_*`, `.aio.create_client`; `python-embedded.adoc` Python version ranges, wheel platforms, `create_database`, `open_database(read_only=True)`, `db.transaction()`, `db.query("sql"|"opencypher", ...)` signature, the both-installed `ImportError`, `create_server`; the `bolt-compatibility.adoc` Python row (not re-run; taken from the page's own pinned matrix); all 46 external links.

## Could not verify

- Any example's output (no server run; queue guard). Output blocks (the protobuf `repr`, row dicts, `500 Internal error ...`) are as the page authors wrote them.
- `LSM_VECTOR METADATA {...}` and `vector.neighbors(...)` in `python-quickstart.adoc` (engine syntax, not Python driver).
- "409 on 26.10.2 and later, 403/400 before" for duplicate users and databases (server behaviour).
- Whether `Grpc:` vs `GRPC:` plugin labels matter to the server (item 12).
- Bolt and PostgreSQL client version claims beyond the Python rows (`bolt-compatibility.adoc` is generated from the conformance matrix).
- Mongo and Redis client behaviour (no Python material on those pages).
- Whether the Antora and PDF builds render the new `xref:` in `grpc-api.adoc` (same style as neighbours; the repo's `docs-validator.py` passes locally; CI is the build).

## Issue drafts (not filed; maintainers decide)

### A. One spelling for the gRPC plugin label (ArcadeData/arcadedb-docs)

Title: Docs register the gRPC plugin under three different labels

I found `-Darcadedb.server.plugins=GRPC:...GrpcServerPlugin` on `python-grpc`, `js-grpc` and `go-grpc`, and `gRPC:...` on `reference/grpc-api`. The text before the colon is only a label, so both work as far as I can tell, but a reader copying one into a config that already uses another may wonder. Would you like one spelling everywhere (I would pick the one in `grpc-api.adoc`, since the drivers link to it)? I did not check whether the server treats the label case-sensitively anywhere. I can send the one-line change if you decide.

### B. The protocol comparison tables describe raw clients, not the official drivers (ArcadeData/arcadedb-docs)

Title: "Choosing a protocol from Python" and the Bolt latency table do not use the official drivers

`python-http.adoc` ("Choosing a protocol from Python") compares `requests`, the `neo4j` driver and raw `grpcio` with self-generated stubs, measured on a 26.10.2-SNAPSHOT image on Docker Desktop. It recommends gRPC streaming for large results, but `arcadedb-driver-grpc` 0.4.0 now ships those stubs, and the 0.4.0 notes say the HTTP driver's `query()` got about 1.5x faster. `bolt.adoc` has a similar one-row-read table (26.10.1, "community measurement") with no source. Both tables name clients a Python user of this page would not use. Would you accept a re-measurement with `arcadedb-driver` and `arcadedb-driver-grpc` on a released 26.11.1 server, with the script and raw results linked? I can run it and attach the numbers, including the same large-result cases (633K ids, 2M edge rows) so the old table can be replaced row by row. If you prefer to keep the current tables, the minimum fix is to label them as raw-client measurements on 26.10.x.

### C. One place that says which route to use from Python (ArcadeData/arcadedb-docs)

Title: A single "which Python route" chooser

Today the advice is spread over four pages: the TIP in `python-quickstart.adoc` lists the routes (HTTP driver first, embedded last), `native-drivers.adoc` says HTTP is the default and gRPC is for throughput-sensitive server-to-server work, `python-embedded.adoc` compares embedded with the HTTP driver only, and `python-http.adoc` has the protocol table. They do not contradict each other, but none covers all of: embedded (`arcadedb`, `arcadedb-jvm`), HTTP driver, gRPC driver, PostgreSQL wire, Bolt. A short table (route, install line, needs a server, stays in one process or not, when to pick it) on `native-drivers.adoc`, linked from the Python card on `languages-drivers.adoc`, would give one answer. Which route should the docs name as the default for a new Python application: the HTTP driver (as today) or the embedded bindings when no server is needed? That is your call; I can draft the table once you pick.

### D. README: list Bolt, gRPC and the native drivers (ArcadeData/arcadedb)

Title: README "ArcadeDB can be used as" omits Bolt, gRPC and the native drivers

The list names embedded Java, embedded Python, HTTP/JSON, Postgres, Redis, MongoDB and MCP. It does not name Neo4j Bolt (the README shows the Bolt conformance badge), the gRPC API, or the Python, JavaScript/TypeScript and Go HTTP and gRPC drivers from `ArcadeData/arcadedb-drivers`. I can add one bullet each, linking `docs.arcadedb.com#bolt-driver` and `docs.arcadedb.com#native-drivers`, on top of #11348 once that merges (same README region).
