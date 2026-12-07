# GAV restore after reopen: example 21 Phase 6 fails on the synced engine (7f65a6e642)

Written 2026-10-22 by the investigation agent. Status: confirmed, bisect between 26.10.2 and the 2026-10-19 SNAPSHOT image RUNNING (see "Bisect state").

## Symptom

`bindings/python/examples/21_graph_analytical_view_sql.py`, Phase 6 (reopen, `wait_for_gav_status(READY)`, then `require(nodeCount == expected)`).
`schema:graphAnalyticalViews` answers `status=READY nodeCount=0 edgeCount=0` right after the reopen, and keeps answering it for as long as nothing queries the view (polled 20 s).
The records are all there (`City=135000`, `ROAD=539955`). The example's `wait_for_gav_status` returns on the first READY, so it sees the 0.

## Results (scripts: `make_probe.py` derives `ex21_probe.py` from the repo example without touching the repo; `run_probe.sh`)

| engine | scale | runs | result | restored (nodeCount / edgeCount) |
|---|---|---|---|---|
| PyPI arcadedb-embedded 26.10.2 (py3.14) | default (135000 / 539955) | 3 | PASS 3/3 | 135000 / 539955 |
| synced wheel 7f65a6e642 (py3.12) | default | 3 | FAIL 3/3 | 0 / 0 (READY, unchanged after 20 s) |
| synced wheel | 2,800 nodes | 1 | PASS | 2800 / 11185 |
| synced wheel | 27,000 nodes | 1 | PASS | 27000 / 107975 |
| synced wheel | 67,500 nodes | 1 | FAIL | 0 / 0 |
| engine jar of image 26.10.2 swapped into the wheel tree, 67,500 nodes | | 1 | PASS | 67500 / 269955 |
| engine jar of image 26.11.1-SNAPSHOT (2026-10-19 20:28Z) swapped in, 67,500 nodes | | 1 | **FAIL** | 0 / 0 |

Deterministic at default scale (3/3). The size threshold sits between 27,000 and 67,500 nodes (why is not established).

## Two findings that change the question

1. **The 2026-10-19 SNAPSHOT image already fails.** Its engine jar (`docker cp` from `arcadedata/arcadedb:26.11.1-SNAPSHOT`) fails the probe at 67,500 nodes, so the regression is NOT among the commits after the image (the #10545/#10546/#10550 sync). It is between 26.10.2 (`e5040d0339`, 2026-10-15) and the image. CI passing with the image does not contradict this: the image fails at the 50k scale used here; whether it fails at the default 135k scale was not run (needs the same swap at default scale: one run, about 2 min).
2. **The mechanism is the deferred restore, not a lost view.** `GraphAnalyticalView.persistCsrIfPossible()` (called from `shutdown()`) writes `gav-<name>.csr` for a READY view. On the next open `mayHavePersistedCsr()` is true, so `restoreFromDiskOrBuildAsync()` only sets `pendingDiskRestore = true; status = READY` (lazy restore, #6632). `FetchFromSchemaGraphAnalyticalViewsStep` then takes the "not built" branch because `liveView.isBuilt()` is false: it prints `status = liveView.getStatus()` (READY) and `nodeCount = 0`, `edgeCount = 0`. `isBuilt()` does not dispatch the deferred restore, so the row never resolves until a query (`checkBuilt()`, `isReady()`, `awaitReady`) runs. The same row is mentioned in ArcadeData/arcadedb#9587 ("right after the reopen, before the first query, the row shows nodeCount 0, edgeCount 0 ... which is the deferred restore"). So the metadata row is a known lazy-state artifact; what changed between 26.10.2 and the image is which flows reach it (the example's final state, a SYNCHRONOUS view after growth, now leaves a usable `.csr`, or a certificate that was rejected before is accepted now). Candidate commits touch the commit-order certificate and overlay: `f8f93a9a6c` (#10256 "GAV changes arrive in commit order"), `a2c54ef20f` (#10250 joined edge types), `6905b6d6c4` (#10341 overlay merge), `00b5c25608` (#10366 pinned snapshot), `d5463d5120`-era (#10212 "ASYNCHRONOUS merges commits instead of rebuilding"). The bisect decides.

The plain-Java repro `GavRestoreRepro.java` (`run_java.sh`) shows the metadata row on ALL three engines (synced, SNAPSHOT image, 26.10.2 image), even at 20,000 nodes, because a view in a plain create-then-close flow also leaves a `.csr` (1.3 MB seen in `java-20000/db`). So it is a valid repro of the row, not of the 26.10.2 to image regression. The regression is which flows hit it; reproduce that with example 21 at 67,500 nodes (`ex21_probe.py --base-cities 50000 --regions 40 --stale-growth-cities 12500 --sync-growth-cities 5000`).

## Bisect state

`bisect.sh` (detached, started 10:11 KST, each engine build via `tools/quiet_build.sh`, one at a time):
- candidates: `e5040d0339` (26.10.2) plus the 53 first-parent upstream commits touching `engine/src/main` after it, up to `b061c8904a` (last commit before the image). Needs lo PASS, hi FAIL, then about 6 builds.
- probe = engine jar of the commit (docker maven `-pl engine -am`) swapped into a hardlinked copy of the unpacked synced wheel, example 21 probe at 67,500 nodes (about 35 s).
- the swap method is validated: the 26.10.2 image jar PASSes, the SNAPSHOT image jar FAILs (`logs/bisect.results`).
- output: `logs/bisect.log` (ends with `FIRST BAD COMMIT:` / `LAST GOOD COMMIT:` / `BISECT-DONE`), per-probe `logs/bisect_<label>.log`, summary `logs/bisect.results`, builds `logs/build_<sha>.log`; `logs/bisect.finished` appears when it stops. Scratch: `~/build-scratch/gav-bisect/` (engine jars `engine-<sha>.jar`, kept).
- a first attempt died on an unbound variable (`logs/bisect_attempt1_*`).

## Not done

- Upstream main newer than the synced tree (head 564fcc964f 2026-10-22T00:32Z, 3 commits after 416a64a1e8; none GAV by title) was not built or tested.
- The default-scale (135k) run on the image engine; the root cause of the 27k/67k threshold.
- Nothing filed. Draft: `upstream-issue-draft.md`.

## Upstream search (2026-10-22, issues + comments, incl. ruispereira)

Nothing open about the metadata row. Closed and related: #9587 (ours, lazy-restore row documented, fixed the plan cache in #9594), #9220/#9221/#9570 (algo.* and queries wait for the deferred restore), #6583/#6632/#6641 (the persisted CSR and its lazy restore), #10368/#10432 (REBUILD of a view whose build failed on open). No issue states that `schema:graphAnalyticalViews` should resolve or wait for a pending restore.
