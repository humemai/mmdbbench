<!-- REMOVE WHEN: the study is scored (OUT/ab-score.md), its verdict is folded into the post1 release record (research/post1-release-checklist-20261109.md step 5) and DECISIONS, and 26.11.1.post1 is released or dropped. PREPARED 2026-11-09 20:56 KST, NOT RUN: no cell has run, nothing was timed, no candidate wheel exists yet, the mini was not touched. -->
# Bindings 26.11.1 against the post1 candidate: the glue-fix figures (timed laptop A/B, `ab.py` ABBA, prepared 2026-11-09)

RULES WRITTEN 2026-11-09 20:56:21 KST (`date`), BEFORE any run script of this folder was written and before any timed run. A rule change after any timed run is a new study with a new OUT and a new README section (DECISIONS #240 point 8). The eleven points of #240 are numbered in the section headings below.

Question: do the glue PRs of 26.11.1.post1 (ArcadeData/arcadedb-python, into `release/26.11.1`) make the figures they target faster, and does any figure get slower, on the same engine? Engine, jars and image are byte-identical by construction (DECISIONS #297, guard `tools/post1_identity_check.py`); only the bindings glue differs.

| PR / issue | what it changes | figures here |
|---|---|---|
| #325, #316 + #333 (native) | `insert_columns(parallel=True)` keeps the columnar entry; date, date-time, decimal, bytes columns stay columnar | `n_li_par`, `n_li_date`, control `n_li_seq` |
| #324 + #334 (JVM) | string columns cross JPype as one UTF-8 blob plus offsets | `j_li_par`, control `j_li_num` |
| #319 + #335 (both) | vertex types load through the columnar insert, with the database's WAL settings and a 10,000-row commit | `*_g1_df`, `*_e2_ar`, `*_l3d_ar` (DURABILITY-CONFOUNDED), controls `*_g1_cv`, `*_e2_cv`, `*_l3d_cv` |
| #318 + #330 (both) | rows checked in the one `json.dumps` pass | information `j_li_impar`; `g1_cv` is the JSON vertex path |
| #317 + #329 (native) | created or updated record reads its row in the statement's crossing | `n_create_batched`, `n_update_batched`, `n_edge_batched`, information `n_create_tx` |
| #331 (native) | column frames for `to_arrow`, `to_columns`, `to_dataframe` | information `n_read` (6 figures); `j_read` is its control (the JVM wheel's read path is untouched) |

## 1. Arms and identity (#240 point 1)

Two independent families, never pooled: `native` (dist `arcadedb`) and `jvm` (dist `arcadedb-jvm`). Arms inside a family: A = the released 26.11.1 wheel of that backend, pinned by sha256 (below); B = the candidate wheel of that backend; Z = A again (the A/A control; only the GATING units run it, see section 3). Ratios are B/A and Z/A (time, lower is better, below 1.00 means B is faster).

| arm | native | JVM |
|---|---|---|
| A, Z | `arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl`, sha256 `3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54` | `arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl`, sha256 `fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934` |
| B | the wheel at `GLUE_B_NATIVE_WHL`, sha256 `GLUE_B_NATIVE_SHA256` | the wheel at `GLUE_B_JVM_WHL`, sha256 `GLUE_B_JVM_SHA256` |

The A wheels are the PyPI files of 26.11.1 (the copies in `~/build-scratch/merged-wheels-pair-release-26.11.1/{native,jvm}`, sha256 checked against the PyPI JSON on 2026-11-06 per the result-transport pins, bindings `2f28a328be`, engine `a3a5d12457`). `prep.sh` copies each wheel into the study's own folder `~/build-scratch/bindings-post1-glue-ab-20261109/wheels`, checks the sha256, unzips it to `x/<arm>-<backend>` and writes the tree hash (`find . -type f` without `.pyc`, sorted, `sha256sum | sha256sum`); `run_ab.sh` refuses to run when a tree hash differs from `arms.txt`. Every run prints an `INFO arm` line (backend, version, wheel tree, imported-from check), and `score.py` makes a run INVALID when the arm's own tree was not the one imported or the backend is not the family's.

The candidate does not exist yet. The study REFUSES TO START without it: `run_ab.sh` and `release.sh` read the four variables from the environment or from `candidate.env` in this folder (one `NAME=value` per line, written when the candidate is built), and exit 4 naming every variable that is unset, empty, or whose file is missing or has another sha256. The queue line carries a skip marker until `release.sh` removes it (section 12). The candidate's wheel versions must differ from `26.11.1` (a `26.11.1.postN` is expected) and `post1_identity_check.py` must pass on both pairs, else `release.sh` stops.

Heap and cores as in the result-transport study: native gets an explicit `-Xmx` of 50 percent of MemTotal (the wheel default written out; Serial GC, no `-Xms`), the JVM wheel its own default (`MaxRAMPercentage=50`, G1). Python 3.12, numpy 2.5.4, pyarrow 26.0.0, pandas 3.1.0, JPype1 1.7.1 (JVM arms), all from the uv cache with `--offline` (the versions of the result-transport pins). Config profile: engine defaults, no profile set, relaxed durability class as in the lanes.

## 2. Figures, roles, rule classes (#240 point 2)

Every figure is a wall time in seconds of the measured calls of one fresh process (UNIT = one process per arm per round; several figures of one unit share the process in a fixed order). Untimed: data generation, schema, the warm-up loads into a twin type, the digest check. Shapes are the ones of the ingest profile (`repros/bindings-ingest-profile-20261109`, same generator functions copied), so the study ties to its verdicts.

| unit | figures (value = summed wall of the measured calls) | call, as the lane makes it | role | arms | rounds |
|---|---|---|---|---|---|
| `n_li_par` | `n_li_par` | `insert_columns("LineItem", cols, parallel=True)`, 10 columns, 4 calls of 122,880 rows, 1 warm-up call | GATING (#325) | A B Z | 0..12 |
| `n_li_date` | `n_li_date` | `insert_arrow("LineItem", table)`, same 10 columns but `l_shipdate` as `date32`, 4 calls of 122,880 rows (a column kind the released columnar entry does not have) | GATING (#316, #333) | A B Z | 0..12 |
| `n_li_seq` | `n_li_seq` | `insert_columns(..., parallel=False)`, the unchanged columnar path | CONTROL | A B | 0..12 |
| `n_rowops` | `n_create_batched`, `n_update_batched`, `n_edge_batched` | 10 transactions of 1,000 `new_vertex(...).set(...).save()`, of `v.set(...); v.save()` on saved vertices, of `v.new_edge(...)`, per figure | GATING (#317, #329) | A B Z | 0..12 |
| | `n_create_tx` | 500 creates, one transaction each (the l2 oltp style, commit-bound) | INFO | | |
| `n_vtx_cv` | `n_g1_cv`, `n_e2_cv`, `n_l3d_cv` | `graph_batch(use_wal=True)` + `create_vertices`, the lane call (WAL on in both arms): g1 20 x 5,000 rows, e2 2 x 50,000 rows (64 floats), l3d 10 x 10,000 rows (96 floats) | CONTROL | A B | 0..12 |
| `n_vtx_df` | `n_g1_df`, `n_e2_ar`, `n_l3d_ar` | `insert_dataframe` (g1), `insert_arrow` (e2, l3d, the vector as `FixedSizeList<float32>`), same rows and calls | CONFOUNDED (section 6) | A B | 0..12 |
| `n_read` | `n_<path>_<100k or 1M>` for `to_arrow`, `to_columns`, `to_dataframe` | one public call incl. query, drain, build, free, median of 3 measured calls after 1 warm call, on a 1,000,000-row table | INFO | A B | 0..6 |
| `j_li_par` | `j_li_par` | as `n_li_par` on the JVM wheel | GATING (#324, #334) | A B Z | 0..12 |
| `j_li_num` | `j_li_num` | the 6 numeric columns only, parallel (no string column) | CONTROL | A B | 0..12 |
| `j_li_impar` | `j_li_impar` | `insert_many("LineItem", rows, parallel=True)`, rows built by the loader | INFO (#318, #330) | A B | 0..6 |
| `j_vtx_cv`, `j_vtx_df` | as the native units, `j_` prefix | as the native units | CONTROL, CONFOUNDED | A B | 0..12 |
| `j_read` | as `n_read`, `j_` prefix | as `n_read` | INFO, control of #331 | A B | 0..6 |

Every figure above is both a target for its PR and a guard for the others: all units run on both arms in every round, so a PR that slows a figure it does not target shows up in that figure's own row. The expected effect (guess from the ingest profile at 4 cores, NOT a claim): `n_li_par` at least 1.5x faster (the profile's sequential columnar call took 50.2 percent of the parallel call's wall), `n_li_date` at least 1.5x, `j_li_par` about 1.2x to 1.4x (string columns were 38.9 percent of the wall), the row operations at most 1.1x (four crossings become three), all controls 1.00x.

Cores: the timed pair is cores 6,7 only, two cores (CORES.md), the profile studies used four (8-11). With two cores the parallel paths have fewer writers; each unit records the executor's parallel level (`writers`) in its `INFO arm` line, and the effect of `parallel=True` can be smaller than in the profile. That is a property of the lane the verdict is for, said here; no 4-core cell exists in this study.

## 3. Verdict rule and names (#240 points 3 and 4)

For every figure the ratio B/A is the median of the per-round ratios (ab.py: ABBA pairing, round 0 dropped as warm-up, `--noise` log, bootstrap 95 percent interval of the median, 10,000 resamples). Numbers are fixed here:

| name | holds when |
|---|---|
| WIN | not CONFOUNDED, valid, not WEAK, and the CI upper bound of B/A is below 0.90 (B at least 10 percent faster, interval excludes) |
| NO-CHANGE | valid, not WEAK, and the CI lies inside [0.97, 1.03] (the equivalence band; "no difference" is never claimed because an interval contains 1.00) |
| REGRESSION | valid, not WEAK, not CONFOUNDED, and the CI lower bound is above 1.03 (B slower than the band) |
| GRAY | valid, not WEAK, none of the above (final: no confirmatory rerun is declared for this study) |
| WEAK | fewer than 10 clean pairs (B vs A) at the round cap, or a CI wider than 0.10 x its median, or the unit's A/A (Z vs A) has fewer than 10 clean pairs or a CI wider than 0.10 x its median. Rerun, report nothing. Applies to GATING and CONTROL figures |
| INVALID | a COLLISION in ab.py, an arm identity check failed (tree, backend, import path), a digest differs between runs of one unit or between arms, or the A/A CI lies entirely outside [0.97, 1.03] (the harness is biased more than the band). Rerun, report nothing |
| CONFOUNDED | the WAL route of A and B differs or is unknown (section 6). The line is printed as `DURABILITY-CONFOUNDED: B/A x [lo, hi]`, never as WIN or REGRESSION, with the WAL records of both arms and the commit sizes |
| ERR | no run of one arm produced the figure (an API refusal, for example a loader that refuses a column kind). A finding, with the exception text, not WEAK |

INFO figures carry no verdict name: ratio, CI, clean pairs, label `INFO`, whatever their width. The A/A control (Z) runs only in the GATING units (4 of 13 units); the controls and the confounded and info units rely on the A/A of the same family, and say so in the table.

Release-gate line (DECISIONS #298, "no regression on the figures it touches"): `NO-REGRESSION: PASS` only when no GATING or CONTROL figure is REGRESSION, WEAK, INVALID or ERR; `FAIL` names the figures. That line is not a speed claim. Speed claims (WIN) are made per PR only from its GATING figures.

## 4. Repetitions, stopping rule, confirmatory rerun (#240 points 5 and 6; rule: repetitions-scale-with-the-claim)

The memory rule asks 3 runs per arm for effects of 2x or more, 5 or more for 1.3x to 2x, 10 or more under 1.3x. Effect classes of the targets: `n_li_par` and `n_li_date` 1.3x to 2x or more (5 needed), `j_li_par` and the row operations under 1.3x (10 needed), the controls test a 3 percent band (10 needed). So every GATING and CONTROL figure gets the strictest class: rounds 0..12 (12 clean pairs after round 0), then +2 rounds at a time ONLY while a GATING or CONTROL figure is WEAK, at most round 14. INFO units get rounds 0..6 (6 pairs, below the rule, which is why they carry no verdict name), no top-up. These counts are the estimate's cut: reps were taken from the information figures (`j_li_impar`, `n_read`, `j_read`) first, from 12 to 6, and not from any target. No extra rounds because a result looks close. A GRAY is final; there is no confirmatory rerun.

## 5. Non-speed adoption (#240 point 7)

Shipping a PR of this list for a reason other than speed (correctness, parity, the removal of a dead path) needs a no-harm margin: no GATING or CONTROL interval with a lower end above 1.03, and no speed claim. The `NO-REGRESSION` line of section 3 is that test.

## 6. Durability confound (#319, #335)

The candidate drops the GraphBatch WAL-off route: the released `insert_dataframe` and `insert_arrow` on a vertex type call `db.graph_batch()` with no `use_wal` (the engine's GraphBatch default, log off per the body of #335), commit per 1,000 rows (native) or per flush of 100,000 (JVM); the candidate loads through the columnar insert with the database's WAL settings and a 10,000-row commit. A speed change of `*_g1_df`, `*_e2_ar`, `*_l3d_ar` is therefore not a win and not a regression: it is DURABILITY-CONFOUNDED. Each of those cells records, in an untimed probe in the same process before the measured calls (never inside a window): (a) the keyword arguments of every `graph_batch` call the load makes (a spy on the method, so `use_wal` unset, `True` or `False` is seen, and "no graph_batch call" is seen too), (b) the database transaction's WAL flag read back inside an open transaction (`is_transaction_use_wal()` on the native wheel; on the JVM wheel `getTransaction().isUseWAL()` of the Java database object when it is reachable), (c) the commit size the route used where it can be read. They are printed as one `WAL` line per figure, and `score.py` compares the `wal_route` string of A and B: equal and known on both sides is the only way a vertex figure leaves CONFOUNDED. The matched controls are the `*_cv` figures: the lane call passes `use_wal=True` explicitly in both arms, and they are WAL-matched by construction (and recorded the same way).

## 7. Validity checks inside each run (#240 point 4)

Each unit checks outside every timer: backend and import path of the arm's tree, the stored row count, the sums of the numeric columns, the group counts of the string columns, the date range (`n_li_date`), vector spot reads (e2, l3d), the row count of every read result and an `id` checksum (reads), and prints `CHECK ok <unit>` only when every figure of the unit that ran passed; an exception in a figure prints `ERR <figure> <Type>: <text>` and the figure has no `RESULT`. A unit with no `RESULT` at all prints `CHECK err`, and `run_ab.sh` stops after three consecutive runs without `CHECK ok` (a study that runs on nothing fails loudly). `score.py` refuses a figure with zero rows and exits nonzero when it read zero runs.

## 8. Memory, resource profile (#240 point 11; the user asked to be aware of RSS)

Per figure and per run, information only, never gating, never in the intersection rule: before the measured phase `gc.collect()`, then `clear_refs` resets `VmHWM`; after the last measured call the run reads `RssAnon`, `RssFile`, `VmHWM` (process, `/proc/self/status`) and the cgroup files of its own cgroup (`memory.current`, `memory.stat` anon, file, kernel, shmem) when readable. Printed as `RESULT <figure>__anon_mib` (RssAnon growth over the measured phase), `__file_mib`, `__hwm_mib` (peak), and a `MEM` JSON line with every raw value. `score.py` reports each as B/A with its interval, medians per arm, and bytes per row (anon growth over rows loaded). The queue's cgroup is the runner's service cgroup, so the cgroup columns are growth figures, not absolutes; the process columns are the ones to quote. The watcher `resource-watch` attaches by itself to every process pinned inside cores 6,7 and writes its sidecar profile to `OUT/sc/`; nothing here edits for it. The memory readings are taken between windows, never inside a timed call.

## 9. Reporting (#240 point 9)

`score.py OUT` writes `ab-score.md`, `ab.txt` (every ab.py output), `weak.txt`, and prints the verdict block; every number in any later report is copied from those files by script, with the commits measured named (bindings of A: `2f28a328be`; B: the candidate's `SOURCE_COMMIT` and version, read from the wheel). Invalid and weak runs stay on disk with their reason. `night_score.sh` counts pairs only: also read `ab-score.md`'s own verdict (the 2026-11-09 lesson of result-transport ab2).

## 10. Timed hours, ESTIMATE (not measured; no cell of this study has run)

Generated by `uv run --no-project python -I estimate.py 25` (arithmetic, nothing measured). Inputs: per-process seconds P = fixed cost (12 s native, 14 s JVM) + 1.5 x the measured-window wall of the ingest profile (4 cores; the factor 1.5 for two cores is a guess) + warm-up and data generation; the read units from the read-path profile (0.22 s per 100k and 2.1 s per 1M rows) and the row operations from an assumed 150 microseconds per record; G = night gate and cool-down per arm run, assumed 25 s (the least certain input: the result-transport study ran about twice its model). Rounds: 13 (rounds 0..12) for gating, control and confounded units, 7 (rounds 0..6) for information units.

| unit | figure group of the brief | seconds per process (P) | arms | rounds | hours (G = 25 s per arm run) |
|---|---|---|---|---|---|
| `n_li_par` | 1 | 23 | 3 | 13 | 0.52 |
| `n_li_date` | 1 | 24 | 3 | 13 | 0.53 |
| `n_li_seq` | 1 | 18 | 2 | 13 | 0.31 |
| `j_li_par` | 2 | 19 | 3 | 13 | 0.48 |
| `j_li_num` | 2 | 17 | 2 | 13 | 0.30 |
| `n_vtx_cv` | 3 | 20 | 2 | 13 | 0.33 |
| `n_vtx_df` | 3 | 24 | 2 | 13 | 0.35 |
| `j_vtx_cv` | 3 | 24 | 2 | 13 | 0.35 |
| `j_vtx_df` | 3 | 28 | 2 | 13 | 0.38 |
| `j_li_impar` | 4 | 23 | 2 | 7 | 0.19 |
| `n_rowops` | 5 | 28 | 3 | 13 | 0.57 |
| `n_read` | 6 | 52 | 2 | 7 | 0.30 |
| `j_read` | 6 | 55 | 2 | 7 | 0.31 |

| figure group of the brief | hours |
|---|---|
| 1 native LineItem (#325, #316, #333) | 1.36 |
| 2 JVM LineItem (#324, #334) | 0.78 |
| 3 vertex loads (#319, #335), controls and confounded | 1.42 |
| 4 JVM `insert_many` (#318, information) | 0.19 |
| 5 native one-row create and update (#317) | 0.57 |
| 6 reads (#331, information) | 0.61 |

Total ESTIMATE: 4.93 h planned at G = 25 s, 5.56 h at the cap (gating and control rounds 0..14 when a figure stays WEAK). Sensitivity to G: 3.94 h planned and 4.45 h at the cap for G = 15 s; 6.40 h planned and 7.24 h at the cap for G = 40 s. The plan stays under 6 hours for any G up to about 35 s (8,892 s of process time plus 354 arm runs times G). The cut to fit 6 hours was taken from the information units first (rounds 12 to 6, no A/A, no top-up); the targets keep 12 clean pairs. If a real night shows G above 35 s the hours go over 6; no figure is dropped then, the overrun is reported.

## 11. What is not covered, said up front

- Cores: two (6,7), not the profiles' four. The vertex load of the paper lanes is `create_vertices` with `use_wal=True` (the `*_cv` controls); the paper's own `l2`, `e2` and `l3d` loads do not call `insert_dataframe` or `insert_arrow`, so the confounded figures describe the user-facing API, not a paper cell. Edge loads, the vector index build, the 500k and 10M scales, the durability class sweep and the served arms are not here.
- `n_li_date` covers the `date32` kind only. Date-time, decimal and bytes are in #333's own tests; no timed figure for them.
- The vector column of `*_e2_ar` and `*_l3d_ar` goes as an Arrow `FixedSizeList<float32>`. Whether the released and the candidate loaders accept it for an `ARRAY_OF_FLOATS` property is not verified; a refusal is an ERR with its text.
- The WAL read-back on the JVM wheel goes through the Java database object; the attribute name is not verified on the pinned tree. When it is not reachable the record says `unknown`, and the figure is CONFOUNDED by the rule.
- The A trees are the released pair; the B trees are what `release.sh` unpacks from the candidate wheels on the day.

## 12. How to run and release

Through the timed queue only (`repros/laptop-night-queue-20261022/queue.txt`, id `bindings-post1-glue-ab-laptop-20261109@ab`), behind the skip marker `skip/bindings-post1-glue-ab-laptop-20261109@ab`. Steps when the candidate wheels exist: write `candidate.env` (four lines), run the untimed smoke test through the heavy lane (`smoke.sh`, queue line in the report of the preparing session, MEASURE 0 on cores 14,15, writes `dry/SMOKE-OK`), then `bash release.sh` here: it checks the four variables, the two sha256, the engine identity guard (`tools/post1_identity_check.py` on both pairs), `prep.sh`, `dry/SMOKE-OK`, `tools/check_timed_runners.sh`, and only then removes the skip marker. The runner then resumes over several nights (rounds are skipped when on disk; the lock is held per unit and round).

Files: `env.sh` (pins), `prep.sh`, `glue_ab.py` (the worker), `run_one.sh`, `run_ab.sh`, `score.py`, `estimate.py`, `release.sh`, `smoke.sh`, `PINS`.

## State

Prepared 2026-11-09, not run, no candidate. Static checks only (see the commit message of the preparing session). Whether every API call of `glue_ab.py` is accepted by the pinned trees is not verified without a run: the smoke test is where that is found.

## Amendments (dated; each written after a run, before the rerun it governs)

**Amendment 1, 2026-11-10 04:0x KST, after the first run of the candidate-3 wheels (ab/ab-score.md), before any rerun.**
(a) The release line did not list a REGRESSION of a gating or control figure (j_g1_cv, B/A 1.307, was counted in the summary but missing from `NO-REGRESSION: FAIL (...)`): a bug of score.py against section 3, fixed; the first run's verdict stays FAIL and now names it.
(b) Section 6 asks for the WAL record of a WAL-matched control to be equal on both arms and known. The native wheel cannot read the DATABASE's WAL flag back ('unknown' on both arms in the first run), so the three native `*_cv` controls (n_e2_cv, n_g1_cv, n_l3d_cv) were INVALID although both arms had identical records and passed `use_wal=True` explicitly to `graph_batch`, which makes a difference impossible by construction. Rule from now on: a control whose A and B records are identical and whose route passed `use_wal=True` explicitly counts as WAL-matched even if the database flag is unreadable; the score marks it in the note. The first run's verdicts are kept as they were (INVALID by the rule as written); `amended1/` holds a rescoring of the same data with the amended rule, labelled as such, for reading only.
