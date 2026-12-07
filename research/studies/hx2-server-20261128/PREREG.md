<!-- REMOVE WHEN: the httpx2 question of ArcadeData/arcadedb-drivers#207 is settled. PRIVATE (this notes repository has no remote). Written 2026-11-28 KST before any run of this kit on the benchmark host. -->
# hx2-server: what an `arcadedb-driver` user would feel from httpx2 against a real ArcadeDB server

The rules that decide the result are sections 4 to 8. The client-only kit beside this one (`../hx2-client-20261128`) is a separate study and is not changed by this one.

## 1. Question

On a quiet, pinned host, with the official ArcadeDB 26.11.1 server in a container: what do a one-row `query()`, a one-row `command()` in a transaction, a 100-row read, a 5,000-row read, and a batch load cost the client (wall time, CPU, memory) on `httpx`, on the ported `httpx2` driver, and on `transport="http.client"`? And is `httpx2` worth its breaking changes for a user of the driver (section 7)?

## 2. What this kit does NOT answer

- A network between client and server. Both are on one host (the container's bridge address), which is the best case for seeing a client difference. Over a network every call also pays the round trip, so the same difference in microseconds is a smaller share. The kit prints the difference in microseconds so it can be set against a round trip.
- Another server: the native image, other versions, more than one server core (the server has one cpu here; with a faster server the client's share is larger, with a slower one smaller), or databases on a real disk. The databases are on tmpfs, so the commit and batch figures hold no disk time, which again flatters any client difference.
- Concurrency: threads sharing one client, many calls at once, the async client at all.
- A new client or a new connection per call, TLS, HTTP/2, proxies, NDJSON streams, large request bodies other than the one batch.
- Import time (the client-only kit records it), memory over a long-running process, other Python versions, free-threaded Python, the gRPC driver, the `httpx2.alias_httpx()` method.
- Reasons for the switch other than speed and memory (maintenance and security fixes of the two libraries, their future).
- Absolute figures for a page or a paper: this is a compare lane of two cpus. Ratios are the result; microseconds belong to this host and this lane.

## 3. Pins, arms, server

| arm | driver source | HTTP library | role |
| --- | --- | --- | --- |
| `httpx` | `src/main` (upstream `634e3c9`) | `httpx` 0.29.0 | baseline |
| `aa` | the same, same environment, separate process | `httpx` 0.29.0 | A/A control |
| `httpx2` | `src/spike` (the ported driver, `d6f047d`) | `httpx2` 2.16.2 | the real switch |
| `http.client` | `src/main`, `transport="http.client"` | `http.client` (the client object is still `httpx`'s) | the option that exists today |

- `httpx` 0.29.0 was released on 2026-11-26 and the driver requires `httpx>=0.27`, so a new install gets it. The client-only kit used 0.28.1: its `httpx` figures and this kit's are not the same baseline. The release notes of 0.29.0 name no speed change (as told to me; not read by this kit).
- `httpx2` 2.10.0 states that typical requests got about 8 percent faster because cookie extraction is skipped for a response without a `Set-Cookie` header. The kit records once per run, with `http.client` and no library in between, whether the server sends that header on query, command, begin, commit, and batch (`$OUT/set_cookie.txt`, and the first line of `$OUT/analysis.txt`). It is a note beside the result and decides nothing.
- `transport="http.client"` carries `query()`, `command()`, and the transaction calls, not `batch_load()`: the batch cell has three arms.
- Python 3.12.13. One `uv.lock` per driver environment (`arms/`). The `httpx` lock is the client-only kit's with `httpx` moved to 0.29.0 (`uv lock --upgrade-package httpx`).
- Server: `arcadedata/arcadedb@sha256:22a049898f34f01c256b56a1ba95fb01d32e5e14755d3c4367415c8e55ae5035` (tag 26.11.1, JVM; on the mini already on 2026-11-28). The image's own JVM and garbage collector settings, except a fixed heap (`-Xms2g -Xmx2g`) and no remote JMX. Container memory 4 GB, no swap; databases on a 1 GB tmpfs; bridge network, no published port; a random password per run. One server for the whole run.
- Host: the mini, lane `compare1` (cpus 0,2), claimed as `compute`, `memory_gb` 6, turbo off, governor `powersave`. Every client process is pinned to the first cpu of the lane, the server container to the second (`--cpuset-cpus`, label `humemops.job=$HUMEMOPS_JOB`, so the Worker counts the container as the job's own).
- `SHA256SUMS` pins every file of the kit; the job refuses to start when one differs.

## 4. Cells and one process

Each measurement is a fresh client process: import the driver, one fully checked call, the warm-up calls, the timed calls, one fully checked call.

| cell | one call | warm-up | timed |
| --- | --- | --- | --- |
| `query1` | `query()`, one row by an indexed id, one parameter | 2,000 | 4,000 |
| `txcommand` | one transaction around a one-row `UPDATE` through `command()`: begin, command, commit (three requests) | 500 | 1,500 |
| `read100` | `query()` returning 100 rows | 500 | 1,500 |
| `read5000` | `query()` returning 5,000 rows | 20 | 100 |
| `batch` | one `batch_load()` of 5,000 vertices and 5,000 edges | 2 | 12 |

- Rows of the read cells: three properties (integer, short string, float) plus the server's own fields.
- The batch database is dropped and created again before every batch process, so every arm loads into the same state.
- Before round 0, one discarded `httpx` process per cell warms the server up.

## 5. Pairs, rounds, order

- 24 rounds, fixed. A round is the five cells; the cell that goes first rotates by round. Inside a cell the arms run back to back (a block), one process each, in an order that rotates by round and reverses in every second block of as many rounds as there are arms, so each arm takes each position equally often (checked by `selftest`). No round is added or removed after the first run.
- Pairs, each a ratio inside one round: `httpx2` / `httpx` (decides), `http.client` / `httpx` (decides), `http.client` / `httpx2` (information only), and `aa` / `httpx` (the control).
- Before a round the job waits until the package is at most 70 C, at most 60 s.
- A block (one cell in one round) is clean when the throttle time of the two cpus plus the package is readable and at most 1 percent of the block's wall time. Fewer than 18 clean blocks of a cell: that cell is WEAK and nothing of it is reported (exit 3).

## 6. Figures and what counts as a difference

- Deciding figure: `wall_us`, the timed wall time divided by the number of timed calls (everything the user waits for, garbage collection included).
- Information only for the exit code: `p50_us`, client `cpu_us` per call, `rss_import_kib` (resident memory after the import), `rss_peak_kib` (peak resident memory of the process).
- Estimate: the median over the clean rounds of the round's ratio, with a 95 percent percentile bootstrap interval (10,000 resamples, seed 1), the lowest and highest round, and the median difference in the figure's unit with its interval.
- A/A, per cell and figure: when the `aa` / `httpx` median is outside [0.97, 1.03], that figure of that cell is INVALID and reports no ratio.
- Verdict of a ratio, in this order: WEAK (interval upper end divided by lower end above 1.10, no ratio reported); LESS (upper end below 0.97); MORE (lower end above 1.03); WITHIN (whole interval in [0.97, 1.03]); otherwise AT THE EDGE.
- A difference is a LESS or a MORE with a valid A/A. WITHIN means no difference that matters. AT THE EDGE, WEAK, and INVALID are no finding either way.

| Limit | Why |
| --- | --- |
| margin 3 percent | the margin my other registrations use for "no difference that matters" |
| A/A in [0.97, 1.03] | the same code against itself must not move by more than the margin |
| width 1.10 | wider than that cannot tell the 10 percent of section 7 from nothing |
| 24 rounds, 18 clean | more than twice the 10 runs per arm my rule asks for effects below 1.3x, divisible by 3 and 4 arms |

## 7. Is httpx2 worth it for a driver user

What the switch breaks for a user, observed with the ported driver (`httpx2` 2.16.2, and `httpx` 0.28.1 installed beside it as in an existing application; GitHub Actions run 46124792402 on the fork; not repeated with 0.29.0):

| code written for the driver today | on the ported driver |
| --- | --- |
| `except httpx.HTTPError` around a call (both transports) | no longer catches: `httpx2.ConnectError` goes through |
| `timeout=httpx.Timeout(5.0)`, on the server object or per call (both transports) | `TypeError` |
| per-call `timeout=httpx.USE_CLIENT_DEFAULT` | `TypeError` |
| `httpx_args={"transport": httpx.HTTPTransport()}` or `httpx.MockTransport(...)` | `AssertionError` |
| `httpx_args={"limits": httpx.Limits(...)}` | still works |
| `raw.get_httpx_client()` | an `httpx2` client, not an `httpx.Client` |
| `raw.set_httpx_client(httpx.Client())` | `TypeError` on the next call |
| `respx.mock()` around a driver call | intercepts nothing, the request goes to the network |
| the `User-Agent` sent | `python-httpx2/2.16.2` |

So every user who names an `httpx` type has to edit code, and tests that mock with `respx` stop mocking. The bar, set before any timed run, and applied by the script to `httpx2` / `httpx` (last line of `analysis.txt`):

- Gain that is worth it: `query1` or `txcommand` (the calls an application makes in volume) has its whole interval of `wall_us` at or below 0.90, that is at least 10 percent less wall time per call on a real server.
- Cost: in any cell, the whole interval of `wall_us` above 1.03, or of `rss_peak_kib` above 1.10.
- Only readings with a valid A/A, enough clean rounds, and a verdict other than WEAK count.

| answer, taken in this order | when |
| --- | --- |
| MIXED | a gain and at least one cost |
| NOT WORTH IT | `query1` and `txcommand` are both read and both have their whole interval above 0.90 |
| WORTH IT | a gain, no cost, and every cell has a wall time reading |
| UNDECIDED | anything else, including an interval of a common call that straddles 0.90 with no gain on the other |

Why 10 percent: the cost is paid once by every user who touches an `httpx` name, so the gain has to be one a user can notice; this setup (one host, tmpfs) is the most favorable one for it; and the library's own figure for typical requests is about 8 percent before any server time. The bar is a judgment, and it can only be changed before the first timed run.

`http.client` / `httpx` is printed beside it: what a user can get today, per client object, without any breaking change (not for `batch_load`). When that ratio is well below `httpx2` / `httpx`, a user who needs speed has it without the switch. This is a reading for the decision, not part of the rule.

## 8. Validity, smoke, reruns, reporting

- The job stops at once (exit 4) when a run fails a check: wrong server version, server not ready in 180 s, wrong rows, wrong library loaded for the arm, wrong transport in use, writes that did not all commit, or a run longer than 600 s.
- It refuses to start (exit 2 or 5) on a wrong sum, lane, core set, missing job name, turbo, governor, a failed `uv sync`, or, for `main`, an absent server image. It is stopped after 2 hours (exit 124). The server container is removed when the job ends; its log is `$OUT/server.log`.
- A halted job resumes: finished rounds are kept; the server and its rows are made again.
- `OUT=smoke`: the whole path with very few calls, one round. It pulls the image by digest if the host lacks it, runs the analysis code on its data, and throws the text and the data away. It prints which checks passed and the `Set-Cookie` line, and no figure of any arm. Queue `main` only after a passed smoke.
- A first run with a deciding figure INVALID or WEAK runs once more, unchanged (`OUT=main-r2`), and the second run is the one reported, whole. No other rerun.
- Any change of arms, workload, limits, or pins after a timed run is a new study.
- Every posted number is copied by script from `analysis.txt` or `rounds/*.json`. Ratios with intervals, never a lone percentage.

## 9. State

Prepared 2026-11-28 KST. Nothing queued, nothing copied to the mini, nothing timed.

Checks done in GitHub Actions on the fork `humemai/arcadedb-drivers`, branch `spike/207-hx2-server`, workflow `hx2 server smoke (fork only)`, run 46127321831 at `bfc508d`, steps passed: `bash -n`, shellcheck, `compile()`, pyflakes, `selftest` (the verdict rules, the rule of section 7, and the arm order, on made-up values), the lock of the `httpx` arm, the refusals of `run_ab.sh` (exit 2 and 5), and `OUT=smoke` through `run_ab.sh` against the pinned server image (no figure reported). The CI runner ran with `HX2_CI=1`, so the turbo and governor checks, and the Worker's view of the container, are first exercised on the mini. Before sealing, the kit's `hx2_server.py`, `run_ab.sh`, `config.env`, and `arms/` were compared byte for byte with the branch (`spike/hx2-server/`, `spike/hx2/arms/httpx2`), and `src/` file by file with the two pinned commits.

Estimate (not measured on the mini): smoke about 0.1 h with the first `uv sync`; main about 0.5 to 1 h including gate waits; the job stops itself at 2 h. The `pace` step of the same workflow prints the wall time of one round with the main call counts on a CI runner.

Queue (Tower, `host=mini`, `lane=compare1`, `cell_class=compute`, `memory_gb=6`, `issue=adhoc`): `smoke` first, then `main` after a passed smoke. Copy first: `rsync -a hx2-server-20261128 mini:humem-drill/repros/`.
