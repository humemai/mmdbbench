# Driver profile: where the per-call time of the official Python driver goes (UNTIMED)

Read this first. This is a cProfile run, not a timing. **Call counts are exact. cProfile adds a cost to every function call, so every seconds figure (us = microseconds per request under the profiler) is relative:** compare groups and arms with each other, never with the timed latencies of the study. The unprofiled wall times in section 1 are only a check that the profile ran the same call the study timed.

Arms: **X** = arcadedb-driver 0.4.0 (httpx); **L** = lean arm: lean_http.LeanSession (persistent http.client). The statement is the bound one-row SQL read `sql.read1` (`SELECT ckey, pkey, qty FROM Crud WHERE ckey = :c`), the same closure the study times; the second statement is the 5,000-row read `sql.read5000`. Groups: a Python function belongs to the package of its file; a C function (builtin or method) is added to the group of the Python function that called it (C calls and C time are shown separately from Python calls). `own us` is time spent in the group's own code plus the C calls it makes (these partition the profiled time); `cum us` is the time of calls that enter the group from outside it.

## Run

```
date 2026-11-08 12:57:54 KST, host laptop, kernel 7.0.0-43-generic
cpu Intel(R) Core(TM) Ultra X9 388H
client taskset 8,9, server container cpuset 10,11, memory cap 3g; the timed pair 6,7 and the timed lock are not used
container odp-profile, host ports http 2680 pg 5632 bolt 7887 grpc 50251 mongo 27217 redis 6579
image arcadedata/arcadedb:26.11.1-native sha256:2a8460b1a02a802f4599147364d94b0b8ef8846c8e1471c0a342eb7e31af836d unit native expected engine build 0f3bb2238c
2026-11-08 03:56:53.376 INFO  [ArcadeDBServer] <ArcadeDB_0> ArcadeDB Server v26.11.1 (build 0f3bb2238c3cfc79c4a1c2cf2d8c5e36489652c0/1793827332511/UNKNOWN) is starting up...
arms X L, python 3.14, calls 3000 after warm-up 500, 200 calls for the 5000-row read
libs httpx==0.28.1 httpcore==1.0.9 h11==0.16.0 anyio==4.15.1 attrs==26.1.0 websockets==17.4 grpcio==1.85.1 protobuf==7.36.2 numpy==2.5.3 psycopg[binary]==3.3.6 neo4j==6.4.1 neo4j-rust-ext==6.4.1.0 pymongo==4.18.1 redis==8.1.0 requests==2.34.2
pins checked at start: SHA256SUMS, wheel sha256, image id
```

Versions (X environment): arcadedb-driver 0.4.0, httpx 0.28.1, httpcore 1.0.9, h11 0.16.0, anyio 4.15.1, sniffio absent, attrs 26.1.0, python 3.14.5.

Answers: every arm returned the same rows (digest b08af7695d223db6 for one row, f091b980249ee413 for 5,000 rows).

## 1. Sanity check: unprofiled wall time per call (NOT a result)

Same calls, no profiler, in the same process right before the profile. Only a check against the timed ratios of the study digest (research/official-driver-protocol-digest-20261108.md): a large departure would mean the profile did not run what the study measured. This job is untimed: no timed lock, no cool-down gate, one fresh process per arm, one run each.

| statement | arm | calls | p50 us | p95 us | mean us | client cpu us/call | p50 / L | cpu / L |
|:---|:---|---:|---:|---:|---:|---:|---:|---:|
| read1 | X | 3000 | 340.1 | 562.1 | 380.2 | 264.2 | 1.92 | 2.77 |
| read1 | L | 3000 | 177.4 | 357.2 | 215.4 | 95.3 | 1.00 | 1.00 |
| read5000 | X | 200 | 23644.5 | 29766.9 | 24672.3 | 2768.6 | 1.03 | 1.36 |
| read5000 | L | 200 | 23034.3 | 31074.5 | 24401.1 | 2039.9 | 1.00 | 1.00 |

