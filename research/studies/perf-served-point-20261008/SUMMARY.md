# Served point read (l2 point, openCypher over HTTP), decomposed at 26.10.1 (2026-10-08)

Verdict: no upstream-actionable server cost. About two thirds of the served p50 is OUR Python client (lean_http over http.client); the server side (loopback, Undertow, auth, JSON, engine) is about a third and has no dominant item. No issue drafted.

## Current rows (26.10.1, d36b4ca3a, mini, 3 reps x 2 sets, warm point p50, ms)

| scale | served (arcadedb_graph_server, lean_http) | embedded (Python bindings) | ratio |
|---|---|---|---|
| sf1 | 0.0975 (first pass 0.1075) | 0.013 (first pass 0.014) | 7.5x (7.7x) |
| sf10 | 0.117 (first pass 0.1125) | 0.017 (first pass 0.017) | 6.9x |

October's 1.23 ms served was the requests.Session client; lean_http (row 72) took it to about 0.1 ms. The lane's query is `MATCH (p:Person) WHERE p.id = $id RETURN p.name AS name, p.age AS age`, bound, `limit: -1`.

## Setup

Laptop, official 26.10.1 image arcadedb-c25:d36b4ca3a (Corretto 25.0.4, compact headers, -Xms2g -Xmx2g, G1, -m 4g, cpuset 0-3), my own container psp-arcadedb (removed). Client on cores 4-7 (E cores; server on P cores as asked, so absolute numbers carry a cross-type hop). Data: 20,000 Person (unique index on id), 100,000 KNOWS (protocol-audit3 setup_data.py). 3,000 timed calls after 1,000 warm-up, fresh process per cell, 5 interleaved rounds (round 0 discarded), median of per-round p50. Laptop is shared (load 3 to 3.7, other agents), so only the shape is trusted; sub-100 us absolutes are indications. Embedded Java: host OpenJDK 25.0.4 (Ubuntu build), compact headers, cores 0-3, same engine jars from the image.

## Decomposition, bound Cypher point read, p50 us

| layer | measure | us | share of 104 |
|---|---|---|---|
| Whole served call, lane client (lean_http post + json) | py_probe lean | 104 (round range 102-106) | 100% |
| OUR client: Python + http.client + lean_http + JSON encode/decode | lean minus raw socket | ~72 | ~69% |
| Raw socket, prebuilt bytes, Python (server + network) | raw | 32 (26 via container IP, no docker NAT) | 31% |
|  - TCP loopback echo floor (64 B, same pinning) | tcp_floor | 8 | 8% |
|  - docker published-port NAT hop (deployment, ours) | 32 vs 26 | ~6 | 6% |
|  - Undertow HTTP floor above the echo (GET /ready: no auth, no body) | ping 22 minus floor and NAT | ~8 | 8% |
|  - handler: body parse, auth, DatabaseContext, tx, JSON out, metrics (cy.noop 30 minus ping 22, less ~3 noop exec) | | ~5 | 5% |
|  - engine: cached parse and plan, index seek, record load, projection | embedded Java, in process | 8.4 (noop 2.9) | 8% |
| JSON decode alone (rawjson minus raw) | | 3 to 4 | 3% |

Other reads, same session (lean / raw): ping 77 / 22, cy.noop 101 / 30, sql.read1 112 / 36, cy.lit (literal id, parsed per call) 161 / 73 (the lane binds, so it does not pay this).
Embedded Java in process: cy.read1 8.4, sql.read1 9.7, cy.noop 2.9. Bindings embedded on mini is 13 us, so the bindings add about 4 us to the Java call.

## Server-side profile (JFR of the server JVM, 300,000 raw cy.read1 calls, jdk.ExecutionSample 1 ms, depth 64)

Samples inside AbstractServerHttpHandler.handleRequest (1,846 of 2,618); proportions only, JFR does not see kernel time:
- engine (OpenCypher executor, NodeIndexSeek, LSM index get, record load): about 43% (serializeResultSet 33.5% pulls the plan; NodeIndexSeek 23%; OpenCypherQueryEngine.query 7%)
- response write (Undertow, syscall): 15%
- JSON (request parse plus result serialise, Gson/JSONObject): 18%; Gson.toJson alone 8%
- DatabaseContext init 8%, micrometer TimeWindowMax 5.5%, ThreadLocal lookups 6%
- authentication under 1%; no session creation per call (no HttpSession frames); statement cache 1%
No single item above 10% outside the engine, response write and JSON. Server CPU per raw call about 25 us (cgroup), p50 wall 32 us.

## Other JDKs and newest main (raw / lean p50 us, 5 rounds)

| server | cy.read1 raw / lean | cy.noop | ping | sql.read1 |
|---|---|---|---|---|
| 26.10.1 d36b4ca3a, Corretto 25, compact headers | 33.8 / 111.7 | 36.4 / 101.1 | 21.6 / 77.4 | 41.0 / 111.8 |
| 26.10.1 d36b4ca3a, Temurin 21.0.12 (official image) | 37.0 / 110.2 | 33.8 / 106.4 | 21.5 / 78.9 | 42.1 / 116.8 |
| main d0b8c6e0d0 (26.11.1-SNAPSHOT, 2026-10-07), Temurin 21.0.12 | 36.5 / 111.8 | 35.0 / 112.3 | 23.4 / 78.9 | 40.6 / 122.1 |

