<!-- REMOVE WHEN: the study is scored (results/score.txt), its N per path and wheel is quoted in arcadedb-python#336, and every loss it found has its own issue. PREPARED 2026-11-09 21:20 KST (date -Is: 2026-11-09T21:17+09:00 at the start of this folder), NOT RUN: no cycle has run. The rules below were written before any cycle. -->
# Ingest integrity stress: do the ingest paths of both released wheels ever lose, duplicate or alter a row? (untimed, prepared 2026-11-09)

Question: after an ingest call, is every row stored exactly once with every column unchanged, and is that still true after the database is closed straight after the call and opened again from disk? ArcadeData/arcadedb-python#336 asks for a CI test file (written, `tests/test_ingest_integrity.py`) and this stress study (the part that repeats the cycles in fresh processes with random shapes, sizes, chunking, threads and injected failures). The CI file proves each family can fail (a mutation proof); this study estimates how rare a loss is.

THIS IS A CORRECTNESS STUDY, NOT A BENCHMARK. It reports no seconds as a result. It runs untimed on cores 8-11 (the untimed lane); the seconds it records only feed the ESTIMATE below.

## Rules (written first, 2026-11-09 21:20 KST)

1. A cycle is one randomized ingest of one path on a FRESH database: create, ingest, check, close, reopen from disk, check, delete. A process runs `CYCLES_PER_PROC` cycles of one path on one wheel and then exits, so the JVM or the native library starts fresh for every 25 cycles; each process is its own `python -I` run with the wheel tree first on `sys.path`.
2. Everything is seeded: the plan of a cycle is a pure function of `(study seed, path, process, cycle)`. A loss is replayed with `stress.py --replay SEED`, which prints the plan and runs that one cycle. Replaying a rare race need not repeat the loss; the plan and the stored counts are in the result line.
3. The check is the CI check, written again here so the study has no import from the repo: the record count read three ways, an order-independent digest of every column read two ways (sum and xor of a 64-bit hash of each row), every key exactly once, after the call and after the reopen. The expected side is the generated data, never what the path says it did.
4. Failure cycles (a duplicate key or a value the declared type refuses in the middle of a batch, `many` and `cols` only) must end with exactly the committed commit-batches stored and the error raised (the documented outcome). Parallel failure cycles check only what is documented for `parallel=True`: the error is raised, no key is stored twice, no key was never sent, the count after the reopen equals the count after the call.
5. Classes of a cycle, counted apart: `silent` (the call returned and the check found a mismatch: THE LOSS), `outcome` (a failure cycle that did not end as documented), `raised` (the call raised where nothing was injected; not a silent loss, but each is read), `clean`. The study never says "no loss"; it says `0 of N cycles` and the upper bound: with N cycles and none found, the rate is below 3 / N at 95 percent (rule of three).
6. The base needs as many cycles as the candidate (`rare-race-base-claims`): the released pair (26.11.1) and any candidate wheel run the same N per path, with the same seeds. A candidate result is compared with the base at equal N only. N per path and wheel is at least 300 cycles; a path that found a loss goes on until it has 2 further losses or 3,000 cycles, so a rate can be quoted, and each loss gets its own issue (first person, numbers copied from `results/cells` by script, the replay line in it).
7. Fixed inputs, checked at every start: the released pair trees of the result-transport study (the same pins as `repros/bindings-ingest-profile-20261109`): native `arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl` sha256 `3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54` (bindings `2f28a328be`, engine `a3a5d12457`), JVM `arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl` sha256 `fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934`; the unzipped trees are pinned by the hash of their file list (run.sh). A candidate wheel comes later from `IS_CAND_TREE_N` and `IS_CAND_TREE_J` (unzipped trees of a candidate wheel; their tree hash goes to RUN-INFO, no pin); the candidate arms run only when the variable is set. Python 3.12, numpy 2.5.0, pandas 3.0.3, pyarrow 25.0.1, JPype1 1.7.1 (versions of 2026-11-09).
8. Quiet before every process: the busy share of cores 8-11 over 3 s windows at most 0.05, up to 120 s; a process that started loud is VOID for timing only, a correctness cycle still counts (the check does not depend on the load, and a loud machine is the harder case for a race).
9. Empty runs fail loudly: the number of result lines against the number of cycles started; a process that exits nonzero is counted, not hidden.
10. No fix is made here. A loss goes to an issue, a candidate wheel gets the same study.

## Paths (one `--path` each; both wheels run all of them)