## 2. One-row read (`sql.read1`): calls and profiled time per request, by package

Python calls per request: X 848.0, L 177.0 (X/L 4.79); C calls per request: X 846.0, L 333.0. Own time of X by group: httpcore 35.4%, httpx 23.7%, h11 21.4%. Transport stack of X (httpx, httpcore, h11, anyio, sniffio): 80.5% of X's own time; arcadedb_driver + attrs + json: 2.8%. Profiled wall per request: X 996.1 us, L 365.9 us (inflated by the profiler).

| group | X py calls | X C calls | X own us | X own % | X cum us | L py calls | L C calls | L own us | L own % | L cum us | X-L py calls | X-L own us |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| arcadedb_driver | 5.0 | 1.0 | 7.8 | 0.8 | 993.5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | +5.0 | +7.8 |
| httpx | 229.0 | 285.0 | 235.9 | 23.7 | 1168.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | +229.0 | +235.9 |
| httpcore | 177.0 | 165.0 | 351.9 | 35.4 | 621.7 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | +177.0 | +351.9 |
| h11 | 207.0 | 199.0 | 212.8 | 21.4 | 221.7 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | +207.0 | +212.8 |
| json | 8.0 | 15.0 | 20.2 | 2.0 | 20.2 | 7.0 | 10.0 | 12.1 | 3.3 | 12.1 | +1.0 | +8.1 |
| socket | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 7.0 | 4.0 | 137.0 | 37.5 | 137.2 | -7.0 | -137.0 |
| http.client | 5.0 | 4.0 | 7.2 | 0.7 | 54.2 | 51.0 | 134.0 | 98.0 | 26.8 | 323.9 | -46.0 | -90.9 |
| lean_http (study L client) | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 10.0 | 12.0 | 18.6 | 5.1 | 362.5 | -10.0 | -18.6 |
| harness (routes.py, this script) | 2.0 | 0.0 | 1.9 | 0.2 | 995.4 | 3.0 | 0.0 | 2.9 | 0.8 | 365.4 | -1.0 | -1.0 |
| other stdlib | 211.0 | 176.0 | 154.3 | 15.5 | 173.2 | 99.0 | 173.0 | 96.8 | 26.5 | 96.8 | +112.0 | +57.5 |
| other | 4.0 | 1.0 | 2.5 | 0.3 | 2.5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | +4.0 | +2.5 |
| **total** | 848.0 | 846.0 | 994.5 | 100.0 | - | 177.0 | 333.0 | 365.4 | 100.0 | - | +671.0 | +629.0 |

### Top 25 functions by own time, arm X, one-row read

