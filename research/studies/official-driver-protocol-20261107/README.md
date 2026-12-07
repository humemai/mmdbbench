<!-- REMOVE WHEN: the study is reported (figures in the issues trail and the upstream issues of section "Contribution") or dropped. Designed 2026-11-07 (DECISIONS #258); NOTHING in this folder was run: no server, no client, no timing. Static checks only (compile, pyflakes, bash -n). -->
> **Rerun v2 (2026-11-08):** the first ab-native run is INVALID (answers differ: `Person.age` was rewritten by arm B and never restored). The change, what stayed and the new OUT names are in [RERUN-v2.md](RERUN-v2.md); the study below is as pre-registered and is unchanged.
# official-driver-protocol: do the official ArcadeDB Python drivers and every other protocol of the server work, and how fast are they (designed 2026-11-07)

**Question.** (1) On every statement kind the benchmark lanes send to a served ArcadeDB, do the clients return identical answers: the official HTTP driver 0.4.0, the old pinned 0.2.0, our lean `http.client`, the official gRPC driver 0.4.0, and the compatibility protocols (PostgreSQL wire, Bolt, MongoDB wire, Redis)? (2) Is the official HTTP driver 0.4.0, the headline client of every served ArcadeDB arm (DECISIONS #258), fast enough against lean HTTP, and what do the other protocols cost? Server: ArcadeDB 26.11.1, JVM image and native image, each in its own container.

## Protocols, images and clients (what the server speaks)

Verified from the 26.11.1 source (ArcadeData/arcadedb at tag 26.11.1: `GlobalConfiguration`, `PluginManager`, `ServerPlugin`, `package/src/main/docker/Dockerfile`, `native/pom.xml`, `docs/native-image.md`) unless marked inferred. **No wire plugin runs by default**: `arcadedb.server.plugins` defaults to empty and `ServerPlugin.isAutoDiscovered()` is `false` in all five wire plugins, so every protocol below is off until its plugin is named in `-Darcadedb.server.plugins=Name:Class,...`. A plugin that is named but not in the image is skipped without a log line (docs/native-image.md), so the port probe of `server.sh` is the witness, not the log.

| protocol | plugin class (name used here) | container port | enable | JVM image `arcadedata/arcadedb:26.11.1` | native image `...:26.11.1-native` | client under test (pin) | language carried |
|---|---|---|---|---|---|---|---|
| HTTP/JSON | built in | 2480 | always on | yes (verified) | yes (verified) | lean `http.client` (inputs/lean_http.py); `arcadedb-driver` 0.4.0 and 0.2.0 (httpx 0.28.1) | SQL, sqlscript, openCypher; also NDJSON stream, `/batch`, `/ts`, `/vector`, `/ws` insert (0.4.0) |
| gRPC | `GRPC:com.arcadedb.server.grpc.GrpcServerPlugin`; port `arcadedb.grpc.port`, `arcadedb.grpc.enabled` default true (matters once named) | 50051 | named in plugins | module in the distribution (inferred: `package/pom.xml` lists `arcadedb-grpcw`, Dockerfile `EXPOSE 50051`; jars not inspected) | yes (verified: `native/pom.xml` and docs list gRPC) | `arcadedb-driver-grpc` 0.4.0 (grpcio 1.84.0, protobuf 7.36.2) | SQL, sqlscript, openCypher, streams, InsertStream |
| Bolt | `Bolt:com.arcadedb.bolt.BoltProtocolPlugin`; `arcadedb.bolt.port` | 7687 | named in plugins | module in the distribution (inferred: `package/pom.xml` lists `arcadedb-bolt`; the Dockerfile has NO `EXPOSE 7687`: cosmetic, we publish it ourselves) | yes (verified) | `neo4j` 6.4.1 with `neo4j-rust-ext` 6.4.1.0 (the harness pins, build_images.sh) | openCypher |
| PostgreSQL wire | `Postgres:com.arcadedb.postgres.PostgresProtocolPlugin`; `arcadedb.postgres.port` | 5432 | named in plugins | yes (Dockerfile `EXPOSE 5432`, pom) | yes (verified; the CI wire check needs `psql`, linux/amd64 leg) | `psycopg[binary]` 3.3.6 (harness pin; PyPI latest is 3.3.8) | SQL |
| MongoDB wire | `MongoDB:com.arcadedb.mongo.MongoDBProtocolPlugin`; `arcadedb.mongo.port` | 27017 | named in plugins | yes (Dockerfile `EXPOSE 27017`, pom) | yes (verified) | `pymongo` 4.18.1 (harness pin; latest 4.19.0) | MongoDB query language (find, count, insert) |
| Redis | `Redis:com.arcadedb.redis.RedisProtocolPlugin`; `arcadedb.redis.port` | 6379 | named in plugins | yes (Dockerfile `EXPOSE 6379`, pom) | yes (verified) | `redis` 8.1.0 (harness pin and latest) | Redis commands (PING, SET, GET, HSET...) |
| Gremlin | `GremlinServerPlugin` | 8182 | named in plugins | yes | **no, excluded by design** (`native/pom.xml` omits it; docs/native-image.md) | none (Gremlin is out of the benchmark) | Gremlin |

So the two images differ in exactly one protocol plugin (Gremlin, documented, out of scope). Anything else that is missing on the native image at run time (a port that is down although its module is in `native/pom.xml`) is a finding to file upstream; `release.sh` records `ports.txt` and `server.txt` per unit, and `run_ab.sh` drops an arm whose port is down and says so in `arms.txt`. Server start flags are those of the harness runner and the protocol audits (heap 2g, memory cap 3g, JVM image G1 through `ARCADEDB_OPTS_GC=""`, native image takes `-Xmx2g -D...` as arguments, `runner.native_server_arm`), plus the five plugin names. Every arm sees the same server configuration, so the plugins' presence is a constant of the unit.

## Arms (DECISIONS #240 point 1)

Reference **A = L**. Each arm is a fresh client process in its own `uv run --no-project` environment, offline, Python 3.14, with the same shared libraries installed in every arm (`env.sh LIBS`); arms differ only by the arcadedb driver wheel. Arm identity lines (wheel sha256, library versions, driver version read from the installed package) are in every RESULT and checked by `score.py`.

| arm | client | question it answers | group |
|---|---|---|---|
| L | lean `http.client`, keep-alive (our copy of the audit-3 lean client) | the floor on the same HTTP protocol | headline |
| X | `arcadedb-driver` 0.4.0, sync, httpx | the headline client of every served arm: fast enough? | headline (gating) |
| O | `arcadedb-driver` 0.2.0 | what changed since the pin the harness has today (the #108 fix landed upstream as #168) | headline (info) |
| G | `arcadedb-driver-grpc` 0.4.0 | does gRPC pay for any call kind | headline (info) |
| Z | = X again | A/A control | control |
| P | PostgreSQL wire, psycopg | SQL over the wire, the lightest client | reference group |
| B | Bolt, neo4j + Rust extension | Cypher over Bolt | reference group |
| M | MongoDB wire, pymongo | the same rows through MQL | reference group |
| D | Redis, redis-py | RESP latency floor (PING, SET, GET only; no SQL analogue, never paired) | reference group |

The reference group is labelled and never enters the headline verdict. It runs only the common paths (one-row read, 100-row read, 5,000-row read, update by key, a 200-row insert batch, a transaction where the protocol has one).

## Correctness matrix (untimed; `client/matrix.py`, `client/correctness.py`)

69 statements in 12 groups: reads (noop, bound one-row SQL and Cypher, 100-row, 5,000-row, the 20,000-row default cap with and without `limit=-1`, empty results, aggregation, 2-hop, bound vector read, time-series last point), types (unicode, escapes, int64 extremes and 2^53+1, doubles, `-0.0`, datetime, decimal, bool and null, nested list and map, parameters: int64 max, 2^64, NaN, float32-style arrays, nested lists, maps), other languages carrying the same rows (Mongo find by key and by group, count, `insert_many`; Redis PING, SET and GET, HSET and HGETALL, counters, an error), writes with read-back (update, 200-row insert in SQL, executemany, Cypher UNWIND, the `sqlscript` new-order transaction of l1_tpc), transactions (commit, rollback, commit after a failed command, read-own-write), NDJSON streams and gRPC StreamQuery, batch loads (`/batch`, `batch_load`, InsertStream, edges), the 0.4.0 `/ws` insert session, time-series ingest, native vector search, errors (syntax, unknown type, Cypher syntax, missing parameter, duplicate key, write on the query endpoint, server TIMEOUT, bad password, unknown database, 8 MiB parameter) and gzip (a 20,000-row compressible read). Each entry lists the clients **expected** to carry it; the table that `correctness.py --merge` writes shows which clients ran which statement (S same, L same after documented coercions, D diff, e error equal, E error different, r recorded, - not expected, n adapter cannot encode, F adapter failure).

**Pre-registered classes and gate.** Same = identical strict digest (values and types), against lean when lean can run the statement, otherwise against the first client that ran it; a statement in another language (MQL) must equal its `same_as` entry's lean answer. A `lenient_ok` entry (dates and decimals as strings on the JSON clients, typed values on the wire clients, 1 versus 1.0) gates on the lenient digest only and lists the strict difference. Error entries compare kind and normalised server message; the exception class per client is listed, not gated. `error_or_rows` entries (NaN, 2^64, nested list parameters, missing parameter) record each client's outcome, not gated: they are the findings behind hunt-protocol issues 1 to 3. A DIFF on any statement a lane sends makes the driver unusable for that statement kind: the lane keeps the lean fallback (`OfficialSession` already falls back for bulk loads, transactions, NDJSON and the probe) and the DIFF is an upstream issue. An ADAPTER-FAIL (an exception that is not a server answer) is our code or an API change, never reported as a protocol finding before it is read. **Known gap:** `e.client_timeout` needs a per-client timeout setting per library and is NA-ADAPTER until the dry-run follow-up writes it.

## Speed study (timed; `run_ab.sh`, `client/speed_client.py`, `score.py`)

Layout (CORES.md, the layout of driver-hotpath-laptop-20261023, no new layout): server container and client process both on the timed pair 6,7 while a unit-round holds the shared timed lock (the container sits on 4,5 between rounds), memory cap 3 g, loopback ports. **Deviation from the design brief, stated:** the existing studies (protocol audits, driver-hotpath) run the client as a host process under `taskset`, not in a second container, because the arms are `uv run` environments pinned by wheel sha256 and need no image build; so does this one. The production pass runs the client in a container on a bridge network: the bridge adds the same cost to every arm, but the study does not measure it (a later container sensitivity is possible, see Decisions). One unit = one server image (2 units: jvm, native; a third unit is not used). One OUT per unit, never pooled, no figure compares the units.

A unit-round = every arm that can run on the unit once, under one lock hold, in a rotated order (reversed on odd rounds), `night_arm_gate` before each run (cap 90 s), round 0 dropped by `ab.py`, `ab.py --noise`. Pairs are formed from runs of the same round: L to X (gating), X to Z (A/A), L to O, O to X, L to G, and L to P, B, M (reference). Rounds 0..12, then +2 at a time while any gating figure has fewer than 10 clean pairs, cap round 20.

**Figures** (per run; every one reported). Per call kind, p50 / p95 / p99 latency in us: `sql.read1`, `cy.read1`, `sql.read100`, `cy.read100`, `sql.read5000`, `ndjson.read5000`, `sql.update1`, `sql.tx1` (begin, update, commit), `sql.ins200` (200-row insert batch), `vec.sql`, `ping`; per call of a 10,000-row load (rows/s derived): `sql.bulk` (documents), `cy.bulk` (vertices); client CPU per call (`time.process_time` over the timed block); server CPU per call (cgroup); peak RSS of the timed phase (VmHWM reset at its start, DECISIONS #240 point 11.8; a sidecar profile joins through `resource_watch`, no probe inside the process).

### Rule (written before any run; DECISIONS #240 points 1 to 11)

1. **Question and arms:** above; each arm pinned by wheel sha256 (env.sh, checked by `fetch_wheels.py` and `run_ab.sh`) and image id (checked at every server start); the arm identity lines are in every RESULT.
2. **Figure roles.** Gating: p50 of `sql.read1`, `cy.read1`, `sql.read100`, `sql.read5000`, `sql.update1`, `sql.tx1`, `sql.bulk`, X against L. Controls: X to Z on the same figures (the A/A pair). Info (never decide): p95, p99, client CPU, server CPU and RSS of every pair; O, G and the reference group against L; `ndjson.read5000`, `sql.ins200`, `vec.sql`, `ping`.
3. **Verdict rule (intersection).** FAST ENOUGH only if EVERY gating figure has the CI upper end of X/L below **1.30** (the standing 1.3x fairness line of DECISIONS #169 rule 1) and every control median lies in [0.97, 1.03]; SLOW if any gating figure has its CI lower end above 1.30; GRAY otherwise. The verdict does not decide adoption (DECISIONS #258 decided that: the official driver is the headline whatever it measures); it decides what goes upstream and what the page says about client overhead.
4. **Validity before verdict.** INVALID (rerun, report nothing): the A/A control is outside [0.97, 1.03] on a gating figure, a COLLISION, an arm-identity mismatch (shared library versions differ between arms, an arm has the wrong or no driver wheel), or the HTTP and gRPC arms give different answer digests for one op (a different answer is a correctness finding, not a timing). WEAK (rerun, report nothing): fewer than 10 clean pairs on a gating figure at the cap, or a gating figure with no result for X.
5. **Stopping rule.** Rounds 0..12, then +2 at a time up to round 20, only for WEAK; no extra rounds because a result looks close.
6. **Confirmatory rerun.** A GRAY gets at most ONE rerun (`OUT=...-r2`), identical arms, pins and rule, final; both runs reported.
7. **Non-speed adoption.** Not applicable: the headline was adopted by DECISIONS #258 for a non-speed reason; the study measures its cost, it does not decide it.
8. **Changes after a run** are a new study.
9. **Reporting.** Intervals only; every number generated by `score.py` into `ab-score.md`; the commits and wheels measured are named; invalid and weak runs stay on disk with their reason.
10. **Precedent.** Rule written before the first run (this file, 2026-11-07).
11. **Resource profile.** Information figures only, collected from outside by the `resource-watch` unit (attaches to every process pinned inside cores 6,7); in-process only the VmHWM reset-and-read of point 11.8.

A failing or NA op of an arm (the 0.2.0 driver has no `query_stream`; a protocol that cannot run an op) is reported as such under `fail` and `na`, never as a missing pair.

### Estimate (script-generated: `uv run --no-project python -I estimate.py`; a model from the earlier studies' round costs: driver-hotpath ab3 median run 4.4 s and 6.8 s between rounds, audit-3 call costs; the dry run replaces it)

- Timed lane, both units, all nine arms: **about 3.8 h typical, 6.0 h at the cap** (unit-round about 8.3 min; 13 rounds per unit).
- Headline arms only (drop the reference group): 2.8 h typical, 4.4 h at the cap (unit-round 6.0 min).
- Light gate (`release.sh`, cores 14,15, correctness on both images plus the dry run): about 1.0 h. Prep (`fetch.sh`, online): about 10 min.
- Agent-hours to finish and review the adapters: the matrix and speed clients were written against the wheel sources and never executed; expect one dry-run iteration.

## Contribution to ArcadeData/arcadedb-drivers (fill from results; issues with measurements, PRs only for clear fixes, maintainers decide, we suggest; posts say I, not we)

- [ ] **Speed.** If SLOW or GRAY: per call kind, the p50 ratio against lean with CI, the client CPU per call, and the cost split (a profile of one `db.query()` on the current main: request model, httpx, response parse); placeholders: `<ratio>`, `<where the time goes>`; candidate fix PR only if the fix is small and clear.
- [ ] **Answers.** Each DIFF or ERR-DIFF row of `correctness.md`: statement, driver call, the two answers, the server's answer through lean; one issue per subsystem (types, errors, streams, transactions, batch).
- [ ] **API gaps.** NA rows where the lean client can do it through a documented endpoint (0.2.0 `command()` without `limit`, no `query_stream`, edge rows of `batch_load`): `<list>`.
- [ ] **Edge cases found on the way:** timeouts (`httpx` default is NO timeout), NaN and 2^64 parameters, nested list parameters (hunt-protocol issues 1 to 3), commit after a failed command (issue 5).
- [ ] **Upstream server (arcadedb):** a wire plugin missing from the native image, a protocol answer that differs between the two images: `<ports.txt, server.txt>`.
- [ ] **0.4.0 `/ws` insert session and websockets dependency:** works or not, `<result>`.

## Dependencies (honest)

- **Runs without any harness change.** The study is self-contained: it runs its own copy of the protocol-audit-3 client code (`inputs/`, generated by `make_inputs.sh` from the archived audit, sha256 of the archive pinned) and its own clients (`client/`), not the benchmark harness and not `lean_http.py`/`OfficialSession`. It needs only: the two server images (local, ids pinned), the three wheels (`fetch.sh`), the timed queue, `tools/ab.py`, `night_lib.sh`.
- **Does not depend on the pass.** It touches no file of the harness worktree (`$BUILD_SCRATCH/wt-bench-import`, HEAD 48efdd6035) and no mini state; it can run before or beside the four-arm deployment, on the laptop only.
- **What must land in the harness separately (not by this study):** (1) the pin `lean_http.OFFICIAL_PIN`, `build_images.sh` (`arcadedb-driver==0.2.0`), COMPARATORS.md and CAMPAIGN.md row 82 move from 0.2.0 to 0.4.0 before the four-arm pass is deployed (DECISIONS #258 decision 2); (2) `OfficialSession` compatibility with 0.4.0 (it calls `db.query(language=, command=, params=, limit=)` and `db.command(...)` and reads `env.result/limit/returned/truncated`, `ArcadeDBError.status/.error/.detail/.exception`): this study's X arm exercises exactly those calls, so a green X arm is evidence for it, but the audit of `OfficialSession` itself is the other agent's job; (3) any statement kind this study finds the driver cannot carry stays on the lean fallback.
- **Layout deviation:** host-process client (see above).
- **Assumptions to check at the dry run:** `server.txt` shows the build numbers; the Mongo and Redis wire plugins accept unauthenticated connections or the adapters need credentials (unknown: they are written without); `GraalVM` native image start flags; the adapters' API calls (the 0.4.0 `EdgeRow`, `NdJsonQueryEvent`, `insert_session`, `db.vector.search` names were read from the wheel but never called).

## Files

`env.sh` (every pin), `PINS`, `SHA256SUMS` (generated by `make_sums.sh`, includes `inputs/`), `make_inputs.sh` (generator of `inputs/`), `fetch.sh` and `fetch_wheels.py` (untimed prep), `uvrun.sh` (the arm environments), `server.sh` (start, probe, stop), `client/matrix.py`, `client/correctness.py`, `client/speed_client.py`, `run_ab.sh`, `score.py`, `release.sh` (dry run and gate), `estimate.py`, `QUEUE-LINES.txt` (the queue texts, not appended anywhere).

## Decisions for the user

1. **Gating threshold 1.30** (the #169 fairness line) versus a tighter 1.20: with 3.16x measured on 0.2.0 and the #108 fix landed, 0.4.0 may land between 1.3x and 2x; 1.30 is the standing rule, stated here so it is not chosen after seeing results.
2. **Reference group in the timed run** (adds about 1 h typical, 1.6 h cap) or headline arms only, with the compatibility protocols checked for correctness only and timed in a later slot.
3. **Client placement:** host process (done, the audits' layout) versus a client container on a bridge network (production layout; needs an image with the arm environments, one more study folder).
4. **Order against the pass:** the study is independent of the harness; it can queue behind or before the four-arm dry run. Priority class (CORES.md global order) is the user's.
