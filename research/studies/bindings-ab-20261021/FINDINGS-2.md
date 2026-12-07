REMOVE WHEN: the bindings A/B study (README.md here) is finished and its do/avoid lines are in the docs or dropped.

# Untimed probes for the upstream-alignment gaps (b), 2026-10-21

Engine 26.10.2 (the main checkout's wheel with the `~/build-scratch/bindings-ab-overlay/pr390` Python code laid over it, as the earlier robustness study did; the async, graph_batch and SQL paths probed here were not diffed against the wheel's). UNTIMED: no figure here is a speed claim. Run with `run_probes.sh SCRIPT` on cores 12,13, `nice -n 10`, on the host (as `../bindings-robust-20261021/run.sh` does; not in docker), one JVM at a time, `-Xmx512m` (q2: `-Xmx3g`, serial collector). Scratch data removed. Raw output: `probes2-out/`. Nothing committed, nothing pushed, nothing filed.

## (i) Async callbacks: applied is not durable (`q1_child.py`, `q1_async_kill.py`)

Setup: one async worker, `commit_every` 100, 1,000 records into a document type, SIGKILL from inside the process, reopen read-write, count, `CHECK DATABASE`. Four kill points (inside the first `on_ok`; inside the per-record callback of record 150; right after submitting all 1,000 without `wait_completion()`; right after `wait_completion()` without `close()`), two submit paths (`create_record` with a per-record callback; `command("sql", "INSERT ...")` with a result callback), three executor settings (WAL on with sync `no`; WAL on with `yes_nometadata`; WAL off).