| # | calls/req | own us | cum us | group | function |
|---:|---:|---:|---:|:---|:---|
| 1 | 1.00 | 169.8 | 169.8 | httpcore | `<method 'recv' of '_socket.socket' objects>` |
| 2 | 220.00 | 24.9 | 47.5 | httpcore | `<built-in method builtins.isinstance>` |
| 3 | 2.00 | 24.0 | 52.3 | h11 | `h11/_headers.py:152(normalize_and_validate)` |
| 4 | 2.00 | 19.9 | 19.9 | httpcore | `<method 'send' of '_socket.socket' objects>` |
| 5 | 14.00 | 19.8 | 22.0 | other stdlib | `contextlib.py:108(__init__)` |
| 6 | 5.00 | 19.4 | 38.8 | httpx | `httpx/_models.py:144(__init__)` |
| 7 | 6.00 | 16.5 | 63.1 | h11 | `h11/_connection.py:272(_process_event)` |
| 8 | 11.00 | 15.2 | 26.7 | httpx | `httpx/_models.py:284(__getitem__)` |
| 9 | 27.00 | 14.9 | 14.9 | h11 | `<method 'fullmatch' of 're.Pattern' objects>` |
| 10 | 59.00 | 14.8 | 23.1 | httpx | `httpx/_models.py:166(encoding)` |
| 11 | 44.00 | 12.9 | 19.8 | httpcore | `httpcore/_models.py:19(enforce_bytes)` |
| 12 | 99.00 | 12.3 | 12.3 | httpx | `<method 'decode' of 'bytes' objects>` |
| 13 | 1.00 | 12.1 | 465.1 | httpcore | `httpcore/_sync/http11.py:65(handle_request)` |
| 14 | 30.00 | 11.5 | 16.2 | other stdlib | `<built-in method builtins.next>` |
| 15 | 27.00 | 11.3 | 30.7 | h11 | `h11/_util.py:84(validate)` |
| 16 | 3.00 | 10.1 | 41.3 | httpcore | `httpcore/_models.py:53(enforce_headers)` |
| 17 | 1.00 | 8.8 | 575.1 | httpx | `httpx/_transports/default.py:230(handle_request)` |
| 18 | 12.00 | 8.1 | 21.0 | other stdlib | `email/message.py:433(__setitem__)` |
| 19 | 22.00 | 7.6 | 7.6 | other stdlib | `<method 'match' of 're.Pattern' objects>` |
| 20 | 1.00 | 7.5 | 719.4 | httpx | `httpx/_client.py:1001(_send_single_request)` |
| 21 | 59.00 | 7.4 | 7.4 | httpx | `<method 'append' of 'list' objects>` |
| 22 | 1.00 | 7.3 | 523.6 | httpcore | `httpcore/_sync/connection_pool.py:199(handle_request)` |
| 23 | 3.00 | 7.3 | 305.3 | httpcore | `httpcore/_sync/http11.py:209(_receive_event)` |
| 24 | 4.00 | 7.3 | 108.9 | h11 | `h11/_connection.py:438(next_event)` |
| 25 | 2.00 | 7.1 | 32.7 | httpcore | `httpcore/_sync/connection_pool.py:270(_assign_requests_to_connections)` |

### Top 25 functions by own time, arm L, one-row read

| # | calls/req | own us | cum us | group | function |
|---:|---:|---:|---:|:---|:---|
| 1 | 1.00 | 129.6 | 129.6 | socket | `<method 'recv_into' of '_socket.socket' objects>` |
| 2 | 8.00 | 15.0 | 27.2 | http.client | `http/client.py:1323(putheader)` |
| 3 | 2.00 | 14.1 | 14.1 | http.client | `<method 'sendall' of '_socket.socket' objects>` |
| 4 | 8.00 | 8.1 | 20.5 | other stdlib | `email/message.py:506(get)` |
| 5 | 2.00 | 8.0 | 56.0 | other stdlib | `email/feedparser.py:218(_parsegen)` |
| 6 | 1.00 | 6.9 | 67.8 | http.client | `http/client.py:1369(_send_request)` |
| 7 | 1.00 | 6.9 | 19.6 | other stdlib | `email/feedparser.py:472(_parse_headers)` |
| 8 | 1.00 | 6.8 | 349.6 | lean_http (study L client) | `lean_http.py:267(request)` |
| 9 | 60.00 | 6.3 | 6.3 | other stdlib | `<method 'lower' of 'str' objects>` |
| 10 | 6.00 | 5.3 | 8.9 | other stdlib | `email/_policybase.py:310(header_source_parse)` |
| 11 | 1.00 | 4.9 | 14.4 | http.client | `http/client.py:1167(putrequest)` |
| 12 | 1.00 | 4.8 | 8.3 | http.client | `http/client.py:218(_read_headers)` |
| 13 | 1.00 | 4.3 | 238.8 | http.client | `http/client.py:329(begin)` |
| 14 | 27.00 | 4.0 | 4.0 | http.client | `<method 'encode' of 'str' objects>` |
| 15 | 4.00 | 3.9 | 19.6 | other stdlib | `email/message.py:608(get_content_type)` |
| 16 | 10.00 | 3.4 | 3.4 | other stdlib | `<method 'match' of 're.Pattern' objects>` |
| 17 | 29.00 | 3.3 | 3.3 | http.client | `<method 'append' of 'list' objects>` |
| 18 | 1.00 | 3.2 | 4.3 | socket | `socket.py:307(makefile)` |
| 19 | 9.00 | 3.1 | 3.9 | other stdlib | `email/feedparser.py:79(readline)` |
| 20 | 7.00 | 3.0 | 6.5 | other stdlib | `email/_policybase.py:298(_sanitize_header)` |
| 21 | 22.00 | 3.0 | 3.0 | http.client | `<built-in method builtins.hasattr>` |
| 22 | 9.00 | 2.9 | 6.8 | other stdlib | `email/feedparser.py:129(__next__)` |
| 23 | 1.00 | 2.8 | 2.8 | json | `json/encoder.py:207(iterencode)` |
| 24 | 8.00 | 2.5 | 134.0 | http.client | `<method 'readline' of '_io.BufferedReader' objects>` |
| 25 | 8.00 | 2.5 | 2.5 | http.client | `<method 'fullmatch' of 're.Pattern' objects>` |

