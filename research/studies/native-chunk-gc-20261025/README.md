<!-- REMOVE WHEN: the verdict is folded into DECISIONS (bulk-insert commit-size defaults) or a timed ab.py study of a candidate has been scored. No number here goes into public docs. -->
# Does the bulk-insert commit size change GC work on the native wheel? (2026-10-25, UNTIMED)

Question: the bindings' bulk APIs commit in chunks. `../gc-survivors-20261023/README.md` found that each young GC on native copies 16-29 MB, the in-flight transaction state (about 1.5 KB per inserted document, alive from `save()` to commit), under an eden fixed at 48 MB. If the state in flight is smaller, does the collector copy less? Which commit size cuts the copied volume, and is it worth a timed study?
Wall times here are indicative only: three lanes run side by side on a laptop that may be busy with another heavy job. No speed claim comes out of this folder.

## Commit-size parameters in the bindings (read from the wheel under test and from `engine/` on main)
| API | parameter | default | what it does |
|---|---|---|---|
| `Database.insert_many(type, rows, commit_every=)` | `commit_every` | 10,000 | one transaction per `commit_every` rows; rows are read and serialized 10,000 at a time (`_INSERT_MANY_CHUNK`) and a chunk never straddles a commit boundary, so for `commit_every` < 10,000 the chunk shrinks to it |
| `Database.insert_columns(..., commit_every=)` | `commit_every` | 10,000 | same, columnar |
| `Database.insert_arrow` / dataframe ingest `(batch_size=)` | `batch_size` | 10,000 | each batch is one `insert_columns(commit_every=batch_size)` call, so one transaction per batch |
| `GraphBatch.create_vertices(type, rows)` | none: the size of one call | one call = one transaction, but the bindings cross in chunks of 100,000 rows (`_BULK_CHUNK`), so 100,000 vertices per transaction at most | the caller chunks to change it |
| `Database.graph_batch(commit_every=)` | `commit_every` | unset = 0 = one commit per flush; a flush happens at `batch_size` buffered edges (`expected_edge_count`, clamped to 100,000..5,000,000, sets it when `batch_size` is unset) | explicit `commit_every=N` commits every N edges inside a flush (the engine default value 50,000 only applies when the WAL is on) |

## Arms
- docs: `insert_many("D", rows, commit_every=N)`, N = 1,000 / 5,000 / **10,000 (the default)** / 20,000 / 100,000.
- graph: vertices created N per `create_vertices` call (one transaction each) and `graph_batch(commit_every=N)` for the edges, N = 1,000 / 5,000 / 20,000 / 100,000, plus **def** = the call pattern of `../native-xms-ab-laptop-20261023/large.py` (all 200,000 vertices in one `create_vertices` call, so two 100,000-vertex transactions; `commit_every` unset, so the 500,000 buffered edges are flushed and committed once). The edge buffer (`expected_edge_count=500000`, one flush at close) is the same in every arm; only the transaction size changes.
- Backends: the published native wheel and, for contrast, the JVM wheel (same sizes). Three runs per (wheel, workload, size); each run is a fresh process.

