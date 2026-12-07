<!-- REMOVE WHEN: the bindings A/B study is finished and its tables are in bindings/python/docs (performance.md, import.md, core/queries.md). Private notes repo; nothing here is committed to the public repo. -->
# Bindings A/B study (2026-10-21): new Python-binding APIs against the recommended ones

Built, smoke-tested untimed, NOT run timed. Question: do #390 (`insert_dataframe`, `insert_arrow`, `ResultSet.to_polars`) and #391 (`Database.register_function`, `Database.on`)
change what the best-practice docs should recommend (performance.md, import.md "Bulk Ingest Recommendation", queries.md "Performance and Materialization")?

## Files
| file | job |
|---|---|
| `bcommon.py` | args, seeded data (`numeric`, `mixed`, `temporal`, `strings`), JVM/db setup, RSS sampler, `RESULT` printing |
| `ingest.py`, `materialize.py`, `udf.py`, `callbacks.py` | one comparison each: `--arm NAME --rows N ...`, fresh process, answers asserted, then `RESULT <figure> <value> <unit>` and `CHECK ok` |
| `run_ab.sh` | interleaved A/B driver for one pair (sidecar, 65 C gate, cores 6-7, resumable, top-up to 12 clean pairs, max 20; since 2026-10-23 it aborts with exit 4 when runs give no `RESULT` line, see the incident section) |
| `plan.sh` | all pairs in priority order, `list`, `estimate`, `run [TIER]` |
| `to_jsonl.py`, `gen_tables.py` | rounds to `ab.py` input; `ab.py` output to Markdown tables in `tables/` (no typed numbers) |
| `py.sh`, `setup_overlay.sh`, `smoke.sh`, `calibrate.sh` | wheel launcher (refuses a wheel whose cpNN tag is not `STUDY_PY`, default 3.12); PR overlay on the built wheel (untimed smoke only); smoke test; wall-clock sizing |

## Arms and what is timed
- ingest (`--rows 10000|100000|1000000 --shape numeric|mixed|temporal`): `insert_dataframe_pandas`, `insert_dataframe_polars`, `insert_arrow`, `insert_columns`, `insert_many`, `row_loop`
  (SQL INSERT per row, 10k only). Suffix `+declared` declares every property first; `@bsN` sets the batch size (`insert_columns`/`insert_many`: `commit_every`). The containers
  are built before the clock; timed = the API call (it commits itself) plus, for `insert_columns` on `temporal`, the datetime64 to Python datetime conversion the bridge forces
  (`prep`). Figures: `total`, `call`, `prep`, `rows_per_s`, `rss_delta` (peak RSS during the call minus RSS before, 20 ms sampler thread, same in every arm).
- materialize (`--rows 1000|100000|1000000 --shape numeric|strings`): `to_polars`, `to_arrow`, `to_dataframe`, `to_columns`, `to_list` on `SELECT FROM T`; DB built once per size in
  `~/build-scratch/bindings-ab-dbs`, copied per run. Figures: `seconds`, `rss_delta`.
- udf (`--mode select|where --rows ...`): `python_function`, `python_function_det` (deterministic=True), `sql_expression`. `per_row_us`. The select mode reads the column with `to_columns()` in both arms.
- callbacks (`--via insert_many|insert_columns --rows 100000|1000000`): `none`, `after_create_noop`, `before_create_noop`, `before_create_veto_none` (returns True), `after_create_count`. `per_record_us`.
Every run does an untimed 1000-row warm-up of the same arm first (`--no-warm` to skip), and checks counts/sums (floats to 1e-6) before it prints a figure.

## Running (when told to)
`export WHEEL=<merged wheel with #390 and #391>`; `./plan.sh estimate`; `./plan.sh run 1` (tier by tier); `./gen_tables.py`. Timed runs need the laptop free (cores 6-7, no call). Smoke: `./smoke.sh`
(needs `setup_overlay.sh pr390 <worktree>` and `setup_overlay.sh pr391 <worktree> java`); dry driver: `DRY_TIMING=1 OVERLAY=<dir> OUT=smoke/ab ./run_ab.sh ... -n 2 -m 2`.

## Added 2026-10-21 (UPSTREAM-ALIGNMENT.md figures D1 to D6 and the untimed probes of FINDINGS-2.md)
| file | job |
|---|---|
| `loadpath.py` | tiers 7 and 8: `sync`, `par` (insert_many parallel=True), `async_command`, `import_csv`, `idx_KIND_before|after` with `@bkN` buckets and `@bsN` commit size; figures `total`, `rows_per_s`, `rss_delta`, `build_s`, `rows_lost`, `workers`, `cpus` |
| `vectors.py` | tier 9 (D6, `mbr_default|mbr_high|mbr_high+rebuild`); `int8|product` for D5 (deferred, `product` never run) |
| `q1_*.py`, `q2_graphbatch_rss.py`, `q3_buildmode.py`, `qcommon.py`, `run_probes.sh` | untimed probes: async durability under kill -9, GraphBatch memory, index buildMode SORTED; output in `probes2-out/`, summary in `FINDINGS-2.md` |
| `smoke2.sh`, `calibrate2.sh`, `calibration2.txt` | untimed smoke and wall-clock sizing of the new programs (cores 12,13) |
Tier 8 is engine-bound: run it once per engine (`ENGINE=26.10.2 WHEEL=... ./plan.sh run 8`, then `ENGINE=main WHEEL=... ./plan.sh run 8`). `plan.sh deferred` prints D5.

