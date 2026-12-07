# Re-verification of ArcadeData/arcadedb PR 11524 at its second head (lvca, fixes #11523), 2026-11-12

REMOVE WHEN: the verdict of this re-verification is posted on PR 11524 (or the PR is merged or closed) and `repros/export-overwrite-pr11524-20261112/` and this folder are marked finished (then `rm -rf ~/build-scratch/export-overwrite-pr11524-head2`; the jars stay for other studies). This folder is a sibling of the first study, never an edit of it: the first study folder is finished and untouched.

Written and committed BEFORE any job of this study ran: at the time of writing there is no `raw/`, no `smoke/`, no `RESULTS.md`, no `jars-efcc70af2b` in `~/build-scratch`, no `smoke.OK` in the scratch dir `~/build-scratch/export-overwrite-pr11524-head2`, and no queue line of this study had been added (2026-11-12 09:10 KST, `date` of the writing session; the commit of this folder and the queue lines come after this text).

## Why a second study

The first study (`repros/export-overwrite-pr11524-20261112/`, RESULTS.md there) measured head `2a5faf0c3a` of PR 11524 and gave `S-PASS-C-PASS` (26 of 26 S, 6 of 6 C, controls on the base held), on which "OK to merge" was said, naming that head. lvca then pushed three more commits, so the PR is no longer the commit that was verified:

| commit | what it changes | files |
|---|---|---|
| `bbcf2476f5` | CI re-trigger (no file changed) | none |
| `9a622f417c` | "export filter lists are trimmed and tolerate a repeated entry": new `ExporterSettings.parseList(String)` (split at commas, trim each entry, drop empty ones, collect into a `HashSet`) replaces `Set.of(value.split(","))` for `includeTypes`, `excludeTypes` and `includeRecords` | `ExporterSettings.java` +19 -3, `Issue11523ExportOverwriteSettingTest.java` +4 |
| `efcc70af2b` | a direct unit test of `StringUtils.closestMatch` and `editDistance` | `StringUtilsClosestMatchTest.java` +66 (test only) |

Head now: **`efcc70af2b` = `efcc70af2b5bc1226cf6916ac79c7b766dd1c964`** (read from `gh api repos/ArcadeData/arcadedb/pulls/11524 --jq .head.sha` on 2026-11-12 09:09 KST, PR open, last update 2026-11-12T00:05:45Z; the compare `2a5faf0c3a...efcc70af2b` is `ahead` by 3 commits and 3 files, nothing merged from main). Base (control), unchanged: **`7008b6663e` = `7008b6663ea0e96ece481b4d6865f88876be10f8`**, the merge base of the head (`compare 7008b6663e...efcc70af2b`: merge base `7008b6663e`, behind 0). The PR's own base on main has moved to `c4998a462b`; the control stays at the merge base so the two arms differ by the PR only, as in the first study, and its jars are already in `~/build-scratch/jars-7008b6663e`. Both are 26.12.1-SNAPSHOT CI builds of `build-engine-jars.yml`. The shas live in `common.sh` and `PINS` (re-pinned with `set_head.sh`, not by hand); if lvca pushes again: `bash set_head.sh FULL_HEAD_SHA` here, then delete the `pr11524h2-*` markers and `smoke.OK` of the scratch dir.

What lvca said in his three newest comments on the PR (2026-11-11T23:55Z to 23:58Z), the words the new cases are written from:

1. (23:55Z) "Filter lists: `includeTypes`/`excludeTypes`/`includeRecords` are now trimmed, empty entries dropped and repeats tolerated, so `'A, B,A,'` means {A, B}. Before, a repeat threw "duplicate element" and `'A, B'` filtered on `" B"`, silently exporting nothing of type B. Regression cases added." Also: the Python bindings "send only `includeTypes`, `excludeTypes` and `verboseLevel` (all accepted)".
2. (23:57Z) "setting names were already matched case-sensitively, a lowercase `includetypes` was just silently ignored before. It is now refused, and the hint names `includeTypes` (the edit distance is case-insensitive)." He added `StringUtilsClosestMatchTest`.
3. (23:58Z) breaking change (unknown settings refused) "called out under Compatibility in the PR description and in the reference docs"; `parseParameter` returns void, no other caller; the CLI cases are covered by `Issue11523ExportOverwriteSettingTest`.

