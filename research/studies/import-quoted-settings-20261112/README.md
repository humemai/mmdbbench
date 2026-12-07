# Verification of ArcadeData/arcadedb#11367 (quoted WITH setting names) on its merge commit, 2026-11-12

REMOVE WHEN: the verification reply on #11367 is posted and the follow-up issue is filed or dropped (then `rm -rf ~/build-scratch/import-quoted-settings`; the jars stay for other studies).

## The question

Issue #11367 (ours): on `main` since #11363, `IMPORT DATABASE ... WITH ..., `parallel` = 1` answered `FAIL` with `Unknown importer setting '`parallel`'`, because `ImportDatabaseStatement` handed the setting name to the importer as `Expression.toString()` renders it, back-ticks kept. `parallel` is a reserved word of the SQL grammar (unquoted it is a syntax error, checked on 26.11.1), so the quoted form is the only way to write it. PR 11441 (ours, merged by robfrank 2026-11-11 19:30:37Z as `4dc44565cf`) adds `Statement.settingName(Expression)` and uses it in `ImportDatabaseStatement` only. The review bot's note 2 named four more statements with the same `entry.getKey().toString()` (Export, Backup, RebuildType, RebuildIndex); I answered on the PR (comment 6805275451) that I would open a follow-up issue with a repro for each rather than widen the PR.

Two questions, one run:

1. Does the merge commit accept the quoted `parallel` of #11367 and behave like the import without it, on JDK 25 and JDK 21?
2. What does each of the other four statements do with a quoted setting name, against the same name unquoted?

Commit measured: **fix = `4dc44565cf` = `4dc44565cfcad130e962265e536b157efe8ef157`** (squash merge commit of PR 11441 on main, `git rev-parse` in the read-only clone `~/build-scratch/adb-pr11521` on 2026-11-12). Control: **pre = `6b40050f7d` = `6b40050f7d3b7dd14944f0a0a560a76b4c30a370`**, its parent on main (the same tree without the PR). Both are 26.12.1-SNAPSHOT CI builds of `build-engine-jars.yml`. The shas live in `common.sh` (and `PINS` comments); `jars-77dc93d5b3` (an ancestor of both, no `settingName` in `Statement.java`, importer already refusing unknown names) is on disk as a fallback control.

## Pass rule (fixed before any run)

On the merge commit, in every JVM of both JDKs (3 fresh JVMs per arm and JDK):

- **R1** `IMPORT parallel quoted=true` is accepted (`ok`) and leaves what the same import without the setting leaves (same record count and names), in both statement forms: the form of the PR test (`IMPORT DATABASE WITH documents = ..., documentType = 'Doc', `parallel` = 1`, expected 3 records Ann, Bob, Cid) and the form of the issue (`IMPORT DATABASE file:///x.csv WITH documents = ..., `parallel` = 1`, type `Document`).
- **R1b** the quoted `parallel` with a non-number value (`'abc'`) is refused with the number parser's reason (`For input string`), as the unquoted `commitEvery = 'abc'` is: the quoted name reaches the setting's own parser, so it is applied and not only accepted.
- **R0** (harness control, precondition) on the parent, `IMPORT parallel quoted=true` is refused with a reason that names `parallel` in back-ticks. If not, the harness does not see the bug and the verdict is HARNESS-FAIL, not PASS.
- PASS = R0, R1, R1b. FAIL = R0 holds and R1 or R1b does not. A missing or incomplete run, a differing case set, or a failed R0 is a FAIL of the harness, not a PASS of the PR.
- **Every other statement** (EXPORT, BACKUP, REBUILD TYPE, REBUILD INDEX), and the extra IMPORT rows (the typo `paralell`, the dotted name `arcadedb.typeDefaultBuckets`, the unquoted `parallel`): the report lists `ok` or `error:<message>` for quoted against unquoted, parent against merge. No pass or fail.

Not tested: a server, HTTP or the other languages; Python bindings (they pass SQL through unchanged); durability of the results of an import (the probe counts records and names only).

## Reading of the code (merge commit `4dc44565cf`, read 2026-11-12, before any run)

All five statements build the key the same way: `SQLASTBuilder.putSetting` stores `new Expression(Identifier)`, and `Identifier.toString()` renders a quoted identifier as written, with back-ticks (`Identifier.java` `toString(prefix)`: `if (quoted) return '`' + value + '`'`). The plain name is `Identifier.getStringValue()`, which `Statement.settingName` (Statement.java:108) returns.