## Added 2026-10-21: public pipeline
| file | job |
|---|---|
| `to_public.py` | `ab/<pair>/` output to the public result format (`bindings/python/docs/benchmarks/ab-results/<figure-id>.json`, PR for the generator `scripts/render_ab_tables.py`); then `render_ab_tables.py --write` puts the tables in the docs. Private paths stay here. |

## 2026-10-23 incident: qMA05 timed 135 empty pairs on mini
Tiers 1-7 and 9 of the mini stage qMA05 (`out/bindings`, Oct 23 00:00-01:11 UTC) produced no data: every `A.k.txt`/`B.k.txt` is empty and every `.meta` shows t1-t0 = 0.05 s. **Cause (reproduced 2026-10-23 on the laptop with the same wheel, sha256 f0283c8c...):** `conf/wheel-main` pointed at the **cp314** wheel of CI run 39597549907 (commit 2817fd1c3f; step2.sh took `head -1` of the artifacts when no cp312 one matched its glob) and `py.sh` runs `uv run --python 3.12`. uv stops at once: `error: Failed to determine installation plan ... A path (...cp314...whl) dependency is incompatible with the current platform; hint: The wheel is compatible with CPython 3.14 (cp314), but you're using CPython 3.12 (cp312)`. `run_ab.sh` piped the output through `grep -a -E "RESULT|CHECK ok|INFO|Error|Exception|assert"`: that message starts with lower-case `error:`, so nothing matched, the run was written as an empty file plus a `.meta`, and the script printed "round k done". No log kept the error. Tier 8 of 26.10.2 was not hit (it uses the cp312 PyPI wheel).
**Fixed (same day):**
- `py.sh`: the interpreter is `STUDY_PY` (default 3.12) and the wheel's `cpNN` tag must match it, else exit 3 with the reason on stderr (also for a missing wheel). Python stays the same for every arm and engine on purpose; `PY_CHECK_ONLY=1` runs only the checks.
- `run_ab.sh`: asks `py.sh` once before the first run (exit 4 + `bindings ABORT` line if it refuses); keeps the raw output of every run as `<label>.<k>.log` (last 100 kB; nothing is swallowed); a run without a `RESULT` line prints "NO RESULT LINE" with the last 8 log lines on stderr and counts; `EMPTY_MAX` (3) in a row = exit 4 and an `ABORT` line in `$STATUS_FILE` (mini: default `~/STATUS.txt`, set by `mini-ab-prep/gen_bundle.py`). Exit codes: 0 done, 4 no result.
- `plan.sh`: a pair that exits 4 ends the whole call (`PLAN ABORT`), no further pair is tried. Tested 2026-10-23 on the laptop with the cp314 wheel (3 refusals, exit 4, status line) and the cp312 wheel (RESULT lines, `CHECK ok`).
**Wheel:** `arcadedb_embedded-26.11.1.dev0-cp312-cp312-manylinux_2_34_x86_64.whl`, sha256 `3da4ab1a01dc7e4a36c17e25e79df496243daf6ba7190a249759bd21c3c0a753`, the CI artifact `wheel-linux-amd64-py3.12` of the same run 39597549907 (commit 2817fd1c3f). No local build was needed: the engine and server jars inside are byte-identical to the cp314 wheel (engine 707cf340cad3, server 267867b7b931), and `import arcadedb_embedded` printed 26.11.1.dev0 under Python 3.12. On mini: `~/ab-2610/scratch/` (the cp314 file stays; `conf/wheel-main` is unchanged on purpose: the running `bindings_job.sh` has already read it, and `requeue_bindings.sh` pins the cp312 wheel by sha256 itself).
**Requeue (on mini):** `requeue_bindings.sh` waits for the `native-scale END` STATUS line and then runs, with that wheel, tiers 1, 2, 8 (ENGINE=main; the 26.10.2 half is `out/bindings-engine-26.10.2`), 3, 5, 7 in this order (priority; each `plan.sh` call stops starting pairs at `conf/deadline`, Oct 26 18:00 KST) into `out/bindings-r2` (tier 8 into `out/bindings-engine-main`). Estimate with the 1.3 factor observed on tier 8: 4.8 + 2.9 + about 3.5 + 6.8 + 3.4 + 6.8 = about 28 h, about 24-26 h are available, so tier 7 (and part of 5) is cut at the deadline. Not requeued: tiers 4, 6, 9 (not asked). `jvcall_last.sh` (the jvector call study, was qMA06) follows it and only runs if at least 156 min remain before the deadline. The tier 8 main call of the OLD job (`bindings_job.sh` is open on mini and cannot be edited) now hits the guard and ends at once with an ABORT line; its empty `out/bindings-engine-main` folder holds only `arms.txt`.
