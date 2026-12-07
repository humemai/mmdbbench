<!-- REMOVE WHEN: the study is finished and its verdict is posted on ArcadeData/arcadedb-python PR 202 and folded into DECISIONS. PREPARED 2026-11-03, NOT STARTED: nothing in this folder has run; queue line and release are the parent's (QUEUE-LINES.txt). -->
# native-rid-param-ab-laptop-20261103: record ids go to the engine as a parameter, not in the statement text (one cached statement text instead of one per record)

Question: PR 202 (ArcadeData/arcadedb-python, draft, branch `perf/native-rid-param`, head `185ef1f26b7433b82b50cb7ecbcd6fe8b1e05d6b`, base main `317ae3076626a05cf40efaa483794f54b623c290`; ported from humemai/arcadedb-embedded-python branch `perf/native-rid-param`, which was never measured: the only evidence so far is counts, tests/`test_native_*.py` in the PR) changes Python files only. Does that show in time per call on the native wheel, and is it worth the change?

## Rule (written 2026-11-03, before any run; `score.py` implements it and prints the verdict)
Ratios are B/A (B = the PR's files, A = main); below 1 means the PR is faster. Figures: 6, roles `headline` / `target` / `guard`:
- `lookup_rid_us`: `db.lookup_by_rid(rid)` over 1,000 distinct records in turn, more than the 300-entry statement cache (headline)
- `out_edges_us`: `vertex.get_out_edges('Knows')` over 1,000 pre-read vertices in turn (headline)
- `edge_ends_us`: `edge.get_in()` over 1,000 pre-read edges in turn (headline)
- `save_us`: `db.lookup_by_rid(rid).modify()`, `set`, `save()` over the 1,000 records, committed every 100 (target: `UPDATE :rid MERGE :row`)
- `ctl_first_us`: `SELECT FROM P WHERE id = ?` `.first()` over the same 1,000 ids (guard: one text on both arms, untouched)
- `ctl_count_us`: `SELECT count(*) AS c FROM P` (guard: untouched)

- **SHIP**: every headline figure has median B/A <= 0.97 and a 95% CI upper end < 1.00; no headline or target figure has a CI lower end > 1.00; every guard figure has its CI inside [0.97, 1.03]; the result is not weak.
- **DROP** (close the PR, the change is not worth its code): every headline figure has a CI lower end >= 0.97 (a win under 3% at best), or some headline figure has a CI lower end > 1.00 (slower).
- **GRAY** (anything else on a result that is not weak, including a moved guard): rerun on mini or later up to round 30; if still gray the median decides with the interval quoted.
- **WEAK** (exit 3, rerun, never reported): any figure with < 10 clean pairs; a B/A CI wider than 0.08; more than 1 of the 6 A/A CIs excluding 1.00 or an A/A median outside [0.97, 1.03]; any `COLLISION:` from ab.py.
Reportable only if the run ends `ALLDONE` and `ab-score.md` ends "ok". Quote the interval, never a single percentage. Stop rule: rounds 0..12, then two at a time until all figures have >= 10 clean pairs and CI width <= 0.08, at most round 30. A new commit on the PR branch that touches `src/arcadedb/_native/` restarts the study (re-save `pr/`, re-pin).

## Arms (`env.sh`, `prep.sh`)
| arm | what |
|---|---|
| A | the native wheel CI builds at main `317ae30766`, unzipped to `~/build-scratch/native-rid-param-ab-laptop-20261103/x/armA`; `_native/database.py` and `records.py` must equal main's (sha256 in `env.sh`) |
| B | A's tree with only `_native/database.py` and `_native/records.py` replaced by the PR head's files (saved in `pr/`); `libarcadedb.so` is the same file in A and B, so no image rebuild is a confound |
| Z | A again: the A/A control |
Every run: a fresh process, `ARCADEDB_BACKEND=native`, isolate `-Xmx` 80% of RAM, cores 6,7 only through the queue (`run_ab.sh` holds the timed lock, `night_arm_gate`), ABBA order, round 0 dropped, `uv run --offline` Python 3.12. `bench.py` builds its own small database with SQL texts the PR does not touch and fails its CHECK unless the arm is the arm (tree, native backend, the PR marker present in B and absent in A, file sha256). B is a swap of files into the wheel of main rather than the wheel CI builds for the PR, because the PR changes no Java: two image builds of the same sources can differ by a percent or two, which would be a confound the A/A control does not see.

## Wheels (what you start; draft PRs skip the `test-native.yml` legs)
`gh workflow run test-native.yml --repo ArcadeData/arcadedb-python --ref main` (arm A; or reuse a main run whose `src/` and `native/` equal `317ae30766`, `prep.sh` refuses otherwise), and `gh workflow run test-native.yml --repo ArcadeData/arcadedb-python --ref perf/native-rid-param` (the PR's own wheel and parity run, the first run of its tests). The artifact `native-wheel-linux-x86_64` (job "Image and wheel (linux-x86_64)", uploaded by the step after "Collect the build record") of the main run goes to `~/build-scratch/native-rid-param-ab-laptop-20261103/dl/` (`gh run download RUNID --repo ArcadeData/arcadedb-python -n native-wheel-linux-x86_64 -D ~/build-scratch/native-rid-param-ab-laptop-20261103/dl`). Then `PIN=1 bash prep.sh` once (the release step does it).

## Files
`bench.py` (figures), `env.sh`, `prep.sh`, `run_one.sh`, `run_ab.sh` (from native-save-token `run_ab2.sh`), `dry.sh`, `release.sh`, `score.py` (ab.py per figure), `pr/` (the two PR files), `PINS`, `SHA256SUMS`, `QUEUE-LINES.txt`. Estimate (model, not measured): a run is a few minutes of benchmark per arm; the save-token study's 3 arms x 13 rounds took 0.4 to 1 h, so plan 1 to 2 h to round 12.

## First run (OUT=ab, head 185ef1f26b): result
Verdict DROP by the rule above (`ab/ab-score.md`, 12 clean pairs per figure, A/A clean, guards flat). B/A: `lookup_rid_us` 1.022 [1.019, 1.025] (slower), `out_edges_us` 0.792 [0.790, 0.794], `edge_ends_us` 0.792 [0.789, 0.794], `save_us` 0.805 [0.801, 0.809] (faster). Its inputs are kept: `pr-ab1/` (the two files of that head), `pinned.env.ab1`, `dry-ab1/`, `dry-ab1.log`, `prep-dry-ab1.log`.

## Second run, OUT=ab2 (amendment written 2026-11-03 10:10, BEFORE any run of it)
Why: the first run showed one figure slower (`lookup_by_rid`, the parameter path costs about 2 %) and three faster (edge getters, edge ends, save). PR 202 is narrowed to head `3256b013e5433a3f0a4a2fd4e5fc32da8626665b`: `NativeDatabase.lookup_by_rid` is back to main's literal text (`_native/database.py` is byte-identical to main, sha256 `d16376bc...`), `_native/records.py` is unchanged from the first head (sha256 `68b90cac...`). So B is A plus `records.py` only; `libarcadedb.so` is still one file in both. The PR marker `DELETE FROM :rid` in `records.py` still tells B from A (`delete()` keeps its parameter), so `bench.py` is unchanged. Pinned again by `PIN=1 bash prep.sh` (`pinned.env`: tree B changed, wheel A, tree A and `libarcadedb.so` unchanged; `logs/prep-pin-ab2.out`). The first rule's text above stays as written for the first run; `score.py` applies the rule below when the output folder name starts with `ab2` (or `SCORE_RULE=2`).

Figures (same `bench.py`, same six): headlines `out_edges_us`, `edge_ends_us`, `save_us`; guards `lookup_rid_us` (now untouched on both arms, expected 1.00), `ctl_first_us`, `ctl_count_us`. `new_edge` and `delete()` have no figure; they are kept on the pattern of the timed paths and are not part of the verdict.
- **SHIP**: every headline figure has median B/A <= 0.97 and a 95% CI upper end < 1.00; every guard figure has its CI inside [0.97, 1.03]; the result is not weak.
- **DROP**: some headline figure has a CI lower end >= 0.97 (a win under 3% at best, this includes any headline that is slower), or some guard figure has its CI outside [0.97, 1.03].
- **GRAY** (anything else on a result that is not weak): extended to round 30; if still gray the median decides with the interval quoted.
- **WEAK**: as in the first rule (any figure with < 10 clean pairs; a B/A CI wider than 0.08; more than 1 of the 6 A/A CIs excluding 1.00 or an A/A median outside [0.97, 1.03]; any `COLLISION:` from ab.py). Reportable only if the run ends `ALLDONE` and `ab-score.md` ends "ok". Stop rule as before (rounds 0..12, then two at a time, at most round 30).
A new commit on the PR branch that touches `src/arcadedb/_native/` restarts this run too (re-save `pr/`, re-pin).

Parser check, no timing (written 2026-11-03 10:10): `SCORE_RULE=2` on a copy of the first run's data (the OLD head 185ef1f26b, so its content says nothing about the new head) parses and prints SHIP there, because the old head's `lookup_rid_us` 1.019 to 1.025 sits inside the guard band and the other figures pass. The default rule on the same copy still prints DROP. `release.sh` takes the OUT name as its first argument (`bash release.sh ab2`) and removes the skip marker `@ab2`.
