<!-- REMOVE WHEN: the study is scored (OUT/ab-score.md), its verdict is folded into the #335 thread and the post1 release record (research/post1-release-checklist-20261109.md step 5), and 26.11.1.post1 is released or dropped. PREPARED 2026-11-10 KST, NOT RUN AT SCALE: only the untimed smoke ran (smoke ok, section 12); no timed cycle ran, nothing is queued, the mini was not touched. -->
# Arrow vertex loads on the JVM wheel: is the speed and memory gap the WAL or the glue? (matched-durability probe, prepared 2026-11-10)

RULES WRITTEN 2026-11-10 10:26 KST (`date`, taken just before this file was written), BEFORE any timed cycle of this folder. The untimed smoke (section 12) ran before this text; it measured nothing and no number from it is used. A rule change after any timed run is a new study with a new OUT and a new README section (DECISIONS #240 point 8; same rule as the post1 glue A/B, `../bindings-post1-glue-ab-laptop-20261109/README.md`).

Question: in the post1 glue A/B, `insert_arrow` of a vertex type on the JVM wheel was slower and used more memory in the candidate (B) than in the released 26.11.1 (A), but the two routes differ in durability (PR #335, `README.md` there section 6): the released route runs the engine's GraphBatch with its default (WAL off), the candidate runs the columnar insert with the database's own WAL setting. If both are made to run with the WAL on, or both with the WAL off, does the gap close? If it closes, the extra time and memory are the durability the user wants. If it does not, the Arrow-to-columns conversion in the glue costs time and memory and is a fix target.

Reference, the as-shipped figures of that study (`../bindings-post1-glue-ab-laptop-20261109/ab2/ab-score.md`, B = candidate-4, 14 pairs, cores 6,7; the table is generated from that file by script):

| figure | A median s | B median s | B/A [CI] | pairs | peak RSS A MiB | peak RSS B MiB | peak B/A [CI] | RssAnon A MiB | RssAnon B MiB | anon B/A [CI] |
|---|---|---|---|---|---|---|---|---|---|---|
| `j_e2_ar` | 1.138 | 1.456 | 1.309 [1.215, 1.337] | 14 | 510.1 | 651.5 | 1.252 [1.219, 1.323] | 348.6 | 518.5 | 1.452 [1.408, 1.563] |
| `j_l3d_ar` | 1.246 | 1.744 | 1.405 [1.362, 1.438] | 14 | 550.5 | 761.8 | 1.414 [1.335, 1.477] | 468.7 | 678.0 | 1.483 [1.388, 1.556] |
| `j_g1_df` | 1.053 | 0.765 | 0.719 [0.630, 0.794] | 14 | 510.5 | 453.2 | 0.870 [0.822, 0.967] | 331.9 | 322.7 | 0.920 [0.776, 1.064] |

The same figures on the native wheel are the other way round (`n_e2_ar` B/A 0.090 [0.087, 0.090], `n_l3d_ar` 0.073 [0.071, 0.074] in the same file), so there is no gap to explain there and the native wheel is not in this study (section 11).

## 1. The two routes, from the pinned trees

| | A, the released 26.11.1 JVM wheel | B, the post1 candidate-4 JVM wheel |
|---|---|---|
| vertex type, `insert_arrow` and `insert_dataframe` | `dataframe.py:426` `graph_batch = db.graph_batch() if is_vertex else None`, no argument; `_insert_vertices` (`:475`) hands one dict per row to `graph_batch.create_vertices`; `graph_batch.close()` in `finally` (`:471`) | `dataframe.py:474` `db.insert_columns(type_name, columns, commit_every=batch_size, parallel=parallel)`; no GraphBatch; a vertex load inside a transaction the caller opened raises (`:448` to `:454`) |
| WAL | `GraphBatch` builder `withWAL` is called only when `use_wal` is not None (`graph_batch.py:90`); `insert_*` passes nothing, so the engine's GraphBatch default applies (off; `core.py:2186` says "Off by default") | the Java `DocumentBatcher.insertColumns` runs a normal transaction: the database's WAL setting (engine key `arcadedb.txWAL`, default on) |
| commit | one commit per GraphBatch flush (batch size 100,000 rows, as recorded in section 6 of the post1 README) or at close; `commit_every` unset | one transaction per 10,000-row batch (`insert_arrow(batch_size=10_000)`, `core.py:1339`) |

The commit size is part of each route's glue, not of durability, and stays as shipped in every regime below (section 11).

## 2. Can the WAL be matched? Yes on the JVM wheel, with these means

Verified 2026-11-10 by reflection on the released jar and by an untimed probe through `quiet_build` (cores 12-15; nothing timed):

- Engine facts: `GlobalConfiguration.TX_WAL` (`arcadedb.txWAL`, default true), `LocalDatabase.setUseWAL(boolean)`, `TransactionContext.isUseWAL()`, `GraphBatch.isUseWAL()`, `GraphBatch$Builder.withWAL(boolean)`, and `TransactionManager.getStats()` with `bytesWritten`, `pagesWritten`, `logFiles` (counters since the database was opened).
- WAL off for the database: `ARCADEDB_JVM_ARGS=-Darcadedb.txWAL=false` before the JVM starts. In the probe the configuration read back false, the first transaction's `isUseWAL()` was false and the WAL had written 0 bytes; with the default the flag was true and bytes were written. This is the route of `../durability-wal-ab-laptop-20261026` ("the bindings have no setter for plain transactions or `insert_many`"); the wheel's own `set_wal_flush` docstring (`core.py:1921`) names the same mechanism for `txWalFlush`. It is a JVM-wide setting, applied to both arms identically by `run_one.sh`.
- Per call: the candidate's `insert_arrow` and `insert_columns` have no `use_wal` argument and cannot run a vertex load inside a caller transaction, so no per-transaction flag can reach them. The released route's `graph_batch` has the argument, but `insert_arrow` does not pass one; the harness adds `use_wal=<regime>` to every `graph_batch()` call the released loader makes (a class-level wrapper in `glue_dur.py`, the way a user who passed the keyword would). The wheel files are not edited.
- A second database-level route exists: `db._java_db.setUseWAL(bool)` (a public Java method; the wheel itself calls `self._java_db.setWALFlush` the same way). In the probe it flipped the flag for the following transactions. It reaches through a private attribute, so the scripts use the JVM property and keep this one as the fallback if the property ever fails the regime check below.
- WAL off is not a configuration a user of the candidate's Python API can choose per call. The off cells are a diagnostic of what the WAL costs each route, not a product claim about the candidate.
- No belief without observation: every figure records the WAL it actually saw (section 6): the configuration read back, the transaction flag, the GraphBatch's own flag, and the bytes the engine wrote to the WAL, in an untimed probe and over the measured phase. A regime that is not in force in any run makes the figure INVALID (section 5).

## 3. Arms and regimes

Two arms inside one family (JVM wheel; the native wheel is not here): A = the released 26.11.1 wheel, sha256 `fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934`, tree `1f633fd7914aa46dd4f3c4922bb88c30bd804563c873fc60b0b5040554f6db74` (bindings `2f28a328be`, engine `a3a5d12457`); B = the post1 candidate-4 JVM wheel, sha256 `7cc571062a665b747c541e9d1eacec6b49e5aee7ea0e3629980195a83046f171`, tree `01845e6e3e59f7581ffd771e2ff3ddb677eaa080b18f4d4c9768cb1e39d4614b` (the fork branch `integration/post1-candidate-4-lite` 1d91ee8, code of head 4cc08cf; `candidate.env` of the post1 study); Z = A again (the A/A control, matched units only). Engine, jars and image are byte-identical by construction (DECISIONS #297); `prep.sh` unpacks both wheels into this study's own folder under `~/build-scratch`, checks sha256 and tree hash against the pins in `env.sh`, and `run_ab.sh` refuses when a tree changed. Ratios are B/A and Z/A (time, lower is better, below 1.00 means B is faster).

| unit (regime) | what is forced, the same way on A, B and Z | arms | role |
|---|---|---|---|
| `j_dur_on` | `ARCADEDB_JVM_ARGS=-Darcadedb.txWAL=true` and `use_wal=True` added to the released route's `graph_batch()` call: both arms with the WAL on | A B Z | GATING |
| `j_dur_off` | `-Darcadedb.txWAL=false` and `use_wal=False`: both arms with the WAL off | A B Z | GATING |
| `j_dur_asis` | nothing forced: the released route as the engine default runs it (WAL off), the candidate as the database default runs it (WAL on). Reproduces the post1 figures inside this study | A B | ANCHOR (DURABILITY-CONFOUNDED by construction) |

Cores 6,7 (two cores), heap, Python 3.12, numpy 2.5.4, pyarrow 26.0.0, pandas 3.1.0, JPype1 1.7.1, G1 with the bindings' own default heap flag (`MaxRAMPercentage=50`): as the post1 study. Engine defaults otherwise: `txWalFlush` stays at its default 0 (no flush at commit) in every regime; page cache and group commit are untouched.

## 4. Figures

One unit = one process per arm per round, the figures of a unit run in a fixed order (g1, e2, l3d, sc) in the same process, as in the post1 `j_vtx_df`, so the as-shipped cells are comparable to the reference table. Value = summed wall of the measured calls, in seconds. Untimed: data generation, schema, warm-up loads into a twin type, the WAL probe, the digest check, every memory and WAL-counter reading.

| figure (regime suffix `_on`, `_off`, `_asis`) | call, as a user makes it | shape | role |
|---|---|---|---|
| `j_e2_ar_*` | `insert_arrow` | Product: INTEGER, INTEGER, 64 floats as `FixedSizeList<float32>` into `ARRAY_OF_FLOATS`; 2 calls x 50,000 rows, 1 warm-up call | gating in on and off |
| `j_l3d_ar_*` | `insert_arrow` | Article: INTEGER, 96 floats; 10 calls x 10,000 rows, 2 warm-up calls | gating in on and off |
| `j_sc_ar_*` | `insert_arrow` | Reading: LONG, INTEGER, DOUBLE, INTEGER; scalars only, no string, no index, no vector; 10 calls x 10,000 rows, 2 warm-up calls (new in this study: the l3d shape without its vector column) | gating in on and off |
| `j_g1_df_*` | `insert_dataframe` | Person: LONG, STRING, INTEGER, STRING with a UNIQUE index on `id`; 20 calls x 5,000 rows, 4 warm-up calls (runs first, as in the post1 unit; scalar shape with strings and an index) | INFO |

The three asis figures of e2, l3d and sc are the ANCHOR rows: printed with their interval and the WAL records, never as WIN or REGRESSION. g1 is INFO in every regime: ratio, interval and pairs, no verdict name.

## 5. Verdict rule and names (copied from the post1 README, sections 3 and 4, with one addition)

For every figure the ratio B/A is the median of the per-round ratios (`tools/ab.py`: ABBA pairing, round 0 dropped as warm-up, `--noise` log, bootstrap 95 percent interval of the median, 10,000 resamples, start-temperature pairs more than 5 C apart dropped). Numbers are fixed here:

| name | holds when |
|---|---|
| WIN | gating, valid, not WEAK, and the CI upper bound of B/A is below 0.90 |
| NO-CHANGE | gating, valid, not WEAK, and the CI lies inside [0.97, 1.03] (the equivalence band; "no difference" is never claimed because an interval contains 1.00) |
| REGRESSION | gating, valid, not WEAK, and the CI lower bound is above 1.03 |
| GRAY | valid, not WEAK, none of the above (final: no confirmatory rerun is declared for this study) |
| WEAK | fewer than 10 clean pairs (B vs A) at the round cap, or a CI wider than 0.10 x its median, or the unit's A/A (Z vs A) has fewer than 10 clean pairs or a CI wider than 0.10 x its median. Rerun, report nothing. Gating figures only |
| INVALID | a COLLISION in ab.py, an arm identity check failed (tree, backend, import path), a digest differs between runs of one figure, the A/A CI lies entirely outside [0.97, 1.03], or (the addition of this study) the regime of the unit is not in force in any run: in `j_dur_on` and `j_dur_off` every run's WAL record must show the configuration, the database flag, the GraphBatch flag (when a GraphBatch was built) and the observed WAL at the regime's value, and the bytes the engine wrote to the WAL in the measured phase must be above 0 with the WAL on and exactly 0 with it off; unreadable counters are INVALID too |
| CONFOUNDED | the anchor rows: printed as `DURABILITY-CONFOUNDED: B/A x [lo, hi]` with the WAL records of both arms |
| INFO | g1 and the two WAL-cost rows: ratio, CI and clean pairs, whatever their width |
| ERR | no run of one arm produced the figure (an API refusal, for example a loader that refuses a column kind). A finding, with the exception text |

The anchor and the g1 rows have no A/A of their own (the asis unit runs no Z); they rely on the A/A of the matched units, which is the same wheel and the same shape of process, and the table says so.

## 6. What is recorded per run and per figure

- Wall (the figure), and per figure `RESULT <fig>__hwm_mib` (peak RSS of the measured phase, `VmHWM` after a `clear_refs` reset), `__anon_mib` (`RssAnon` at its end), a `MEM` JSON line with every raw reading: process (`RssAnon`, `RssFile`, `VmHWM`), the cgroup files of the run's own cgroup, the JVM heap (used, committed, max, read as it stands, no `System.gc()`), and pyarrow's allocated bytes. All taken between windows, never inside a timed call. Peak RSS includes JVM heap that G1 does not return between shapes; the four shapes share one process in a fixed order, as in the reference.
- The WAL record per arm, read in an untimed probe (500 rows into a twin type, before the measured calls; never inside a window): the `graph_batch` and `insert_columns` calls the load made (spies on the methods: `use_wal` and `commit_every` as the wheel's own glue passed them, or "no graph_batch call"), the configuration `TX_WAL` read back (`cfg_txwal`), the transaction flag inside an open transaction (`db_wal`), the GraphBatch's own flag (`gb_wal`, `GraphBatch.isUseWAL()`, `na` when there is none), and the observed WAL (`wal_obs=on` when the probe made the engine write bytes to the WAL). One `WAL` line per figure.
- `WALSTAT` lines: the deltas of `TransactionManager.getStats()` (bytes written, pages written, WAL files) over the probe and over the measured phase. These, not the flags, are the proof that the regime was in force.
- `score.py` prints the records and the median WAL bytes per arm next to each verdict, the memory ratios with their intervals, the bytes per row, and two INFO rows per shape that cost the WAL in each route: `A with WAL on / A as shipped` and `B with WAL off / B as shipped` (the same arm in two units, paired by round).

## 7. Repetitions, stopping rule (rule: repetitions-scale-with-the-claim)

The as-shipped gap is 1.3x to 1.4x, the matched cells may land anywhere from 1.0x up, and the equivalence band is 3 percent: the strictest class applies. Rounds 0..12 for every unit (12 clean pairs after round 0), then +2 rounds at a time ONLY while a gating figure is WEAK, at most round 14. No extra rounds because a result looks close. A GRAY is final. Each round runs `j_dur_on` (A B Z), `j_dur_off` (A B Z), `j_dur_asis` (A B), arm order rotated and reversed per round (ABBA), under one hold of the shared timed lock, with `night_arm_gate` before every arm. Resumable over several nights (rounds on disk are skipped).

## 8. Reporting

`score.py OUT` writes `ab-score.md`, `ab.txt` (every ab.py output), `weak.txt` and prints the verdict block. Every number in any later report is copied from those files by script, with the commits measured named (A: bindings `2f28a328be`; B: the candidate-4 head 4cc08cf). Invalid and weak runs stay on disk with their reason.

## 9. What each outcome means for a fix (read per shape from `ab-score.md`, the decision table; written before any run)

closed = the matched cell is NO-CHANGE or WIN; open = REGRESSION; partial = GRAY; undecided = WEAK, INVALID, ERR or missing (rerun first; no reading).

| WAL on both | WAL off both | meaning | what to do |
|---|---|---|---|
| closed | closed | durability only: with the WAL matched the candidate is not slower | no glue fix on speed; the cost is the WAL the user wants; say so in #335 and in the docs (a vertex load through `insert_arrow` is now durable, the released one was not) |
| closed | open | the candidate's conversion costs time that only shows without the WAL, hidden when the WAL dominates | secondary fix target (the conversion), and `insert_arrow` has no WAL-off route for a user who wants the old behaviour: a decision for the maintainers (a `use_wal` argument or a documented limit) |
| open | closed | the candidate's durable path costs more than the released durable path | fix target is the transaction path: commit size (10,000-row transactions against one commit per 100,000-row flush, which the matched cells keep as shipped), not the conversion; a follow-up cell with equal commit sizes would settle it |
| open | open | the gap stays with the WAL matched both ways | glue fix target: the Arrow-to-columns conversion (`_column_values` in `dataframe.py`, `_column_to_java` in `core.py`) costs time and memory by itself |
| any partial | | at least one matched cell is GRAY | read the intervals; no fix is justified on this alone |

The share of the as-shipped gap explained by the WAL is printed as `1 - ln(r_on) / ln(r_asis)` (descriptive, no threshold, only when the anchor is a REGRESSION). Scalar against vector: if `sc` is closed in both regimes and e2 or l3d is open, the cost is specific to the `FixedSizeList` vector conversion; if `sc` is open too, it is not vector-specific.

Memory (INFO, never gating; the unit is the B/A ratio of peak RSS and of `RssAnon` with the ab.py interval): equal when the CI lies inside [0.90, 1.10], higher when its lower end is above 1.10, lower when its upper end is below 0.90, open otherwise (the 10 percent margin is the speed WIN margin, chosen before any run).

| memory, WAL on | memory, WAL off | meaning |
|---|---|---|
| equal | equal | the as-shipped excess was the WAL's own footprint (the released route ran without it); same conclusion as speed |
| higher | higher | the memory excess is not the WAL: the conversion or the Java-side per-batch buffers of the columnar insert hold more than GraphBatch; a glue fix target, check the JVM heap columns against RssAnon to see whether the growth is Java or Python side |
| higher | equal | the candidate's durable path holds more memory than the released durable path: transaction size or WAL buffers, not the conversion |
| equal | higher | an unexpected cell: read the cells and the `WALSTAT` bytes before any claim |

## 10. Timed hours, ESTIMATE (not measured; no timed cell of this study has run)

Generated by `uv run --no-project python -I estimate.py 25` (arithmetic, nothing measured; the table below is that output). Inputs: P = 30 s per process (the post1 estimate of 28 s for its `j_vtx_df` process, plus about 2 s for the sc shape and the probe; a guess for the WAL-on cells), G = night gate and cool-down per arm run, assumed 25 s (the least certain input: the result-transport study ran about twice its model). 13 rounds (0..12) per unit; the cap is 15 rounds (0..14).

| unit | seconds per process (P) | arms | rounds | hours (G = 25 s per arm run) |
|---|---|---|---|---|
| `j_dur_on` | 30 | 3 | 13 | 0.60 |
| `j_dur_off` | 30 | 3 | 13 | 0.60 |
| `j_dur_asis` | 30 | 2 | 13 | 0.40 |

- G = 15 s: planned 1.30 h, at the cap (rounds 0..14) 1.50 h, 104 arm runs planned
- G = 25 s: planned 1.59 h, at the cap (rounds 0..14) 1.83 h, 104 arm runs planned
- G = 40 s: planned 2.02 h, at the cap (rounds 0..14) 2.33 h, 104 arm runs planned

Total ESTIMATE: about 1.6 hours planned (104 arm runs), about 1.8 hours at the cap, at G = 25 s; 1.3 to 2.0 hours planned over G = 15 to 40 s. If a real night shows G above 40 s the hours go over 2; no figure is dropped then, the overrun is reported.

## 11. What is not covered, said up front

- Cores: two (6,7), as the post1 study. Native wheel: not here (no gap there, section above); its WAL flag is readable (`is_transaction_use_wal()`) and `graph_batch(use_wal=)` exists, so a native cell would be possible later if that changes.
- Commit size is not matched: the released route commits per GraphBatch flush or at close, the candidate per 10,000-row batch. That is glue, kept as shipped; section 9 names the follow-up if the on cells stay open.
- Durability class: `txWalFlush` stays at its default 0 everywhere; the strict flush levels, group commit, the page cache and a server arm are not here. WAL "on" means the engine's default durability for a process crash, not a power cut.
- The WAL-off regime of the candidate is reached through a JVM-wide property, which no Python-API user does per call (section 2).
- Edge loads, the vector index build, other scales and the native-image server are not here. The probe counts WAL bytes of one database; it does not read the on-disk WAL files' content.

## 12. How to run, and the smoke

Not queued: adding a line to `repros/laptop-night-queue-20261022/queue.txt` is the parent's decision. Run only through the timed queue (shared lock, cores 6,7): `bash run_ab.sh` here (OUT default `ab`; it resumes over several nights). Files: `env.sh` (pins), `prep.sh`, `glue_dur.py` (the worker), `run_one.sh`, `run_ab.sh`, `score.py`, `estimate.py`, `smoke.sh`. They are copies of the post1 study's `glue_ab.py`, `run_ab.sh`, `run_one.sh`, `score.py`, `estimate.py`, `prep.sh`, `env.sh`, `smoke.sh` with the native arms, the other units, the candidate variables and the information units removed; the post1 folder was not edited. `run_ab.sh` writes the sha256 of every file into `OUT/arms.txt`.

Smoke 2026-11-10 (untimed, through `quiet_build` on cores 14,15, `NIGHT_DRY=1`, a throwaway lock, 1,000 rows per call, rounds 0 and 1, all three units, 16 runs): smoke ok. `bash -n` of the shell scripts, `compile(src, name, "exec")` and pyflakes of the Python files, `glue_dur.py --selfcheck`, `score.py --selftest`, `prep.sh` (both pins matched), every run printed `CHECK ok`, every figure of every run has its `WAL` and `WALSTAT` lines, the regime check of `smoke.sh` held on both arms in `j_dur_on` and `j_dur_off`, and `score.py` read the runs. The smoke is not a measurement; its folder `smoke-<stamp>/` is not committed and no number from it is used here.

## State

Prepared 2026-11-10, smoke ok, not queued, no timed cycle. The decision table of `score.py` was exercised only on smoke data (every cell undecided there, by design: one clean pair); its cross-unit WAL-cost rows and its outcome text have not seen real intervals yet.
