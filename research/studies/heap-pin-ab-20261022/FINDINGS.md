<!-- REMOVE WHEN: the numbers are in the bindings docs (A/B tables pipeline, #424) and the paper's method section; fold the decision into DECISIONS. -->
# Embedded ArcadeDB heap: `-Xms` pinned to the cap vs left unset (laptop ab.py, 2026-10-22)

Question: does leaving the JVM's initial heap unset (the bindings' documented practice, #403/#420, and the 2026-11 instrument's embedded arms, #429) cost time against pinning `-Xms` to the `-Xmx` cap, and what does it save?

Setup: `probe.py` in this folder, one fresh process per run, merged-main wheel `arcadedb_embedded-26.11.1.dev0-cp314` (wheel-main-2817fd1c3f), Python 3.14 through `uv run --no-project`. A = `start_jvm(heap_size="4g")` (unset), B = `start_jvm(heap_size="4g", jvm_args=["-Xms4g"])` (pin). Phases: JVM start + create; 1,000,000 documents through `insert_columns`; graph of 100k vertices and 500k edges through `graph_batch` plus 1,000 two-hop traversals; 100k x 128-d LSM_VECTOR index (EUCLIDEAN, maxConnections 32, beamWidth 100) plus 1,000 vectorNeighbors searches; close. Cores 6-7, nice 0, quiet gate + 65 C thermal gate, ABBA, round 0 dropped, 12 rounds + top-up to 10 clean pairs; `tools/ab.py --noise`. Result: 10 clean pairs per figure (rounds 5, 11, 13 dropped). Raw: `ab/`, verdicts `ab/ab.txt`.

| figure | median ratio B (pin) / A (unset) | 95% CI | verdict |
|---|---|---|---|
| total wall | 1.046 | [1.006, 1.071] | pin worse by 1 to 7% |
| peak RSS | 2.062 | [1.769, 2.278] | pin worse by 77 to 128% (about 2.4 GB vs 1.4 GB) |
| heap committed at end | 4.328 | [3.765, 5.333] | pin worse by 276 to 433% (4,096 MiB vs about 1 GB) |
| GC count | 0.319 | [0.287, 0.363] | pin better by 64 to 71% |
| GC time | 0.776 | [0.628, 0.880] | pin better by 12 to 37% |
| ingest 1M documents | 0.951 | [0.924, 0.977] | pin better by 2 to 8% |
| graph build | 0.934 | [0.888, 0.958] | pin better by 4 to 11% |
| vector index build | 1.062 | [1.020, 1.093] | pin worse by 2 to 9% |
| vector search | 1.030 | [0.969, 1.125] | no detectable difference |
| traversal | 0.967 | [0.837, 1.097] | no detectable difference |
| JVM start + create | 0.988 | [0.978, 1.033] | no detectable difference |
| close | 0.855 | [0.695, 1.167] | no detectable difference |

Reading: leaving `-Xms` unset costs no time end to end (it is 1 to 7% faster in total on this mix) and roughly halves peak RSS. Pinning trades memory for fewer GCs, which helps the allocation-heavy ingest and graph-batch phases a few percent and hurts the vector build a few percent. One laptop, one mix, one heap size (4g): a direction for the docs and the paper's method note, not a law for every workload. Side note: every run's vector build left about 1,564 of 100,000 vectors unreachable (served from the delta scan; the #7190 path).