## Decision rule (written before any run; not changed afterwards; implemented in `report.py`)
Cell = (wheel, workload). D = the default arm of the cell (docs: 10,000; graph: def). S = any other size. Statistics over the 3 runs of an arm. Figures per run: C = copied GB (native, `-XX:+VerboseGC`: Survivor after + Old growth, summed over young GCs), young GC count, full GC count, GC share = total GC pause / wall of the timed phase, R = peak RSS (VmHWM at the end of the process), W = wall of the timed phase.
S is a **CANDIDATE** in a native cell when all three hold:
1. C cut: median C(S) <= 0.70 x median C(D), and max C(S) < min C(D) (the cut is not noise).
2. RSS not higher: median R(S) <= median R(D) + (max R(D) - min R(D)).
3. Wall not worse: W <= 1.05 x median W(D) in each of the 3 runs of S (this is the guard the lanes' noise can trip; a failure on W alone is reported as such).
Each API has its own default, so a candidate in the docs cell is a candidate for `insert_many` and one in the graph cell for `graph_batch`. A **timed ab.py study** (laptop, cores 6,7, `--noise`) is warranted for every candidate, and for none otherwise. The JVM wheel is contrast only: no rule is applied to it (G1's `-Xlog:gc` has no copied figure, so its table has counts, pause seconds, GC share and RSS).
Prediction, before running: copied GB per young GC grows with the commit size (more state in flight per collection), the total copied GB moves much less, because the same documents are copied either way and a smaller transaction only shortens how many collections each document lives through. A size that cuts C by 30% needs the state to die before the next young GC, i.e. a commit smaller than an eden (48 MB / 1.5 KB = about 30,000 documents); so 1,000 and 5,000 are the sizes that could pass, at the price of more commits (wall).

## Method
Pinned wheel and settings are in `run-info.txt` (written by `chain.sh`: sha256 of the wheel, Python, cores, load average).
- Native: the published `arcadedb-embedded-native` 26.10.2.dev1 wheel (`~/build-scratch/native-inline-ab/wheels/dev1/`, unzipped once to `~/build-scratch/native-xms-ab-laptop-work/nat`, sha256 checked at the start of `chain.sh`). JVM: `arcadedb-embedded==26.10.2.post1` through `uv run --no-project --with ...` (offline, cached by the xms study).
- Heap = the laptop's real defaults written as explicit flags, because `quiet_build`'s systemd scope makes GraalVM and the JVM read its MemoryMax as the machine's RAM (the same reason as in `../native-xms-ab-laptop-20261023/README.md`): native `-Xmx` = 80% of RAM and NO `-Xms` (initial heap 128 MB, eden 48 MB), JVM `-Xmx` = 50% of RAM and `-Xms` = RAM/64 (G1). GC logging: native `-XX:+PrintGC -XX:+VerboseGC` via `ARCADEDB_NATIVE_ISOLATE_ARGS`, JVM `-Xlog:gc` via `ARCADEDB_JVM_ARGS`. Nothing else is added.
- Workloads are `chunk_probe.py`: the docs phase and the graph phase of `../native-xms-ab-laptop-20261023/large.py` at 1M documents (UNIQUE index on `id`, `insert_many`) and 200k vertices + 500k seeded random edges (`GraphBatch`, `parallel_flush=True`, `expected_edge_count`), one client thread, each run a fresh process that prints `CHECK ok` only when the counts are right (a run without it, with rc != 0, without young GCs or with a JVM run that is not G1 is repeated once and reported as incomplete otherwise).
- Execution: `chain.sh` through `NEED_GB=8 JOB_MEM_GB=10 HEAVY_CPUS=8-13 quiet_build.sh` (the timed queue on cores 6,7 pauses while it holds the flag); 60 runs in an order shuffled per replicate (`order.tsv`, seed 20261025), dealt to three lanes on cores 8,9 / 10,11 / 12,13. Load average at the start and end of each run is in `runs.tsv`.
- Parsing: `report.py` uses the regexes of `gcsum.py` (native `Pause Incremental|Full GC`, `Eden/Survivor/Old` lines; G1 `Pause Young|Full`). Copied bytes per young GC = Survivor after + (Old after - Old before); full GCs are counted but their copying is not in the copied figure. GC share = total pause / wall of the timed phase (a handful of pauses before it, at database creation, are included).
- Caveats: insert_many reads its rows 10,000 at a time, so for `commit_every` < 10,000 the chunk crossing the boundary shrinks with it (smaller size means more crossings and more commits, not only a smaller transaction); the three lanes share memory bandwidth and the laptop may run another heavy job (`runs.tsv` load columns), so wall figures carry noise and the wall guard of the rule can fail on noise alone; one data point per cell is three runs, with the range shown.

## Results (generated by report.py from raw/)

<!-- RESULTS -->
Cells are median [min-max] over the 3 runs. GB copied = native `-XX:+VerboseGC` (Survivor after + Old growth, young GCs); GC share = total pause / wall of the timed phase; peak RSS = VmHWM; wall is indicative only (3 lanes side by side).

### native wheel, docs (1M documents, UNIQUE index)

| commit size | runs | young GCs | full GCs | copied GB | copied MB per young GC | eden MB | GC pause s | GC share % | peak RSS MiB | phase wall s |
|---|---|---|---|---|---|---|---|---|---|---|
| 1000 | 3 | 188 [188-194] | 9 [9-11] | 1.08 [1.07-1.08] | 5.9 [5.7-5.9] | 47 [45-47] | 0.60 [0.59-0.65] | 4.4 [4.4-4.5] | 224 [224-225] | 13.5 [13.4-14.3] |
| 5000 | 3 | 178 [177-178] | 8 [8-9] | 1.73 [1.69-1.75] | 10.0 [9.7-10.1] | 48 [48-48] | 2.45 [2.17-2.50] | 15.2 [14.5-15.6] | 248 [248-248] | 16.0 [15.0-16.0] |
| 10000 (default) | 3 | 177 [177-178] | 9 [8-9] | 2.64 [2.62-2.74] | 15.3 [15.1-15.8] | 48 [48-48] | 3.83 [3.76-3.89] | 23.3 [23.0-23.5] | 270 [269-272] | 16.5 [16.4-16.6] |
| 20000 | 3 | 145 [145-145] | 6 [6-6] | 3.68 [3.68-3.68] | 26.0 [26.0-26.0] | 58 [58-58] | 5.43 [5.43-5.99] | 30.2 [30.2-31.0] | 311 [311-311] | 18.0 [18.0-19.4] |
| 100000 | 3 | 97 [95-97] | 7 [7-7] | 5.63 [5.63-5.86] | 59.5 [59.4-63.1] | 80 [80-81] | 10.07 [10.03-10.11] | 45.1 [44.9-45.2] | 687 [681-693] | 22.4 [22.3-22.4] |

### native wheel, graph (200k vertices + 500k edges)

| commit size | runs | young GCs | full GCs | copied GB | copied MB per young GC | eden MB | GC pause s | GC share % | peak RSS MiB | phase wall s |
|---|---|---|---|---|---|---|---|---|---|---|
| 1000 | 3 | 50 [50-50] | 3 [3-3] | 0.88 [0.88-0.94] | 18.0 [18.0-19.3] | 48 [48-48] | 0.83 [0.82-0.91] | 12.6 [12.5-13.7] | 342 [341-360] | 6.6 [6.6-6.7] |
| 5000 | 3 | 48 [48-48] | 3 [3-3] | 1.07 [1.07-1.07] | 22.9 [22.8-22.9] | 48 [48-48] | 1.25 [1.18-1.26] | 17.8 [17.7-17.9] | 409 [409-409] | 7.0 [6.7-7.0] |
| 20000 | 3 | 48 [47-48] | 3 [3-3] | 1.31 [1.12-1.31] | 27.9 [24.4-27.9] | 48 [48-49] | 1.68 [1.37-1.68] | 22.6 [20.4-22.6] | 434 [428-435] | 7.4 [6.7-7.4] |
| 100000 | 3 | 48 [47-48] | 3 [3-3] | 1.44 [1.42-1.46] | 31.1 [30.2-31.5] | 49 [48-49] | 1.92 [1.88-1.94] | 26.1 [25.3-26.5] | 444 [435-451] | 7.3 [7.2-7.7] |
| def (default) | 3 | 48 [48-48] | 3 [3-3] | 1.51 [1.50-1.51] | 32.1 [31.9-32.3] | 49 [48-49] | 2.08 [2.04-2.18] | 27.8 [27.8-28.0] | 490 [489-495] | 7.5 [7.3-7.9] |

### jvm wheel, docs (1M documents, UNIQUE index)

| commit size | runs | young GCs | full GCs | copied GB | copied MB per young GC | eden MB | GC pause s | GC share % | peak RSS MiB | phase wall s |
|---|---|---|---|---|---|---|---|---|---|---|
| 1000 | 3 | 24 [23-28] | 12 [11-15] | n/a | n/a | n/a | 0.32 [0.30-0.34] | 3.2 [3.1-3.4] | 1017 [911-1092] | 10.3 [9.0-10.7] |
| 5000 | 3 | 19 [17-24] | 8 [7-11] | n/a | n/a | n/a | 0.31 [0.27-0.48] | 3.1 [2.8-3.8] | 1501 [1052-1639] | 10.0 [9.4-12.6] |
| 10000 (default) | 3 | 22 [17-25] | 8 [7-11] | n/a | n/a | n/a | 0.47 [0.38-0.66] | 5.0 [4.0-5.0] | 1435 [1189-2005] | 9.5 [9.4-13.2] |
| 20000 | 3 | 23 [21-24] | 9 [9-13] | n/a | n/a | n/a | 0.97 [0.87-0.99] | 8.6 [8.6-9.1] | 1569 [1490-1735] | 10.7 [10.2-11.5] |
| 100000 | 3 | 25 [21-28] | 12 [7-17] | n/a | n/a | n/a | 2.55 [1.66-4.03] | 20.4 [15.0-23.0] | 2131 [1815-2446] | 12.5 [11.1-17.5] |

### jvm wheel, graph (200k vertices + 500k edges)

| commit size | runs | young GCs | full GCs | copied GB | copied MB per young GC | eden MB | GC pause s | GC share % | peak RSS MiB | phase wall s |
|---|---|---|---|---|---|---|---|---|---|---|
| 1000 | 3 | 9 [6-9] | 4 [4-6] | n/a | n/a | n/a | 0.22 [0.12-0.27] | 4.1 [2.5-5.1] | 1412 [1349-1431] | 5.2 [4.9-5.3] |
| 5000 | 3 | 9 [9-10] | 4 [2-5] | n/a | n/a | n/a | 0.22 [0.16-0.28] | 3.2 [2.9-4.1] | 1079 [845-1245] | 5.4 [5.0-9.8] |
| 20000 | 3 | 9 [8-13] | 6 [5-7] | n/a | n/a | n/a | 0.30 [0.30-0.52] | 5.5 [4.9-9.9] | 1255 [774-1518] | 5.4 [5.3-6.0] |
| 100000 | 3 | 8 [8-12] | 2 [2-4] | n/a | n/a | n/a | 0.36 [0.31-0.55] | 5.6 [5.6-8.7] | 1837 [961-1848] | 6.3 [5.5-6.4] |
| def (default) | 3 | 8 [8-10] | 2 [2-4] | n/a | n/a | n/a | 0.38 [0.33-0.46] | 5.9 [5.7-8.0] | 1860 [1502-1993] | 5.8 [5.8-6.4] |

### Decision rule, native cells

S is a candidate when (1) median C(S) <= 0.70 x median C(D) and max C(S) < min C(D); (2) median R(S) <= median R(D) + (max R(D) - min R(D)); (3) W <= 1.05 x median W(D) in each of its 3 runs. D = 10000 (docs), def (graph).

| cell | size | C ratio S/D (median) | max C(S) < min C(D) | RSS median S vs limit | worst W(S)/median W(D) | 1 | 2 | 3 | candidate |
|---|---|---|---|---|---|---|---|---|---|
| native docs | 1000 | 0.41 | yes | 224 vs 273 | 0.87 | pass | pass | pass | **CANDIDATE** |
| native docs | 5000 | 0.66 | yes | 248 vs 273 | 0.97 | pass | pass | pass | **CANDIDATE** |
| native docs | 20000 | 1.39 | no | 311 vs 273 | 1.17 | FAIL | FAIL | FAIL | no |
| native docs | 100000 | 2.13 | no | 687 vs 273 | 1.36 | FAIL | FAIL | FAIL | no |
| native graph | 1000 | 0.58 | yes | 342 vs 497 | 0.89 | pass | pass | pass | **CANDIDATE** |
| native graph | 5000 | 0.71 | yes | 409 vs 497 | 0.94 | FAIL | pass | pass | no |
| native graph | 20000 | 0.87 | yes | 434 vs 497 | 1.00 | FAIL | pass | pass | no |
| native graph | 100000 | 0.96 | yes | 444 vs 497 | 1.03 | FAIL | pass | pass | no |

Candidates: docs 1000, docs 5000, graph 1000

### Verdict by the rule (generated)

Candidates (native cells): docs 1000, docs 5000, graph 1000.
Timed ab.py study warranted: yes, for docs commit size 1000, docs commit size 5000, graph commit size 1000.

### Observations (generated)

- native docs: default 10000 copies 2.64 GB in 177 young GCs (15.3 MB per GC, GC share 23.3%). Other sizes vs default: 1000: 0.41x copied GB, 1.06x young GCs, 5.9 MB per GC; 5000: 0.66x copied GB, 1.01x young GCs, 10.0 MB per GC; 20000: 1.39x copied GB, 0.82x young GCs, 26.0 MB per GC; 100000: 2.13x copied GB, 0.55x young GCs, 59.5 MB per GC.
  Spread of the median copied GB over all sizes: 1.08-5.63 GB (max/min 5.20).
- native graph: default def copies 1.51 GB in 48 young GCs (32.1 MB per GC, GC share 27.8%). Other sizes vs default: 1000: 0.58x copied GB, 1.04x young GCs, 18.0 MB per GC; 5000: 0.71x copied GB, 1.00x young GCs, 22.9 MB per GC; 20000: 0.87x copied GB, 1.00x young GCs, 27.9 MB per GC; 100000: 0.96x copied GB, 1.00x young GCs, 31.1 MB per GC.
  Spread of the median copied GB over all sizes: 0.88-1.51 GB (max/min 1.71).
- JVM docs (contrast): GC share 3.1-20.4% over the sizes, median young GCs 19-25, median full GCs 8-12 (of which caused by System.gc(): 8-12).
- JVM graph (contrast): GC share 3.2-5.9% over the sizes, median young GCs 8-9, median full GCs 2-6 (of which caused by System.gc(): 2-6).

<!-- /RESULTS -->