| statement | where the name is read | how it is matched | unknown name | a quoted name reaches the code as | quoted name mishandled | quoting needed |
|---|---|---|---|---|---|---|
| IMPORT | `ImportDatabaseStatement.java:116` `settingName(entry.getKey())` (the fix); `ImporterSettings.parseParameter` (:284) | exact, `SETTINGS.contains(name)` (:285) | refused: result row `FAIL`, `Unknown importer setting '<name>'. Did you mean...` | the plain name since the fix; with back-ticks before it | no (fixed) | yes: `parallel` is a lexer keyword that is not allowed as an identifier, and `arcadedb.typeDefaultBuckets` (in `SETTINGS`) has a dot |
| EXPORT | `ExportDatabaseStatement.java:121` `entry.getKey().toString()`, then `ExporterSettings.parseParameter(name)` (:66) | exact `equals` (`format`, `file`/`f`, `d`, `overwrite`, `o`, `includeTypes`, `excludeTypes`, `includeRecords`), after `name = FileUtils.getStringContent(name)` (:67) | accepted: stored in `options` (:88), never read for a missing name | with back-ticks, which `FileUtils.getStringContent` strips again (FileUtils.java:156-157: outer back-ticks) | no: the exporter unquotes it | no: `format` and `overwrite` are keywords, but both are on the identifier list |
| BACKUP | `BackupDatabaseStatement.java:136` `entry.getKey().toString()` | exact `switch (settingName)` (:138): `encryptionAlgorithm`, `encryptionKey`, `compressionLevel`, `compressionThreads`, `maxMBPerSecond` | refused: `CommandExecutionException` `Unsupported backup setting '<name>'. Supported settings are: ...` (:153) | with back-ticks | **yes**: `` `compressionLevel` `` is refused as unsupported, and so is `` `encryptionKey` `` (the safe direction: no silent cleartext archive) | no: none of the five names is a keyword |
| REBUILD TYPE | `RebuildTypeStatement.java:89` `e.getKey().toString()` | `equalsIgnoreCase` (:90, :99): `batchSize`, `repartition` | refused: `CommandSQLParsingException` `Unrecognized setting '<name>' in REBUILD TYPE statement (supported: batchSize, repartition)` (:111) | with back-ticks | **yes**: `` `batchSize` `` is refused with a message that names `batchSize` as supported | no |
| REBUILD INDEX | `RebuildIndexStatement.java:98, 100, 102` `entry.getKey().toString()` (and :105 in the message) | `equalsIgnoreCase`: `batchSize`, `maxAttempts`, `statsOnly` | refused: `CommandSQLParsingException` `Unrecognized setting '<name>' in rebuild index statement` (:105) | with back-ticks | **yes**: same as REBUILD TYPE | no |

