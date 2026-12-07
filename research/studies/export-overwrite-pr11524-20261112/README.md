# Pre-verification of ArcadeData/arcadedb PR 11524 (lvca, fixes #11523), 2026-11-12

REMOVE WHEN: the pre-verification comment on PR 11524 is posted and the PR is merged or closed (then `rm -rf ~/build-scratch/export-overwrite-pr11524`; the jars stay for other studies).

## The question

Issue #11523 (ours, from run 2 of the import-quoted-settings study): `EXPORT DATABASE ... WITH overwrite = false` overwrites an existing export file exactly like `overwrite = true`, because `ExporterSettings.parseParameter` set `overwriteFile = true` for the name `overwrite` (and `o`) without reading the value; it also accepted every setting name it did not know. PR 11524 (lvca, opened within 15 minutes of the issue) reads `overwrite` strictly (`true` or `false` only, otherwise refused), adds an allow-list `ExporterSettings.SETTINGS` (`format`, `overwrite`, `includeTypes`, `excludeTypes`, `includeRecords`; anything else refused with `Unknown export setting '<name>'. Did you mean '<closest>'?`), makes `file`, `f` and `d` command-line only, makes `graphml` and `graphson` refuse the three record filters, names `overwrite` in the existing-file refusal, parses the command line as `-o` (flag) and `-name value` pairs (a trailing `-o` is no longer dropped; since `2a5faf0c3a` a recognized option in a value position fails with `Missing value for -<name>`), and removes the unused `options` map and the reflective `setOverwrite(false)` of the statement.

Two questions, one run:

1. Does the head do what it says: a second export to an existing file keeps the file for every spelling of `overwrite = false`, rewrites it for `overwrite = true`, refuses what it does not know, and still exports with the documented settings?
2. Does it break the callers that exist today (the allow-list refuses every name it does not list)?

Commit measured: **head `2a5faf0c3a` = `2a5faf0c3a6ddb7c350da2ef66a9f10d06c273fc`** (read from `gh api repos/ArcadeData/arcadedb/pulls/11524 --jq .head.sha` on 2026-11-12 before the lines were queued; branch `fix/11523-export-overwrite-false` of ArcadeData/arcadedb; the first read of this study was `340f8d4a24`, lvca pushed `2a5faf0c3a` while the study was being written: command-line parsing only). Base: **`7008b6663e` = `7008b6663ea0e96ece481b4d6865f88876be10f8`**, the base of the PR on main (the same tree without the PR, the control). Both are 26.12.1-SNAPSHOT CI builds of `build-engine-jars.yml`. The shas live in `common.sh` and `PINS`; if lvca pushes again: `bash set_head.sh FULL_HEAD_SHA [FULL_BASE_SHA]` in this folder moves both, then delete the `.stale` marker and re-run the jars line.

## Pass rule (fixed before any run)

On the head, JDK 25 and JDK 21, 2 fresh JVMs each (4 runs), with the base as control on the same:

- **S** (the claims of the PR): every case E01 to E14 and N01 to N12 below passes in every run of the head.
- **C** (compatibility of the Java API as the Python bindings call it): every case A01 to A06 passes in every run of the head.
- **Controls on the base** (the parent of the PR), in every run: E01 refused and the file unchanged, E02 rewrites, **E04 (`overwrite = false`) rewrites** (the original defect of #11523 is seen by this harness), N01, N07, N09 and A03 export. If one control fails the result is HARNESS-FAIL, not a verdict on the PR.
- Verdict: HARNESS-FAIL (a run is missing or incomplete, the case set is not the rule's, a control failed) | S-FAIL | S-PASS-C-FAIL | S-PASS-C-PASS. `S-PASS-C-PASS` is the only verdict that allows "OK to merge" in the comment; `S-PASS-C-FAIL` is "Not yet" with the failed C case as the reason; each case is pass or fail by `summarize.py`, never by eye.

Definitions. `refused` = the statement answered an error. `unchanged` = the file has the same size and sha256 before and after the second export. `rewritten` = not unchanged and the file now holds Dee (the fourth Doc, inserted between the two exports). Fixture per case (a fresh database): Doc (Ann, Bob, Cid), Other (Xia, Yan), vertex type Person (Vic, Wes). Existing-file cases: a first export without WITH writes `exports/x-N.jsonl.tgz` (all seven names), Dee is inserted, the statement under test is the second export; the file is read before and after whatever the answer was. New-path cases: one export to a path that does not exist. The names a file holds are read from its gunzipped content as JSON strings.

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

Controls on the base (every JVM): E01-no-with refused_kept; E02-ow-true rewritten; E04-ow-false rewritten; N01-ow-false-new ok_names (Ann|Bob|Cid|Xia|Yan|Vic|Wes); N07-graphml-control ok_exists; N09-graphson-control ok_exists; A03-api-no-settings ok_names (Ann|Bob|Cid|Xia|Yan|Vic|Wes).

Spellings of `overwrite = false` (E04 to E07): unquoted, back-ticked, quoted value `'false'`, upper-case value `FALSE` (a SQL boolean literal, as in the PR's own test). For those four the rule is `unchanged`, whether the answer is an error or ok: the coordinator's routine says "refused or kept". The did-you-mean predictions were computed with the PR's algorithm before the run (Levenshtein, case-insensitive, closest within half the name's length): `overwite` gives `overwrite`, `exludeTypes` gives `excludeTypes`, `bogusSetting`, `o`, `file`, `f`, `d` and `verboseLevel` give no hint (`Supported settings: [...]`).

Not tested (say so in the comment): the command line (`java ... com.arcadedb.integration.exporter.Exporter -d <db> -f <file> -format jsonl -o`, `-f -o`, `-overwrite yes`, a trailing `-o`, a file named `-backup.jsonl.tgz`): the probe drives the SQL statement and the Java API only; the PR's own tests cover `parseParameters` directly. It would take a database on disk that is closed first (the command-line exporter opens and closes it itself), `new Exporter(String[] args)` per case with a fresh working directory, and the same before and after reads; about eight cases. Also not tested: the native image, the HTTP/server routes, Studio, a database with timeseries types, concurrent exports, the `exports/` default name with no URL, formats other than `jsonl`, `graphml`, `graphson`.

## Reading of the diff and the callers (head `2a5faf0c3a`, read 2026-11-12)

What changed in the public surface: `ExporterSettings.parseParameter(String, String)` returns `void` (it returned `int`); the `options` map is gone; `ExporterSettings.SETTINGS` is new; `Exporter.setSettings(Map)` now throws `IllegalArgumentException` for a name not in `SETTINGS`; `AbstractExporterFormat.supportsRecordFilters()` is new (false unless overridden, true for `jsonl`), so a third-party format would refuse the three filters; `StringUtils.closestMatch` and `editDistance` moved from `ImporterSettings`.

Callers of the exporter settings, on main (`git grep` of the read-only clone `~/build-scratch/adb-pr11521` at `7008b6663e`, plus the two local Python-binding clones), and which break on the allow-list:

| caller | what it sets | on the head |
|---|---|---|
| SQL `EXPORT DATABASE` (`ExportDatabaseStatement`, reached by every client that can run SQL: HTTP, the wire protocols, the console, Studio) | `WITH` keys through `Exporter.setSettings(Map)` | only a key outside `format`, `overwrite`, `includeTypes`, `excludeTypes`, `includeRecords` is refused: it was silently ignored before |
| `Exporter.main` / `new Exporter(String[] args)` (command line) | `-name value` pairs and `-o` | refuses an unknown name, `-overwrite` with a non-boolean, a trailing name without a value, an argument not starting with `-`, and since `2a5faf0c3a` a recognized option in a value position; a trailing `-o` now works. No script in the repo (`*.sh`, `*.bat`, `*.yml`) calls it |
| Python bindings, `arcadedb-embedded-python` (`bindings/python/src/arcadedb_embedded/exporter.py`) | `Exporter(db, file)`, `setFormat`, `setOverwrite`, `setSettings({includeTypes, excludeTypes, **verboseLevel**})`; `verbose` defaults to 1, so `verboseLevel` is sent on every call | **breaks**: `verboseLevel` is not in `SETTINGS` (`Unknown export setting 'verboseLevel'`); before it fell into the ignored `options` map |
| Python bindings, `arcadedb-python` (`src/arcadedb/exporter.py:102`; the native path `_native/extras.py:973` sends the same settings dict as JSON to the native library) | the same | **breaks** the same way (native path: same dict, not run here) |
| scheduled and on-demand backups (`BackupCoordinator`, `AutoBackup*`, `BACKUP DATABASE`) | use `Backup`, not `Exporter` | unaffected |
| our `repros/export-import-20261111` study (`run.py`, SQL path) | `EXPORT DATABASE file://name` with no WITH | unaffected |
| tests on main (at least 30 files under `integration`, `engine`, `gremlin`, `ha-raft`) | mostly `EXPORT DATABASE file://...` with no WITH or with `format`/`overwrite = true` | not run here; the PR says the exporter and importer packages, the statement and parser tests, the gremlin round trip and the census tests are green |
| `grpc-client` `RemoteGrpcServer.setOverwrite` | a gRPC request builder, not the exporter (not read further) | unrelated |

Documented SQL: the reference (`arcadedb-docs`, `src/main/asciidoc/reference/sql/sql-database-admin.adoc`, a sparse clone of `main` at `5bd07f7` of 2026-11-11 in `~/build-scratch/arcadedb-docs-ro`) documents `format` and `overwrite` as the `WITH` settings; its examples are `EXPORT DATABASE file://Movies.graphson.tgz WITH format = 'graphson', overwrite = true` and `EXPORT DATABASE WITH overwrite = true`, both accepted by the allow-list. `includeTypes`, `excludeTypes` and `includeRecords` appear in a note about link fidelity and are on the allow-list. No documented example uses a refused setting. The docs do not mention that `graphml` and `graphson` now refuse the three filters, and say nothing of the refusal text (a docs change the PR does not carry).

Risks to existing users, from the reading: (1) the Python bindings above (the default call of `export_database` breaks); (2) any script that put a typo or a bindings-style extra such as `verboseLevel` in a `WITH` clause or `setSettings` map now fails where it used to succeed (intended); (3) `parseParameter` changed its return type (binary incompatible for compiled external callers; none in tree); (4) the strict `overwrite` parse refuses `1`, `'yes'`, `0` where they were all `true` before (they all overwrote).

## Files

| file | what |
|---|---|
| `ExportProbe.java` | the probe: 32 cases (E01 to E14 and N01 to N12 through `EXPORT DATABASE`, A01 to A06 through the Java API); adapted from `repros/import-quoted-settings-20261112/ExportProbe.java`, which is untouched |
| `common.sh`, `jars_ci.sh`, `smoke.sh`, `run.sh`, `set_head.sh` | shas and helpers, CI jars of the two commits (copy of the pr11441 approach), smoke (compile, cases E02 and A03 on head JDK 25, base JDK 25, head JDK 21), the run, the one-command re-pin |
| `summarize.py` | `smoke DIR`, `run RAW --write RESULTS.md`, `rules`: every answer from the `.cases` files, the rule above applied by script; exit 0 unless HARNESS-FAIL (2) |
| `PINS` | queue pins: PR 11524 open at the head, #11523 open |
| `DRAFT-COMMENT.md` | the pre-verification comment for PR 11524, `{{placeholders}}` for results only (nothing is posted) |

Outputs: `raw/` (`env.txt`, `<arm>-jdk<N>-jvm<k>.cases|out|err`, `progress.txt`), `RESULTS.md`, `smoke/`, `jars.out`. Scratch (databases, classes): `~/build-scratch/export-overwrite-pr11524`.

## Queue lines (MEASURE-QUEUE.txt, in this order, all `MEASURE 0`, cores 14,15, one line at a time)

1. `pr11524-jars` (NEED_GB 1): CI jars of the head and the base into `~/build-scratch/jars-<sha10>`.
2. `pr11524-smoke` (NEED_GB 2): compile and the two cases; writes `~/build-scratch/export-overwrite-pr11524/smoke.OK`.
3. `pr11524-run` (NEED_GB 2): `run.sh`; exits 3 while `smoke.OK` is missing; writes `RESULTS.md`.

Placed directly under the last `pr11441-*` line and above the first `after=timed-deciding` line (a gated line holds back everything below it). Nothing in these lines posts anywhere.

## Exact commands (what the queue runs; never from a session shell)

```
bash REPRO/jars_ci.sh > REPRO/jars.out 2>&1
bash REPRO/smoke.sh > REPRO/smoke.out 2>&1
bash REPRO/run.sh > REPRO/run.out 2>&1                 # CPUS=14,15 JVMS=2 by default
```

with `REPRO=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/export-overwrite-pr11524-20261112`. Afterwards (the run writes it too): `uv run --no-project --python 3.12 python summarize.py run raw --write RESULTS.md`.

## Expected time (estimates, not measured)

jars: two CI builds staggered by 150 s, cap 45 minutes each (the pr11441 jars line and its smoke took under 8 minutes on 2026-11-12: its log was created at 04:46:59 KST and the run of the same study started at 04:54:56), smoke about 2 minutes, run: 8 JVMs of 32 cases (a fresh database per case, a second export, the graph formats load the gremlin classes once per JVM), about 1 to 2 minutes per JVM, so about 8 to 16 minutes. About 12 to 20 minutes of lane time after the jars, up to 50 minutes more for the jars.

## Not compiled by the writing session

The laptop guard keeps `javac` out of a shell, so `ExportProbe.java` was parsed with tree-sitter-java (0 syntax errors) and its engine and exporter calls were checked against `Database`, `BasicDatabase`, `DatabaseFactory`, `ResultSet`, `Result`, `Constants` and `Exporter` on main, but never compiled. A compile error shows as `pr11524-smoke` failing in its first minute: fix the source, delete `~/build-scratch/measure-queue/pr11524-smoke.fail`, and the run line stays refused until `smoke.OK` exists. The Python and the shell were checked with `compile()`, pyflakes, `bash -n`; the summarizer was run on synthetic `.cases` files for S-PASS-C-PASS, S-PASS-C-FAIL and a base without the defect (HARNESS-FAIL).

**Head history (2026-11-12):** 340f8d4a24 (first read), ced88da027 (command-line parsing: a recognized option in a value position fails with `Missing value for -<name>`), 2a5faf0c3a (lvca, after my heads-up from reading that both Python bindings send `verboseLevel`: it is now in `ExporterSettings.SETTINGS` and applies, integer 0 to 3 only; `includeTypes`/`excludeTypes` with graphml or graphson are refused). The runs measure 2a5faf0c3a; the pass rule above is unchanged and was written before any run: case A01 (the bindings' default call with `verboseLevel`) is now expected to pass on the head.
