# Instrument 2026-12 smoke on real cgroups (PR humemai/arcadedb-embedded-python#559)

REMOVE WHEN: PR #559 is merged or closed and, if merged, this smoke's result is quoted in the PR thread (then delete the folder and `~/build-scratch/instrument-2612-smoke-work`). If #559 gets a new head, re-pin `SHA` in `run.sh` first (it aborts when the worktree HEAD is not `SHA`).

Written 2026-11-03 (not run). The MEASURE-QUEUE line below is text only; it is not in `MEASURE-QUEUE.txt`.

## Question

Does the 2026-12 instrument do on a real laptop cgroup what its unit tests (fake cgroup directories, mocked `sudo`) say it does?

1. The grant helper `/usr/local/sbin/bench-cgroup-grant` plus its sudoers rule give the runner write access to `memory.peak` of both measured containers, so `mem_probe_grant` is `ok`.
2. With that, every phase of the cell is `kernel-reset` with an exact `mem_<phase>_peak_mib`, the sampled breakdown beside it, and a settled per-phase disk reading (`disk_<phase>_settled`, `disk_<phase>_settle_s`).
3. With the variable unset, the row is the 2026-11 row, field for field: `instrument` = 2026-11, no 2026-12 field, `mem_probe_peak_kind` = `sampled-0.25s`.

## Cells

Both on the lane `l2`, workload `oltp`, scale `micro` (the synthetic graph, 5 phases `load`, `index_build`, `warmup`, `queries`, `idle`), reps 1, `--tier sweep --workers 1`, ArcadeDB 26.10.2 (`CURRENT_PIN`; embedded image `dbbench:arcadedb-26.10.2`, server image `arcadedata/arcadedb:26.10.2`, both present locally):

| backend | topology | runs |
| --- | --- | --- |
| `arcadedb_graph_embedded` | embedded, one container | `BENCH_INSTRUMENT=2026-12`, then unset |
| `arcadedb_graph_server` | client and server, two containers | `BENCH_INSTRUMENT=2026-12`, then unset |

Why these and not the PR's suggestion (l3d dense small, l2 sf1): `micro` is the smallest tier and l2 oltp is the one lane here that emits all five phases (load, index build by `post-build-done`, warmup, queries, idle), so every boundary the probe resets at is exercised; l3d has no warm-up marker and `small` is 1M vectors. sf1 would need LDBC through `/data` for no extra probe coverage. Same lane for both topologies, so the client/server split fields (`_peak_server_mib`, `_peak_client_mib`) get checked by the server cell and the embedded cell shows the one-container case. The pinned reference row for the 2026-11 key-list comparison also exists only for `l2/oltp/arcadedb_graph_server` (below).

CPUs: the line's `HEAVY_CPUS` is `8,9`; `quiet_build` pins `run.sh` there and `run.sh` gives docker the same set (`BENCH_CPUSET=8,9`). Cores 0-3 (the user's) and 6,7 (the timed pair) are untouched. These cells report memory and disk, not timings; no timing from them is quoted.

`run.sh` unpacks the pinned tree (`git archive 4c5764e0a1 benchmarks/experiments`) into `~/build-scratch/instrument-2612-smoke-work` so `results/` never lands in the worktree or the repo, runs the four cells one after the other (2026-12 first, then unset, per backend), copies each row to `out/<backend>.<2026-12|unset>.jsonl`, logs to `logs/`, and ends with `check.py`. It aborts before any container if the helper, the sudoers rule, cgroup v2, an image, the wheel or the worktree head is not as expected, and exits nonzero on any runner failure, any run that did not leave exactly one row, or any `CHECK FAIL`.

## MEASURE-QUEUE line (text only)

```
instrument-2612-smoke | 1 | 4 | 6 | 8,9 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/instrument-2612-smoke-20261103/run.sh > $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/instrument-2612-smoke-20261103/run.out 2>&1 | pins=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/instrument-2612-smoke-20261103
```

`MEASURE 1` because it reports memory peaks and settle seconds (it then runs alone and pauses the timed lane while it runs, a few minutes). Priority P2 by the global order (instrument evidence for the 2026-12 pass); there is no `after=` needed. Before queueing: add a `PINS` file in this folder (`repo humemai/arcadedb-embedded-python 4c5764e0a1 benchmarks/experiments`, `pr humemai/arcadedb-embedded-python#559 OPEN 4c5764e0a1`, `path /usr/local/sbin/bench-cgroup-grant`, `checked <date>`), and review the whole queue as CORES.md requires for any addition.

## NEED_GB and JOB_MEM_GB

