<!-- REMOVE WHEN: the study is scored (results/score.txt), its verdict is folded into research/native-wheel-large-result-analysis-20261109.md, and any PR it names (F1, F2, F3, F4, F6, F7 of that note) is opened or dropped. PREPARED 2026-11-09 16:40 KST, NOT RUN: no cell has run, nothing was timed, nothing was built. -->
# Native wheel, large columnar reads: which cause dominates (untimed profile, prepared 2026-11-09)

Question: on the released native wheel (`arcadedb` 26.11.1), `to_arrow`, `to_columns`, `to_dataframe` and `to_polars` on a 100,000-row and a 1,000,000-row narrow result are 2.2 to 3.4 times slower than on the JVM wheel (`ab-score.md` of `repros/result-transport-ab-laptop-20261026/ab2`, native / JVM at 1M narrow: `to_arrow` 3.356, `to_columns` 2.519, `to_dataframe` 2.232, `to_polars` 3.300), while the JSON row paths are at parity. Section 2 of `research/native-wheel-large-result-analysis-20261109.md` names five candidate causes (C1 to C5). Which of them holds the wall time? This study answers that by measuring the phases of the native read separately.

THIS IS A PROFILE, NOT A BENCHMARK. It runs untimed on cores 8-11 (the untimed lane), with counters and loggers inside the process. Its seconds are shares for the decision rule below. No figure from it is a speed claim, goes on a benchmark page, or is quoted as a result outside the decision it feeds. The only timed numbers the question rests on are the study's own, copied above with their source.

## What each experiment decides

The experiment names are those of section 4 of the analysis note. A "cell" is one fresh process; its mode is the first word of its label.

| experiment | cell mode | what it measures | rule it feeds |
|---|---|---|---|
| E1 | `split` | phases of the public method run by hand: `query` (statement plus the eager 256-row first batch), `drain` (`rs._drain_dicts()`), `build` (`columns.to_arrow` / `columns.to_columns` / `pd.DataFrame`, and for `to_polars` the Arrow step plus `pl.from_arrow`), `free` (drop of the row dicts, which the public method also pays before it returns) | R1, R2 |
| E3 | `split` (counters in every counter cell) | seconds inside `lib.call_bin` / `lib.call` (Java encode, copies, ctypes) and inside `codec.loads_tagged` (`json.loads`), summed over the query and the drain; the rest of the read is Python glue | R2b |
| E4 | `split` (collections) and `nogc` | number and seconds of Python cyclic collections per phase (`gc.callbacks`); the same call with `gc.disable()` | R4 |
| E5 | `jgc` and `jxms` | `ARCADEDB_NATIVE_ISOLATE_ARGS` with `-XX:+PrintGC -XX:+VerboseGC` (jgc) and with `-Xms256m` added (jxms): young and full collections, pause seconds and an eden proxy per phase (PHASE marker lines share the stdout with the GC log), and the wall under each | R5 |
| E2 | `kind1` | `columns._kind` replaced by a lookup on the first non-null value, bindings only; the build seconds and a table or column equality check against the unpatched result | R3 |
| E6 | `first` | `rs.first()` with `database._FIRST_BATCH` 256 (default) against 1, in alternating blocks (ABBA), on the narrow and the wide template | R6 |
| cProfile | `cprof` | one public call under cProfile at 100,000 rows, top frames by tottime (evidence for C2; it perturbs the wall, so it never shares a cell with a counter) | none (named frames only) |

Not in this study: `perf record` and `py-spy` (py-spy is not installed here; perf needs the `perf_event_paranoid` setting checked first, and the E3 counters already split Java from `json.loads`), the vector widths (`vec128`, F6), the wide table for the columnar paths, `_NEXT_BATCH` sweeps (F5, a timed question), and every experiment that needs a native image rebuild (F1 encoder, the F4 character budget). The JVM wheel is not run: the rules below use shares of the native wall, not a ratio to the JVM wheel.

## Pinned inputs

Read from the result-transport study, not modified by it. `run.sh` checks the three hashes at every start and stops on a mismatch.