How "needed" was read: every setting name of the five statements was intersected with the lexer's keyword tokens (`SQLLexer.g4`) and the alternatives of the parser's `identifier` rule (`SQLParser.g4`, 181 alternatives). The only names that are keywords the identifier rule does not allow: IMPORT `parallel`. The only name that is not a lexer identifier at all: IMPORT `arcadedb.typeDefaultBuckets` (dot). Everything else is writable unquoted, so quoting there is possible (a generator that quotes every identifier, a habit) and never needed. By the rule "an issue only where a quoted name is mishandled AND quoting is plausible", the three mishandled statements (BACKUP, REBUILD TYPE, REBUILD INDEX) are in the "possible, not needed" class; the public commitment on the PR is why a draft exists anyway (DRAFT-ISSUE-followup.md; the decision to file it is the user's).

Side finding from the same read, not part of the question: `ExporterSettings.parseParameter` sets `overwriteFile = true` for the name `overwrite` whatever the value is (:75-76), and the AST builder never sets the statement's own `overwrite` field, so `EXPORT DATABASE ... WITH overwrite = false` would overwrite. The probe has the case (`EXPORT overwrite:false`); not searched upstream.

## What the probe does

`Probe.java` (engine API, no server; one fresh database per case; EXPORT and BACKUP write below the working directory, a fresh one per JVM). One line per case in the `.cases` file: `CASE <statement> <setting> quoted=true|false RESULT ok [EFFECT ...] | error:<message>`. 49 cases: IMPORT in two forms (PR test form, issue form) with `(none)`, `parallel`, `commitEvery` (quoted and unquoted), `parallel` and `commitEvery` with `'abc'`, the typo `paralell`, the dotted `arcadedb.typeDefaultBuckets`; EXPORT `overwrite` (with a second export to the same file), `overwrite = false`, `includeTypes`, `format`, an unknown name; BACKUP the three numeric settings and an unknown name; REBUILD TYPE `batchSize`, `repartition = false`, an unknown name; REBUILD INDEX `*` with `batchSize`, `maxAttempts`, `statsOnly`, an unknown name. Each EXPORT, BACKUP and REBUILD case is run unquoted and quoted.

## Files

| file | what |
|---|---|
| `Probe.java` | the probe |
| `common.sh`, `jars_ci.sh`, `smoke.sh`, `run.sh` | shas and helpers, CI jars of the two commits (copy of the pr11521 approach), smoke (compile, the two quoted-`parallel` cases on fix and pre of JDK 25 and fix of JDK 21), the run |
| `summarize.py` | `smoke DIR`, `run RAW --write RESULTS.md`: every answer from the `.cases` files, the pass rule evaluated; exit 0 on PASS or FAIL, 2 on a harness failure |
| `PINS` | queue pins: PR 11441 stays merged, #11367 stays closed |
| `DRAFT-REPLY-11367.md`, `DRAFT-ISSUE-followup.md` | the two drafts (nothing is posted; numbers are `{{placeholders}}` until the run) |

Outputs: `raw/` (`env.txt`, `<arm>-jdk<N>-jvm<k>.cases|out|err`, `progress.txt`), `RESULTS.md`, `smoke/`, `jars.out`. Scratch (databases, classes): `~/build-scratch/import-quoted-settings`.

## Queue lines (MEASURE-QUEUE.txt, in this order, all `MEASURE 0`, cores 14,15, one line at a time)

1. `pr11441-jars` (NEED_GB 1): CI jars of `4dc44565cf` and `6b40050f7d` into `~/build-scratch/jars-<sha10>`.
2. `pr11441-smoke` (NEED_GB 2): compile and the two cases; writes `~/build-scratch/import-quoted-settings/smoke.OK`.
3. `pr11441-run` (NEED_GB 2): `run.sh`; exits 3 while `smoke.OK` is missing; writes `RESULTS.md`.

Placed under the last `eix-*` line and above the first `after=timed-deciding` line (a gated line holds back everything below it). Nothing in these lines posts anywhere.

## Exact commands (what the queue runs; never from a session shell)

```
bash REPRO/jars_ci.sh > REPRO/jars.out 2>&1
bash REPRO/smoke.sh > REPRO/smoke.out 2>&1
bash REPRO/run.sh > REPRO/run.out 2>&1                 # CPUS=14,15 JVMS=3 by default
```

with `REPRO=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/import-quoted-settings-20261112`. Afterwards (the run writes them too): `uv run --no-project --python 3.12 python summarize.py run raw --write RESULTS.md`.

## Expected time (estimates, not measured)

jars: two CI builds staggered by 150 s; the build time is not recorded (the same line for PR 11521 ended at 02:54 KST on 2026-11-12, its start is not logged), so allow up to 50 minutes: cap 45 minutes per build plus the stagger. Smoke about 2 minutes (compile about 15 s, three JVMs of a few seconds). Run: 12 JVMs of 49 cases, each case a fresh database (a few hundred milliseconds, backups and exports a second or two): about 30 to 60 s per JVM, so about 6 to 12 minutes. Lane time in all: the jars line (unknown, up to 50 minutes) plus about 10 to 15 minutes for smoke and run.

## Not compiled by the writing session

The laptop guard keeps `javac` out of a shell, so `Probe.java` was parsed with tree-sitter-java (0 syntax errors) and its engine calls were checked against `Database`, `BasicDatabase`, `DatabaseFactory`, `ResultSet`, `Result` and `Constants` on main, but it was never compiled. A compile error shows up as `pr11441-smoke` failing in its first minute: fix the source, delete `~/build-scratch/measure-queue/pr11441-smoke.fail`, and the run line stays refused until `smoke.OK` exists. The Python and the shell were checked with `compile()`, pyflakes, `bash -n`; the summarizer was run on synthetic `.cases` files for a PASS, a FAIL and a missing-run scenario.