The code change of this head against the verified one is only `parseList`. The two questions of this study:

1. Is everything the first study showed on `2a5faf0c3a` still true on `efcc70af2b`? (Re-run every case E, N and A, same rules, same base.)
2. Does `parseList` do what lvca says: lists with a blank after the comma, a repeated entry, an empty entry or a trailing comma, a setting name in another case; and does it break the way the Python bindings build a list (`",".join(include_types)`)?

## Pass rule (fixed before any run)

On the head, JDK 25 and JDK 21, 2 fresh JVMs each (4 runs), with the base as control on the same:

- **S** (the claims of the PR, unchanged from the first study): every case E01 to E14 and N01 to N12 passes in every run of the head.
- **C** (compatibility of the Java API as the Python bindings call it, unchanged): every case A01 to A06 passes in every run of the head.
- **L** (new: the claims of commit `9a622f417c`): every case L01 to L15 passes in every run of the head.
- **I** (new, information only): cases I01 to I05 are compared with the expectation written below, MATCH or DIFFERS. They never gate a verdict; a DIFFERS is reported as an observation with the answer, and is not a claim of lvca's.
- **Controls on the base** (unchanged, every run): E01 refused and the file unchanged, E02 rewrites, **E04 (`overwrite = false`) rewrites**, N01, N07, N09 and A03 export. If one control fails the result is HARNESS-FAIL, not a verdict on the PR.
- **Base predictions** (new, never gating): for the L and I cases the base's behavior is predicted from the old code, `Set.of(value.split(","))`, and the base column of RESULTS.md says "as predicted" or "NOT as predicted". They exist to see whether lvca's description of the old behavior ("a repeat threw duplicate element", "`'A, B'` filtered on `" B"`", "a lowercase `includetypes` was silently ignored") is true; a prediction that does not hold is a finding about the description, never a HARNESS-FAIL.
- **Verdict**: `HARNESS-FAIL` (a run is missing or incomplete, the case set is not the rule's, a control failed) or `S-<PASS|FAIL>-C-<PASS|FAIL>-L-<PASS|FAIL>`. **Only `S-PASS-C-PASS-L-PASS` allows "OK to merge" for head `efcc70af2b`.** Any `FAIL` is "Not yet" with the failed cases as the reason, except that a harness failure is no statement about the PR. Each case is pass or fail by `summarize.py`, never by eye.

Definitions (unchanged): `refused` = the statement answered an error. `unchanged` = the file has the same size and sha256 before and after the second export. `rewritten` = not unchanged and the file now holds Dee. Fixture per case (a fresh database): type Doc (Ann, Bob, Cid), type Other (Xia, Yan), vertex type Person (Vic, Wes). The names a file holds are read from its gunzipped content as JSON strings. `none` means the file exists and holds none of the eight names. Existing-file cases: a first export without WITH writes `exports/x-N.jsonl.tgz`, Dee is inserted, the statement under test is the second export. New-path cases: one export to a path that does not exist. The L cases are all new-path cases except L13.

Expected results and the rule of each case (generated from `summarize.py rules`, the same table the script applies; the pass rule column is the expectation written from lvca's words and the diff):

| case | group | WITH clause (or call) | pass rule on the head |
|---|---|---|---|
| E01-no-with | S | `(no WITH clause)` | refused; the file is byte for byte unchanged |
| E02-ow-true | S | `overwrite = true` | ok; the file is rewritten (it now holds Dee) |
| E03-ow-true-backtick | S | `` `overwrite` = true `` | ok; the file is rewritten |
| E04-ow-false | S | `overwrite = false` | refused or ok, and the file is byte for byte unchanged |
| E05-ow-false-backtick | S | `` `overwrite` = false `` | refused or ok, and the file is byte for byte unchanged |
| E06-ow-false-quoted | S | `overwrite = 'false'` | refused or ok, and the file is byte for byte unchanged |
| E07-ow-false-upper | S | `overwrite = FALSE` | refused or ok, and the file is byte for byte unchanged |
| E08-ow-yes | S | `overwrite = 'yes'` | refused (the message names overwrite); the file is unchanged |
| E09-ow-1 | S | `overwrite = 1` | refused (the message names overwrite); the file is unchanged |
| E10-ow-flase | S | `overwrite = 'flase'` | refused (the message names overwrite); the file is unchanged |
| E11-o-false | S | `o = false` | refused as unknown ('o'); the file is unchanged |
| E12-bogus | S | `bogusSetting = 1` | refused as unknown; the file is unchanged |
| E13-typo-overwite | S | `overwite = true` | refused with a did-you-mean naming overwrite; the file is unchanged |
| E14-typo-exludeTypes | S | `exludeTypes = 'Other'` | refused with a did-you-mean naming excludeTypes; the file is unchanged |
| N01-ow-false-new | S | `overwrite = false (path does not exist yet)` | ok; the file is written with all seven names |
| N02-format-jsonl | S | `format = 'jsonl'` | ok; all seven names |
| N03-includeTypes | S | `includeTypes = 'Doc'` | ok; only Ann, Bob, Cid |
| N04-excludeTypes | S | `excludeTypes = 'Other'` | ok; Ann, Bob, Cid, Vic, Wes (not Xia, Yan) |
| N05-includeRecords | S | `includeRecords = '<rid of Ann>'` | ok; only Ann |
| N06-graphml-includeTypes | S | `format = 'graphml', includeTypes = 'Doc'` | refused (the message names includeTypes); no file |
| N07-graphml-control | S | `format = 'graphml'` | ok; a file is written (control for N06) |
| N08-graphson-includeTypes | S | `format = 'graphson', includeTypes = 'Doc'` | refused (the message names includeTypes); no file |
| N09-graphson-control | S | `format = 'graphson'` | ok; a file is written (control for N08) |
| N10-file-in-with | S | `file = 'elsewhere-N.jsonl.tgz'` | refused as unknown; no file at the target, nothing written elsewhere |
| N11-f-in-with | S | `f = 'elsewhere-N.jsonl.tgz'` | refused as unknown; no file at the target, nothing written elsewhere |
| N12-d-in-with | S | `d = 'elsewhere-N.jsonl.tgz'` | refused as unknown; no file at the target, nothing written elsewhere |
| A01-bindings-verbose | C | `API: setFormat, setOverwrite(false), setSettings{verboseLevel=1} (the default call of export_database)` | ok; the file is written with all seven names |
| A02-bindings-include-verbose | C | `API: as A01 plus includeTypes='Doc' (export_database(include_types=...))` | ok; only Ann, Bob, Cid |
| A03-api-no-settings | C | `API: setFormat, setOverwrite(false), no setSettings` | ok; all seven names |
| A04-api-include-only | C | `API: setSettings{includeTypes='Doc'}` | ok; only Ann, Bob, Cid |
| A05-api-overwrite-true-existing | C | `API: second export, setOverwrite(true)` | ok; the file is rewritten |
| A06-api-overwrite-false-existing | C | `API: second export, setOverwrite(false)` | refused; the file is unchanged |
| L01-inc-space | L | `includeTypes = 'Doc, Other'` | ok; Ann, Bob, Cid, Xia, Yan (the blank after the comma is trimmed) |
| L02-inc-blanks-both-sides | L | `includeTypes = ' Doc ,  Other '` | ok; Ann, Bob, Cid, Xia, Yan |
| L03-inc-repeat | L | `includeTypes = 'Doc,Doc'` | ok; only Ann, Bob, Cid (a repeat is tolerated) |
| L04-inc-space-repeat-trailing | L | `includeTypes = 'Doc, Other,Doc,'` | ok; Ann, Bob, Cid, Xia, Yan (lvca's own example 'A, B,A,') |
| L05-inc-empty-entry | L | `includeTypes = 'Doc,,Other'` | ok; Ann, Bob, Cid, Xia, Yan (the empty entry is dropped) |
| L06-inc-trailing-comma | L | `includeTypes = 'Doc,'` | ok; only Ann, Bob, Cid |
| L07-exc-space | L | `excludeTypes = 'Other, Person'` | ok; only Ann, Bob, Cid (Other and Person both excluded) |
| L08-exc-repeat | L | `excludeTypes = 'Other,Other'` | ok; Ann, Bob, Cid, Vic, Wes |
| L09-rec-space | L | `includeRecords = '<rid of Ann>, <rid of Bob>'` | ok; only Ann and Bob |
| L10-rec-repeat | L | `includeRecords = '<rid of Ann>,<rid of Ann>'` | ok; only Ann |
| L11-name-lower | L | `includetypes = 'Doc'` | refused with a did-you-mean naming includeTypes; no file |
| L12-name-upper | L | `INCLUDETYPES = 'Doc'` | refused with a did-you-mean naming includeTypes; no file |
| L13-overwrite-cap-false-existing | L | `Overwrite = false (existing file)` | refused with a did-you-mean naming overwrite; the file is unchanged |
| L14-api-two-types | L | `API: setSettings{includeTypes='Doc,Other', verboseLevel=1} (export_database(include_types=['Doc','Other']))` | ok; Ann, Bob, Cid, Xia, Yan |
| L15-api-repeated-type | L | `API: setSettings{includeTypes='Doc,Doc', verboseLevel=1} (include_types=['Doc','Doc'])` | ok; only Ann, Bob, Cid |
| I01-inc-value-lower | I | `includeTypes = 'doc'` | expected: ok; the file holds none of the names (type names are case-sensitive, the commit does not change the case) |
| I02-inc-empty-value | I | `includeTypes = ''` | expected: ok; the file holds none of the names (an empty filter exports no record, silently) |
| I03-inc-only-blanks-and-comma | I | `includeTypes = ' , '` | expected: ok; none of the names (every entry dropped) |
| I04-format-upper-value | I | `format = 'JSONL'` | expected: ok; all seven names (the format value is lower-cased) |
| I05-exc-empty-value | I | `excludeTypes = ''` | expected: ok; all seven names (an empty exclusion excludes nothing) |

Controls on the base (every JVM): E01-no-with refused_kept; E02-ow-true rewritten; E04-ow-false rewritten; N01-ow-false-new ok_names (Ann|Bob|Cid|Xia|Yan|Vic|Wes); N07-graphml-control ok_exists; N09-graphson-control ok_exists; A03-api-no-settings ok_names (Ann|Bob|Cid|Xia|Yan|Vic|Wes).

Predicted behavior of the BASE for the added cases (from `Set.of(value.split(","))`, never gating; generated from `BASE_PREDICT` in `summarize.py`):

| case | base predicted | refusal message carries |
|---|---|---|
| L01-inc-space | ok; names Ann\|Bob\|Cid | - |
| L02-inc-blanks-both-sides | ok; names none | - |
| L03-inc-repeat | refused; no file | duplicate |
| L04-inc-space-repeat-trailing | refused; no file | duplicate |
| L05-inc-empty-entry | ok; names Ann\|Bob\|Cid\|Xia\|Yan | - |
| L06-inc-trailing-comma | ok; names Ann\|Bob\|Cid | - |
| L07-exc-space | ok; names Ann\|Bob\|Cid\|Vic\|Wes | - |
| L08-exc-repeat | refused; no file | duplicate |
| L09-rec-space | ok; names Ann | - |
| L10-rec-repeat | refused; no file | duplicate |
| L11-name-lower | ok; names Ann\|Bob\|Cid\|Xia\|Yan\|Vic\|Wes | - |
| L12-name-upper | ok; names Ann\|Bob\|Cid\|Xia\|Yan\|Vic\|Wes | - |
| L13-overwrite-cap-false-existing | refused; file unchanged | - |
| L14-api-two-types | ok; names Ann\|Bob\|Cid\|Xia\|Yan | - |
| L15-api-repeated-type | refused; no file | duplicate |
| I01-inc-value-lower | ok; names none | - |
| I02-inc-empty-value | ok; names none | - |
| I03-inc-only-blanks-and-comma | refused; no file | duplicate |
| I04-format-upper-value | ok; names Ann\|Bob\|Cid\|Xia\|Yan\|Vic\|Wes | - |
| I05-exc-empty-value | ok; names Ann\|Bob\|Cid\|Xia\|Yan\|Vic\|Wes | - |

Reasons: `Set.of` throws on a repeated element (so `Doc,Doc` is refused with a "duplicate element" message), the blank after a comma stays part of the name (`'Doc, Other'` selects types `Doc` and ` Other`, the second does not exist, so only Doc is exported), `"Doc,".split(",")` already drops the trailing empty string, a record id compared as the string `" #1:1"` never matches, and a setting name outside the (old) `overwrite`/`o` special cases was stored in a map nothing read, so `includetypes` filtered nothing.

What I expect to see (a prediction, not a result): the head passes all of S, C and L, on both JDKs, in both JVMs: `parseList` is a short method and the first study already showed the rest on `2a5faf0c3a`; the base shows the old behavior for L01, L02, L03, L04, L07 to L12, L15. For I: I01 `includeTypes = 'doc'` exports nothing (type names are case-sensitive and `parseList` does not change the case), I02 and I03 (an empty value, or a value of blanks and commas) answer OK and export nothing, because every entry is dropped and an empty filter set is not the same as no filter; that would be a silent empty export, the same family as the defect lvca describes for `'A, B'`, but not something he claimed to fix; I04 `format = 'JSONL'` exports everything (the value is lower-cased); I05 `excludeTypes = ''` excludes nothing. If I02 or I03 show an empty export on the head I report it as an observation and offer the question (refuse an empty list, or ignore it), never as a failure of his claims.

## What this study does not test

Unchanged from the first study: the command line (`Exporter -d <db> -f <file> -format jsonl -o`, `-f -o`, a trailing `-o`), the native image, the HTTP and wire routes, Studio, timeseries types, concurrent exports, formats other than `jsonl`, `graphml` and `graphson`. The list parsing through the command line (`-includeTypes 'A, B,A,'`) is covered by lvca's own test (`commandLineOverwriteFlagAndSetting`), not by mine. Also not tested: a type whose name has a leading or trailing blank (it can no longer be selected by a list, since entries are trimmed; ArcadeDB type names with blanks at the ends are not something I know to exist), the reference docs text lvca says he changed (`sql-database-admin.adoc` on the branch; read it before saying anything about the docs), and the CI state of the head (`unstable`, 8 checks in progress at 09:09 KST).

## Files

| file | what |
|---|---|
| `ExportProbe.java` | the probe: 52 cases, the 32 of the first study unchanged plus L01 to L15 and I01 to I05 (the ids are the same set as the `RULES` of `summarize.py`, checked by script) |
| `common.sh`, `jars_ci.sh`, `smoke.sh`, `run.sh`, `set_head.sh` | copies of the first study with the head re-pinned by `set_head.sh`, the scratch dir `W` separate (`~/build-scratch/export-overwrite-pr11524-head2`, so the first study's `smoke.OK` does not release this run), the smoke running three cases (E02, A03, L09) |
| `summarize.py` | `smoke DIR`, `run RAW --write RESULTS.md`, `rules`: groups S, C, L, I, the controls and the base predictions applied by script |
| `PINS` | queue pins: PR 11524 open at `efcc70af2b`, #11523 open |

Outputs: `raw/` (`env.txt`, `<arm>-jdk<N>-jvm<k>.cases|out|err`, `progress.txt`), `RESULTS.md`, `smoke/`, `jars.out`. Not copied from the first study: `make_comment.py` and `DRAFT-COMMENT.md` (the coordinator reads RESULTS.md and decides what to post; nothing here posts).

## Queue lines (MEASURE-QUEUE.txt, in this order, all `MEASURE 0`, cores 14,15, one line at a time)

1. `pr11524h2-jars` (NEED_GB 1): CI jars of the head into `~/build-scratch/jars-efcc70af2b` (the base library is already there, the script skips it after its 150 s stagger).
2. `pr11524h2-smoke` (NEED_GB 2): compile and the three cases; writes `~/build-scratch/export-overwrite-pr11524-head2/smoke.OK`.
3. `pr11524h2-run` (NEED_GB 2): `run.sh`; exits 3 while `smoke.OK` is missing; writes `RESULTS.md`.

Placed directly under `pr11524-run` and above the first `after=timed-deciding` line (a gated line holds back everything below it). Nothing in these lines posts anywhere.

## Exact commands (what the queue runs; never from a session shell)

```
bash REPRO/jars_ci.sh > REPRO/jars.out 2>&1
bash REPRO/smoke.sh > REPRO/smoke.out 2>&1
bash REPRO/run.sh > REPRO/run.out 2>&1                 # CPUS=14,15 JVMS=2 by default
```

with `REPRO=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/export-overwrite-pr11524-head2-20261112`. Afterwards (the run writes it too): `uv run --no-project --python 3.12 python summarize.py run raw --write RESULTS.md`.

## Expected time (estimates for this study; the first study's lines are the measured basis)

From `~/build-scratch/measure-queue.out` of the first study (2026-11-12 KST): `pr11524-jars` 06:00:09 to 06:08:58 (about 9 minutes for the pair of CI builds, cap 45 minutes each), `pr11524-smoke` 06:08:59 to 06:09:04 (5 seconds), `pr11524-run` 06:09:06 to 06:09:44 (38 seconds for 32 cases in 8 JVMs). This study builds one head (the base library is present) and has 52 cases: ESTIMATE (not measured) jars about 5 to 10 minutes (up to 48 minutes in the worst case: the 45 minute cap plus the 150 s stagger), smoke under 1 minute, run about 1 to 2 minutes, the whole chain about 10 to 15 minutes once the lane is free.

## Checks done by the writing session (before the queue lines)

`bash -n` on the five scripts; `compile(src, name, "exec")` and `pyflakes` on `summarize.py`; `ExportProbe.java` parsed with tree-sitter-java (0 syntax errors; the laptop guard keeps `javac` out of a session shell, so the first compile is the first minute of `pr11524h2-smoke`: a compile error shows there, fix the source, delete `~/build-scratch/measure-queue/pr11524h2-smoke.fail`, and the run line stays refused until `smoke.OK` exists); the 52 case ids of the Java file equal the 52 rules of the script; the summarizer was run on six synthetic sets of `.cases` files (all as expected: `S-PASS-C-PASS-L-PASS`; one L case failing on one JVM gives `...-L-FAIL`; a failed control on the base gives `HARNESS-FAIL`; a DIFFERS in an I case does not change the verdict; a base that does not behave as predicted is printed "NOT as predicted" and does not change the verdict; one C case failing gives `S-PASS-C-FAIL-L-PASS`). The smoke could not be run by the session: the head's jars do not exist before the CI build, and a session shell may not start `java`.

**Head history (2026-11-12):** 340f8d4a24, ced88da027, 2a5faf0c3a (first study, verified, "OK to merge"), efcc70af2b (this study).