| input | pin |
|---|---|
| wheel | `arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl`, sha256 `3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54` (bindings `2f28a328be`, engine `a3a5d12457`, git tag `26.11.1`) |
| wheel tree | `~/build-scratch/result-transport-ab-pair-release-26.11.1/x/native`, tree hash `501b5235b5f8d5e26a0715ba3cc54fda1fee7748fe2870b784329e02fba74be9` |
| template narrow | `.../template/narrow/db`, 1,000,000 documents of type D (`id`, `grp`, `val`, `cat`), directory hash `f14a2d88e28d48c3172d271352895132723c9414b946457f3f4a558af8ab8843` |
| template wide | `.../template/wide/db` (50 columns, E6 only), directory hash `f4a04ff9006a9465f872f7af84e1cea92698ab897ec88a228b627e826318ba97` |
| tools | Python 3.12 through `uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with pyarrow==26.0.0 --with pandas==3.1.0 --with polars==2.1.0`, one wheel tree on `sys.path` (inserted by `profile.py`, which runs under `python -I`) |
| heap | the wheel's default written out as in the result-transport study: `-Xmx` = 50 percent of MemTotal, Serial GC, no `-Xms` in the base arms; `jgc` adds `-XX:+PrintGC -XX:+VerboseGC`, `jxms` adds those and `-Xms256m` |
| query | `SELECT id, grp, val, cat FROM D LIMIT n` (narrow), `n` = 100,000 and 1,000,000 |
| cores | 8-11 only (nothing on 6 and 7), `taskset -c 8-11`, `nproc` asserted to be 4 by the script and the cell row (`cpus`) |

## Design

- One fresh process per cell. Each cell starts on a fresh `cp -r` of the template (not timed, removed afterwards), does one untimed warm-up call at 10,000 rows, then 2 measured calls: call 0 (first) and call 1 (steady). The table headlines call 1 and prints the call-0 wall beside it.
- 3 repetitions per cell, REP-MAJOR: the outer loop is the repetition, inside it the row count, the path, and the mode (the mode list rotated by the repetition, so no mode has a fixed slot). Cells per repetition: 2 row counts x (to_arrow 5, to_columns 5, to_dataframe 4, to_polars 5 modes; `kind1` does not apply to pandas) = 38, plus 2 `first` cells; plus 4 `cprof` cells in repetition 1 only. Total 124 processes.
- Before every cell the script waits for quiet on cores 8-11 (busy share at most 0.05 over 3 s windows, up to 120 s, as `run_native_rung.sh`). A cell that never got quiet leaves a nonempty `.foreign.txt` and is VOID.
- VOID cells (rc not 0, `cpus` not 4, foreign load, an in-process check failed) are listed by `score.py` and left out of every median; a result file missing for a started cell is FAILED and fails the run.
- In-process checks (outside the timers): the backend is native and imported from the pinned tree, the result has `n` rows, the `id` checksum is the same in every cell with the same path and row count (a mismatch makes the verdict invalid), `nogc` cells see zero Python collections, the `kind1` table or columns equal the unpatched ones.
- Perturbation, stated: the phase timers, the PHASE marker prints (outside the timers), the `gc.callbacks` hook and the wrappers around `lib.call_bin`, `lib.call` and `codec.loads_tagged` add a small cost per call (about 489 wrapper calls for 1M rows). The `nogc`, `jgc`, `jxms` and `kind1` cells carry the same instrumentation as `split`, so comparisons between them are like for like; absolute seconds are not for quoting.

## Decision rule (written BEFORE any run, 2026-11-09 16:40 KST; `score.py` implements exactly this and prints the verdict)

Reference cell: `split`, median over the 3 repetitions of the steady call. W = query + drain + build + free; read = query + drain; S_read = read / W; S_cols = build / W. Headline: `to_arrow` at 1,000,000 rows; the other three paths are printed the same way. A verdict stands only if the 100,000-row cells give the same answer; otherwise the line says SIZE-DEPENDENT. A wall-drop effect (R4, R5) must also exceed the relative spread of its reference cell (max minus min over the repetitions, divided by the median).

