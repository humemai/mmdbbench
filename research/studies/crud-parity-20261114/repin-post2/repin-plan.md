# Re-pin plan: result-transport-ab-laptop-20261026 from the 26.11.1 pair to the 26.11.1.post2 pair

Prepared 2026-11-14 (dry run only; nothing in the study, the queues or build-scratch was changed). Evidence files are in this directory. The scratchpad is on tmpfs: copy what you keep (post2-pair.sh, amend-post2.md, tool.patched.sh, this plan) before the session ends.

## 1. Verdict

The re-pin cannot be applied yet. Four things stand in the way, in this order:

1. A stray `ab4` runner is alive. `night_queue.sh` started `run_ab.sh` with `OUT=ab4` at 2026-11-14 01:15:08 (pid 2288097, pgid 2288097, parent night_queue.sh 2287544). Commenting the queue line out at 02:25 did not stop it. It sits in `night_gate` (the `sleep 30` loop, waiting for quiet_build's flag, raised by the running heavy job `native-heap-dry`). `ab4/ab` is empty, so no timed arm ran. The moment the flag drops it starts timing the OLD 26.11.1 wheels, and the apply would change `env.sh` under it. It must be stopped first (step 1).
2. The post2 pair directories and the markers `04.done`, `06.done`, `07.done` do not exist. `tools/repin_pair.sh --apply` refuses without them. The release pair was made by `release-pair.sh static` and `verify`; step 2 and 3 are the same for post2 (`post2-pair.sh`, drafted here).
3. `tools/repin_pair.sh` has a bug for this case: `--old-wheel-ver 26.11.1` is a prefix of `--wheel-ver 26.11.1.post2`, so its bare-version replacement runs on text that already has the new version and writes `26.11.1.post2.post2` (BASE path and both wheel names in `env.sh` and `SHA256SUMS`; see `dry-real.out`). A small patch fixes it (`repin_pair.patch`, `tool.patched.sh`); the patched copy gives the correct output (`dry-mock-patched.out`).
4. `ab4/` has `arms.txt` and `wheel.txt` but no `state/...@ab4.DONE`, so the tool calls it in flight. Stopping the runner in step 1 makes `night_queue.sh` write that DONE marker (rc 143), which clears the refusal.

## 2. The pair (provenance checked today)

| | native `arcadedb` | JVM `arcadedb-jvm` |
|---|---|---|
| file | `arcadedb-26.11.1.post2-py3-none-manylinux_2_28_x86_64.whl` | `arcadedb_jvm-26.11.1.post2-py3-none-manylinux_2_28_x86_64.whl` |
| sha256 (local copy) | `f0ee610944707bdc51201ef5d7a0efb491265648ac7baf9d7bab5b480ac9d51e` | `20b5ecf30cb4f7a9f6c8809a6e109686b6b957d62799be254f7f20b4cf8614d1` |
| sha256 (PyPI JSON fetched 2026-11-14) | same, uploaded 2026-11-10T12:25:32Z | same, uploaded 2026-11-10T11:55:47Z |
| tree hash (prep.sh pipeline) | `70d2529fc3093ad6db067ed5b54317837634d66e28163c39de772b0c26327a50` | `2d373d7792782504f52404187f64967ea01db5aa4f7b03e1bd9b64ce0089c38d` |
| local copy | `$BUILD_SCRATCH/post2-smoke-20261110/wheels/` (also `post2-after-tag/pypi/`, `post2-after-tag/native/dl/`) | same directories |

- Bindings: tag `26.11.1.post2` = `14548090045494d8ce1d1595aea813e84ee7fa67` (commit date 2026-11-10 18:16 KST), equal to the `SOURCE_COMMIT` in the native wheel's `_build_info.py`; the tag exists on ArcadeData/arcadedb-python and the commit is an ancestor of origin/main. It contains #331 (`0ec5399`, merged as `integration: merge perf/312-native-columnar-frames`); the 26.11.1 tag `2f28a328beb496426a4a23081fa960d83b438648` does not.
- Engine: `buildNumber = a3a5d124572608412aa187f9c4b290e071699473` in `libarcadedb.so` of the native wheel and in `arcadedb-engine-26.11.1.jar` of the JVM wheel (equal), the same engine commit as the 26.11.1 pair (`merged-wheels-pair-release-26.11.1/ENGINE-COMMIT.txt`) and as `post2.pins` (`research/post2-rerun-20261110/post2.pins`, also at `build-scratch/post2-smoke-20261110/post2.pins`, which says post2 is wheels-only and the engine jars are the live ones). The engine jar keeps the name `26.11.1`; only the wheel version has `.post2`.
- No `VERIFY OK` markers exist yet for post2: there is no `04.done`, `06.done` or `07.done` under any post2 directory (`post2-smoke-20261110`, `post2-candidate-wheels`, `post2-after-tag`). The after-tag logs in `post2-after-tag/` are the upload checks, not the pair markers.
- Do NOT use `$BUILD_SCRATCH/post2-candidate-wheels/native/arcadedb-26.11.1.post2-...whl` (sha256 `a21caa3ab2ec2a05c424b00f3ed2c3ca74b65156d07838a79fafd6a5cd2e90a3`): it is a pre-tag candidate and not the file on PyPI. Its JVM file is a 26.11.1 wheel.
- `check_pair_facts.out` reproduces the sha256, buildNumber and SOURCE_COMMIT checks read-only.

## 3. Templates

Decision: the four 1M-document templates built on the 26.11.1 wheel CAN be reused (same engine build `a3a5d12457` in both pairs, so the on-disk format is the same; post2 changes bindings only), but the plan REBUILDS them in a new BASE. Reasons: the README says the templates are built once on the pinned native wheel and every earlier re-pin (2026-10-30, 2026-11-01, 2026-11-06) rebuilt them; the cost is small (the last build, `prebuild-rel.out`, took 8, 30, 21 and 76 s for narrow, wide, vec128 and vec768, 135 s in total, untimed, cores 14,15, plus hashing about 4.7 GB); and an old-pair template under a new pin would need its own sentence in the amendment. The README's template facts: each template is a directory hash in `$TMPL/<width>.sha256`, checked by `prep.sh` at every start and copied into `OUT/arms.txt`; a changed template stops the run. The release templates (hashes `f14a2d88...`, `f4a04ff9...`, `fed636b1...`, `bae67fa2...` in `ab3/arms.txt`) stay untouched in `result-transport-ab-pair-release-26.11.1`. The template digests of two builds differ even with the same engine (compare `prebuild-pair.out` and `prebuild-rel.out`), so a rebuilt digest is not evidence of a changed format.

Faster alternative, if the owner wants to skip the rebuild: `cp -a result-transport-ab-pair-release-26.11.1/template result-transport-ab-pair-post2/template` after the apply (the digest is over file content and relative path, so it still verifies), and say so in the amendment. Not the default.

Gotcha found: `dry.sh` defaults `RT_TMPL` to `~/build-scratch/result-transport-ab/template-dry`, the very first BASE (built 2026-10-30 by the 4d012f3114 dev pair), independent of BASE. The queue lines below set `RT_TMPL` to the new BASE so the dry templates are built by the post2 native wheel.

## 4. What the dry run refuses (dry-real.out, unpatched tool, real paths)

Markers and pair (all because the pair is not assembled yet; `--apply` exits 1):
- $BUILD_SCRATCH/native-post2/04.done missing or not 'VERIFY OK: ...'
- $BUILD_SCRATCH/merged-wheels-pair-post2/06.done missing or not 'VERIFY OK: ...'
- $BUILD_SCRATCH/merged-wheels-pair-post2/07.done missing (pair directory not assembled)
- native wheel missing: $BUILD_SCRATCH/native-post2/dist/arcadedb-26.11.1.post2-py3-none-manylinux_2_28_x86_64.whl
- JVM wheel missing: $BUILD_SCRATCH/merged-wheels-pair-post2/jvm/arcadedb_jvm-26.11.1.post2-py3-none-manylinux_2_28_x86_64.whl
- $BUILD_SCRATCH/merged-wheels-pair-post2/SHA256SUMS or SOURCE.txt missing
In flight: result dir `ab4` has no `state/result-transport-ab-laptop-20261026@ab4.DONE` (the stray runner of section 1).
Tool bug: the unpatched output prints `.../result-transport-ab-pair-post2.post2/wheels/...26.11.1.post2.post2-...whl` in `SHA256SUMS` (and the same doubling in `env.sh`). With the patched copy (`dry-mock-patched.out`, run against a mock pair in the scratchpad with markers in the exact format, symlinks to the real wheels) the output is correct and `MARKERS: 04.done, 06.done, 07.done verified for exactly these wheels`; the only remaining refusal is `IN FLIGHT ab4`. `dry-real-patched.out` is the same patched tool against the real (not yet existing) paths.

What `--apply` changes in the study (from the dry output): `env.sh` (BASE, SRC, wheel names, both sha256, both tree hashes, a RE-PINNED comment line), `score.py` (title string only: arcadedb 26.11.1.post2, bindings 1454809004), `SHA256SUMS` (two wheel lines and the new hash of `env.sh`), `PINS` (both `repo` lines to the post2 commit, both `path` lines, a comment and `checked`), `README.md` (amendment appended), and two renames into `dry-pair-2f28a328be/` (`dry`, `dry.qb.out`). `prep.sh` and `run_ab.sh` are unchanged.

## 5. Steps, in order (11)

Variables: `B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench`, `R=$B/repros`, `ST=$R/result-transport-ab-laptop-20261026`, `D=$R/matched-pair-post2-20261114`, `SC=/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/repin-post2`, `AP=$BUILD_SCRATCH/merged-wheels-pair-post2/applied`. Every command starts with an explicit `cd`.

1. Stop the stray runner (its own Bash call), then read the result in a later call.
```
cd $ST && ps -o pid,pgid,etimes,cmd -p 2288097 && ls ab4/ab | wc -l          # still the ab4 run_ab.sh, 0 files
kill -- -2288097
cd $R/laptop-night-queue-20261022 && cat state/result-transport-ab-laptop-20261026@ab4.DONE && tail -3 STATUS.txt   # rc=143 marker, then QUEUE EMPTY
cd $B && uv run --no-project --python 3.12 python -I tools/timed_idle.py --own $$ ; echo rc=$?                  # nothing left on the timed cores or the lock
date '+%F %T %Z'                                                               # this is KILL_TIME for step 5
```
2. Install the pair script and build the pair directories (light, session shell is fine, no markers are written).
```
mkdir -p $D/repin-amend && cp $SC/post2-pair.sh $D/post2-pair.sh && chmod +x $D/post2-pair.sh && bash -n $D/post2-pair.sh
cd $D && bash ./post2-pair.sh fetch && bash ./post2-pair.sh static
```
Expect `SHA256SUMS` with `f0ee61094470...` and `20b5ecf30cb4...`, `SOURCE.txt` tree hashes `70d2529fc309...` and `2d373d779278...`, `ENGINE a3a5d124572608412aa187f9c4b290e071699473`, `BINDINGS 14548090045494d8ce1d1595aea813e84ee7fa67`. `fetch` is two read-only GETs of the PyPI JSON; it copies the local wheels and does not download wheels.
3. Verify the pair (this writes the markers; it runs the wheels, so it goes through the lane, light, cores 14,15). Add the first MEASURE-QUEUE line of section 7 (`post2-pair-verify`, no gate) and wait for it, or run the same command inside `NEED_GB=2 JOB_MEM_GB=4 HEAVY_CPUS=14,15 bash $B/tools/quiet_build.sh`. When it is done:
```
cat $BUILD_SCRATCH/native-post2/04.done $BUILD_SCRATCH/merged-wheels-pair-post2/06.done $BUILD_SCRATCH/merged-wheels-pair-post2/07.done
```
Each of the first two must read `VERIFY OK: <wheel file> engine a3a5d124572608412aa187f9c4b290e071699473 bindings 1454809004 ...`.
4. Patch the tool (FILE.new, mode kept, syntax check, then mv; the assertion proves the tool is the file this plan was made against).
```
cd $B/tools && [ "$(sha256sum repin_pair.sh | cut -d' ' -f1)" = 3c45d65624a1defddc190ce3ca8c1d26d29435f77126ca2889126c16f0da4a51 ] && cp $SC/tool.patched.sh repin_pair.sh.new && chmod --reference=repin_pair.sh repin_pair.sh.new && bash -n repin_pair.sh.new && [ "$(sha256sum repin_pair.sh.new | cut -d' ' -f1)" = 2319bea45868ba74c0b0bac73ab2fa1f503595505112cae75cc1e125ca9a6f1a ] && mv repin_pair.sh.new repin_pair.sh
```
5. Write the amendment with the real stop time of step 1.
```
cd $D && sed 's/@@KILL_TIME@@/<KILL_TIME from step 1>/' $SC/amend-post2.md > repin-amend/result-transport-ab-laptop-20261026.md && ! grep -n '@@' repin-amend/result-transport-ab-laptop-20261026.md
```
6. Dry run on the real pair, then read it before step 7 (expected: `MARKERS ... verified`, no `IN FLIGHT`, no `post2.post2`, 5 files written, 2 renames).
```
cd $B && bash tools/repin_pair.sh --dry --study $ST \
  --old-pair-dir $BUILD_SCRATCH/merged-wheels-pair-release-26.11.1 --old-native-dir $BUILD_SCRATCH/native-release-26.11.1 --old-jvm-dir $BUILD_SCRATCH/merged-wheels-pair-release-26.11.1 \
  --old-py 2f28a328be --old-wheel-ver 26.11.1 --old-engine a3a5d124572608412aa187f9c4b290e071699473 \
  --pair-dir $BUILD_SCRATCH/merged-wheels-pair-post2 --native-dir $BUILD_SCRATCH/native-post2 \
  --new-py 1454809004 --new-py-full 14548090045494d8ce1d1595aea813e84ee7fa67 --engine a3a5d124572608412aa187f9c4b290e071699473 --wheel-ver 26.11.1.post2 \
  --sub "/build-scratch/result-transport-ab-pair-release-26.11.1.post2=/build-scratch/result-transport-ab-pair-post2" \
  --archive-dry --amend-file $D/repin-amend/result-transport-ab-laptop-20261026.md
```
The `--sub` names the OLD BASE with `.post2` because the bare-version rule runs first (the same ordering the dry run showed).
7. Apply: the same command with `--apply` instead of `--dry`. Then check, in separate calls:
```
cd $ST && sha256sum -c SHA256SUMS
cd $ST && for f in env.sh prep.sh run_ab.sh; do bash -n "$f" && echo "syntax ok $f"; done
cd $ST && uv run --no-project --python 3.12 python -I -c 'compile(open("score.py").read(), "score.py", "exec"); print("score.py compiles")'
cd $ST && grep -c 'post2.post2' env.sh SHA256SUMS PINS ; bash $B/tools/check_timed_runners.sh
```
Expect every line OK, `post2.post2` count 0 in all three files (the README is not counted: it names `26.11.1.post2` in prose), `check_timed_runners.sh` OK.
8. Skip markers first, then the queue lines (the order matters: a line without its marker can start).
```
cd $R/laptop-night-queue-20261022 && touch skip/result-transport-ab-laptop-20261026@ab5 skip/result-transport-ab-laptop-20261026@ab6 && mkdir -p $AP && touch $AP/result-transport.done
```
Then add the three remaining MEASURE-QUEUE lines and the two timed lines of section 7 (FILE.new + mv, final newline kept; this plan did not touch either file).
9. After the prebuild line has finished: `cd $ST && tail -3 prebuild-post2.out` must end `prep ok` with four `template <w> ok <digest> <MB>` lines; then `uv run --no-project --python 3.12 python -I $B/tools/pin_check.py $ST` must print a `RELEASE-PIN repo ArcadeData/arcadedb-python 1454809004 (release pin: 26.11.1.post2, N commits after, ignored)` line. Before the wheels are in the new BASE it would say STALE (at least 18 commits on main after the post2 commit touch the watched paths, by a count against the local origin/main); `prep.sh` copies the wheels there.
10. After the dry run of ab5 has ended (about 8 min of run time on the release pair for the same seven paths): `cd $ST && uv run --no-project --python 3.12 python -I dry_report.py` (24 of 24 `CHECK ok`, no RSS flag, read the `Estimate:` line), then `rm $R/laptop-night-queue-20261022/skip/result-transport-ab-laptop-20261026@ab5`. `release_gated.py` is NOT used (it only knows `@ab`).
11. After `ab5` has finished and the ab6 dry run has passed (`uv run --no-project --python 3.12 python -I dry_report.py dry6`), `rm skip/...@ab6`. Rule: a WEAK result at the cap is not reported and is rerun as a new OUT (ab7) under a new README section.

## 6. README amendment (appended by step 7; `<DATE>`, `<NS>`, `<NT>`, `<JS>`, `<JT>`, `<PAIR>`, `<NATIVE>`, `<JVM>` are filled by the tool; `@@KILL_TIME@@` by step 5)

**Amendment <DATE> [repin-pair 1454809004-a3a5d12457] (written before any run of `OUT=ab5` or `OUT=ab6`; rule, arms, units, figures, caps and the estimate model are unchanged).** Re-pinned to the 26.11.1.post2 pair, the wheels shipped now (the user's decision of 2026-11-14; the amendment of 2026-11-14 02:25 KST [ab4 WITHDRAWN before any run] above names the reason): native `arcadedb` 26.11.1.post2 from PyPI, sha256 `<NS>`, tree `<NT>`, file `<NATIVE>`; JVM `arcadedb-jvm` 26.11.1.post2 from PyPI, sha256 `<JS>`, tree `<JT>`, file `<JVM>`; bindings ArcadeData/arcadedb-python tag 26.11.1.post2 (14548090045494d8ce1d1595aea813e84ee7fa67, the SOURCE_COMMIT of the native wheel), engine buildNumber a3a5d124572608412aa187f9c4b290e071699473 in both (read from libarcadedb.so and from the engine jar of the JVM wheel, equal; the same engine build as 26.11.1, post2 ships new bindings only; pair directory `<PAIR>`). The post2 pair contains ArcadeData/arcadedb-python#331 (native column frames for to_arrow, to_columns, to_dataframe and to_polars, merged 2026-11-10); the 26.11.1 pair of `ab2` and `ab3` does not. Before: the release pair 2f28a328be + a3a5d12457 (the amendment [repin-pair 2f28a328be-a3a5d12457] above). Nothing measured on that pair is superseded or edited.

Baseline and mixing. `ab`, `ab2` and `ab3` stay as they are: they measured the OLD code (26.11.1, before #331) and are the baseline of it. A figure of `ab5` or `ab6` is never pooled, averaged or ranked together with a figure of `ab`, `ab2` or `ab3`; a table quotes the pin of its OUT, and a before and after reading puts the two OUTs side by side with each its own interval and never as one number. A figure that `ab2` or `ab3` reported validly stays final for the old code and is not replaced by anything measured on post2. The earlier amendment of 2026-11-14 declaring `ab4` stands as history: `ab4` never produced a figure (its queue line was dequeued; a start of the queue runner at 2026-11-14 01:15 KST that was still waiting at the quiet gate was stopped at @@KILL_TIME@@, before any timed arm; `ab4/ab` holds no file).

Paths and OUTs. All fifteen read paths, in two runs, the seven that were measured on 26.11.1 first. `OUT=ab5`, `RT_PATHS=first,iter_json_batches,to_arrow,to_columns,to_dataframe,to_json_list,to_polars` (the seven paths of `ab2`; the four columnar readers are the ones #331 changes). Then `OUT=ab6`, `RT_PATHS=iter_dicts,to_list,list_rs,iter_dict,count,iter_get,iter_get_rec,to_list_rec` (the eight paths never measured on a released pair; before this amendment they exist only in the WEAK `ab` of the old dev pair, which reports nothing). `RT_PATHS` is carried on the queue line and never changed on resume. Same widths, counts, arms (A native, B JVM, Z native again), grid (160 figures per arm over all fifteen paths, 100 gating), rule, rounds 0..12 then +2 until no gating figure is WEAK, cap round 20, and the Study standard (DECISIONS #240, points 1 to 11 above, which governed `ab2` and `ab3` the same way) with the pins and path lists of this amendment: a figure WEAK at the cap is not reported and is rerun as a new OUT under a new README section written before it.

Templates. BASE moves to `~/build-scratch/result-transport-ab-pair-post2`. Its four templates are rebuilt by `prebuild.sh` on the post2 native wheel (untimed; about 135 s in total on the last build, `prebuild-rel.out`); the engine build is the same as in 26.11.1, so the on-disk format is unchanged, and the rebuild only keeps the rule that the templates are built by the pinned native wheel. The templates and `template-dry` of the release BASE are not reused, copied or edited. The old dry run was moved to `dry-pair-2f28a328be/`; a new dry run on these wheels (every arm on its own wheel tree, `template-dry` built by the post2 native wheel in the new BASE through `RT_TMPL`) must print 24 of 24 `CHECK ok` and no RSS flag before the skip marker of `ab5` is removed; the eight paths of `ab6` get their own dry run, and the skip marker of `ab6` is removed only after it passes.

Estimate (models, not measurements; the dry runs replace them). `ab5`: round 24 min by this README's model on the `ab2` figures (fixed + figures x calls + 30 s per timed run), so 15 rounds about 6.1 h and the cap of 21 rounds about 8.5 h; the measured analogues on the release pair are `ab2` (the same seven paths, 6.55 h of run time over 21 rounds) and `ab3` (five of them, 08:33 to 13:24 UTC on 2026-11-13). The native arms may be faster if #331 helps, so this is an upper reading. `ab6`: round about 33 min, 15 rounds about 8.1 h and the cap about 11.4 h, from the figures of `ab` (old dev pair, the only run that holds these paths). Claims these outputs may support: the read-side rows for the fifteen paths on the post2 wheels, per the rule above. Not claimed: the effect of #331 or of any single change of the pair (the run measures the pair), any statement about the 26.11.1 wheels beyond what `ab2` and `ab3` reported validly, and any speed claim before the benchmark page's protocol.

## 7. Queue lines (proposals; NOT added)

MEASURE-QUEUE.txt (`$B/MEASURE-QUEUE.txt`, format `name | MEASURE | NEED_GB | JOB_MEM_GB | HEAVY_CPUS | command [| after=...]`; each runs through quiet_build; the heavy lane window is open from 01:00 KST):
```
post2-pair-verify | 0 | 2 | 4 | 14,15 | bash $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/matched-pair-post2-20261114/post2-pair.sh verify > $BUILD_SCRATCH/post2-pair-verify.log 2>&1
post2-prebuild-result-transport | 0 | 8 | 10 | 14,15 | cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/result-transport-ab-laptop-20261026 && bash prebuild.sh > prebuild-post2.out 2>&1 | after=any:$BUILD_SCRATCH/merged-wheels-pair-post2/applied/result-transport.done
post2-dry-result-transport-ab5 | 0 | 8 | 10 | 14,15 | cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/result-transport-ab-laptop-20261026 && RT_PATHS=first,iter_json_batches,to_arrow,to_columns,to_dataframe,to_json_list,to_polars RT_TMPL=$BUILD_SCRATCH/result-transport-ab-pair-post2/template-dry ./dry.sh > dry.qb.out 2>&1 && grep -a -q ALLDONE dry.qb.out | after=any:$BUILD_SCRATCH/merged-wheels-pair-post2/applied/result-transport.done
post2-dry-result-transport-ab6 | 0 | 8 | 10 | 14,15 | cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/result-transport-ab-laptop-20261026 && DRY_OUT=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/result-transport-ab-laptop-20261026/dry6 RT_PATHS=iter_dicts,to_list,list_rs,iter_dict,count,iter_get,iter_get_rec,to_list_rec RT_TMPL=$BUILD_SCRATCH/result-transport-ab-pair-post2/template-dry ./dry.sh > dry6.qb.out 2>&1 && grep -a -q ALLDONE dry6.qb.out | after=any:$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/laptop-night-queue-20261022/state/result-transport-ab-laptop-20261026@ab5.DONE
```
Keep the order verify, prebuild, dry ab5, then the ab6 dry. The dry of ab5 and the prebuild both wait for the apply marker because `prep.sh` sources the re-pinned `env.sh`.

Timed queue (`$R/laptop-night-queue-20261022/queue.txt`, at the end, where the dequeued ab4 lines are; everything above is DONE or skipped, so these are the first runnable lines):
```
# P1 result-transport-ab-laptop-20261026 ab5, the seven read paths measured on 26.11.1 (ab2, ab3), now on the 26.11.1.post2 pair (bindings 1454809004, #331 in; README amendment written before any run); skip marker until the ab5 dry run passes; estimate 6.1 h typical, 8.5 h at the cap (model, section 8)
# issue: ArcadeData/arcadedb-python#312
result-transport-ab-laptop-20261026 OUT=ab5 RT_PATHS=first,iter_json_batches,to_arrow,to_columns,to_dataframe,to_json_list,to_polars
# P1 result-transport-ab-laptop-20261026 ab6, the eight read paths never measured on a released pair, same pair as ab5; skip marker until the ab6 dry run passes; estimate 8.1 h typical, 11.4 h at the cap (model from the old dev pair)
# issue: ArcadeData/arcadedb-python#312
result-transport-ab-laptop-20261026 OUT=ab6 RT_PATHS=iter_dicts,to_list,list_rs,iter_dict,count,iter_get,iter_get_rec,to_list_rec
```
ab2 and ab3 are the baseline of the old code: their directories stay and no script reads them together with ab5 or ab6.

## 8. Estimate

Method: the study's own model (`dry_report.py`: fixed cost + sum of figure x calls + 30 s per timed run, 12 runs per round, 15 rounds typical, 21 at the cap), with the figures of the runs that already measured the same paths (`est_model.py`, `est_model2.py`, outputs `est_model.out`, `est_model2.out`).

| run | paths | basis | round | 15 rounds | cap (21 rounds) |
|---|---|---|---|---|---|
| ab5 | the seven | figures of ab2 (same seven paths, 26.11.1 wheels), model | 24.2 min | 6.1 h | 8.5 h |
| ab6 | the eight | figures of ab (old dev pair, the only run with these paths), model | 32.5 min | 8.1 h | 11.4 h |
| ab6 | the eight | measured run time per round of ab times the eight paths' share of the summed figure time (26.8 min busy, 32.8 min with gates) | 32.8 min | 8.2 h | 11.5 h |

Measured anchors on the release pair: `ab2` (the same seven paths) ran 21 full rounds (0..20), 6.55 h of run time, median 18.7 min per round; `ab3` (five of the seven) ran 21 full rounds, 4.39 h of run time, median 12.5 min per round, and the last session took 08:33 to 13:24 UTC on 2026-11-13 (4 h 51 min). Both reached the cap of 21 rounds and ended WEAK, so plan for the cap. If #331 makes the native columnar paths faster, ab5 is shorter than its model; the ab5 dry run replaces this figure. Time before the first timed arm of ab5 (after this plan is accepted): step 1 about 1 min, steps 2 and 3 about 15 min (verify waits behind `native-heap-dry` on the heavy lane), step 4 to 8 about 5 min, prebuild about 5 min including hashes, ab5 dry about 8 min of run time plus its own template-dry build.

## 9. Files the apply changes

Study `$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/result-transport-ab-laptop-20261026`:
- edited: `env.sh`, `score.py`, `SHA256SUMS`, `PINS`, `README.md` (appended); all through FILE.new, mode kept, `bash -n` or `compile`, then mv (by the tool).
- renamed: `dry` and `dry.qb.out` into `dry-pair-2f28a328be/`.
- unchanged: `prep.sh`, `run_ab.sh`, `run_one.sh`, `rt_ab.py`, `rt_gen.py`, `tmpl_build.py`, `build_template.sh`, `dry.sh`.
- created later by runs: `prebuild-post2.out`, `dry/` or `dry.qb.out` (ab5 dry), `dry6/`, `dry6.qb.out`, `ab5/`, `ab6/`. The `ab4/` stub (`arms.txt`, `wheel.txt`, empty `ab/`) stays as history.
Tools: `$REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/repin_pair.sh` (patch of section 1, item 3).
New folder `$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/matched-pair-post2-20261114`: `post2-pair.sh`, `repin-amend/result-transport-ab-laptop-20261026.md`.
Build-scratch (outside the repo): `post2-pair-src/`, `native-post2/` (dist, src, `04.done`), `merged-wheels-pair-post2/` (native, jvm, jvm-src, `SHA256SUMS`, `SOURCE.txt`, `ENGINE-COMMIT.txt`, `BINDINGS-COMMIT.txt`, `06.done`, `07.done`, `applied/result-transport.done`), `result-transport-ab-pair-post2/` (wheels, x trees, template, template-dry, work), `post2-pair-verify.log`.
Queues: `$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/laptop-night-queue-20261022/queue.txt` (two lines), `skip/result-transport-ab-laptop-20261026@ab5` and `@ab6`, `$REPOS/humemai/arcadedb-embedded-python/.notes/bench/MEASURE-QUEUE.txt` (four lines). Not changed: `queue.txt` was not touched by this preparation.

## 10. Risks

- The stray ab4 runner (section 1). Killing it hands the timed lane to the next runnable queue line; the queue was empty at 00:22 before ab4 was added, so nothing else is pending as of this writing.
- Patching a shared tool: other studies that use `repin_pair.sh` with a different version pair behave as before (the new `rep()` only differs when the new value starts with the old one); the patched copy was dry-run for this study only.
- `pin_check` sees at least 18 commits on main after the post2 commit under the watched paths. It passes only as a RELEASE PIN, which needs the wheels in the new BASE with the listed sha256 and the tag on GitHub (the tag exists). Check step 9 before queueing.
- `verify` runs `uv run --with <wheel>` and needs the packages in the uv cache or network, as the release verify did; if the JVM wheel's `__version__` is not `26.11.1.post2` the assert stops it before any marker is written.
- ab5 and ab6 may end WEAK at the cap like ab2 and ab3 (noise, foreign load on cores 15 and 16); the README rule then asks for a new OUT.
- ab6's estimate comes from the old dev pair; the post2 pair has not measured those paths.
- The post2 bindings carry other changes (ingest, Arrow vector columns, CDS archive for the JVM wheel), so a difference to `ab2` and `ab3` is a property of the pair; the amendment says no effect is attributed to #331 alone.

## 11. Evidence in this directory

`dry-real.out` (unpatched tool, real paths: the refusals and the `.post2.post2` bug), `dry-real-patched.out`, `dry-mock-patched.out` (patched tool, mock pair with markers), `dry-mock.out`, `check_pair_facts.out`, `tree_hashes.out`, `pypi-post2-listing.txt` with the two PyPI JSON files, `local-wheel-sha256.txt`, `est_model.out`, `est_model2.out`, `repin_pair.patch`, `tool.patched.sh`, `post2-pair.sh`, `post2-pair.diff` (against `release-pair.sh`), `amend-post2.md`.
