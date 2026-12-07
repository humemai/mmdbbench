<!-- REMOVE WHEN: the study is finished and its verdict is posted on ArcadeData/arcadedb-python PR 201 and folded into DECISIONS. PREPARED 2026-11-03, NOT STARTED: nothing in this folder has run; queue line and release are the parent's (QUEUE-LINES.txt). -->
# native-tx-crossings-ab-laptop-20261103: run_in_transaction takes the commit-count witness from the begin reply (4 to 3 crossings; a failing block 6 to 4)

Question: PR 201 (ArcadeData/arcadedb-python, draft, branch `perf/native-tx-crossings`, head `d7ba23cafd8a1d9a5e08a28f58819901b12010a6`, base main `317ae3076626a05cf40efaa483794f54b623c290`; ported from humemai/arcadedb-embedded-python branch `perf/native-tx-crossings`, which was never measured: the only evidence so far is counts, tests/`test_native_*.py` in the PR) changes Python files only. Does that show in time per call on the native wheel, and is it worth the change?

## Rule (written 2026-11-03, before any run; `score.py` implements it and prints the verdict)
Ratios are B/A (B = the PR's files, A = main); below 1 means the PR is faster. Figures: 6, roles `headline` / `target` / `guard`:
- `rit_empty_us`: `db.run_in_transaction(lambda: None)` (headline: pure transaction overhead, 4 to 3 crossings)
- `rit_insert1_us`: `run_in_transaction` whose block inserts one record (headline)
- `rit_raise_us`: `run_in_transaction` whose block raises `ValueError`, caught by the caller (headline: 6 to 4 crossings)
- `rit_insert10_us`: the block inserts ten records (target, not headline: the crossing saving is a smaller share)
- `ctl_with_tx_us`: `with db.transaction(): pass` (guard: the PR does not change this path, 3 crossings before and after)
- `ctl_first_us`: `db.query('sql', 'SELECT FROM T WHERE id = ?', i).first()` (guard: a read, untouched)

- **SHIP**: every headline figure has median B/A <= 0.97 and a 95% CI upper end < 1.00; no headline or target figure has a CI lower end > 1.00; every guard figure has its CI inside [0.97, 1.03]; the result is not weak.
- **DROP** (close the PR, the change is not worth its code): every headline figure has a CI lower end >= 0.97 (a win under 3% at best), or some headline figure has a CI lower end > 1.00 (slower).
- **GRAY** (anything else on a result that is not weak, including a moved guard): rerun on mini or later up to round 30; if still gray the median decides with the interval quoted.
- **WEAK** (exit 3, rerun, never reported): any figure with < 10 clean pairs; a B/A CI wider than 0.08; more than 1 of the 6 A/A CIs excluding 1.00 or an A/A median outside [0.97, 1.03]; any `COLLISION:` from ab.py.
Reportable only if the run ends `ALLDONE` and `ab-score.md` ends "ok". Quote the interval, never a single percentage. Stop rule: rounds 0..12, then two at a time until all figures have >= 10 clean pairs and CI width <= 0.08, at most round 30. A new commit on the PR branch that touches `src/arcadedb/_native/` restarts the study (re-save `pr/`, re-pin).

## Arms (`env.sh`, `prep.sh`)
| arm | what |
|---|---|
| A | the native wheel CI builds at main `317ae30766`, unzipped to `~/build-scratch/native-tx-crossings-ab-laptop-20261103/x/armA`; `_native/database.py` and `records.py` must equal main's (sha256 in `env.sh`) |
| B | A's tree with only `_native/database.py` and `_native/records.py` replaced by the PR head's files (saved in `pr/`); `libarcadedb.so` is the same file in A and B, so no image rebuild is a confound |
| Z | A again: the A/A control |
Every run: a fresh process, `ARCADEDB_BACKEND=native`, isolate `-Xmx` 80% of RAM, cores 6,7 only through the queue (`run_ab.sh` holds the timed lock, `night_arm_gate`), ABBA order, round 0 dropped, `uv run --offline` Python 3.12. `bench.py` builds its own small database with SQL texts the PR does not touch and fails its CHECK unless the arm is the arm (tree, native backend, the PR marker present in B and absent in A, file sha256). B is a swap of files into the wheel of main rather than the wheel CI builds for the PR, because the PR changes no Java: two image builds of the same sources can differ by a percent or two, which would be a confound the A/A control does not see.

## Wheels (what you start; draft PRs skip the `test-native.yml` legs)
`gh workflow run test-native.yml --repo ArcadeData/arcadedb-python --ref main` (arm A; or reuse a main run whose `src/` and `native/` equal `317ae30766`, `prep.sh` refuses otherwise), and `gh workflow run test-native.yml --repo ArcadeData/arcadedb-python --ref perf/native-tx-crossings` (the PR's own wheel and parity run, the first run of its tests). The artifact `native-wheel-linux-x86_64` (job "Image and wheel (linux-x86_64)", uploaded by the step after "Collect the build record") of the main run goes to `~/build-scratch/native-tx-crossings-ab-laptop-20261103/dl/` (`gh run download RUNID --repo ArcadeData/arcadedb-python -n native-wheel-linux-x86_64 -D ~/build-scratch/native-tx-crossings-ab-laptop-20261103/dl`). Then `PIN=1 bash prep.sh` once (the release step does it).

## Files
`bench.py` (figures), `env.sh`, `prep.sh`, `run_one.sh`, `run_ab.sh` (from native-save-token `run_ab2.sh`), `dry.sh`, `release.sh`, `score.py` (ab.py per figure), `pr/` (the two PR files), `PINS`, `SHA256SUMS`, `QUEUE-LINES.txt`. Estimate (model, not measured): a run is a few minutes of benchmark per arm; the save-token study's 3 arms x 13 rounds took 0.4 to 1 h, so plan 1 to 2 h to round 12.