### Top 25 functions by cumulative time, arm X, one-row read

| # | calls/req | own us | cum us | group | function |
|---:|---:|---:|---:|:---|:---|
| 1 | 1.00 | 1.4 | 995.4 | harness (routes.py, this script) | `routes.py:526(<lambda>)` |
| 2 | 1.00 | 3.1 | 993.5 | arcadedb_driver | `arcadedb_driver/__init__.py:162(query)` |
| 3 | 1.00 | 1.9 | 971.7 | httpx | `httpx/_client.py:771(request)` |
| 4 | 1.00 | 2.4 | 864.9 | httpx | `httpx/_client.py:879(send)` |
| 5 | 1.00 | 1.8 | 727.1 | httpx | `httpx/_client.py:930(_send_handling_auth)` |
| 6 | 1.00 | 1.7 | 721.8 | httpx | `httpx/_client.py:964(_send_handling_redirects)` |
| 7 | 1.00 | 7.5 | 719.4 | httpx | `httpx/_client.py:1001(_send_single_request)` |
| 8 | 1.00 | 8.8 | 575.1 | httpx | `httpx/_transports/default.py:230(handle_request)` |
| 9 | 1.00 | 7.3 | 523.6 | httpcore | `httpcore/_sync/connection_pool.py:199(handle_request)` |
| 10 | 1.00 | 2.3 | 470.3 | httpcore | `httpcore/_sync/connection.py:69(handle_request)` |
| 11 | 1.00 | 12.1 | 465.1 | httpcore | `httpcore/_sync/http11.py:65(handle_request)` |
| 12 | 3.00 | 7.3 | 305.3 | httpcore | `httpcore/_sync/http11.py:209(_receive_event)` |
| 13 | 1.00 | 2.4 | 274.9 | httpcore | `httpcore/_sync/http11.py:170(_receive_response_headers)` |
| 14 | 1.00 | 2.1 | 175.5 | httpcore | `httpcore/_backends/sync.py:124(read)` |
| 15 | 1.00 | 169.8 | 169.8 | httpcore | `<method 'recv' of '_socket.socket' objects>` |
| 16 | 5.00 | 3.0 | 131.7 | h11 | `<method 'join' of 'bytes' objects>` |
| 17 | 1.00 | 0.9 | 130.8 | httpx | `httpx/_models.py:876(read)` |
| 18 | 1.00 | 2.1 | 129.6 | httpx | `httpx/_models.py:1101(extract_cookies)` |
| 19 | 2.00 | 6.1 | 128.4 | httpx | `httpx/_models.py:884(iter_bytes)` |
| 20 | 2.00 | 4.6 | 110.9 | httpx | `httpx/_models.py:935(iter_raw)` |
| 21 | 1.00 | 3.3 | 110.4 | httpcore | `httpcore/_sync/http11.py:140(_send_request_headers)` |
| 22 | 4.00 | 7.3 | 108.9 | h11 | `h11/_connection.py:438(next_event)` |
| 23 | 1.00 | 5.1 | 105.0 | httpx | `httpx/_client.py:340(build_request)` |
| 24 | 3.00 | 2.7 | 82.9 | httpcore | `httpcore/_sync/http11.py:163(_send_event)` |
| 25 | 1.00 | 5.3 | 74.3 | httpx | `httpx/_models.py:1249(__init__)` |

