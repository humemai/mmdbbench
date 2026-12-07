# io.stat double count (issue humemai/arcadedb-embedded-python#555)

Written 2026-11-06. Nothing here modifies a result file.

## What was wrong

`read_io_stat` (runner.py) and `parse_io_stat` (memory_probe.py) summed rbytes and wbytes over every device line of the container's cgroup v2 `io.stat`. On the mini the file lists `259:0` (NVMe) and `252:0` (a device-mapper device stacked on it) with identical bytes (`wbytes=8691597312` each), plus an unrelated `8:0` with 5 write IOs and 0 bytes. The recorded `io_*` fields are therefore 2X plus a negligible term. Real file: `../resource-profile-20261106/fixtures/mini-20261106/cgroup-files.txt`, section `@@@ io.stat`.

## The fix

On the branch `bench/arcadedb-import-26111` (PR 554, the four-arm branch), commit 6c9c58b5b8. Main and the running paper pass are untouched. A listed device is skipped when it is a slave (directly or through further layers, partitions resolved to their whole disk) of another listed device, per `/sys/dev/block/<maj:min>/slaves`. The top of the stack is kept. Unrelated devices are still summed. A device sysfs says nothing about is counted as before. Return keys are unchanged and no row field was added. The plan is to land it on main after the paper pass (with #554, after qC80).

## Rows already written

Fields affected, every figure derived from io.stat: `io_read_mib`, `io_write_mib`, `io_read_mib_sum`, `io_write_mib_sum`, `{client,server,server_container,sidecar_<name>}_io_{read,write}_mib`, and the memory probe's `io_<phase>_{read,write}_mib`.

Rule: for a row with `bench_host == "mini"` (the row field is `bench_host`) written before the fix, corrected = recorded / 2 (the 8:0 term is 0 bytes in the real file). Rows from the fixed harness are not corrected. Raw rows (`runs.jsonl`) and every result file stay as written.

## Where the correction lives (2026-11-06, row-stamp design)

> UPDATE 2026-11-06 15:06 KST (DECISIONS #248): PR 571 is merged per the 2026-11-06 session record (not re-checked here); PR 570 is still held for 'REORDER reruns finished'. The text below is the state when it was written.

Two draft PRs on humemai/arcadedb-embedded-python, cut from main, nothing merged. Merge order: 571, then 570.

- PR 571, branch `fix/io-stat-freeze-correction` (merges FIRST, no effect on stage start): `benchmarks/experiments/io_stat_correction.py`, called from `make_paper_tables.freeze_paper_rows`. For a row with `bench_host` in `io_stat_fix.json` (`mini`) that does not carry `io_stat_dedup == 1`, it halves the io fields in the FROZEN copy (`runs_paper.csv`) only; the frozen stamp of such a row reads `halved`. A stamped row is never halved, other hosts are untouched, any other stamp value raises. In-memory rows, `runs.jsonl` and the tables' inputs stay raw; `generated/io_stat_correction.json` lists each corrected row with its raw values. The column `io_stat_dedup` is declared in `page_check.NOT_PRINTED` and ignored by `provenance_check`'s schema-homogeneity check (reps may straddle the fix). The fixture pipeline (freeze, export, page_check, provenance_check, fairness_check, degenerate_check, resource_check) returns 0 on the branch. An AST import walk from the stage entry points (runner, cell_cost_check, version_pin_check, make_2611_stages, the lane scripts) reaches 44 modules; none is make_paper_tables, page_check, provenance_check, export_web, land_stage or io_stat_correction.
- PR 570, branch `fix/io-stat-stacked-devices` (merges SECOND, held): the harness fix (commit 6c9c58b5b8 cherry-picked) plus one added key, `"io_stat_dedup": 1`, in the one row literal the runner builds (next to `instrument`). It does change the runner path, but only by that key and the dedup function; the stage scripts are unaffected until the mini pulls main after the merge. Merge condition, one line: PR 571 is merged AND `ssh mini 'grep -c "REORDER reruns finished" ~/STATUS.txt'` prints 1 or more (0 at the time of writing; qC22 was still running).

Why a stamp and not a cutoff: rows record `engine_commit` (the engine's), `manifest` and `ts_utc` but no harness commit. The user decided 2026-11-06 that a fixed row must say so itself, so no time cutoff has to be set later (the earlier manifest-cutoff design is dropped). TO DO after both merge: nothing to set; confirm in the next freeze report (`io_stat_correction.json`: `rows_stamped_untouched` rises as fixed rows arrive).

`io_row_correction.py` here is the original scratch helper (superseded by the repo module; its field name is now `bench_host`).

## Laptop

No laptop row feeds the paper or the page, and no laptop factor is claimed. The laptop sysfs shows the same layout (`252:0` on `nvme0n1p3`, and `252:1` on `252:0`), so laptop io may be doubled or more, but no container io.stat from the laptop was read. Read one laptop cell's io.stat before applying any factor there; `io_stat_fix.json` lists `mini` only.