`NEED_GB` = 4, `JOB_MEM_GB` = 6. Basis: the only 2026-11 ArcadeDB l2 oltp rows with a probe on this laptop (`wt-bench-import/.../smoke_native_server_*.jsonl`, scale tiny, native server image) peak at 285 to 399 MiB per phase over client and server together (`mem_<phase>_peak_mib`, extracted by script from the file). A JVM embedded cell at micro starts without `-Xms` and a 5,000-vertex graph is small, so 1 to 2 GiB is the expectation. The runner's own ceiling for micro is `--mem 8g` per cell with `-Xmx4g`, which is a cap, not a use. `JOB_MEM_GB` covers the host-side runner (stdlib Python, well under 1 GB) with margin; the containers sit outside the `quiet_build` scope. Both numbers are kept under 8 on purpose: `JOB_MEM_GB >= 8` would wait for the 03:00 KST heavy window, and a measured use of about 2 GB does not justify that. If the first row shows any phase above 4 GiB, raise both and say so in the PR thread. Laptop at writing: about 19 GB available of 30.

## Expected outputs

`out/` holds four rows; `logs/check.out` the check, ending `SMOKE PASSED`.

For each `out/<backend>.2026-12.jsonl` row: `instrument` = `2026-12`; `mem_probe_grant` = `ok`; `mem_probe_peak_kind` = `kernel-reset` and no `mem_probe_peak_reset_error`; for each phase in `mem_probe_phases` a `mem_<phase>_peak_kind` of `kernel-reset`, `mem_<phase>_peak_mib`, the five sampled fields (`_peak_anon_sampled_mib`, `_peak_shmem_sampled_mib`, `_peak_file_sampled_mib`, `_peak_owned_sampled_mib`, `_peak_sampled_mib`) and `_peak_samples`, `disk_<phase>_settled`, `disk_<phase>_settle_s` (a few seconds per reading), `phase_<phase>_probe_s`; on the server cell also `_peak_server_mib` and `_peak_client_mib`.

For each `out/<backend>.unset.jsonl` row: `instrument` = `2026-11`, no field matching the PR's 2026-12 regex (copied from `test_memory_probe_2612.py`), `mem_probe_peak_kind` = `sampled-0.25s`, and a key list equal to the 2026-11 row of the same cell.

## check.py (`python3 -I check.py out/`, stdlib only)

One line per row, `CHECK ok <cell> <instrument>` or `CHECK FAIL <cell> <instrument>: <reason>`, then `CHECK summary`. Exit 1 on any FAIL, a missing mode, a file with other than one row, or no rows.

2026-12 row: `rc` 0; `instrument` 2026-12; `mem_probe_grant` ok; phases include `load` and `idle` (no empty pass); per phase `peak_kind` kernel-reset, positive `mem_<ph>_peak_mib`, server and client peaks on a two-container cell, the five sampled fields numeric, `_peak_samples` >= 1, sampled peak not above the kernel peak (lower bound), owned sampled peak not above the sampled `memory.current` peak, `disk_<ph>_settled` boolean (null means the reading failed, a FAIL), `disk_<ph>_settle_s` >= 0, `disk_<ph>_mib`, `mem_<ph>_owned_mib` (the 2026-11 headline is kept), `phase_<ph>_probe_s`; cell-level `mem_probe_peak_kind` kernel-reset and no `mem_probe_peak_reset_error`; and the 2026-12 row minus the 2026-12 fields has the same key set as this smoke's own unset row of that backend. A `disk_<ph>_settled` of false is printed as a NOTE, not a failure (it is a fact about the engine, not the instrument).

Unset row: `rc` 0; `instrument` 2026-11; no 2026-12-only field; `mem_probe_peak_kind` `sampled-0.25s`; a probe ran; and the key set equals that of the newest rc 0 2026-11 row for the same lane, workload and backend found in `REF_GLOBS` (default: `~/build-scratch/*/benchmarks/experiments/results/*.jsonl`, `~/build-scratch/*/results/*.jsonl`, `~/build-scratch/*/res*/*.jsonl`, and the repo's `benchmarks/experiments/results/` two levels). Looked at 2026-11-03: the only matches are `l2/oltp/arcadedb_graph_server` rows at scale tiny in `~/build-scratch/wt-bench-import/benchmarks/experiments/results/smoke_native_server_*.jsonl` (native server image, 26.11.1-SNAPSHOT); there is no 2026-11 row for `arcadedb_graph_embedded` l2 oltp, and none for either backend at micro, on this laptop. With no reference the check prints a NOTE and relies on the sibling comparison. Read the printed key diff before calling a reference mismatch a defect: the reference is another scale and a native server, so a field that depends on either may legitimately differ.

`check.py` was exercised on synthetic rows built from the reference row (a clean pair passes; a pair with `mem_probe_grant` absent, an `unavailable` phase, a missing peak and settle field, and an unset row carrying a 2026-12 field fails with each reason named). It has not seen a real 2026-12 row.

## What this does not cover

A reset refused by the kernel (the cumulative-rise fallback, `mem_probe_grant` other than `ok`) is covered by the PR's unit tests and is not forced here; if the helper is missing the smoke aborts instead. `mini` (root-owned `memory.peak`, its own sudoers install) needs the same smoke there after the user installs the helper; this one proves the code path on cgroup v2 under the systemd Docker driver, kernel 7.0.

## Blockers to running it

None found on the laptop: helper and sudoers rule present (`sudo -n -l` lists it), images and wheel present, cgroup v2. Remaining: queue the line (after the PINS file and a queue review), and the PR head must still be `4c5764e0a1`.