| Probe | Result | Verdict | Do / avoid |
|---|---|---|---|
| kill after `wait_completion()` returned (12 runs: 2 reps x 2 paths x 3 settings) | PASS 12/12: 1,000 of 1,000, ids contiguous, CHECK clean, in every setting including WAL off | PASS | DO call `wait_completion()` (or wait for `on_ok` after the last record) before you treat async writes as stored. Evidence: `probes2-out/q1.tsv`, rows `wait_kill`. |
| kill inside the per-record callback of record 150 (`applied`) | 100 of the 150 applied records are stored in every WAL-on run (40 runs: `q1.tsv` 8, `q1-repeat.tsv` 32); the other 50 are gone; always a whole number of 100-record batches, CHECK clean | OBSERVED, as lvca says (#6470) | AVOID reading the per-record callback (or `Document.save` inside it, or a SQL result callback) as "stored": at that moment 50 of 150 records were not. Evidence: `q1-repeat.tsv`, `q1.tsv` rows `kill_applied`. |
| kill inside `on_ok` / after the last `on_ok` (WAL on) | the stored count equals the `applied` count logged at that `on_ok` (100 of 100 at the first real `on_ok`; later `on_ok`s likewise); 0 acknowledged records lost in 48 WAL-on runs | PASS | DO use `on_ok` as the "this batch is committed" signal. Evidence: `q1-repeat.tsv` (column `lost_after_on_ok` = 0 in all 32 WAL-on rows), `q1.tsv` (older format: compare `count` with the `on_ok` list). |
| kill with no `wait_completion()` | 0 to 500 of 1,000 stored (whole batches of 100, ids contiguous, CHECK clean) | OBSERVED | AVOID exiting (or crashing) between the last `create_record`/`command` and `wait_completion()` when the rows matter: the tail is dropped without an error. Evidence: `q1.tsv`, rows `nowait_kill`. |
| executor sync `no` against `yes_nometadata` | same counts after kill -9 in every cell | OBSERVED, expected | The flush mode only matters for a power cut, which a SIGKILL does not test (page cache survives). Keep R12 as it is; not testable here. |
| WAL off (`set_transaction_use_wal(False)`), kill in the per-record callback of record 150 | 100 of 100 acknowledged records stored in 49 of 50 runs; ONE run (SQL command path, matrix rep 1) stored 0, although `on_ok` for the first batch had fired; CHECK clean, ids contiguous (an empty type) | FAIL, rare (1 of 50 WAL-off runs; 0 of 25 on the `create_record` path) | AVOID `set_transaction_use_wal(False)` when `on_ok` has to mean durable: a committed batch can vanish on a crash with the WAL off (no recovery log). Evidence: `probes2-out/q1.tsv` (row `kill_applied command no nowal`, rep 1, count 0), `q1-repeat.tsv`, `q1-nowal.tsv` (15 more reps, all 100). One occurrence: re-run before it goes in a doc. |
| number of `on_ok` calls | with the executor's WAL or sync setting changed from the default, the FIRST `on_ok` fires with 0 records applied (an empty commit when the workers are reconfigured); with the defaults it fires after record 100 | OBSERVED | AVOID counting `on_ok` calls as batches or records; compare against your own submitted count. Evidence: `q1.tsv`, column `on_ok` log in `KILL` lines (`on_ok=2` where the default setting has `on_ok=1`). |

Not tested: a power cut (the flush modes), more than one worker, a graceful exit without `wait_completion()`/`close()`, engine 26.11.1.

## (ii) GraphBatch memory against distinct vertices and against batch_size (`q2_graphbatch_rss.py`)

Setup: `db.graph_batch(batch_size=B, use_wal=False)`, V vertices created with `create_vertices("V", D)`, 300,000 edges between uniformly random vertices of the D (`new_edges`, 100,000 per call), bidirectional, one fresh process per point, 3 repeats, JVM `-Xmx3g -XX:+UseSerialGC` with tight free ratios. RSS = `VmHWM` of the whole process (JVM plus Python, includes the D RIDs held in Python). The 1,000-edge points ("vertices only") give the cost of creating the vertices alone. Medians of 3:

| Axis | Point | Peak RSS (MB) | Live JVM heap after close (MB) |
|---|---|---|---|
| distinct vertices, 1,000 edges | D = 20k / 80k / 320k | 181 / 212 / 371 | 31 / 34 / 54 |
| distinct vertices, 300,000 edges, batch_size 100,000 | D = 20k / 80k / 320k | 325 / 402 / 597 | 50 / 70 / 97 |
| batch_size, D = 100,000, 300,000 edges | B = 10k / 50k / 300k | 400 / 418 / 490 | 77 / 77 / 86 |

Peak JVM committed heap is noisy (the three repeats differ by up to 50%), RSS by about 10%; read the table, not single points. Baseline RSS before the load: 134 MB.

| Verdict | Do / avoid |
|---|---|
| OBSERVED, supports Discussion 5597 | DO size the heap and the container by the number of DISTINCT vertices the load touches: 16x more vertices (20k to 320k) at the same 300,000 edges and the same batch_size raised peak RSS by 84% (325 to 597 MB) and the live heap by 94% (50 to 97 MB); creating the vertices alone accounts for 190 MB of that (181 to 371 MB). Evidence: `probes2-out/q2.tsv`, axes `vertices_only` and `distinct_vertices`. |
| OBSERVED | AVOID lowering `batch_size` to save memory: 30x smaller (300k to 10k) saved 90 MB of 490 (18%) and 9 MB of live heap, an order of magnitude less than the vertex axis. Evidence: `q2.tsv`, axis `batch_size`. |
| not for docs yet | These are small sizes (320k vertices, 300k edges) on one shape; the slopes (roughly 0.6 KB of RSS per vertex created, 0.3 KB more per extra distinct vertex touched by edges) are from 3 repeats each and need a larger run before any number goes in graph_batch.md. The upstream figure (209M vertices needing about `-Xmx24g`) is 0.1 KB of heap per vertex, a different regime; not checked. |

Incidental: a first version of the probe sampled the JVM heap from a Python background thread (`jpype.attachThreadToJVM`, `Runtime.totalMemory()` every 20 ms) while `GraphBatch` ran in the main thread; the process crashed in native code (`PyObject_RichCompareBool`, hs_err) and a rerun hung for 600 s. One occurrence, cause not isolated; the probe now reads the JVM only from the main thread. AVOID calling the JVM from your own Python threads during a bulk load until this is understood.

## (iii) Index `buildMode: SORTED` against the default build, correctness (`q3_buildmode.py`)

Setup: four document types (UNIQUE and NOTUNIQUE, default and `METADATA {"buildMode": "SORTED"}`), the same 20,000 shuffled rows loaded first (`insert_many`), the index created after the load through SQL (`db.command`). Checked after the build and again after close and reopen: index-path count equals scan count (20,000), 400 point lookups per type and 20 range counts per type equal the ground truth computed in Python (0 mismatches in all 8 checks), `CHECK DATABASE` clean; a duplicate insert into either UNIQUE type is refused; a populated type with every key twice refuses `CREATE INDEX ... UNIQUE` in both modes and leaves no index. The engine log shows the sorted bulk loader (`LSMTreeIndexBulkLoader ... Sorted index build`) for the three `SORTED` builds and the record-by-record build for the default.

| Verdict | Do / avoid |
|---|---|
| PASS (ALL EQUAL) | DO treat `METADATA {"buildMode": "SORTED"}` as a speed choice only: the index answers exactly as the default build on 26.10.2 (equality, range, uniqueness, reopen, CHECK clean). Create it with SQL (`db.command("sql", 'CREATE INDEX ON T (id) UNIQUE METADATA {"buildMode": "SORTED"}')`); `Schema.create_index` has no argument for it. Evidence: `probes2-out/q3.txt`. |
| by the engine source | AVOID `buildMode` on `UNIQUE_HASH` or other index types: `CreateIndexStatement` rejects it for anything but an LSM tree (UNIQUE or NOTUNIQUE). Not run against a hash index. |
| UNTIMED hint, not a figure | Whole-process wall clock of `loadpath.py` at 1,000,000 rows on 26.10.2: UNIQUE after the load 25.8 s, SORTED after the load 12.9 s; `idx_unique_after` at 100k / 300k / 1M took 5.1 / 8.0 / 25.8 s per process, so the build grows faster than the load. Evidence: `calibration2.txt` (not a measurement: setup and checks included, one run each, no gate). The tier 8 A/B decides. |

Not tested: 26.11.1's automatic switch to the sorted build (the wheel `~/build-scratch/wheel-sync-a830b2114a` is 26.11.1.dev0 but does NOT contain it: a default UNIQUE build of 100,000 rows logs no `Sorted index build`; tier 8 on "main" needs a build that includes the #10334 fix); NOTUNIQUE auto-switch (#10267); a crash during a sorted build; `buildMode` with `UNIQUE_HASH`.
