# Native soak re-run on the 26.11.1 release-candidate wheel (prepared 2026-11-05)

OPEN-ITEMS row 35, required before the 26.11.1 tag (DECISIONS #232 amendment 2026-11-05 10:35). Re-run of `../native-soak-20261026/` (read its README first) on a native `arcadedb` wheel built from ArcadeData/arcadedb-python `main` after the batch PRs, linking engine 26.11.1, which contains upstream #10836 (merged 2026-10-28, the fix of our #10746). The 2026-10-29 `soak-clean` failed by the literal rule on wheel e60a748617 (engine 26.10.2) because of #10746: A fds steps while data files appeared, B RSS +17.3%, B fixed-query p50 -12.3%, database 1.3 GB and round time about 4x.

Prepared statically (nothing was run; the fetch script was dry-run against GitHub only). Untimed: no speed claim, the fixed query is compared only with itself.

## Criteria: unchanged from the pre-registered soak

`soak.py` and `analyze.py` are byte copies of `../native-soak-20261026/` (sha256 `9b278a1f168d3e589bdb3b2b59b83d69910ce75b3e9864049d2e184fd9966c5e` and `7650b6696e2b86ab4a6dde70b40c871666af5b2d0e5ae696a3e6286cb3a02a1e`; check with `sha256sum` against the old folder before the run). Workload, seed (20261026), window (60 rounds), sampling (60 s) and the 3 h per variant are the same. The rule below is quoted verbatim from the old README:

> Per variant. The first 10% of the planned run (18 min of 3 h) is warm-up, and is dropped, and so is the shutdown sample. On the remaining per-minute samples a least-squares line is fitted (time in hours) with the classical 95% interval `b +- t(0.975, n-2) * SE(b)` (a constant series: slope 0, interval [0, 0]).
>
> | Metric | PASS when |
> |---|---|
> | open fds | the slope interval does not lie above 0 |
> | threads | the slope interval does not lie above 0 |
> | callback table size | the slope interval does not lie above 0 |
> | RSS | the slope interval does not lie above 0, OR the fitted rise over the evaluation window is at most 5% of the warm-up level (the median RSS of the second half of the warm-up window) |
> | fixed query p50 | the median per-minute p50 of the last 10% of the evaluation samples is within +-10% of the median of the first 10% (at least 3 samples each) |
> | errors | the run ended `complete` with 0 errors in `errors.jsonl` (any exception, a failed exact-count or callback check, or the disk guard: database over 10 GB or under 3 GB free) |
> | run length | at least 98% of the planned time ran |
>
> The variant passes when every row passes. INFO only, no verdict: Python object count, anon/file RSS, database bytes/files/WAL, log heap, p99 of the fixed query, round time, vector self-hit rate.

Verdict: `uv run --frozen python -I analyze.py run-rc` (literal rule, both variants; OVERALL PASS needed). The A fds criterion fits steps in the file count: if A fails only on fds steps again, read the file count first (the old failure was 25 to 51 files from #10746); with #10836 in the engine the database should stay flat, and a flat database is part of what this run shows (INFO rows database bytes and file count, round time first vs last hour).

Run length: A 3 h then B 3 h, about 6 h; the old run took 04:23 to 10:23 local alone.

## Wheel identity (recorded before the run)

The wheel is an input, not a pin in this folder (`pyproject.toml` has numpy 2.5.4 and scipy 1.18.1 from the old lock, CPython 3.12.13 in `.python-version`; the wheel is layered on with `uv run --with <wheel>`; tested with the old wheel: `find_spec("arcadedb")` resolves under `python -I`).

- Source: workflow `.github/workflows/test-native.yml` ("Test native (arcadedb)"), job "Image and wheel (linux-x86_64)", artifact `native-wheel-linux-x86_64` (about 62.7 MB, retention 30 days). It appears 10 to 25 minutes after the run starts (observed 2026-11-03 to 11-05 on five runs: 9 to 12 minutes, once 24), before the parity tests, so it exists even when a newer push cancels the run (most push runs on main are cancelled that way). On 2026-11-05 `main` links `DEV_ENGINE` 26.10.2, which does NOT contain #10836: the push run of a merge commit is the wrong wheel. Engine 26.11.1 comes from a `workflow_dispatch` of `test-native.yml` on `main` with inputs `version=26.11.1.dev0`, `engine=26.11.1` (all four platforms, so slow and shares the runner cap), or from a merged `scripts/bump_engine.py` change. Dispatch only after the batch is merged, on the commit the soak will test.
- `fetch_rc_wheel.py REF` (REF = commit SHA or `main`): refuses (exit 2) a commit that is not main or an ancestor of main; looks at every run of the workflow for that commit and takes the newest whose plan job resolved the wanted engine; downloads the artifact to `~/build-scratch/soak-rc-<sha10>/wheel/`; checks inside the wheel: file name `arcadedb-<ver>-py3-none-manylinux_*_x86_64.whl`, METADATA Name `arcadedb` and Version starting 26.11.1, `arcadedb/_build_info.py` `ENGINE_VERSION == 26.11.1` and `SOURCE_COMMIT ==` the commit, `libarcadedb.so` present (a native wheel carries no engine jar: `ENGINE_VERSION` is the record of the release jars the image was built from); writes `IDENTITY.json` (commit, run, artifact, sha256, engine, whether the commit was the main head), `WHEEL_HEAD`, `WHEEL_SHA256`. Exit 3 = not ready (nothing written), 4 = mismatch (wheel moved to `rejected/`). `--dry-run` lists the candidates and downloads nothing.
- `01-fetch.sh SHA`: the above, then `uv sync --frozen` into `~/build-scratch/soak-rc-<sha10>/venv`, an import-path check, a copy `IDENTITY-<sha10>.json` into this folder, and last `IDENTITY.ok`.
- `run_all.sh` refuses to start without `IDENTITY.ok`, re-checks the wheel sha256 against `WHEEL_SHA256`, and checks that `IDENTITY.json` names engine 26.11.1, the commit of `WHEEL_HEAD` and that sha256. Every variant's `meta.json` repeats `wheel_sha256`, `engine`, `source_commit` and `main_head_commit` (read by `soak.py` from the loaded wheel): compare them to `IDENTITY.json` before reading the verdict. `run-rc/identity.json` is a copy taken at the start.

## Queue lines (for the queue owner; `<SHA>` is the full commit, `<SHA10>` its first ten characters)

Placed by the global order (CORES.md, P1: it blocks the 26.11.1 tag). The soak takes no timed lock, so `after=timed-deciding` is not needed for the deadlock; it is a choice of order (one `after=` per line; the gate here is the identity file). If a wanted timed study must run first, put `| after=timed-deciding` on the FETCH line instead. A waiting line holds the lane behind it, so place the soak line last or wait to add it until the wheel exists; a fetch that exits 3 writes a `.fail` marker (delete it to retry once the artifact exists).

```
soak-rc-fetch-<SHA10> | 0 | 1 | 1 | 8,9 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-soak-rc-20261105/01-fetch.sh <SHA> > $BUILD_SCRATCH/soak-rc-fetch-<SHA10>.out 2>&1
soak-rc-<SHA10> | 1 | 2 | 6 | 8,9 | cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-soak-rc-20261105 && SOAK_RC_DIR=$BUILD_SCRATCH/soak-rc-<SHA10> SOAK_CPUS=8,9 ./run_all.sh run-rc | after=any:$BUILD_SCRATCH/soak-rc-<SHA10>/IDENTITY.ok
```

Same resources as `soak-clean` (MEASURE 1, NEED_GB 2, JOB_MEM_GB 6, cores 8,9, `MemoryMax=4G` scope, nice 19). Smoke before the long run (plumbing only; `SOAK_SECONDS=150`) is the old recipe with `SOAK_RC_DIR` set: `HEAVY_CPUS=8,9 NEED_GB=2 JOB_MEM_GB=6 bash ../../tools/quiet_build.sh env SOAK_RC_DIR=... SOAK_SECONDS=150 SOAK_SAMPLE_S=5 ./run_all.sh smoke-rc`.

## Not checked here

- `soak.py` was not run against the RC wheel: the batch changes native point operations (#230), `find_nearest` (#204), `insert_many` and `iter_json_batches`; a smoke of 150 s on the real wheel is the first thing to do (any API break shows as an error row and `errors.jsonl`).
- The download branch of `fetch_rc_wheel.py` was tested only in parts (the wheel checks and sha256 on the 2026-10-26 wheel, the run and artifact discovery by dry run), because no artifact of the current main head exists yet.

## Result (2026-11-06 00:26 KST): OVERALL FAIL by the literal rule, one row of one variant

Run `run-rc-2f28a328be` (wheel `c13253134e7403186ee6ea77fec49501ab0e1fc4c91926b11eb793c4dc7ad476`, main `2f28a328be`, engine 26.11.1, cores 8,9 alone, A 18:22 to 21:22 KST, B 21:22 to 00:22 KST). Both variants ended `complete`, 0 errors (A 89,059 rounds, B 32,807). `uv run --frozen --project . python -I analyze.py run-rc-2f28a328be` (the unchanged `analyze.py`, hash checked before the run):

- Variant A: every row PASS (open fds, threads, callbacks flat; RSS falling 52% of its warm-up level; fixed-query p50 drift -1.5%; errors 0).
- Variant B: every row PASS except **fixed query p50 drift: early 1.6857 ms, late 0.8821 ms, -47.7% (allowed +-10%)**. Open fds, threads and callbacks are flat, RSS +9.05% of the warm-up level (interval includes 0), errors 0. The previous clean soak (2026-10-29) had the same row failing at -12.3%, also "faster late", beside the since-fixed engine bug of #10746/#10836; that bug's signature (B RSS rise, A fds steps) is gone on this wheel.

What the data shows (`p50_shape.py`, 10-minute medians of the per-minute p50): B stays between 0.76 and 1.29 ms for the whole run except minutes 20 to 30 (1.655 ms, p99 7.1 ms, round time 0.207 to 0.291 s), the stretch in which the database was still adding files (28 to 38). The criterion compares the first and last 10% of the evaluated samples; B's first 16 evaluated samples are minutes 18 to 34, so that bump sits in the reference window. No trend over the 3 hours. This is an interpretation of the data after the fact: the rule has not been changed and the verdict stays FAIL.

Open decision (the user's): accept the one failed row as a documented deviation and tag, rerun B with the same rule (3 h alone), or rerun with a declared longer warm-up (a rule change is a new study). Recommendation written in the chat of 2026-11-06 00:50 KST: accept with disclosure.
