<!-- REMOVE WHEN: the httpx2 question of ArcadeData/arcadedb-drivers#207 is settled. PRIVATE (this notes repository has no remote). Written 2026-11-28 KST before any run of this kit on the benchmark host. -->
# hx2-client: client-only cost of a one-row query on httpx, httpx2, and http.client

The rules that decide the result are sections 3 to 7.

## 1. Question

On a quiet, pinned host, what does a one-row `query()` through `arcadedb-driver` cost the client on `httpx`, on `httpx2` (the ported driver, and the unported one after `httpx2.alias_httpx()`), and on `transport="http.client"`? And do the figures of my earlier hand run (busy laptop, posted on #207 on 2026-11-28 and then deleted) reproduce? It was: `httpx` 233 us, `httpx2` through the alias 193 us (ratio 0.828), `http.client` 61 us (ratio 0.262).

## 2. What this kit does NOT answer (dropped when the work was cut short, none of it written)

Everything against a real ArcadeDB server: one-row command, transaction, 100-row and 5,000-row read, NDJSON stream, batch load, large request body, a new client or a new connection per call, threads sharing one client, many concurrent async calls, the async client at all, client memory on those workloads, and both server images (JVM and native 26.11.1). So this kit cannot decide the switch for a real user. It only checks the client-cost figures. Also not covered: TLS, HTTP/2, proxies, a network that is not loopback, other Python versions, free-threaded Python, the gRPC driver.

## 3. Pins and arms

| arm | driver source | HTTP library | role |
| --- | --- | --- | --- |
| `httpx` | `src/main` (upstream `634e3c9`) | `httpx` 0.28.1 | baseline |
| `aa` | the same, same environment, separate process | `httpx` 0.28.1 | A/A control |
| `alias` | `src/main` | `httpx2` 2.16.2 through `httpx2.alias_httpx()` | the method of the earlier run |
| `httpx2` | `src/spike` (the ported driver, commit in `config.env`) | `httpx2` 2.16.2 | the real switch |
| `http.client` | `src/main`, `transport="http.client"` | `http.client` (the client object is still `httpx`'s) | the option that exists today |

- Python 3.12.13. Each arm group has its own `uv.lock` (`arms/`); the shared dependencies (anyio, idna, attrs, typing-extensions, websockets, h11) are at the same versions in all three.
- Server: a canned keep-alive HTTP/1.1 server in `hx2_client.py` (`serve`), one fixed row, on `127.0.0.1`.
- Host: the mini, lane `compare1` (2 cpus), claimed as `compute`, turbo off, governor `powersave`. The client is pinned to the first cpu of the lane, the canned server to the second.
- `SHA256SUMS` pins every file of the kit; the job refuses to start when one differs.

## 4. Workload and figures

Each run is a fresh process: import the driver, one checked call, 2,000 warm-up queries, then 4,000 timed ones (`SELECT FROM Person WHERE id = :id`, one parameter), then one checked call.

- Deciding figure: `wall_us`, the timed wall time divided by 4,000 (what the earlier run measured).
- Information only, never deciding: `p50_us`, client `cpu_us` per call, `import_ms`, resident memory after the import, peak resident memory of the process.

## 5. Rounds, estimator, and verdicts

- 20 rounds, fixed. A round is the five arms, one process each, in a rotating order that also reverses every five rounds, so each arm takes each position equally often. No round is added or removed after the first run.
- Before a round the job waits until the package is at most 70 C, at most 180 s.
- A round is clean when the throttle time of the two cpus plus the package is at most 1 percent of the round's wall time and readable. Fewer than 16 clean rounds: WEAK, nothing reported (exit 3).
- Ratio of a round: the arm's value divided by the `httpx` value of the same round. Estimate: the median of the ratios over the clean rounds, with a 95 percent percentile bootstrap interval (10,000 resamples, seed 1) and the lowest and highest round.
- A/A: when the `aa` / `httpx` median of a figure is outside [0.97, 1.03], that figure is INVALID and reports no ratio.
- Verdict of a ratio, in this order: WEAK (interval upper end divided by lower end above 1.10, no ratio reported); LESS (upper end below 0.97); MORE (lower end above 1.03); WITHIN (whole interval in [0.97, 1.03]); otherwise AT THE EDGE.
- The earlier figures (`alias`, `http.client`, wall only): REPRODUCED when the median ratio is within 0.05 of the earlier ratio, else NOT REPRODUCED. `httpx2` / `alias` is also printed: whether the real port costs what the alias costs.

| Limit | Why |
| --- | --- |
| margin 3 percent | the margin my other registrations use for "no difference that matters" |
| A/A in [0.97, 1.03] | the same code against itself must not move by more than the margin |
| width 1.10 | the effects in question are 17 percent and 74 percent; 10 percent of width separates them from nothing |
| tolerance 0.05 | the earlier run was on another CPU with other work beside it |
| 20 rounds, 16 clean | twice the 10 runs per arm my rule asks for effects below 1.3x, with 4 rounds of room for throttled ones |

## 6. Validity and smoke

- The job stops at once (exit 4) when a run fails a check: wrong rows, the wrong library loaded for the arm, the alias not in force, or the wrong transport in use. It refuses to start (exit 2 or 5) on a wrong sum, lane, core set, turbo, governor, or a failed `uv sync`. A halted job resumes: finished rounds are kept.
- `OUT=smoke`: one round, 20 warm-up and 50 timed calls per arm. It runs the analysis code on that data and throws the text away. It prints which runs passed and no figure. Queue the main run only after a passed smoke.

## 7. Reruns, changes, reporting

- A first run with a deciding figure INVALID or WEAK runs once more, unchanged (`OUT=main-r2`), and the second run is the one reported. No other rerun.
- Any change of arms, workload, limits, or pins after a timed run is a new study.
- Every posted number is copied by script from `analysis.txt` or `rounds/*.json`. Ratios with intervals, never a lone percentage.

## 8. State

Prepared 2026-11-28 KST. Nothing queued, nothing copied to the mini, nothing timed.

Checks done in GitHub Actions on the fork `humemai/arcadedb-drivers`, branch `spike/207-httpx2`, workflow `hx2 smoke (fork only)`, run 46124792402 at `d6f047d`, passed (no figure reported): `compile()`, pyflakes, `selftest` (the verdict rules on made-up values), the three locked environments (Python 3.12) from `git archive` of the two commits, and `study smoke` with the client on cpu 0 and the server on cpu 1. The kit's `hx2_client.py` and `arms/` are byte-identical to the branch's `spike/hx2/`. `run_ab.sh` itself has only been parsed (`bash -n`); its host checks, its `uv sync` flags, and Python 3.12.13 on the mini are first exercised by `OUT=smoke` there.

Estimate (not measured): smoke about 0.05 h, mostly the first `uv sync`; main about 0.15 h (20 rounds of 5 processes of about 2 to 3 s each), at most 0.25 h with gate waits.

Queue (Tower, `host=mini`, `lane=compare1`, `cell_class=compute`, `memory_gb=2`, `issue=adhoc`): `smoke` first, then `main`. Copy first: `rsync -a hx2-client-20261128 mini:humem-drill/repros/`.
