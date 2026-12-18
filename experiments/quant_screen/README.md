# Vector quantization screen (humemai/mmdbbench#106)

Matched-recall evidence for every quantization scheme of the vector index: ArcadeDB `NONE`, `INT8`, `BINARY` (with the per-query `rerank` option), `PRODUCT` (PQ), and, standalone from the jvector jar that the engine ships, `NVQ` and `BQ` (the engine's SQL takes only `NONE`, `INT8`, `BINARY` and `PRODUCT`, so those two exist in the Java layer only). Two datasets, 100,000 vectors and 1,000 held-out queries each: SIFT at 128 dimensions (L2) and real DBpedia embeddings cut to 768 dimensions (cosine). Two layers: the Java layer (`QuantScreen.java` on the jars of the `arcadedb-jvm` wheel) and the Python layer (SQL, `py_arm.py`, on both released wheels, `arcadedb-jvm` and the native `arcadedb`). Every cell is two independent builds, the A/A arm.

This is a CI job. It measures recall and counters (bytes on disk, heap after GC, peak resident set). It makes no timing claim: a GitHub runner is four shared cores, and the speed part of #106 stays on the benchmark host.

## Rules (written before the first run; `report.py` implements them)

1. Recall@10 is against the exact top 10 that `prep_data.py` computes in float64 from the stored vectors (20 queries re-checked by a plain loop), per query. The tables show the mean of the two builds.
2. A/A validity. For every setting (efSearch by rerank) the paired difference of per-query recall, build b minus build a, gets an interval of the mean: mean plus or minus z bootstrap standard errors (10,000 resamples of the queries, seed 1), where z is the two-sided normal quantile at 5 percent divided by the number of settings of the reference arms of the group (Bonferroni, so a clean group has a 5 percent chance of a false alarm, not one per setting). The A/A arm of a (layer, dataset) group is valid when, for its reference arms (ArcadeDB `NONE`, jvector `FP32`; no training step, so no excuse for a difference), every interval contains 0 and every |mean difference| is at most 0.005, and both builds exist with the same settings, row count and query count. Otherwise the report says **A/A INVALID** at the top; no difference between two arms of that group is then read. A quantized arm's own spread (largest |mean difference| over its settings) is printed as its noise floor. Exit status (`#704`): 3 for a harness failure (a missing planned cell, an incomplete or mismatched replica, a missing reference arm) or when four or more groups of the run are A/A invalid; up to three invalid groups exit 0 and print one `::warning` annotation each on stderr. The builds of an index are not bit-identical: over the nine scheduled runs of 12-09 to 12-17 a group was invalid in 7 of 72 group-runs (about 10 percent, the interval alone gives 5 percent and the 0.005 limit adds the rest), so two or more of 8 groups happen in about 19 percent of runs and four or more in about 0.5 percent (`#738`). The rule of one run is all there is: a check for the same group invalid in two scheduled runs in a row (#718) was removed on 2026-12-18 (#780), because the nightly run no longer repeats a release (below), so two runs in a row are of different releases and the pair says nothing; before that it fired by chance every few weeks over 8 groups.
   History of this rule: the first full run (before any number was posted) used a 95 percent interval per setting. It flagged `NONE` of the java layer at 768 dimensions with two of 48 reference intervals excluding 0 (mean differences of -0.0025, limit 0.005), which is what 48 intervals give by chance; the rule now corrects for the number of intervals in a group. The 0.005 limit on the mean difference is unchanged.
3. Matched recall. Targets 0.95 and 0.99. Per arm and rerank setting: the smallest efSearch of the grid (`default`, 20, 50, 100, 200, 400) at which both builds reach the target, or `not reached`. Nothing is ranked and nothing is recommended in the tables.
4. Counters are read once per build and printed as the mean.
5. A change of an arm, a setting, a target or a limit after a published run is a new study.

## Run it

The workflow `.github/workflows/quant-screen.yml`:

| trigger | what runs | time |
|---|---|---|
| `workflow_dispatch` (mode full, the default) | 2 datasets prepared once, then 36 cells (java layer 10 arms, `py-jvm` 5, `py-native` 3 without PQ, per dataset) times the 2 builds of the A/A arm, one job each (72 jobs, `max-parallel` 12), then the report | see the run |
| `schedule` (every night) | the same, once for each new release: a night whose newest release on PyPI equals the `wheel.txt` of the last full run on main (`screened.sh`, the report artifact, kept 90 days) ends after the plan job; no record to read (expired, or none yet) means one full run, which writes it again; a failure opens one issue | |
| `pull_request` on these files | mode smoke: sift128 at 10,000 vectors, eleven cells, one job; it checks that the kit runs, its numbers are not a result | under 10 minutes |
| dispatch with `wheel` | a given version of both wheels instead of the newest | |
| dispatch with `inject_fault` | replica b of the sift128 cells answers the next query's question; the A/A arm must catch it (the run ends red) | |

By hand, one machine (uv, a JDK 21 or newer with `javac`, Linux): `QS_WHEEL=<version> bash experiments/quant_screen/run_all.sh smoke`. One cell: `run_cell.sh LAYER DATASET ARM` (see its header). Dataset preparation: `uv run --no-project --python 3.12 --with numpy --with h5py --with pyarrow python -I prep_data.py sift128|dbpedia768 OUTDIR`. The report: `uv run --no-project --with numpy python -I report.py RESULTS_DIR --plan plan.json`.

## Files

| file | what |
|---|---|
| `prep_data.py` | the two datasets, pinned downloads (sha256), exact ground truth; the arrays are pinned by sha256 too |
| `QuantScreen.java` | the Java layer: `arcade-build`, `arcade-query` (fresh process, reopen), `jvector` |
| `py_arm.py` | the Python layer: `build`, `query` (fresh process, reopen) |
| `run_cell.sh`, `run_all.sh`, `compile_java.sh`, `jars_dir.sh` | one cell, the whole plan on one machine, the java compile against the wheel's jars |
| `plan.py` | the cells (one place for the workflow matrix and the completeness check) |
| `report.py` | tables, A/A verdict, completeness; exit status 0 or 3 (up to three A/A invalid groups: 0 and a warning each; four or more: 3) |
| `timing_report.py` | the timing tables of the timed study on the benchmark host (not CI): build, open, warm-up and milliseconds a query, with their own A/A rule; exit status 0 or 3 |
| `test_timing_report.py` | tests of that rule on synthetic rows |
| `test_quant_screen.py` | tests of the rules above on synthetic rows (runs in `test-experiments.yml`) |

## Timers and the timed study

`QuantScreen.java` and `py_arm.py` write seconds into the RESULT rows next to the counters: `build_s` (jvector: training, graph build and write; ArcadeDB rows keep `load_s`, `create_index_s`, `graph_s`), a `reopen` row (`open_s`, and `warmup_s` for the first pass of queries after the reopen, which loads the graph) and `query_s` on every query row. The CI job and `report.py` do not read them. The timed study runs the cells of `plan.py` one after the other on the benchmark host and reads them with `timing_report.py`, whose rules (A/A limit of 10 percent between the two replicas of the reference arms `NONE` and `jv-FP32`) are written in its docstring before the first timed run. The jvector arms build, reopen, warm up and query in one JVM (their quantizers and codes live in memory after the build), so their A/A measures an in-process reopen of the written graph, not a fresh query process as the ArcadeDB arms; `timing_report.py` labels them `(in-process reopen)` and their warm-up is not compared with an ArcadeDB one. A replica counts only when each process printed its closing marker, and a cell only when every figure is present in both replicas. The kit with its claim lives with the benchmark host's study folders (`#106`).

## Settings

Graph: the engine defaults (`maxConnections` 32, `beamWidth` 100, neighbor overflow 1.2, alpha 1.2, no hierarchy), the same in the jvector arms. PQ: 256 clusters, subspaces at dim/8 and dim/4 (16 and 32 at 128 dimensions, 96 and 192 at 768). Grid: efSearch default (option omitted), 20, 50, 100, 200, 400; rerank `default` (option omitted), 0, 5, 10 for quantized ArcadeDB arms, 0, 5, 10 for the jvector arms (NVQ: 5 and 10; it is a re-ranker). The jvector arms use efSearch 20 for `default`, the engine's default beam at 10,000 vectors or more, and re-rank `max(10 x rerank, efSearch)` candidates, as the engine does.

The native wheel (`py-native`) has no PQ arm: its PQ cells ran about 34 to 40 minutes of job time at 128 dimensions in the first full run (graph build about 15 minutes, one cell timed out at the 40 minute limit), against about 1 minute for the same cell on the `py-jvm` wheel, so they cannot fit at 768 dimensions. The limit stays at 40 minutes; the PQ screen of the Python layer is the `py-jvm` wheel.

## What was run before

The screen of 2026-10 (`research/studies/vector-quant-screen-20261025`) ran on the pinned wheel 26.10.2.post1, where the per-query `rerank` option did not exist and PQ re-ranked at a fixed multiple, at 128 and 1,536 dimensions, with one build per arm and no A/A arm. This kit is the same question on the released 26.11.1 pair, at 128 and 768 dimensions, with the A/A arm, as a job anyone can rerun.
