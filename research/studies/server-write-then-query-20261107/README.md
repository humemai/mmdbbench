# Server write-then-query for vectors (R9), DESIGN STUB 2026-11-07

REMOVE WHEN: the study is designed and queued (this file becomes its README), or R9 is dropped from `../../VECTOR-PROGRAM.md`.

Status: DESIGN STUB. Written 2026-11-07 from the queue review `research/queue-review-20261107.md` (T4). Nothing here has run, there is no script, and there is NO queue line: it is queued only after the sections marked TO DESIGN are filled and the draft numbers below are fixed. Plan and requirement table: `../../VECTOR-PROGRAM.md` (R9: "embedded, server and Python parity, sync and async"; the gap list names "a server write-then-query study (new)"; async and the Python facade are bindings issue #306 and are not part of this study). Standard: DECISIONS #240. Inventory row: `../../research/vector-program-inventory-20261107.md` R9 (no study of vector insert or query through the server, or by a pool of agents sharing one process).

## Question

An agent writes one vector through the SERVER and queries right away, possibly from another connection. (1) Freshness: is the vector found by the next query on the same connection and on a different one? (2) Cost: what does the write-then-query turn cost through the server compared with the embedded API on the same engine build, for one client and for a small pool of concurrent clients (N agents sharing one server)? The embedded side of the same turn is measured by the exact-vs-graph studies; this study adds the server hop and the pool.

## Pre-registered rule (draft numbers, FIX BEFORE THE FIRST RUN)

- Arms: E = embedded turn (insert, commit, vector query in one process); S = the same turn through the server with the official `arcadedb-driver` (the client the driver study `../official-driver-protocol-20261107/` uses, on the 26.11.1 server images); Z = S again (A/A control). Same engine build a3a5d12457 on every arm, checked in each run by `SELECT version()`.
- Units: collection size n in {1000, 10000, 100000} preloaded, one insert and one query (k = 10) per turn, N in {1, 4, 16} concurrent clients on S, fixed turn count.
- Freshness (validity gate, not a speed figure): every turn counts a miss when the just-written vector is not in the top-k of its own next query (query by the written vector), once on the writing connection and once on a second connection. Any miss in E or S is a FINDING reported with the turn trace (a bug or a documented consistency gap), and the speed figures of that cell are not claimed.
- Gating figure: per-turn p99 of S divided by E at N = 1 and equal n (per-round ratio, bootstrap 95 percent interval). Info figures: p50, throughput at N = 4 and 16, bytes per request, server RSS and heap, GC.
- Verdict: PARITY if the upper interval end is at most 1.5 at every n; HOP-DOMINATED if the lower end is above 2.0 at any n; GRAY otherwise. Repetition rule as in `../many-small-indexes-20261107/README.md` (3, 5 or 10 clean pairs by claim size).
- Validity: INVALID if the A/A control is not clean, a COLLISION is logged, or an image or wheel identity check fails; WEAK if the round plan ends short of the claim's pair count.
- Packages and images: native first (the default install and the native server image), JVM second, one OUT each, never pooled; no figure compares the packages.

## TO DESIGN (nothing below is decided)

1. Client protocol: the official driver only, or also the PG-wire and HTTP/JSON paths already covered by the driver study (a vector parameter crosses as a JSON array on some paths and as a binary buffer on others; the driver study's findings decide which one a vector turn should use).
2. Server body limit: `httpBodyContentMaxSize` 100 MiB broke a served sf10 `/batch` before (memory `served-bulk-load-body-limit`); preload goes through the bulk path and must stay under it or raise it with the setting recorded.
3. Where the server runs relative to the cores (timed pair 6,7 shared with the clients is a confound; the driver study's core layout is the starting point) and the resource profile per DECISIONS #240 point 11.
4. Whether N > 1 belongs here or waits for the asyncio facade (#306), so that this study stays one question.