| path | call | notes |
|---|---|---|
| `many` | `insert_many(list, commit_every)` | also shared type with threads through `run_in_transaction` |
| `many_gen` | `insert_many(generator, commit_every)` | the lazy path (no GC pause) |
| `many_par` | `insert_many(list, parallel=True)` | type with 4 buckets, executor `commit_every` random |
| `cols` | `insert_columns(numpy columns, commit_every)` | |
| `cols_par` | `insert_columns(..., parallel=True)` | |
| `arrow`, `arrow_par` | `insert_arrow(table, batch_size)` | |
| `df`, `df_par` | `insert_dataframe(frame, batch_size)` | |
| `vertices` | `graph_batch().create_vertices` | vertex type |
| `edges` | `graph_batch().new_edges` | endpoint pairs and weights, by Cypher |
| `async_create`, `async_create_par` | `create_record` on the executor, parallel level 1 or 4 | |
| `timeseries` | `append_samples` | |

Random per cycle: the row count (a mix of boundary values 0, 1, 2, 255, 256, 257, small, medium and up to 60,000 rows), the chunk (default or 3, 7, 100, 1000 by patching the module constants, as the CI file does), `commit_every` or `batch_size`, the writer threads (1 to 4, each on its own type, or one shared type for `many`), the injected failure.

## Cost

ESTIMATE (not measured): 14 paths x 2 wheels x 300 cycles = 8,400 cycles; a cycle is a database create, one ingest of a few thousand rows on average, four readers and a reopen, about 1 s on the JVM wheel and about 0.6 s on the native one; 336 processes of about 3 s start-up. About 2.5 to 4 h on cores 8-11 (cap 8 h with the 120 s quiet waits). The smoke (`test.sh`, 2 cycles per path, one process per path and wheel) prints seconds per cycle per path; `score.py --estimate` turns them into hours for N = 300 and replaces this paragraph. NEED_GB 4 (largest cycle: 60,000 rows in Python lists, two readers' copies, the Java heap default), JOB_MEM_GB 6.

## Files

- `stress.py`: ONE process = `CYCLES_PER_PROC` cycles of one path on one wheel; `--selfcheck` runs the pure functions (digest, mutants, plan generator) with no wheel; `--replay SEED PATH` runs one cycle.
- `run.sh`: the study (14 paths x 2 wheels [x 2 candidate arms] x `ceil(300 / CYCLES_PER_PROC)` processes, rotated order, rep-major); `IS_SMOKE=1` is used by `test.sh` only.
- `score.py`: per path and wheel the table `cycles, silent, outcome, raised, clean`, the sentence `0 of N cycles` and the bound, the equal-N check of base against candidate; `--selftest`; `--estimate`.
- `test.sh`: the wiring check that runs before the study (queue line `ingest-integrity-stress-test`).
- results: `results/cells/<wheel>-<path>-p<NN>.jsonl` (one line per cycle) with `.err`, `.wrap.txt`, `.waited.txt`, `results/RUN-INFO.txt`, `results/score.txt`.

## Amendments (dated)

**Amendment 1, 2026-11-10 04:0x KST.** The first full run was the released pair only (candidate variables not set): 0 of 300 on 28 (wheel, path) pairs, kept as `results-base-run1`. test.sh counts the arms from the candidate variables; score.py keys a result by arm (the candidate smoke merged the candidate arms into the base rows).
**Amendment 2, 2026-11-10 04:3x KST, before the run it governs.** Candidate-4 differs from candidate-3 only in the vertex-load paths (JVM `create_vertices` one-pass screen and vector blocks, native Arrow vector columns kept as Arrow). A re-run for candidate-4 may therefore cover only the paths that code reaches (`vertices arrow arrow_par df df_par`), 300 cycles each on all four arms, in a results folder of its own (`IS_AMEND2=1 IS_PATHS="..." IS_RESULTS=results-c4`); the paths it does not re-run keep the candidate-3 result. The equal-N check holds inside each run. A release quotes both folders.
**Amendment 3, 2026-11-10 06:5x KST, before the run it governs.** The candidate-3 run was stopped at 05:10 (rc=143) to free the machine for the post1 A/B: every (arm, path) pair holds 4 or 5 of its 12 processes, none is complete, so none of it is scored; the folder is kept as `results-c3-partial`. Amendment 2 is not used: the paths it says keep the candidate-3 result have no complete candidate-3 result. The candidate-4 trees (the final candidate wheels, byte-identical in code to candidate-5; native tree 46169f6a..., JVM tree 01845e6e..., the same trees the second A/B pins) run the whole study: all 14 paths, all four arms, 300 cycles each, in the fresh `results` folder, after a smoke (`ingest-integrity-stress-c4-test`). The equal-N check and the scoring rules are unchanged.
The first start of that run (2026-11-10 06:53 KST) raised the quiet flag and paused the second post1 A/B on the timed lane, so it was stopped after 15 minutes (rc=143, no cell complete, kept as `results-c4-stopped`, not scored) and re-queued behind the A/B's DONE marker.