Newest main neither closes nor opens anything on the served path. A JDK 25 build of main was not available locally (the snapshot images are Temurin 21), so main is checked on 21 only.

## Reference protocols (psycopg and neo4j driver, same client cores, 3 x 3,000 calls)

- PostgreSQL wire, psycopg, `SELECT name, age FROM Person WHERE id = %s`: 41 to 48 us (0.40 to 0.46x of lean HTTP).
- Bolt, neo4j Python driver, the lane's Cypher: 171 to 178 us (1.6x lean HTTP). Not a server number alone; the Python driver is heavy.

## What is whose

- Ours (client/harness), about 70 us of 104: lean_http and http.client header building and parsing. The tightest hand-written socket loop is 32 us for the same call, and the official httpx driver is 2.8x to 4x lean (driver-profile-20261007). Further gain is only a lighter client (raw socket, or the Postgres wire, which is 0.4x), a harness decision that touches the fairness of the comparison, not an engine matter.
- Deployment, ours: the docker published port adds about 6 us; the lane's own deployment decides it.
- ArcadeDB (server side), about 35 us including 8 us of unavoidable loopback: engine 8.4 us (embedded Java), Undertow plus handler plus JSON about 13 to 18 us. Nothing is a defect or a large single cost; auth and session are not it. The only candidates are micro (metrics TimeWindowMax 5.5%, DatabaseContext init 8%, 2 to 3 us together), well under the 1.3x bar on a 104 us call and 1.1x on the 32 us server round trip. Not worth an issue; held on JDK 25 and 21 and on d0b8c6e0d0.
- For #9165 (unanswered): the measured answer to "which protocol should a latency-sensitive client use" is the Postgres wire for SQL (about 45 us) over HTTP (about 105 us lean, 4x more through httpx).

## Files

py_probe.py (client layers), PointJava.java (raw Java HTTP socket and embedded modes), wire_probe.py (PG and Bolt), jfr_an.py and jfr_an2.py (JFR analysis), start_server.sh, cmp_run.sh, run_py.sh, summ.py, out/ (round logs, cy_read1.jfr). Java raw-socket client: cy.read1 36 us (cores 4-7), the same as Python raw, so Python is not the cost of the raw floor.

## Re-run on dedicated cores (2026-10-08, no other timed job; server on 0-3, client on 4-7)

The first run overlapped another agent's timed job on cores 4-7. This re-run: 8 rounds, round 0 discarded, 7 kept; per round package temperature (x86_pkg_temp) and the sum of core_throttle_count deltas (`out/rerun-idle.txt`, ROUND/END lines): temp 49 to 63 C at round start (round 0 started at 97 C after the data load), throttle delta 0 in every round. Medians with [min-max] over the 7 rounds, p50 us:

| cell | first run (shared) | re-run (dedicated) |
|---|---|---|
| lean cy.read1 | 104 [102-106] | 236 [100-244] (6 of 7 rounds 229-244, one 100) |
| raw cy.read1 | 32 [31-32] | 84 [40-92] |
| raw cy.read1 via container IP | 26 | 60 [28-68] |
| TCP loopback echo floor | 8 | 21 [20-24] (round 0: 8) |
| ping raw | 22 | 50 [21-64] |
| cy.noop lean / raw | 101 / 30 | 98 [97-100] / 82 [76-88] |
| sql.read1 lean / raw | 112 / 36 | 107 [105-273] / 100 [95-111] |
| embedded Java cy.read1 / cy.noop / sql.read1 | 8.4 / 2.9 / 9.7 | 6.1 [5.9-6.3] / 2.5 / 8.9 |

The quiet machine is the SLOWER and noisier one for latency, not the cleaner one. Cores 4-7 sit idle between calls, drop into deep C-states (the echo floor goes from 8 to 21 us, the same effect as protocol-latency/README, C3 exit 1,048 us), and any path that waits on the server pays the wake-up. The first run's neighbour load kept the cores awake, which is why it was stable. A spinner on every core (nice 19) was tried to imitate this and is INVALID: it pushed the package to 98 C with thousands of throttle events per round and 2 to 3 ms stalls (`out/rerun-spin.txt`). The small components (8, 6, 8, 5 us) are therefore not resolvable by wall-clock p50 on this laptop in either state; I do not claim them.

What does not depend on idle states, CPU time per call (cy.read1, 20,000 calls, 7 interleaved rounds, `out/cpu.txt`; client process_time, server container cgroup usage):

| | lean client | raw socket |
|---|---|---|
| client CPU per call | 82 us [80-142] | 17 us [16-17] |
| wall p50 | 102 us [100-226] | 83 us [82-85] |
| server CPU per call | 35 us [31-72] (rep 1: 226, first call after load) | 62 us [61-111] |

The lean client is on-CPU for about 80% of its 102 us wall call; the raw client is on-CPU for 17 us and sleeps the rest, which the quiet machine inflates. The server spends about 31 to 39 us of CPU per lean call (about 60 us per raw call, inflated by wake-ups and spinning in the I/O threads when the client sleeps between calls).

Does the conclusion hold? Yes. The lean client is about 65 us more client CPU than a hand-built socket (82 vs 17), i.e. about 80% of a 102 us call; the server side is about 35 us of CPU with the JFR profile unchanged in shape (no single non-engine item above 10%, auth under 1%, no session creation). Nothing is upstream-actionable and the client is ours. The finer split of the server share (loopback, Undertow, handler) stays an estimate from the first run, not a re-measured fact.
