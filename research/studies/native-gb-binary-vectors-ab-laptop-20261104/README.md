<!-- REMOVE WHEN: the study is finished and its verdict is posted on ArcadeData/arcadedb-python issue 222 / PR 224 and folded into DECISIONS (native graph_batch float32 vectors in a binary side buffer). PREPARED 2026-11-04, NOT STARTED: nothing in this folder has run on the real wheels; the two CI wheels are not downloaded and pinned yet (pin.sh); the queue lines are added by the parent. -->
# Native graph_batch vectors: wheel vs wheel, timed ab.py on the laptop (prepared 2026-11-04)

Question: does PR 224 (`arcadedb_n_gb_bin`: float32 vectors of `create_vertices` rows and `new_edge(s)` props cross in a binary side buffer instead of F-tagged JSON text, issue 222) make the vector lanes' `create_vertices` loads faster on the native wheel? Untimed orientation (`../paper-ingest-probes-20261104`, one run per cell): text 1.7x to 5.4x the float32 bytes, native ndarray load 2.7x to 5.8x the `insert_columns` reference. This study times it.

## Arms (wheel vs wheel, one workflow)
- A = the CI native wheel of main (`native-wheel-linux-x86_64`, push run 41659112491, source 7e64c5e5de, whose native/ and src/ trees equal the PR's base 1b315c1), unzipped. B = the CI native wheel of the PR head (dispatch run 41670671390, head 9ac30ecd21), unzipped. Z = A again (A/A).
- The two wheels differ in `libarcadedb.so` (B has the new entry) and in the Python files of the PR. That is the design: the PR is the library plus the Python. Because of it the control load matters: a `graph_batch` load WITHOUT vectors crosses `arcadedb_n_gb` on both wheels, so a control ratio away from 1.00 says the new library alone (not the vector path) moved the numbers.
- `pin.sh` checks each wheel's `_build_info.py` SOURCE_COMMIT against its commit, that its `_native/*.py` equal the source at that commit, that the two libraries differ and only B's has `arcadedb_n_gb_bin`; `prep.sh` pins the two unzipped trees by hash; `release.sh` requires a dry run in which every arm ran its own tree and crossed its own entries.

## Workload (gb_ab.py, one fresh process per arm and round)
The lanes' call shapes (`../paper-ingest-probes-20261104/probe_vertices.py`), 100,000 vertices per load (`DOCS_N`), four loads in one process, each into its own database (vertex type, declared `embedding ARRAY_OF_FLOATS`, UNIQUE_HASH index on the id), `graph_batch(batch_size=B, commit_every=B, use_wal=True)`, rows built inside the timer from the rows of a float32 matrix (`{"vid": j, "embedding": vecs[j]}`), the `with` block closed inside the timer:
| load | dim | batch | calls | role |
|---|---|---|---|---|
| `sift` | 128, integer-valued float32 | 10,000 | one `create_vertices` per batch | gating (`sift_load_s`) |
| `deep` | 96, normal float32 | 10,000 | one per batch | gating (`deep_load_s`) |
| `e2` | 64, normal float32 | 5,000 | one call for all rows, bidirectional | gating (`e2_load_s`) |
| `ctl` | none (id, views) | 10,000 | one per batch | control (`ctl_load_s`) |
A run counts only with `CHECK ok gbvectors`: the arm's own tree, SOURCE_COMMIT and library hash, the arm's own entries (B: `arcadedb_n_gb_bin` once per commit chunk for the three vector loads and `arcadedb_n_gb` never for `create_vertices`; A and Z: `arcadedb_n_gb` only; ctl: `arcadedb_n_gb` only everywhere), the count, and a sample of ids (every 97th and the last) read back bit-equal to the float32 source. `peak_rss_mib` is reported, not gating. Isolate `-Xmx` = 80% of RAM, no `-Xms`; Python 3.12, numpy 2.5.4; cores 6,7 inside the real queue only (`run_one.sh` refuses without `run_ab.sh`).

## Rule (written 2026-11-04, before any timed run; score.py implements it and prints the verdict)
Ratio B/A of the median per-round ratio (ab.py, `--noise`, ABBA, round 0 dropped; < 1 means B is faster/smaller).
- **SHIP** if every gating figure's 95% CI upper end of B/A is < 1.00 AND the control's (`ctl_load_s`) B/A 95% CI lies inside [0.97, 1.03].
- **DROP** if any gating figure's 95% CI lower end of B/A is > 1.00.
- **GRAY** otherwise (report the figures; no claim).
- **WEAK** (not evaluable, rerun, never report): a gating or control figure has fewer than 10 clean pairs, a gating CI is wider than 0.10, an A/A (Z/A) CI of a gating or control figure excludes 1.00 or has fewer than 10 clean pairs, or a COLLISION is flagged.
Stop rule: rounds 0..12, then +2 rounds until the rule is evaluable, cap round 30.

## Static checks (2026-11-04)
`bash -n` on every .sh, shellcheck -S warning (env.sh with `-s bash -e SC2034`), compile and pyflakes of gb_ab.py and score.py: clean. `score.py` run on synthetic rounds (`SCORE_NOISE=none`): SHIP, DROP and GRAY each fire on a constructed case. `pin.sh` and `prep.sh` were run on fake wheels in a throwaway copy of this folder (the old native wheel with the PR's Python files and a marker string in the library): they passed and wrote wheel.env, pinned.env and the PINS and SHA256SUMS lines; none of that is in this folder. `gb_ab.py` was smoke-run (DOCS_N=3000, cores 8-15) on a tree with the old library: arm A printed CHECK ok, arm B correctly printed CHECK FAILED (no `arcadedb_n_gb_bin` in that library). Nothing here has run on the real wheels.

## What remains (the parent)
1. Read the dispatch run 41670671390 (PR 224 head 9ac30ecd21): if its tests fail, the head moves and PR_HEAD (env.sh), the `pr` line of PINS and the study must be re-pinned. Wait for push run 41659112491 of main (7e64c5e5de), or dispatch main.
2. Download `native-wheel-linux-x86_64` of each run to `~/build-scratch/native-gb-binary-vectors-ab-20261104/dl-7e64c5e/` and `dl-9ac30ec/` (`gh run download RUN -R ArcadeData/arcadedb-python -n native-wheel-linux-x86_64 -D <folder>`).
3. `bash pin.sh <wheel A> 7e64c5e5de29e12665015cab4dd7865230e4a131 41659112491 <wheel B> 9ac30ecd21b647f5d5418327c9c9347f6004d5f1 41670671390` (untimed, seconds).
4. The release step and the timed line through the queue (below). The skip marker `../laptop-night-queue-20261022/skip/native-gb-binary-vectors-ab-laptop-20261104@ab` holds the timed line until `release.sh` passes.

## Queue lines (for the parent; this folder added none)
MEASURE-QUEUE.txt (release step, cores 14,15, after pin.sh):
```
native-gb-binary-vectors-release | 0 | 8 | 10 | 14,15 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-gb-binary-vectors-ab-laptop-20261104/release.sh > $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-gb-binary-vectors-ab-laptop-20261104/release-queue.out 2>&1 | pins=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-gb-binary-vectors-ab-laptop-20261104
```
laptop-night-queue-20261022/queue.txt (timed, waits behind the skip marker):
```
native-gb-binary-vectors-ab-laptop-20261104 OUT=ab SCRIPT=run_ab.sh
```
Estimate: 4 loads of about 100,000 vertices at 35-70 us each, so about 20 s of load per process, three processes per round, 15+ rounds: roughly 30 to 40 minutes plus the gates. The format of the release line was copied from the insert-many-temporal release line; check its fields against CORES.md before adding.
