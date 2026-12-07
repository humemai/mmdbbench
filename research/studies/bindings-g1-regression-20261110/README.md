# bindings-g1-regression-20261110

REMOVE WHEN: PR #339 of ArcadeData/arcadedb-python (branch `perf/337-vector-vertex-loads`) is merged and the post1 candidate is re-measured by the glue A/B study.

## Question

Why did the candidate-3 JVM wheel run the paper's l2 Person load (`j_g1_cv`: row dicts `{id, name, age, city}`, 5,000 rows per `GraphBatch.create_vertices` call) 1.31 times slower than the released 26.11.1 wheel, and why did the Java `float[]` vector vertex load (`j_l3d_cv`) peak at 1.3 times the RSS, and does the fix on the PR branch remove both?

Evidence that raised it: `repros/bindings-post1-glue-ab-laptop-20261109/ab/ab-score.md` (ABBA, 14 clean pairs: g1 B/A 1.307 [1.282, 1.337], l3d peak RSS 628.7 to 813.5 MiB).

## Arms (unpacked wheel trees, `~/build-scratch/`)

- `A` = the released 26.11.1 JVM wheel (`bindings-post1-glue-ab-20261109/x/A-jvm`).
- `B` = the candidate-3 JVM wheel (`.../x/B-jvm`): the regression.
- `C` = `B` with the `src/arcadedb/type_conversion.py` and `graph_batch.py` of the fix commit copied over it (`bindings-g1-regression-20261110/x/C-jvm`, hard links to `B` except those two files). Python only, no Java changed.

## Files

- `g1_regression.py`: one fresh process = one cell. Modes `profile` (g1, 3 warm-up calls, 20 unprofiled calls for the wall per call, 20 calls under cProfile, top 25 by cumulative and own time), `micro` (the pieces of one 5,000-row chunk timed one by one), `mem` (l3d shape, 96-float Java `float[]` vectors, VmHWM reset after the warm-up, peak RSS, peak and final RssAnon, Java heap and GC count).
- `run.sh MODE REPS NAME=TREE...`: rep-major, tree order rotated by the repetition; the caller wraps it in `tools/quiet_build.sh` with `NEED_GB=6 JOB_MEM_GB=8 HEAVY_CPUS=12-15` (cores 12-15 only, niced; the 8 GB cap is the wrapper's, so the JVM sees 8 GB).
- `final.sh` (run 1, `results-run1/`) and `final2.sh` (run 2 on the final bytes after black and isort, with the control arm `B2` = hard-linked copy of `B` at the path `C` lives at; `results-final/`): the proof run (profile 7 repetitions, micro 3, mem 15 with 10 calls, mem 10 with one call) with `-Xms480m -XX:ActiveProcessorCount=2` for every cell (the glue study ran with 2 cpus on a 30 GB host, so its JVM started at 480 MB; this gives the cell the same initial heap and cpu count). `summarize.py results/*` writes `results/SUMMARY.txt`; every number in the PR text comes from it.
- `fuzz_diff.py`, `fuzz.sh`: 36,000 random and scalar-table row lists against the 26.11.1 validation loop (copied from `tests/test_bulk_single_pass_validation.py`), on `B` and on `C`: same text or same exception, whole-input verdicts equal case by case, and a vetted verdict never wrong. Results in `results-fuzz/`.
- `regex_variants.py`, `rv.sh`: what else could decide "may the text hold an integer token beyond 64 bits" (four regexes, a column screen) on the g1 text.
- `mem_phases.py`, `phases.sh`: Java heap bytes per call of the vector load, by phase (`results-phases/`).
- `blocksize.sh`, `results-blocksize/`: the rows-per-crossing experiment for the vector load (8 repetitions each of 100000, 8192, 4096, 2048 rows, interleaved with `A`), run on `C` before the block rule went in.

## Rule

Descriptive and A/B of one change; the fix is accepted when `C/A` of the g1 wall per call is at most 1.02 (median over at least 5 repetitions) and the peak RSS of the vector load is at most 1.05 times `A`. What was not reached is said in the PR text.