### Top 25 functions by cumulative time, arm L, one-row read

| # | calls/req | own us | cum us | group | function |
|---:|---:|---:|---:|:---|:---|
| 1 | 1.00 | 1.0 | 365.4 | harness (routes.py, this script) | `routes.py:116(<lambda>)` |
| 2 | 1.00 | 1.5 | 364.0 | harness (routes.py, this script) | `routes.py:101(_post)` |
| 3 | 1.00 | 1.3 | 350.9 | lean_http (study L client) | `lean_http.py:327(post)` |
| 4 | 1.00 | 6.8 | 349.6 | lean_http (study L client) | `lean_http.py:267(request)` |
| 5 | 1.00 | 1.9 | 246.3 | http.client | `http/client.py:1415(getresponse)` |
| 6 | 1.00 | 4.3 | 238.8 | http.client | `http/client.py:329(begin)` |
| 7 | 1.00 | 2.4 | 135.7 | http.client | `http/client.py:296(_read_status)` |
| 8 | 8.00 | 2.5 | 134.0 | http.client | `<method 'readline' of '_io.BufferedReader' objects>` |
| 9 | 1.00 | 1.0 | 131.4 | socket | `socket.py:716(readinto)` |
| 10 | 1.00 | 129.6 | 129.6 | socket | `<method 'recv_into' of '_socket.socket' objects>` |
| 11 | 1.00 | 0.7 | 91.1 | http.client | `http/client.py:250(parse_headers)` |
| 12 | 1.00 | 1.7 | 82.1 | http.client | `http/client.py:236(_parse_header_lines)` |
| 13 | 1.00 | 1.6 | 79.8 | other stdlib | `email/parser.py:56(parsestr)` |
| 14 | 1.00 | 1.9 | 78.1 | other stdlib | `email/parser.py:41(parse)` |
| 15 | 1.00 | 0.6 | 68.5 | http.client | `http/client.py:1364(request)` |
| 16 | 1.00 | 6.9 | 67.8 | http.client | `http/client.py:1369(_send_request)` |
| 17 | 1.00 | 0.7 | 59.4 | other stdlib | `email/feedparser.py:173(feed)` |
| 18 | 2.00 | 1.5 | 57.4 | other stdlib | `email/feedparser.py:178(_call_parse)` |
| 19 | 2.00 | 8.0 | 56.0 | other stdlib | `email/feedparser.py:218(_parsegen)` |
| 20 | 8.00 | 15.0 | 27.2 | http.client | `http/client.py:1323(putheader)` |
| 21 | 8.00 | 8.1 | 20.5 | other stdlib | `email/message.py:506(get)` |
| 22 | 1.00 | 0.5 | 20.0 | http.client | `http/client.py:1351(endheaders)` |
| 23 | 1.00 | 6.9 | 19.6 | other stdlib | `email/feedparser.py:472(_parse_headers)` |
| 24 | 4.00 | 3.9 | 19.6 | other stdlib | `email/message.py:608(get_content_type)` |
| 25 | 1.00 | 2.2 | 19.5 | http.client | `http/client.py:1113(_send_output)` |

## 3. 5,000-row read (`sql.read5000`): the cost per row

Per request first, then the marginal cost of one extra row ((5,000-row request minus one-row request) / 4,999), which removes the fixed per-request cost shown in section 2. Calls: X 963.0 py calls per request (0.193 per row if divided by 5,000), L 178.0 (0.036 per row).