| rule | holds when | meaning |
|---|---|---|
| dominant phase | S_read at least 0.50: READ (C1 and C3, the JSON drain). Else S_cols at least 0.50: BUILD (C2, the Python column step). Else no phase reaches half | which cause dominates the native wall |
| R1 | S_cols at least 0.20 | the Python column step is worth a bindings-only PR (F2, F6) |
| R2 | S_read at least 0.50 | Python-only changes cannot remove most of the wall; the native columnar frame (F1) is the lever |
| R2b | one of call_bin (Java encode, copies, ctypes), `json.loads`, Python glue is at least 0.50 of the read | names the part of the read that dominates; no part at half is also an answer |
| R3 | `kind1` build seconds are at most 0.75 x `split` build seconds and the tables are equal | per-value kind inference is a main share of the build (F2a) |
| R4 | Python collection seconds are at least 0.10 of W in `split`, or W drops by at least 0.10 with `gc.disable()` (and by more than the spread) | the Python cyclic GC matters (F3); otherwise C4 is closed |
| R5 | Java pause seconds in read plus build are at least 0.10 of read plus build in `jgc`, or W drops by at least 0.10 from `jgc` to `jxms` (and by more than the spread) | the Java GC matters: run a read A/B of `-Xms` before any default change (F7); otherwise C5 is closed |
| R6 | `first()` with a first batch of 1 takes at most 0.50 x the default median (per width) | the eager 256-row first batch explains the constant cost of `first()` (F4) |

If two rules hold, both are reported (R1 and R2 can both hold: a build at a quarter of the wall next to a read at three quarters). A cause is named "dominant" only through the first row. R1 to R6 never turn into a speed claim: the report that quotes them says "profile, untimed" and gives the cell counts.

## How to run

Through the queue only (`MEASURE-QUEUE.txt`, lines `bindings-readpath-profile-test` and `bindings-readpath-profile`). `test.sh` first: `bash -n`, `compile(src, name, "exec")`, pyflakes, `score.py --selftest`, then `RP_SMOKE=1 run.sh` (10,000 rows, 13 processes, every mode, the Java GC flags and `-Xms256m` accepted by the image, PHASE markers present, no void or failed cell). The run line starts only after the test's `.done` marker exists. Output: `results/cells/` (one `.json`, `.stdout`, `.err`, `.wrap.txt`, `.foreign.txt`, `.waited.txt` per cell), `results/RUN-INFO.txt`, `results/score.txt` (the tables and the verdict). To re-score: `uv run --no-project python -I score.py --results results`.

Table in `score.txt`: seconds per phase (E1, E3), Python GC (E4), Java GC (E5), `kind1` (E2), RSS before and peak, `first()` (E6), cProfile top frames, then the verdict block.

## ESTIMATE (not measured; no cell has run)

About 25 minutes typical (0.3 to 0.7 h), cap about 4.5 h if the lane never gets quiet. Derivation: 124 processes. Per process about 8 s of fixed cost (uv start and the four imports 2 to 4 s, template copy and `sync` 0.3 to 1 s, database open and isolate start 0.5 to 1 s, one 3 s quiet window). Work: the study's own native narrow medians at 1M are 2.2 to 2.5 s per call (`ab2/ab-score.md`, native ms table), so a 1M cell does a warm-up plus 2 calls at about 5 to 7 s, a `kind1` cell about 11 s (it re-reads and rebuilds once untimed for the equality check), a 100k cell about 1 s, a `first` cell about 1 to 4 s. Per repetition: 19 cells at 1M about 130 s, 19 at 100k about 20 s, 40 x 8 s of fixed cost = 320 s, so about 8 minutes; 3 repetitions plus the 4 `cprof` cells plus the start-up hash checks of about 20 s gives about 25 minutes. The cap is 124 x (120 s wait + work) if every cell waits its full 120 s.

Memory (queue fields): the study's native narrow peak RSS over all its paths at 1M is 673.5 MiB (`ab2/ab-score.md`, `peak_rss_mib` line of the narrow block). A cell here holds one 1M-row result as dicts plus its Arrow or pandas output; `kind1` re-reads once more (about the same again, the first set is freed); `jxms` adds up to 256 MiB of heap. Expected peak about 1.5 GiB, so NEED_GB 3 and JOB_MEM_GB 4 (the hard cap), under the 8 GB heavy line.

## State

Prepared 2026-11-09, not run. Static checks and `score.py --selftest` only; the smoke is in `test.sh` and runs on the lane. Nothing built, nothing on the mini.
