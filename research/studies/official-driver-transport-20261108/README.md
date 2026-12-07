<!-- REMOVE WHEN: the study is reported (figures in ArcadeData/arcadedb-drivers#187 and the issues trail) or dropped. Designed 2026-11-08 08:47:51 KST (output of `date`); NOTHING in this folder was run on the timed lane: no server, no timed client. Static checks and a scorer smoke test on synthetic copies of the old results only. -->
# official-driver-transport: does the http.client transport of the prototype close the gap of the official Python driver to lean HTTP (designed 2026-11-08 08:47:51 KST)

**Question.** The released `arcadedb-driver` 0.4.0 (arm X, httpx) costs about 2.0x the lean `http.client` client (arm L) on a one-row read, 3x CPU, and is at parity on big reads (study `official-driver-protocol-20261107`, rerun v2, digest `research/official-driver-protocol-digest-20261108.md`: verdict SLOW on `sql.read1`, `cy.read1`, `sql.read100`, `sql.update1`, `sql.tx1`). Our prototype `ArcadeDBServer(..., transport="http.client")` (arm T; ArcadeData/arcadedb-drivers#187) carries `query`, `command` and `begin`/`commit`/`rollback` over one pooled `http.client` connection. Is T fast enough against lean HTTP on those five figures, and how much faster than the released driver is it? The study measures; it does not decide whether upstream adopts the transport (maintainers decide, we suggest).

## Arms (DECISIONS #240 point 1)

Reference **A = L**. Each arm is a fresh client process in its own `uv run --no-project` environment, offline, Python 3.14, the same shared libraries in every arm (`env.sh LIBS`, byte-identical to the old study); arms differ only by the arcadedb driver wheel, installed by absolute path and checked by sha256 (`uvrun.sh`).

| arm | client | wheel | role |
|---|---|---|---|
| L | lean `http.client`, keep-alive (the old study's copy) | none | headline reference (A), the floor on the same protocol |
| X | released `arcadedb-driver` 0.4.0, httpx | `wheels-released/`, sha256 `00fd23e3c3e7...` (PyPI) | the released client; reference pair L to X replicates the old gating pair |
| T | prototype `arcadedb-driver` 0.4.0 with `transport="http.client"` | `wheels-transport/`, sha256 `95a2a8d53a30...` (fork branch `feat/187-http-client-transport`, commit `314151bedbbf`, on main `3e49b43`) | the arm under test |
| Z | = X again | as X | A/A control: the band of the pair T to X |

No compatibility-protocol reference group (P, B, M, D), no gRPC, no 0.2.0: headline arms only. T carries `query`, `command` and the transaction calls over `http.client`; `ping` (`srv.ready()`), `ndjson.read5000` (`query_stream`) and `cy.bulk` (`batch_load`) stay on httpx on purpose, so T against X on those three is a noise reference, not an effect.

**Same version string, told apart by hash.** The prototype wheel is `arcadedb_driver-0.4.0-py3-none-any.whl` like the release. They are separated by path (`wheels-released/` against `wheels-transport/`; uv caches a path wheel under its path, to my knowledge, not verified here) and never trusted to that: `uvrun.sh` checks the wheel's sha256 before each start, `envcheck.sh` builds each environment and compares `arcadedb_driver/__init__.py` with the pinned sha256 (INIT_SHA_X, INIT_SHA_T in `env.sh`; the two files differ) in the order T X Z L X T, and every RESULT carries `transport_used` and the same hash, read from the live objects by `client-t/transport_t.py`. The scorer makes any mismatch INVALID.

## Unit, ops, layout

One unit: `native` (`arcadedata/arcadedb:26.11.1-native`, image id and engine build pinned in `env.sh`, the old study's native unit; `server.sh` is a byte copy, container `odt-native`). The old digest shows the JVM unit gave the same picture; a second unit is a later option.

The 14 speed ops of the old study, so the tables line up: `ping`, `sql.noop`, `sql.read1`, `cy.read1`, `sql.read100`, `cy.read100`, `sql.read5000`, `ndjson.read5000`, `sql.update1`, `sql.tx1`, `sql.ins200`, `vec.sql`, `sql.bulk`, `cy.bulk`. **Gating (five, the figures that failed):** `sql.read1`, `cy.read1`, `sql.read100`, `sql.update1`, `sql.tx1`. The other nine are reported in every pair and never decide. Layout, knobs and the untimed cleanup are the old study's: server container and client on the timed pair 6,7 while a unit-round holds the shared timed lock (container on 4,5 between rounds), CALLS 2000, WARM 500, memory cap 3 g, loopback ports, `night_arm_gate` before each run, arms rotated by round/2 and reversed on odd rounds, round 0 dropped by `ab.py --noise`. `client-t` cleanup restores `Person.age` and raises STATE-DRIFT, as `client-v2`.

## Rule (written before any run, 2026-11-08 08:47:51 KST; DECISIONS #240 points 1 to 11, as the old README)

1. **Question and arms:** above; each arm pinned by wheel sha256 and by the installed driver file's sha256, the image by id (checked at every server start); the arm identity and transport lines are in every RESULT.
2. **Figure roles.** Gating: p50 of the five figures, pair L to T (ratio T/L). Control: X to Z (ratio Z/X) on the same five. Reported, never deciding: L to X (X/L, replicates the old gating pair), T to X (X/T, the improvement: above 1 means the released driver is slower than the prototype), p95, p99, client CPU of the gating, reference and improvement pairs, server CPU and peak RSS, and all nine other ops.
3. **Verdict (intersection).** FAST ENOUGH only if EVERY gating figure has the CI upper end of T/L below **1.30** (the standing fairness line of DECISIONS #169 rule 1, kept, not tightened after the old numbers) and the A/A control holds; SLOW if any gating figure has its CI lower end above 1.30; GRAY otherwise. 95% CI of the median of paired ratios by `tools/ab.py`.
4. **Validity before verdict.** INVALID (rerun, report nothing): the A/A control median outside [0.97, 1.03] on a gating figure, a COLLISION, an arm-identity mismatch (shared libraries differ, an arm has the wrong or no driver wheel, or the wrong `transport_used`: T must be `http.client` with the `transport` option and 5 probe requests, X and Z `httpx` without it, L `lean`, the driver file hashes as pinned), or different answer digests between any of L, X, T, Z for one op (T must equal X, and both lean). WEAK (rerun, report nothing): fewer than 10 clean pairs on a gating figure at the cap, or a gating figure with no result for T.
5. **Stopping rule.** Rounds 0..12, then +2 at a time up to round 20, only for WEAK (never for INVALID, never because a result looks close).
6. **Confirmatory rerun.** A GRAY gets at most ONE rerun (`OUT=ab-native-t-r2`), identical arms, pins and rule, final; both runs reported.
7. **Not decided here.** Whether upstream adopts the transport, flips the default, or what the benchmark harness uses (DECISIONS #258 made the official driver the headline whatever it measures). The study supplies the numbers for the #187 thread.
8. **Changes after a run** are a new study. 9. **Reporting.** Intervals only; every number generated by `score_t.py` into `ab-score.md`; the prototype commit, both wheels and the image are named; invalid and weak runs stay on disk with their reason. 10. **Precedent.** This rule was written before the first run of this study (stamp above); `README.md` is in `SHA256SUMS`, so the launcher stops if it changes.
11. **Repetition standard and resource profile (DECISIONS #240).** The decision sits at the 1.30 line, so effects below 1.3x must be resolved: at least 10 clean pairs per gating figure (rounds 0..12 give 12 after round 0 is dropped). Resource figures are information only: client CPU per call, server CPU by cgroup, peak RSS by the VmHWM reset-and-read of point 11.8; no probe inside the timed loop.

## What differs from the old study (`official-driver-protocol-20261107`, rerun v2; its files are untouched)

- One unit, arms L X T Z, no reference group, gRPC or 0.2.0. Gating five figures instead of seven (`sql.read5000` and `sql.bulk` became information); gating pair T against L instead of X against L; the threshold 1.30 is the same.
- New: arm T (`client-t/transport_t.py`, route `off_http_t`), `wheels-transport/`, `wheels-released/` (a copy of the old X wheel), `envcheck.sh`/`envcheck.py`, `score_t.py`, `run_ab_t.sh`. `client-t/speed_client.py` is `client-v2/speed_client.py` plus 8 added lines and 1 changed (docstring note, `sys.path` and import of `transport_t`, `off_http_t` in `extras()` and `make_route()`, `transport_used`/`transport` in the RESULT through an untimed probe before and a read after the timed phase). `inputs/` and `server.sh` are byte copies.
- Scorer: the old checks, plus the transport identity above; no verdict is printed when the run is INVALID (the old scorer printed one after an A/A failure); `invalid.txt` next to `weak.txt`.
- Launcher: the v2 dry gate kept (real line refuses unless `ab-native-t-dry` is scored with a RESULT for L X T Z in rounds 0 and 1 and no `answers differ` or `arm identity` line); STATE-DRIFT stops the leg, and so does a RESULT whose `transport_used` is not the arm's; `score_t.py` runs through uv, not the system python3; extra rounds only for WEAK.
- Environment: container name `odt-native` (the old one was `odp-native`), default OUT `ab-native-t`. Not carried over: the correctness matrix and `release.sh` (T's answers are compared by digest against X and L in every run; the upstream test suite covers the transport), `PINS` (the arms are pinned by wheel and image id; no repo pin to go stale).

## Estimate (script-generated by `estimate.py` into `estimate.out`; ESTIMATE, from the old study's measured round times)

```
measured, old native rerun (ab-native-r2): 153 runs, 17 rounds, arms B D G L M O P X Z
  median run seconds per arm: B 4.4, D 1.0, G 47.5, L 37.2, M 0.9, O 46.1, P 10.8, X 43.6, Z 43.7
  mean gap between runs of a round 1.8 s, mean gap between rounds 89.9 s, mean round span 4.2 min, whole run 1.58 h
  model check on the old 9 arms: round 5.7 min x 17 rounds = 1.60 h against measured 1.58 h
ESTIMATE, this study (arms L X T Z, T assumed = X per run, CALLS=2000 WARM=500, native only):
  unit-round 4.4 min (runs 37/44/44/44 s + 3 gaps of 2 s + 90 s between rounds)
  real line, rounds 0..12 (13 unit-rounds): about 1.1 h typical
  real line at the cap (rounds 0..20, only for WEAK): about 1.6 h
  dry line (2 unit-rounds at CALLS=200 WARM=50, upper bound = full-size rounds): at most 15 min, plus the same start-up
  range: x0.7 .. x1.5 of typical for run seconds and gate waits (the old study's own band); the dry run replaces all of this
```

## Files

`env.sh` (every pin), `SHA256SUMS` (generated by `make_sums.sh`: scripts, this file, the queue lines, `inputs/`, both wheels), `uvrun.sh`, `envcheck.sh`, `envcheck.py`, `server.sh`, `client-t/` (`speed_client.py`, `transport_t.py`), `inputs/` (the old study's copy of the protocol-audit-3 client code), `run_ab_t.sh`, `score_t.py`, `estimate.py`, `estimate.out`, `QUEUE-LINES.txt` (not appended anywhere), `README-RUN.md` (how to run and read it), `wheels-released/`, `wheels-transport/`.
