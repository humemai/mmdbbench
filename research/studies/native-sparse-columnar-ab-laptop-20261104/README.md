<!-- REMOVE WHEN: the study is finished and its verdict is posted on ArcadeData/arcadedb-python issue 231 / PR 232 and folded into DECISIONS (native insert_many: ragged int and float lists on the columnar entry). PREPARED 2026-11-04, NOT STARTED: nothing in this folder has run on the real wheels; the PR's CI wheel is not downloaded and pinned yet (pin.sh); the queue lines and the skip marker are added by the parent. -->
# Native insert_many sparse rows on the columnar entry: wheel vs wheel, timed ab.py on the laptop (prepared 2026-11-04)

DECISIONS #240 points are numbered in the sections below (1 arms, 2 figures, 3 verdict rule, 4 validity, 5 stopping, 6 rerun, 7 non-speed adoption, 8 changes after a run, 9 reporting, 10 precedent). All ten are fixed here before any run. Model: `../native-gb-binary-vectors-ab-laptop-20261104`.

## 1. Question and arms
Question: does PR 232 (kinds `I Q E D` in `arcadedb_n_insert_colp`: ragged lists of ints and floats cross as int32 offsets plus an element buffer instead of one JSON text per chunk, issue 231) make native `insert_many` of sparse-vector rows faster? Untimed orientation (`../paper-ingest-probes-20261104/out-20261103`, one run per cell, FINDINGS.md): the native sparse loads cost 2.08x (sparse30) and 1.38x (sparse_ragged) the JVM's net microseconds per row, and `columns_declined_by_columnar={'tokens': 200}` for every chunk; this study times it.
- A = the CI native wheel of main (`native-wheel-linux-x86_64`, push run 41659112491, source 7e64c5e5de, whose native/ and src/ trees equal the PR's base 1b315c1), already downloaded to `~/build-scratch/native-gb-binary-vectors-ab-20261104/dl-7e64c5e/` (sha256 874d778e0181ce646525067182f93c28644c06d2f1e5b1fec8455c58b9e0ab05, libarcadedb.so sha256 e96dbc9b189b9ba59a12f6760a6ca6e55e4dd1415cf9bed7de443a73383d0fd1). B = the CI native wheel of the PR head (dispatch run 41720325162, head f91cf142aa; re-pinned if the head moves). Z = A again (A/A control). Each arm is the unzipped wheel on PYTHONPATH, pinned by wheel sha256, tree hash and library hash, and checked at run time (`INFO arm=...` lines, release.sh gate).
- The wheels differ in `libarcadedb.so` (B has the decoder and the probe entry `arcadedb_n_colp_lists`) and in the Python files of the PR. That is the design: the PR is the library plus the Python. Because of it the control matters: a plain-column `insert_many` crosses `arcadedb_n_insert_colp` on both wheels with the same kinds, so a control ratio away from 1.00 says the new library alone (not the list path) moved the numbers.
- `pin.sh` checks each wheel's `_build_info.py` SOURCE_COMMIT, that its `_native/*.py` equal the source at that commit (checkout `~/build-scratch/wt-sparse-col`), that the two libraries differ and only B's has `arcadedb_n_colp_lists`; `prep.sh` pins the unzipped trees by hash; `release.sh` requires a dry run in which every arm ran its own tree and crossed its own entries.

## Workload (`sc_ab.py`, one fresh process per arm and round)
The lanes' call shapes (`../paper-ingest-probes-20261104/probe_sparse.py`, same generator and seed), 100,000 rows per load (`DOCS_N`), three loads in one process, each into its own database, rows built BEFORE the timer, the timer around the one `insert_many` call:
| load | type and index | `insert_many` | role |
|---|---|---|---|
| `sparse30` | `Doc(id LONG, tokens ARRAY_OF_INTEGERS, weights ARRAY_OF_FLOATS)`, `LSM_SPARSE_VECTOR` index on (tokens, weights) created before the load, 30 nonzeros per row | `commit_every=500` | gating (`sparse30_load_s`) |
| `ragged` | the same type and index, 5 to 60 nonzeros per row | `commit_every=500` | gating (`ragged_load_s`) |
| `plain` | `Point(host STRING, ts LONG, uu, us, ui DOUBLE)`, UNIQUE index on (host, ts), no list column | `commit_every=10000` | control (`plain_load_s`) |
A run counts only with `CHECK ok sparsecol`: the arm's own tree, SOURCE_COMMIT and library hash; the arm's own entries counted at `lib.call` (B: `arcadedb_n_insert_colp` once per commit chunk for both sparse loads and `arcadedb_n_insert_rows` and `arcadedb_n_exec_many` never; A and Z: `arcadedb_n_insert_rows` once per chunk and `arcadedb_n_insert_colp` never; plain: `arcadedb_n_insert_colp` only on all arms); the returned count and the stored count; a sample of ids (every 97th and the last) read back with equal tokens and bit-equal float32 weights; the sparse index answering `vector.sparseNeighbors` for three sampled rows. Isolate `-Xmx` = 80% of RAM, no `-Xms`; Python 3.12, numpy 2.5.4; cores 6,7 inside the real queue only (`run_one.sh` refuses without `run_ab.sh`).

## 2. Figures by role
- Gating: `sparse30_load_s`, `ragged_load_s` (seconds of the one `insert_many` call).
- Control: `plain_load_s` (a path the change must not move).
- Info (reported, never decide): `peak_rss_mib` (VmHWM reset before the first load), `rss_pre_mib`. Every figure is reported whatever its role.

## 3. Verdict rule (written 2026-11-04, before any timed run; `score.py` implements it and prints the verdict)
Ratio B/A of the median per-round ratio (ab.py, `--noise`, ABBA, round 0 dropped; < 1 means B is faster/smaller).
- **SHIP** if every gating figure's 95% CI upper end of B/A is < 0.90 (at least a 10% gain on both sparse shapes, the intersection rule) AND the control's (`plain_load_s`) B/A 95% CI lies inside [0.97, 1.03].
- **DROP** if any gating figure's 95% CI lower end of B/A is > 1.00 (clearly worse).
- **GRAY** otherwise (report the figures; no claim; see point 6).
"No difference" is claimed only when an interval lies inside [0.97, 1.03], never because it contains 1.00.

## 4. Validity before verdict
- **INVALID** (rerun, report nothing): the A/A control (Z/A) of a gating figure or of the control has a CI that excludes 1.00, a COLLISION is flagged, or an arm-identity check failed (a run without `CHECK ok sparsecol`).
- **WEAK** (rerun, report nothing): a gating or control figure has fewer than 10 clean pairs, a gating CI is wider than 0.10, or the A/A control has fewer than 10 clean pairs. `score.py` prints WEAK and exits 3 in these cases; invalid and weak runs stay on disk with their reason (never deleted).

## 5. Stopping rule
Rounds 0..12 (round 0 is the warm-up and is dropped), then +2 rounds at a time until the rule is evaluable, cap round 30. The extension applies only to WEAK; no extra rounds because a result looks close.

## 6. Confirmatory rerun (decided now)
A GRAY result gets at most ONE confirmatory rerun, started only after the first result is read, with the identical arms, pins, workload and rule, in a new OUT (`ab2`), rounds 0..12 and the same stopping rule. The rerun is final: its verdict stands, and both runs are reported (the first one is not discarded). A DROP, a SHIP and a WEAK get no such rerun (WEAK is rerun by point 4). Without a clear second result the PR stays a draft.

## 7. Non-speed adoption
If the PR is adopted for a reason other than speed (fewer bytes and less garbage to the JSON text, parity with the JVM build's float32 matrix for the weights), it needs the no-harm margin: no gating interval with its lower end above 1.03 (non-inferiority), and no speed claim. The DROP line (lower end above 1.00) is stricter than that margin, so a non-speed adoption is only on the table from a GRAY or SHIP result.

## 8. Changes after a run
A rule, figure, workload or pin change after any timed run is a new study (new OUT and a new README section written before it), never an edit of this rule. A moved PR head is a re-pin before the first run (env.sh, PINS, SHA256SUMS, wheel.env, trees) and restarts the pass.

## 9. Reporting
Intervals, never single percentages; every number is generated by script from `ab/ab.txt`, `ab-score.md` and the arm records (never typed); the commits measured are named (main 7e64c5e5de, the PR head); invalid and weak runs stay on disk with their reason. The verdict goes on issue 231 and PR 232 with the figures untimed-vs-timed labelled.

## 10. Precedent
PR #221's GRAY rerun (2026-11-04) was declared after the first run; from now on the rerun clause is in the README before the first run (point 6).

## Static checks (2026-11-04)
`bash -n` on every .sh, `shellcheck -S warning` (env.sh with `-s bash -e SC2034`), compile and pyflakes of `sc_ab.py` and `score.py`: clean. `score.py` was run on synthetic rounds (`SCORE_NOISE=none`, files in the session scratchpad): SHIP (B at 0.5x A, control 1.0), DROP (1.2x), GRAY (0.95x) and GRAY for a control at 1.1 each fired as written. Nothing here has run on the real wheels, and no benchmark, engine or test ran on the laptop for this study; the PR's tests run in CI only.

## What remains (the parent)
1. (The first head 5691c47, dispatch run 41715978447, failed one new test on a wrong assertion in the test itself, `test_every_list_shape_stores_what_the_json_path_stores`; the fix changed only that test, so the library and the Python files of the two heads are the same.) Read the dispatch run 41720325162 (PR 232 head f91cf142aa): if its tests fail the head moves, and PR_HEAD (env.sh), the `pr` line of PINS and this README must be re-pinned. Wheel A is already on disk.
2. Download `native-wheel-linux-x86_64` of that run to `~/build-scratch/native-sparse-columnar-ab-20261104/dl-f91cf14/` (`gh run download 41720325162 -R ArcadeData/arcadedb-python -n native-wheel-linux-x86_64 -D <folder>`).
3. `bash pin.sh ~/build-scratch/native-gb-binary-vectors-ab-20261104/dl-7e64c5e/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl 7e64c5e5de29e12665015cab4dd7865230e4a131 41659112491 <wheel B> f91cf142aa2b9c21f9c28611b18c0ad2560e8f06 41720325162` (untimed, seconds).
4. The skip marker `../laptop-night-queue-20261022/skip/native-sparse-columnar-ab-laptop-20261104@ab` (not created by this folder) holds the timed line until `release.sh` passes; then the two queue lines below.

## Queue lines (for the parent; this folder added none)
MEASURE-QUEUE.txt (release step, cores 14,15, after pin.sh):
```
native-sparse-columnar-release | 0 | 8 | 10 | 14,15 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-sparse-columnar-ab-laptop-20261104/release.sh > $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-sparse-columnar-ab-laptop-20261104/release-queue.out 2>&1 | pins=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-sparse-columnar-ab-laptop-20261104
```
laptop-night-queue-20261022/queue.txt (timed, waits behind the skip marker):
```
native-sparse-columnar-ab-laptop-20261104 OUT=ab SCRIPT=run_ab.sh
```
Estimate: per process three loads of 100,000 rows (about 45 to 100 us a row for the sparse loads on the old wheel, less on the new) plus building 200,000 sparse rows (a few seconds), so about 30 to 40 s per process, three processes per round, 13 to 17 rounds: roughly 25 to 35 minutes plus the gates. Memory: the rows of one load (about 100,000 x 60 Python numbers) are held outside the timer, a few hundred MiB. NEED_GB 8 as in the model. The format of the release line was copied from the graph_batch study's release line (`../native-gb-binary-vectors-ab-laptop-20261104/README.md`); check its fields against CORES.md before adding.

2026-11-04 08:43 KST (parent): pinned (pin.sh rc 0, wheel B from run 41720325162 in dl-f91cf14); release queued at NEED_GB 4 / JOB_MEM_GB 6 instead of the copied 8/10, because this README estimates a few hundred MiB and comparable native release steps passed at 4/6 (native-gc-ingest) and 6/6 (native-streaming, 1M-row build); a cgroup kill would fail the line visibly.