| group | X py calls | X C calls | X own us | X own % | X cum us | L py calls | L C calls | L own us | L own % | L cum us | X-L py calls | X-L own us |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| arcadedb_driver | 5.0 | 1.0 | 338.0 | 1.3 | 25778.4 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | +5.0 | +338.0 |
| httpx | 243.0 | 287.0 | 353.2 | 1.4 | 25798.1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | +243.0 | +353.2 |
| httpcore | 199.0 | 171.0 | 22686.9 | 88.0 | 23180.1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | +199.0 | +22686.9 |
| h11 | 261.0 | 213.0 | 389.7 | 1.5 | 405.4 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | +261.0 | +389.7 |
| json | 8.0 | 15.0 | 1771.9 | 6.9 | 1771.9 | 7.0 | 10.0 | 1530.0 | 6.2 | 1530.0 | +1.0 | +241.9 |
| socket | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 9.0 | 7.0 | 22710.7 | 92.0 | 22711.3 | -9.0 | -22710.7 |
| http.client | 5.0 | 4.0 | 13.1 | 0.1 | 67.1 | 51.0 | 134.0 | 203.8 | 0.8 | 23065.9 | -46.0 | -190.8 |
| lean_http (study L client) | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 10.0 | 12.0 | 66.1 | 0.3 | 24675.4 | -10.0 | -66.1 |
| harness (routes.py, this script) | 1.0 | 0.0 | 2.1 | 0.0 | 25780.5 | 2.0 | 0.0 | 6.4 | 0.0 | 24681.8 | -1.0 | -4.2 |
| other stdlib | 237.0 | 194.0 | 218.3 | 0.8 | 246.3 | 99.0 | 173.0 | 164.9 | 0.7 | 164.9 | +138.0 | +53.4 |
| other | 4.0 | 1.0 | 5.2 | 0.0 | 5.2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | +4.0 | +5.2 |
| **total** | 963.0 | 886.0 | 25778.3 | 100.0 | - | 178.0 | 336.0 | 24681.8 | 100.0 | - | +785.0 | +1096.5 |

Marginal cost per extra row:

| group | X py calls/row | X C calls/row | X own ns/row | L py calls/row | L C calls/row | L own ns/row |
|:---|---:|---:|---:|---:|---:|---:|
| arcadedb_driver | 0.0000 | 0.0000 | 66.1 | 0.0000 | 0.0000 | 0.0 |
| httpx | 0.0028 | 0.0004 | 23.5 | 0.0000 | 0.0000 | 0.0 |
| httpcore | 0.0044 | 0.0012 | 4467.9 | 0.0000 | 0.0000 | 0.0 |
| h11 | 0.0108 | 0.0028 | 35.4 | 0.0000 | 0.0000 | 0.0 |
| json | 0.0000 | 0.0000 | 350.4 | 0.0000 | 0.0000 | 303.6 |
| socket | 0.0000 | 0.0000 | 0.0 | 0.0004 | 0.0006 | 4515.6 |
| http.client | 0.0000 | 0.0000 | 1.2 | 0.0000 | 0.0000 | 21.2 |
| lean_http (study L client) | 0.0000 | 0.0000 | 0.0 | 0.0000 | 0.0000 | 9.5 |
| harness (routes.py, this script) | -0.0002 | 0.0000 | 0.0 | -0.0002 | 0.0000 | 0.7 |
| other stdlib | 0.0052 | 0.0036 | 12.8 | 0.0000 | 0.0000 | 13.6 |
| other | 0.0000 | 0.0000 | 0.5 | 0.0000 | 0.0000 | 0.0 |
| **total** | 0.0230 | 0.0080 | 4957.8 | 0.0002 | 0.0006 | 4864.3 |

## 4. How to use this

Fixed cost per call is section 2 (the groups where X has more calls and more own time than L); cost that grows with the answer is section 3. A group that matters and that the driver owns (arcadedb_driver, attrs, json, the harness closure) can be changed inside the driver; httpx, httpcore, h11, anyio and sniffio are the transport and change only with another transport helper. The top-25 lists name the functions. Nothing here is a timing: the timed figures stay those of the study.
