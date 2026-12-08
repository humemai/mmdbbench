# 26.12.1 landing checklist (rehearsed 2026-11-27)

## The comparator rows are measured again at the 10 us idle hold (2026-11-30, read first)

Every row of the comparator studies of 11-25 and 11-27 (280 rows: `b4`, CrateDB `b1`, SurrealDB lifecycle `b1`) carries `cpu_dma_latency_us` 0, the harness default when `BENCH_CPU_DMA_LATENCY_US` is unset. The published rows and the ArcadeDB 26.12.1 rows run at 10. **The landing never takes a row of those three studies.** It states one idle hold, 10 us ([mmdbbench#114 comment](https://github.com/humemai/mmdbbench/issues/114#issuecomment-7265530996)).

| study at 10 us | kit in `.notes/bench/repros/` | claims | harness |
|---|---|---|---|
| `cmp-small-2612-s-20261130-b5` | `cmp-rerun-hold10-20261130` | 27 | `e7ddfe6548` |
| `cmp-crateoltp-2612-s-20261130-b2` | `cratedb-oltp-2612-hold10-20261130` | 3 | `d59ce8e8f28a` (keep the branch `feat/cratedb-oltp-arm` until the landing) |
| `cmp-sdblife-2611-s-20261130-b2` | `sdb-lifecycle-2611-hold10-20261130` | 3 | `d0ae668cac` |

Queued 2026-11-30 05:51Z on the mini solo lane (33 claims, `queue_add_many` x3, in the old order: b5 rounds, CrateDB, SurrealDB); first start 05:51:45Z; estimate all done 2026-12-02 01:15Z (43.2 h of claim time at the old times, plus 4 h at most if the SurrealDB server cell that hit its cap at 0 us now finishes). `queue_order` does not exist for mini claims (start-queue.md): a queued solo claim holds the compare lanes by the Worker's admission check 5, so the research jobs wait behind all 33. Smoke judged: 9 of 9 cells PASS, 9 rows at 10 held, judge BAD only for one 0.78-core foreign sample at a cell boundary (one sample is 0.96 percent of a 104-sample claim, limit 0.5; a DuckDB claim can fail this on one blip, repeat it, 16 min). Harness issue for an unset hold: mmdbbench#232 (after the landing).

Smoke, never a result: `cmp-small-2612-smoke-20261130-b5@m1-duckdb`. The frozen harness trees equal those of the old studies file for file; engine pins, images, release pair, lane, caps, seed, order, and repetitions are the same. Each claim refuses a hold other than 10 (exit 5) and an image id other than the old claims' (exit 4); `s_judge.py` and `pull.sh` fail on any row that is not at 10 and held.

Images: no images claim is queued and none may be while these claims are pending. On `main` at `5a30de4` the final-small ArcadeDB stages build only the targets `arcadedb` and `client-arcadedb` (computed from the generator, 2026-11-30), so the 26.12.1 chain does not rebuild `dbbench:client`; compute it again if `HARNESS_SHA` moves the generator. Optional before the chain starts: `docker tag dbbench:client dbbench-prev:client-7131cd492415` on the mini.

Companion files: `cmp_rows_check.py` (completeness of the comparator rows), `payload_diff.py` (`OLD NEW [--values] [--text]`), `store/landing-store-20261115.tar.gz` (the row log and overlays behind the live page). PUBLISHING.md is the reference; this is the order and the exact commands. `P` is the 9-character 26.12.1 pin (#138).

## What the rehearsal used

Real: the row log of the 11-15 landing (its freeze is byte-identical to the committed `runs_paper.csv`), and rounds 1 and 2 of `cmp-small-2612-s-20261125-b4` (17 claims, all judged OK with `s_judge.py` on the pulled files). Stand-ins: the missing repetitions (copies), ArcadeDB 26.12.1 rows (the 26.11.1 small rows relabelled to a made-up pin), and a made-up equivalence entry. NOT rehearsed: `l3s`, `l4`, `lifecycle`, `restart`, `e4` (no real rows on the laptop), the native-and-JVM two-worktree pull, and `--apply`.

## Second rehearsal, 2026-11-27: l3s, l4, lifecycle, restart, e4

Inputs and scripts in `five-lanes/`: the `dress-2611` rows copied from the mini (read only), JVM 106 and native 81 rows, sparse overlays and one e4 repetition. Tree: `main` plus #206. Stand-ins: repetitions 2 and 3 (copies), ArcadeDB 26.12.1 (the dress rows and the old small rows relabelled to pin `c0ffee261`, made-up equivalence entry), native small `l3s` rows and overlays (copied from JVM), the native dense `addHierarchy` stamp (#31), comparators of the other lanes from the old store. The dress is partial: it ends during native `l3s` (`qXN03`, 11-23 21:37 UTC), so there is no native small `l3s`, native `l4`, or native `restart`.

Passed: two-worktree row merge (187 rows, 2 error rows); split-pin `--dry-run` (exit 0); merge and freeze; exporter, 14 tables (entries: `l3s` 16, `l4` 4, `lifecycle` 84, `restart` 4, `e4` 6); `equivalence_check`, `resource_check`, `provenance_check`, `fairness_check`, `version_consistency_check`, `version_pin_check`, `landing_gates`; comparators with no chain print "not run at this release". NOT passed or not reached: `refresh_web_page.py` end to end (stops at the figures), `page_check` (below), site build, `--apply`.

## Fixed after the second rehearsal (PR #213, merge `d0ae668cac`)

All reproduced on `main` (`0a0d119`) and fixed. With the fix the FULL landing (no `--only-lanes`) passes all 8 gates in scratch, also with stand-in native `l4` rows and SurrealDB `lifecycle` rows. The export of the stored 11-15 row log (`--only-lanes e2,l1tpc,l2,l3d`) is identical before and after, apart from the date.

1. #207: the paper graph table and time series block print one row per build. No `--only-lanes` needed.
2. and 3. #208: figures draw one build (JVM when it has rows); a row no comparator ran prints `f4 <row>: SKIPPED, no comparator has a value for it at this release`; `f8` prints `figure omitted` at a split landing (this was a further stop, seen only unscoped).
4. #209: `page_check` accepts a native row declared under the printed label. Also found then: #212, six `l4` state fields were `UNCOVERED` and refused every page with `l4`.
5. #210: the exporter reads the server of a served row, new `l4` rows record it, and `version_consistency_check` fails an engine list with a release no table prints. No manual check of `arcadedb_engines` is needed.
6. #211 (open until queued): see "SurrealDB lifecycle" below.
7. #167 and the 12-03 `HARNESS_SHA` (recorded in CAMPAIGN.md): the sha must contain `9254105` and `d0ae668cac`: `git merge-base --is-ancestor d0ae668cac <HARNESS_SHA> && echo ok`.

## SurrealDB lifecycle (#211)

Rows to land: study `cmp-sdblife-2611-s-20261130-b2`, kit `.notes/bench/repros/sdb-lifecycle-2611-hold10-20261130/` (top of this file). Same harness `d0ae668cac` and comparator pin `a3a5d1245`. The earlier study `cmp-sdblife-2611-s-20261127-b1` ran at 0 us and is not landed. A round that ends exit 7 (cells at their cap) shows as failed on the Tower: expected.

If the page must fall back to "not run": leave these rows out of the `cat` of step 3.

### Landing-day commands for these lanes (replace P)

`merge_fourarm_rows.py --pull` is not used: it scps unpinned. (Its default results directory is `experiments/results` since #223, so `BENCH_FOURARM_RESULTS` is not needed.) Worktrees per `mini-ab-prep/fourarm-2612/run.sh` (`WT_ROOT=~/rerun2612-wt`); check they exist before the copy.

```
cd ~/repos/humemai/mmdbbench && export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
L=~/build-scratch/land-26121; mkdir -p $L/jvm-wt $L/native-wt $L/jvm $L/native
ssh mini 'nice -n 19 taskset -c 18,19 tar -C ~/rerun2612-wt/jvm/experiments/results -cf - runs_page_P_2611.jsonl sparse_mp_P_2611 dense_mp5_small_P_2611 e4decomp_P' | tar -C $L/jvm-wt -xf -
ssh mini 'nice -n 19 taskset -c 18,19 tar -C ~/rerun2612-wt/native/experiments/results -cf - runs_page_P_2611.jsonl sparse_mp_P_2611 dense_mp5_small_P_2611' | tar -C $L/native-wt -xf -
uv run python experiments/tools/merge_fourarm_rows.py --out $L/arc_rows.jsonl $L/jvm-wt/runs_page_P_2611.jsonl $L/native-wt/runs_page_P_2611.jsonl
mkdir -p experiments/results/sparse_mp_P experiments/results/e4decomp_P
cp -n $L/jvm-wt/sparse_mp_P_2611/*.json $L/native-wt/sparse_mp_P_2611/*.json experiments/results/sparse_mp_P/
cp $L/jvm-wt/e4decomp_P/decomp3m_*.json experiments/results/e4decomp_P/
cp -rp $L/jvm-wt/dense_mp5_small_P_2611 $L/jvm/ && cp -rp $L/native-wt/dense_mp5_small_P_2611 $L/native/
```

Then step 7 as written (no `--only-lanes`), with `BENCH_LAND_HOST=nohost.invalid` so that the script's own `scp` calls never reach the mini (they print `Connection closed` and the files already in `results/` are used; the rehearsals ran this way). Do not set it if you want the script to pull.

## Before 12-08

- [x] #203 merged as `83308ba5ce` (publish dependency group and preflight, overlay manifest, comparator pins, PUBLISHING.md section).
- [ ] CrateDB, #202: A (build a CrateDB OLTP claim kit on the 26.11.1 pair like the S kit, with `HARNESS_SHA` = head of `feat/cratedb-oltp-arm`, `d59ce8e8f28a`; #204 is closed, 5 tests hold the 26.11.1 record, so it is not for main as it is; kit not built or tried; queue 6 cells, solo) or B (drop the `cratedb_tpc` lines from the rerun rows file; the page stays on 6.4.6).
- [ ] The 33 claims of the three 10 us studies done and each `pull.sh` ends `PULL OK: s` (it judges every claim and checks the hold on every row). A comparator cell that fails in round 2 or 3 blocks the version gate: rerun it or drop that arm's rows.
- [ ] 12-03, first native `l3d` rows: `arcadedb_add_hierarchy` is on them (#31). Without it `fairness_check` F14d refuses the landing.
- [ ] #138: `engine_commit_equiv.json` entry for 26.12.1 merged (without it step 4 refuses after the merge).
- [x] Rehearse the five other lanes with real rows (second rehearsal above).
- [x] Fix items 1 to 5 of the second rehearsal and #212 (PR #213, `d0ae668cac`).
- [ ] 12-02: choose `HARNESS_SHA` containing `9254105` (#167) and `d0ae668cac`.
- [ ] SurrealDB lifecycle (#211): measured again at 10 us (study `...20261130-b2`); close #211 when its rows landed.

## Third rehearsal, 2026-11-29: `--apply` end to end (humemai/mmdbbench#220 to #223)

Scratch clones whose origins are scratch bare repositories, stand-in rows (`rehearsal-20261129/`, dress rows from `~/build-scratch/mmland-reh-in/dress`, CrateDB claims from `~/build-scratch/crateoltp-landing-20261128/claims`), host moved to `nohost.invalid` with stub `ssh`/`scp`. Merge of the comparator rows, run without `--apply` (gates pass), then `--apply` with a failing `npm` and again for real, with the site build. Before the fix: `page_status.json` left out of the commit, and the run after a failed build printed "no table changed". After #223: both branches pushed, harness checkout clean, a failed build puts the files back. #223 must be on `main` for the landing (`git pull --ff-only` in step 1 does it).

## 12-03 page step: use a full export, not the restate

The same command is in `experiments/PUBLISHING.md`, "The status block and the update on a rerun day" (#223). Checked again on 2026-11-29: all 8 gates pass and the site builds. This replaces the status-only step of the 11-24 comment on #138.

The restated payload fails `page_check`: 2 multi-model cells keep the old text and 2 durability sentences are unregistered. A full export from the stored row log passes all 8 gates today. Its visible changes are in the generated table at the end.

```
cd ~/repos/humemai/mmdbbench && git pull --ff-only && uv sync --group publish
tar -C experiments/results -xzf .notes/bench/landing-rehearsal-20261127/store/landing-store-20261115.tar.gz runs.jsonl dense_mp5_a3a5d1245 dense_mp5_small_a3a5d1245
# in experiments/page_status.json: "rerun_state": "running"
git -C ~/repos/humemai/humem.ai switch -c mmdbbench-rerun-running
BENCH_ENGINE_COMMIT=a3a5d1245 BENCH_COMPARATOR_PIN=e85469273 BENCH_ONLY_LANES=e2,l1tpc,l2,l3d \
BENCH_MP_ARMS=fp32,arcsrv,arango,duckvss,ladybug,mongo,pgvector,qdrant,redis,sqlitevec \
.venv/bin/python experiments/refresh_web_page.py --site ~/repos/humemai/humem.ai
```

Then a branch and pull request in mmdbbench (payload, `runs/26.12/page.json`, freeze, generated tables, PAGE-SPEC.md, page_status.json) and one in humem.ai (`src/data/dbbench/26.12.json`). The humem.ai merge deploys: owner's word.

## Fourth rehearsal, 2026-11-30: all real comparator rows, two worktrees, comparator dense second pass (read before landing day)

Tree: `main` at `9817f0e`. Scripts in `rehearsal-20261130/`, inputs in `~/build-scratch/mmland/` (disk). Nothing published, nothing written on the mini.

Real inputs: all 27 `b4` claims plus the 3 CrateDB and 3 SurrealDB lifecycle claims (280 rows, `surrealdb_lifecycle` 63, `cratedb_tpc` 9), the 21 files of the comparator `dense_mp5_small_a3a5d1245_2611`, and the `dress-2611` rows of the five other lanes (JVM 105, native 80). Stand-ins: the made-up pin `c0ffee261`, repetitions 2 and 3, the relabelled 26.11.1 small ArcadeDB rows, the equivalence entry, and the native small `l3s`, `l4`, and `restart` rows with their native sparse files (no native row of these exists on the mini or the laptop; made from the JVM rows with the identity fields of real native rows).

Passed: both kit `pull.sh` (run with `PULL_STANDIN` on a pinned copy of the study folders, so the judges ran on the laptop), `cmp_rows_check.py`, the comparator merge, the two-worktree merge, the landing dry run and the run without `--apply` (all gates), and the payload export with `landing_gates`. Page rows: `l3s` 16, `l4` 8, `restart` 8, `lifecycle` 101, `e4` 6, `durability` 232. Large entries: 76 compared with the committed payload, 0 changed (94 large entries are new, with the longer durability table). The warm p50 of all 7 comparator dense rows equals the median of the new second-pass files. `--apply` and the site build were not repeated (third rehearsal).

Do on landing day (additions to the commands below):

- Run `setopt pipefail` (bash: `set -o pipefail`) before every `ssh ... tar | tar` line. A missing folder on the mini otherwise ends with status 0: seen with `dense_mp5_small` absent (`tar: ... Cannot stat`, pipe status `2 0`); the other files were still copied.
- `cp -n` in the sparse union warns on coreutils 9.7: `cp --update=none` is the same thing without the warning.
- Fixed 11-30 (mmdbbench#228 836bf9373f, #229 500f401879): the dense overlay manifest keeps the named source after a dry run, the merge report lists the ArcadeDB commits per lane and size, and the two wrong native-build sentences are gone. Pull `main` at or after `500f401879` before landing day.

Expected failures until the landing pull request updates them: `small_cell_cost.py --check` (the DuckDB `e2` row moves from 3 s and 0.4 GiB to 2 s and 0.5 GiB) and `gen_engines_doc.py --check`.

What the page will say that may surprise (read before publishing). The two latency bullets below were read on the rows at 0 us: read the figures again on the 10 us rows, and do not repeat them.

- ArangoDB dense 1M warm p50 moves from 4.43 to 11.9 ms. The old second pass calibrated to the fallback recall 0.95 (reached 0.934 to 0.948, nProbe 38 to 48); the rerun calibrated to 0.9886 from the frozen ArcadeDB rows (reached 0.988 to 0.990, nProbe 103 to 115). The new figure is the matched-recall one.
- LadybugDB dense 1M warm p50 moves from 69.8 to 93.5 ms at about the same recall (0.977 to 0.979), 0.22.0 to 0.22.3. Cause not looked at.

#202 and #211 stay open: both threads say they close when the rows land.

## Landing day

1. Checkout and store. `git pull --ff-only`, `uv sync --group publish`. `experiments/results/` must hold `runs.jsonl` and `dense_mp5_a3a5d1245` (they exist only in `~/build-scratch/landing3-final-2026-11-15/harness/benchmarks/experiments/results/` and in the tar above). `sha256sum runs.jsonl` of the 11-15 store starts `4538acae911a`.
2. `page_status.json`: `small_release` `26.12.1`, `rerun_state` `landed`.
3. Pull the comparator rows of the three 10 us studies (only when every claim is done; each `pull.sh` reads the mini pinned to cores 18,19). `L` must be fresh: no claim folder of an older pull in it.

```
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
L=~/build-scratch/land-26121; B=~/repos/humemai/mmdbbench/.notes/bench/repros; mkdir -p $L
test ! -e $L/claims && test ! -e $L/cmp && echo fresh
# 27 claims and the dense second pass (into $L/cmp); must end "PULL OK: s"
(cd $B/cmp-rerun-hold10-20261130 && bash pull.sh s $L)
# CrateDB transaction cells (#202, option A), BEFORE the cat; takes the checkout before the landing; must end "PULL OK: s"
(cd $B/cratedb-oltp-2612-hold10-20261130 && bash pull.sh s $L ~/repos/humemai/mmdbbench)
# SurrealDB lifecycle cells (#211), BEFORE the cat; must end "PULL OK: s"
(cd $B/sdb-lifecycle-2611-hold10-20261130 && bash pull.sh s $L)
cat $L/claims/s*/results/runs_page_a3a5d1245_2611_s*.jsonl > $L/cmp_rows.jsonl
```

4. Check, then merge the comparator rows (before `land_stage.py`, which refuses another commit). With the CrateDB kit's rows pulled (option A, decided on #202) there is no `grep -v`; only if the page falls back to option B, first `grep -v '"backend": "cratedb_tpc"'`.

```
uv run --no-project python -I $B/cmp-rerun-hold10-20261130/kit/hold_check.py $L/cmp_rows.jsonl   # must end "HOLD OK: ... all at 10 us held"
uv run python .notes/bench/landing-rehearsal-20261127/cmp_rows_check.py experiments $L/cmp_rows.jsonl   # must end OK
cp -p experiments/results/runs.jsonl $L/runs.jsonl.before-comparators
.venv/bin/python experiments/merge_campaign.py --from-file $L/cmp_rows.jsonl           # dry
.venv/bin/python experiments/merge_campaign.py --from-file $L/cmp_rows.jsonl --apply
```

(`merge_campaign.py` counts cells without the durability class, so its "cells superseded" is lower than the number of rows; the freeze keys on the class.)

4b. SurrealDB lifecycle rows (#211): no separate merge, they are in `cmp_rows.jsonl` (step 3). Before `--apply` check `grep -c '"backend": "surrealdb_lifecycle"' $L/cmp_rows.jsonl` (65 when only `lc100k` vector and `lc1m` graph reach their cap: 23 + 21 + 21; a further `lc1m` cell at its cap takes 2 off, and one at a smaller size also removes the larger sizes of that workload) and that `cmp_rows_check.py` prints `ok, censored at rep 1 and no old row` for each capped cell. `lc1m` vector has no row (cap rule). Without these rows the page says SurrealDB was not run.

5. ArcadeDB inputs (PUBLISHING.md, "Two chains, one pin"): `$L/arc_rows.jsonl` is already built by the pinned `tar` commands of "Landing-day commands for these lanes" (do not use `--pull` here); copy each worktree's `dense_mp5_small_P_2611` to `$L/jvm/` and `$L/native/`; put the union of both `sparse_mp_P_2611/` into `experiments/results/sparse_mp_P/` and the JVM `e4decomp_P/` into `experiments/results/e4decomp_P/` (the landing refuses at its first read without it).
6. Old small overlay as its own source: `mkdir -p $L/old && cp -rp experiments/results/dense_mp5_small_a3a5d1245 $L/old/`.
7. Dry run, then the run without `--dry-run`, then add `--apply --branch land-26121` (site checkout on a clean `main`; needs `npm run build`, which fetches Google Fonts, so a dropped connection fails it: run it again).

```
ex=(); for a in fp32 arcsrv arango duckvss ladybug mongo pgvector qdrant redis; do ex+=(--overlay-exclude $a@old); done
BENCH_LAND_PULLED_FILE=$L/arc_rows.jsonl BENCH_COMPARATOR_PIN=e85469273,a3a5d1245 \
BENCH_MP_ARMS=fp32,arcsrv,arango,duckvss,ladybug,mongo,pgvector,qdrant,redis,sqlitevec \
.venv/bin/python experiments/land_stage.py --pin P --large-pin a3a5d1245 \
  --overlay-merge old:a3a5d1245:$L/old --overlay-merge cmp:a3a5d1245:$L/cmp \
  --overlay-merge jvm:P:$L/jvm --overlay-merge native:P:$L/native "${ex[@]}" \
  --message "Land the 26.12.1 small rows" --dry-run
```

- `crate` has no dense arm: nothing to exclude for it. `sqlitevec` stays from `old`.
- The dry run writes the overlay directories. Delete `results/dense_mp5_small_P` before a run whose sources changed.
- The full landing takes no `--only-lanes` (#207 to #209 fixed by PR #213).
- Without `--apply` the gates run and the site's page file (`src/data/dbbench/26.12.json`) is restored. The 26.12.1 rows land into run 26.12 (`--run` defaults to the newest run folder). To read the page, run `refresh_web_page.py --no-build --site <scratch site>` with the same variables plus `BENCH_ENGINE_COMMIT=P BENCH_LARGE_ENGINE_COMMIT=a3a5d1245`; it builds `experiments/runs/26.12/page.json`, runs `page_model_check.py` and copies the page to the scratch site.
- A re-run after a refusal: the merge is idempotent.

8. Same mmdbbench pull request: `.venv/bin/python experiments/gen_engines_doc.py docs/engines.md` (out of date after the rehearsal), the cost table of `docs/reproduce.md` from `.venv/bin/python experiments/tools/small_cell_cost.py` (CI fails otherwise), then `publish_results_asset.py` after the merge.
9. Read before merging the site pull request: `payload_diff.py` of the live page file against the new one (`git show origin/main:src/data/dbbench/26.12.json` in the site, against the file the landing wrote; it reads the `dataset` of a page model); large rows unchanged; ArcadeDB small rows on P; version lists per size. Then humem.ai#175, then #47, #124, and #133 can close.

## What the page will say that may surprise (decide or accept)

- Outcome notes name the engine version the run used (#205, #206, decided 11-27), also on cells the rerun did not run again (DuckPGQ transaction OOM on DuckDB 1.5.6 beside its 2.0.1 analytics row). The export refuses a note it cannot name.
- The CPU idle-hold sentence must name 10 microseconds only. "0 and 10 microseconds" means rows of a study at 0 us are in the merge: stop and take them out (this is not expected, as an earlier version of this line said).
- The large rows list old versions beside the new small ones (#192, as decided).

## Visible changes of a full export against the live page (generated)

| table | rows live -> full export | new columns |
|---|---|---|
| `l3d` | 27 -> 27 | peak memory GiB per million vectors |
| `l2` | 26 -> 26 | peak memory GiB per million vertices+edges |
| `l2olap` | 17 -> 17 | peak memory GiB per million vertices+edges |
| `e2` | 28 -> 28 | peak memory GiB per million vertices+edges |
| `durability` | 138 -> 232 | - |
| `docs_oltp` | 25 -> 25 | peak memory GiB per million documents |
| `docs_olap` | 24 -> 24 | peak memory GiB per million documents |

Graph analytics ingest rate (`ingest vertices+edges/s`), live value is wrong (#144 fixed the exporter; a restate cannot carry it):

| arm | live | full export | ingest total s |
|---|---|---|---|
| ArcadeDB (embedded, native build) | 1,329 | 118,112 | 143.39 |
| ArcadeDB (embedded, GAV, native build) | 1,157 | 102,855 | 164.66 |
| ArcadeDB (embedded, JVM build) | 1,933 | 171,800 | 98.58 |
| ArcadeDB (embedded, GAV, JVM build) | 1,615 | 143,611 | 117.93 |
| ArcadeDB (server, native build) | 1,078 | 95,841 | 176.71 |
| ArcadeDB (server, GAV, native build) | 881 | 78,284 | 216.34 |
| ArcadeDB (server, JVM build) | 1,531 | 136,109 | 124.43 |
| ArcadeDB (server, GAV, JVM build) | 1,337 | 118,866 | 142.48 |
| ArangoDB | 622 | 55,303 | 306.24 |
| DuckPGQ | 2,481 | 220,550 | 76.79 |
| LadybugDB | 3,179 | 282,644 | 59.92 |
| Memgraph | 1,271 | 112,960 | 149.93 |
| MongoDB | 1,052 | 93,518 | 181.1 |
| Neo4j | 696 | 61,887 | 273.66 |
| PostgreSQL + AGE | 2,079 | 184,831 | 91.63 |
