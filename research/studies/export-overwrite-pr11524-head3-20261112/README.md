# Re-verification of ArcadeData/arcadedb PR 11524 at its third head (lvca, fixes #11523), 2026-11-12

REMOVE WHEN: the verdict of this re-verification is posted on PR 11524 (or the PR is merged or closed) and the three study folders `repros/export-overwrite-pr11524-20261112/`, `-head2-20261112/` and this one are marked finished (then `rm -rf ~/build-scratch/export-overwrite-pr11524-head3`; the jars stay for other studies). This folder is a sibling of the first two studies, never an edit of them: both are finished and untouched.

Written and committed BEFORE any job of this study ran: at the time of writing there is no `raw/`, no `smoke/`, no `RESULTS.md`, no `jars-446b031c85` in `~/build-scratch`, no `smoke.OK` in the scratch dir `~/build-scratch/export-overwrite-pr11524-head3`, and no queue line of this study had been added (2026-11-12 11:18 KST, `date` of the writing session; the commit of this folder and the queue lines come after this text).

## Why a third study

Study 1 (`repros/export-overwrite-pr11524-20261112/`) measured head `2a5faf0c3a`: `S-PASS-C-PASS`. Study 2 (`repros/export-overwrite-pr11524-head2-20261112/`, RESULTS.md there) measured head `efcc70af2b`: `S-PASS-C-PASS-L-PASS` (all 26 S, 6 C and 15 L cases pass on JDK 25 and 21, 2 fresh JVMs each, the base predictions as predicted); that verdict, "OK to merge" naming `efcc70af2b`, was posted on the PR (2026-11-12T00:26Z). lvca then pushed two more commits, so the PR is no longer the commit that was verified:

| commit | pushed (UTC) | what it changes | files |
|---|---|---|---|
| `40e4b717a4` | 2026-11-12 02:09:49 | "a jsonl export selects lightweight edges by their own type, like regular edges": the walk that finds lightweight edges now covers every vertex type (it ran over the SELECTED vertex types only) and keeps an edge when its own type is among the selected edge types; the walk is skipped when no edge type is selected | `JsonlExporterFormat.java` +18 -8 |
| `446b031c85` | 2026-11-12 02:10:41 | "an empty export filter list is refused instead of exporting nothing": `parseList(name, value)` throws `Invalid value '<value>' for -<name>: the list is empty` when no entry is left after trimming and dropping empty ones | `ExporterSettings.java` +8 -5, `Issue11523ExportOverwriteSettingTest.java` +46 |

Head now: **`446b031c85` = `446b031c85848b4e7f997b2f0f8c8e5adb45186e`** (read from `gh api repos/ArcadeData/arcadedb/pulls/11524 --jq .head.sha` on 2026-11-12 11:11 KST and again when the folder was re-pinned, PR open; `compare efcc70af2b...446b031c85` is `ahead` by 2 commits and 3 files, nothing merged from main). Base (control), unchanged: **`7008b6663e` = `7008b6663ea0e96ece481b4d6865f88876be10f8`**, the merge base of the head (`compare 7008b6663e...446b031c85`: merge base `7008b6663e`, behind 0); its jars are in `~/build-scratch/jars-7008b6663e`. Both are 26.12.1-SNAPSHOT CI builds of `build-engine-jars.yml`. The shas live in `common.sh` and `PINS` (re-pinned with `set_head.sh`, not by hand); if lvca pushes again: `bash set_head.sh FULL_HEAD_SHA` here, then delete the `pr11524h3-*` markers and the `smoke.OK` of the scratch dir.

What lvca said, the words the new cases are written from:

1. (2026-11-12T02:09:57Z, reply to the inline review thread at `JsonlExporterFormat.java:184`, CodeRabbit's finding that `includeTypes = 'Follows'` alone exported no lightweight edge): "Valid, fixed in 40e4b717a4. The lightweight-edge walk now covers every vertex type and selects edges by the filtered edge-type set, the same rule `exportEdges` applies to regular edges. So `includeTypes = 'Follows'` alone exports its lightweight edges, and excluding the vertex type keeps them. The walk is skipped entirely when no edge type is selected, which saves a full pass over the vertices for, e.g., `includeTypes = 'Person'`." And: "`jsonl` always applied these filters. `supportsRecordFilters()` only makes `graphml`/`graphson` refuse them, so the gap predates this PR".
2. (02:10:44Z, in answer to my note on PR 11524 that `includeTypes = ''` exported zero records and said OK): "`includeTypes`/`excludeTypes`/`includeRecords` with no entry at all (`''`, `' , '`, `','`) are refused with "Invalid value '...' for -<name>: the list is empty", since as an include filter it would export nothing and answer OK. No follow-up needed on your side."

The rule on the head, read from the diff (`JsonlExporterFormat.exportDatabase`, `exportEdges`, `exportLightweightEdges`): `edgeTypes` are the edge types that pass `includeTypes` and `excludeTypes` on their own name. Regular edges are exported from those types' own buckets (unchanged). Lightweight edges (an entry in the edge lists of the two vertices, no record) are found by walking EVERY vertex type, outgoing direction only, and an edge is exported when it is a lightweight edge and its own type is in `edgeTypes`; the owner's vertex type does not matter. With no selected edge type the walk is skipped. `includeRecords` is not touched by the commit: in the walk it is read against the id of the SOURCE vertex (a lightweight edge has no id of its own), for regular edges against the edge's id. Two consequences I will report and not call failures: `excludeTypes = 'Person'` exports every edge, including the ones whose source is an excluded Person vertex, and `includeTypes = 'Person,Follows'` exports every Follows edge, including the one a Doc vertex owns and whose two ends are both outside the file (regular edges always behaved that way); an include list that names only vertex types exports no edge at all. I do not import such a file here.

How the engine creates lightweight and regular edges (read at `7008b6663e`, `EdgeType.isLightweight`, `GraphEngine.newEdge`, `CreateEdgeTypeStatement`): the shape is a property of the edge TYPE. `CREATE EDGE TYPE Follows LIGHTWEIGHT` (or `buildEdgeType().withLightweight(true)`) makes every edge of that type an entry in the two vertices' edge lists with no record and no properties (an edge with properties on such a type is refused); a regular type (`CREATE EDGE TYPE Rated`) creates an edge record, with or without properties. The deprecated per-call `Vertex.newLightEdge` can still create a lightweight edge in a type that does not declare LIGHTWEIGHT; not tested here.

The questions of this study:

1. Is everything study 2 showed on `efcc70af2b` still true on `446b031c85`? (Re-run every case E, N, A and L01 to L15 with the same rules, same base.)
2. Is a list with no entry refused as lvca says, for the three settings (L16 to L20)?
3. Is a lightweight edge selected by its own type like a regular edge, with the vertex types kept or dropped by the filters (G01 to G14, a graph fixture)?

## Pass rule (fixed before any run)

On the head, JDK 25 and JDK 21, 2 fresh JVMs each (4 runs), with the base as control on the same:

- **S** (the claims of the PR, unchanged from studies 1 and 2): every case E01 to E14 and N01 to N12 passes in every run of the head.
- **C** (compatibility of the Java API as the Python bindings call it, unchanged): every case A01 to A06 passes in every run of the head.
- **L** (filter lists and setting names, study 2's L01 to L15 unchanged, plus L16 to L20 for the empty lists): every case passes in every run of the head. L16 (`includeTypes = ''`), L17 (`' , '`) and L19 (`excludeTypes = ''`) were the information cases I02, I03 and I05 of study 2: lvca's words above make them claims, so they gate now. L18 (`includeTypes = ','`) and L20 (`includeRecords = ' , '`) are new and follow from the same words.
- **G** (new: the claims of commit `40e4b717a4`, on the graph fixture below): every case G01 to G14 passes in every run of the head.
- **I** (information only): cases I01, I04 and I06 are compared with the expectation written below, MATCH or DIFFERS. They never gate a verdict; a DIFFERS is reported as an observation with the answer, and is not a claim of lvca's.
- **Controls on the base** (unchanged, every run, plus one): E01 refused and the file unchanged, E02 rewrites, **E04 (`overwrite = false`) rewrites**, N01, N07, N09 and A03 export, and **G01 (no filter, graph fixture) exports the four vertices, 4 Follows and 3 Rated edges** (the graph fixture works on the base). If one control fails the result is HARNESS-FAIL, not a verdict on the PR.
- **Base predictions** (never gating): for the L, G and I cases added since study 1 the base's behavior is predicted from the old code (`Set.of(value.split(","))`, a lightweight-edge walk over the selected vertex types only), and the base column of RESULTS.md says "as predicted" or "NOT as predicted". A prediction that does not hold is a finding about the description of the old behavior, never a HARNESS-FAIL.
- **Verdict**: `HARNESS-FAIL` (a run is missing or incomplete, the case set is not the rule's, a control failed) or `S-<PASS|FAIL>-C-<PASS|FAIL>-L-<PASS|FAIL>-G-<PASS|FAIL>`. **Only `S-PASS-C-PASS-L-PASS-G-PASS` allows "OK to merge" for head `446b031c85`.** Any `FAIL` is "Not yet" with the failed cases as the reason; a harness failure is no statement about the PR. Each case is pass or fail by `summarize.py`, never by eye.

Definitions (unchanged): `refused` = the statement answered an error. `unchanged` = the file has the same size and sha256 before and after the second export. `rewritten` = not unchanged and the file now holds Dee. Fixture of the S, C, L and I cases: a fresh database with document type Doc (Ann, Bob, Cid), document type Other (Xia, Yan), vertex type Person (Vic, Wes). **Graph fixture of the G cases and I06** (a fresh database per case; Doc is a VERTEX type here): vertex types Person (Vic, Wes) and Doc (Ann, Bob); edge type Follows, declared LIGHTWEIGHT, 4 edges: Vic to Wes, Wes to Vic, Vic to Ann (Person-owned) and Ann to Bob (Doc-owned); edge type Rated, regular, property `stars`, 3 edges: Vic to Wes (5), Wes to Ann (4), Ann to Vic (3). What a file holds is read from its gunzipped content: the names are those of Ann, Bob, Cid, Dee, Xia, Yan, Vic, Wes found as JSON strings, then, for every line whose `t` is `e`, the edge lines counted by their type (`c.t`) as `e:<type>=<count>`, joined with `|` (`none` = the file exists and holds neither). The statement's own `edges=` counter is printed beside as information. Existing-file cases: a first export without WITH writes `exports/x-N.jsonl.tgz`, Dee is inserted, the statement under test is the second export. New-path cases (all L, G and I): one export to a path that does not exist, except L13.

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
| L16-inc-empty-value | L | `includeTypes = ''` | refused (Invalid value '' for -includeTypes: the list is empty); no file |
| L17-inc-only-blanks-and-comma | L | `includeTypes = ' , '` | refused (the list is empty); no file |
| L18-inc-only-comma | L | `includeTypes = ','` | refused (the list is empty); no file |
| L19-exc-empty-value | L | `excludeTypes = ''` | refused (the list is empty); no file |
| L20-rec-only-blanks-and-comma | L | `includeRecords = ' , '` | refused (the list is empty); no file |
| G01-graph-nofilter | G | `(no WITH clause), graph fixture` | ok; all four vertices, Follows 4 and Rated 3 (the fixture works) |
| G02-inc-lightweight-type-alone | G | `includeTypes = 'Follows'` | ok; the 4 Follows edges and no vertex (selected by their own type) |
| G03-inc-regular-type-alone | G | `includeTypes = 'Rated'` | ok; the 3 Rated edges and no vertex |
| G04-inc-both-edge-types | G | `includeTypes = 'Follows,Rated'` | ok; Follows 4 and Rated 3, no vertex |
| G05-inc-person-only | G | `includeTypes = 'Person'` | ok; Vic and Wes, no edge (no edge type selected) |
| G06-inc-doc-only | G | `includeTypes = 'Doc'` | ok; Ann and Bob, no edge (Person-owned edges are not exported, nor any other) |
| G07-inc-person-and-follows | G | `includeTypes = 'Person,Follows'` | ok; Vic, Wes and all 4 Follows edges, also the one owned by a Doc vertex (selected by edge type, not by owner) |
| G08-inc-person-and-rated | G | `includeTypes = 'Person,Rated'` | ok; Vic, Wes and all 3 Rated edges (the regular edges, the same rule) |
| G09-exc-person | G | `excludeTypes = 'Person'` | ok; Ann, Bob and every edge: the vertex type excluded, the edges kept (lvca's own test: all edges) |
| G10-exc-doc | G | `excludeTypes = 'Doc'` | ok; Vic, Wes and every edge (also the Follows edge a Doc vertex owns) |
| G11-exc-lightweight-type | G | `excludeTypes = 'Follows'` | ok; every vertex and the 3 Rated edges |
| G12-exc-regular-type | G | `excludeTypes = 'Rated'` | ok; every vertex and the 4 Follows edges |
| G13-exc-both-edge-types | G | `excludeTypes = 'Follows,Rated'` | ok; every vertex, no edge |
| G14-inc-doc-and-follows | G | `includeTypes = 'Doc,Follows'` | ok; Ann, Bob and all 4 Follows edges, also the three Person-owned ones |
| I01-inc-value-lower | I | `includeTypes = 'doc'` | expected: ok; the file holds none of the names (type names are case-sensitive, the commits do not change the case) |
| I04-format-upper-value | I | `format = 'JSONL'` | expected: ok; all seven names (the format value is lower-cased) |
| I06-graph-rec-source-vertex | I | `includeRecords = '<rid of Vic>' (graph fixture)` | expected: ok; Vic and 2 Follows edges (a lightweight edge has no record id of its own: it is selected by the id of its SOURCE vertex; the 3 Rated edges, whose ids are not listed, are not exported) |

Controls on the base (every JVM): E01-no-with refused_kept; E02-ow-true rewritten; E04-ow-false rewritten; N01-ow-false-new ok_names (Ann|Bob|Cid|Xia|Yan|Vic|Wes); N07-graphml-control ok_exists; N09-graphson-control ok_exists; A03-api-no-settings ok_names (Ann|Bob|Cid|Xia|Yan|Vic|Wes); G01-graph-nofilter ok_names (Ann|Bob|Vic|Wes|e:Follows=4|e:Rated=3).

Predicted behavior of the BASE for the cases added since study 1 (never gating; generated from `BASE_PREDICT` in `summarize.py`):

| case | base predicted | refusal message carries |
|---|---|---|
| L16-inc-empty-value | ok; names none | - |
| L17-inc-only-blanks-and-comma | refused; no file | duplicate |
| L18-inc-only-comma | ok; names none | - |
| L19-exc-empty-value | ok; names Ann\|Bob\|Cid\|Xia\|Yan\|Vic\|Wes | - |
| L20-rec-only-blanks-and-comma | refused; no file | duplicate |
| G01-graph-nofilter | ok; names Ann\|Bob\|Vic\|Wes\|e:Follows=4\|e:Rated=3 | - |
| G02-inc-lightweight-type-alone | ok; names none | - |
| G03-inc-regular-type-alone | ok; names e:Rated=3 | - |
| G04-inc-both-edge-types | ok; names e:Rated=3 | - |
| G05-inc-person-only | ok; names Vic\|Wes | - |
| G06-inc-doc-only | ok; names Ann\|Bob | - |
| G07-inc-person-and-follows | ok; names Vic\|Wes\|e:Follows=3 | - |
| G08-inc-person-and-rated | ok; names Vic\|Wes\|e:Rated=3 | - |
| G09-exc-person | ok; names Ann\|Bob\|e:Follows=1\|e:Rated=3 | - |
| G10-exc-doc | ok; names Vic\|Wes\|e:Follows=3\|e:Rated=3 | - |
| G11-exc-lightweight-type | ok; names Ann\|Bob\|Vic\|Wes\|e:Rated=3 | - |
| G12-exc-regular-type | ok; names Ann\|Bob\|Vic\|Wes\|e:Follows=4 | - |
| G13-exc-both-edge-types | ok; names Ann\|Bob\|Vic\|Wes | - |
| G14-inc-doc-and-follows | ok; names Ann\|Bob\|e:Follows=1 | - |
| I01-inc-value-lower | ok; names none | - |
| I04-format-upper-value | ok; names Ann\|Bob\|Cid\|Xia\|Yan\|Vic\|Wes | - |
| I06-graph-rec-source-vertex | ok; names Vic\|e:Follows=2 | - |

Reasons: `Set.of` throws on a repeated element, keeps the blank after a comma as part of the name and ignores nothing, so an empty or blank-only list is an include set that matches no type (`''`, `','`) or a repeated element (`' , '` is two blanks, which `Set.of` refuses as a duplicate); a lowercase setting name was stored in a map nothing read. For lightweight edges the old walk read the selected vertex types only and then applied the include and exclude sets to the edge's own type, so an edge was exported only when a vertex type that owns it was selected AND its own type passed: `includeTypes = 'Follows'` selects no vertex type (nothing walked, no edge), `'Person,Follows'` walks Person only (3 of the 4 Follows edges; the one Doc owns is lost), `excludeTypes = 'Person'` walks Doc only (1 of 4), `excludeTypes = 'Doc'` walks Person only (3 of 4); regular edges never depended on the owner.

What I expect to see (a prediction, not a result): the head passes S, C, L and G on both JDKs, in both JVMs, and the base shows the old behavior for L16 to L20 (L16, L18 an OK with no record, L19 everything, L17 and L20 a duplicate refusal) and for G02, G04, G07, G09, G10 and G14 (edges lost); G01, G03, G05, G06, G08, G11, G12 and G13 are the same on both arms (G01 is the control). For the information cases: I01 `includeTypes = 'doc'` exports nothing (type names are case-sensitive), I04 `format = 'JSONL'` exports everything, I06 `includeRecords = '<rid of Vic>'` exports Vic and the 2 Follows edges Vic owns and none of the Rated edges (a lightweight edge is selected by its source vertex's id), on both arms. If I06 shows the 2 edges I report it as an observation and offer the question to lvca (a lightweight edge cannot be named in `includeRecords`; its source vertex decides), never as a failure of his claims.

## What this study does not test

Unchanged from studies 1 and 2: the command line (`Exporter -d <db> -f <file> -format jsonl -o`, a trailing `-o`, the empty-list refusal there is covered by lvca's own test, not by mine), the native image, the HTTP and wire routes, Studio, timeseries types, concurrent exports, formats other than `jsonl`, `graphml` and `graphson`. New: importing a file whose edges have endpoints outside it (`excludeTypes = 'Person'`, `includeTypes = 'Person,Follows'`), the deprecated per-call lightweight edge in a type that does not declare LIGHTWEIGHT, unidirectional and unique edge types, edge subtypes (a list names a type, not its subtypes, on both arms), `includeRecords` with edge ids, and the CI state of the head.

## Files

| file | what |
|---|---|
| `ExportProbe.java` | the probe: 69 cases, the 49 of study 2 that stay unchanged (E, N, A, L01 to L15, I01, I04) plus L16 to L20, G01 to G14 and I06 (the ids are the same set, in the same order, as the `RULES` of `summarize.py`, checked by script) |
| `common.sh`, `jars_ci.sh`, `smoke.sh`, `run.sh`, `set_head.sh` | copies of study 2 with the head re-pinned by `set_head.sh`, the scratch dir `W` separate (`~/build-scratch/export-overwrite-pr11524-head3`, so no earlier `smoke.OK` releases this run), the smoke running four cases (E02, A03, L09 and the graph case G07, whose edge counts it checks) |
| `summarize.py` | `smoke DIR`, `run RAW --write RESULTS.md`, `rules`: groups S, C, L, G, I, the controls and the base predictions applied by script |
| `PINS` | queue pins: PR 11524 open at `446b031c85`, #11523 open |

Outputs: `raw/` (`env.txt`, `<arm>-jdk<N>-jvm<k>.cases|out|err`, `progress.txt`), `RESULTS.md`, `smoke/`, `jars.out`. Nothing here posts.

## Queue lines (MEASURE-QUEUE.txt, in this order, all `MEASURE 0`, cores 14,15, one line at a time)

1. `pr11524h3-jars` (NEED_GB 1): CI jars of the head into `~/build-scratch/jars-446b031c85` (the base library is already there, the script skips it after its 150 s stagger).
2. `pr11524h3-smoke` (NEED_GB 2): compile and the four cases; writes `~/build-scratch/export-overwrite-pr11524-head3/smoke.OK`.
3. `pr11524h3-run` (NEED_GB 2): `run.sh`; exits 3 while `smoke.OK` is missing; writes `RESULTS.md`.

Placed directly under `pr11524h2-run` and above the first `after=timed-deciding` line (a gated line holds back everything below it).

## Exact commands (what the queue runs; never from a session shell)

```
bash REPRO/jars_ci.sh > REPRO/jars.out 2>&1
bash REPRO/smoke.sh > REPRO/smoke.out 2>&1
bash REPRO/run.sh > REPRO/run.out 2>&1                 # CPUS=14,15 JVMS=2 by default
```

with `REPRO=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/export-overwrite-pr11524-head3-20261112`. Afterwards (the run writes it too): `uv run --no-project --python 3.12 python summarize.py run raw --write RESULTS.md`.

## Expected time (estimates for this study; study 2's lines are the measured basis)

From `~/build-scratch/measure-queue.out` of study 2 (2026-11-12 KST): queued 09:12, picked up 09:19:49 (the runner waits on its `after=timed-deciding` gate and re-checks every 10 minutes); `pr11524h2-jars` 09:19:49 to 09:25:08 (5 minutes: one CI build), `pr11524h2-smoke` 09:25:09 to 09:25:17 (8 s), `pr11524h2-run` 09:25:18 to 09:26:13 (55 s for 52 cases in 8 JVMs). This study has 69 cases: ESTIMATE (not measured) pickup within 10 minutes of queueing, jars about 5 minutes (up to 48 in the worst case), smoke under 1 minute, run about 1.5 minutes, so about 8 minutes of lane time after pickup.

## Checks done by the writing session (before the queue lines)

`bash -n` on the five scripts; `compile(src, name, "exec")` and `pyflakes` on `summarize.py`; `ExportProbe.java` parsed with tree-sitter-java (0 syntax errors; the laptop guard keeps `javac` out of a session shell, so the first compile is the first seconds of `pr11524h3-smoke`: a compile error shows there, fix the source, delete `~/build-scratch/measure-queue/pr11524h3-smoke.fail`, and the run line stays refused until `smoke.OK` exists; the calls the new code uses, `JSONObject(String)`, `getString(name, default)`, `getJSONObject(name)`, exist in the engine at `7008b6663e`); the 69 case ids of the Java file equal the 69 rules of the script, in the same order; the summarizer was run on six synthetic sets of `.cases` files and one synthetic smoke dir (all as expected: `S-PASS-C-PASS-L-PASS-G-PASS`; one G case failing on one JVM gives `...-G-FAIL`; one L case failing gives `...-L-FAIL`; a failed G01 control on the base gives `HARNESS-FAIL`; a DIFFERS in an I case and a base that does not behave as predicted do not change the verdict; the smoke check of the graph fixture passes). The smoke could not be run by the session: the head's jars do not exist before the CI build, and a session shell may not start `java`.

**Head history (2026-11-12):** 340f8d4a24, ced88da027, 2a5faf0c3a (study 1, "OK to merge"), efcc70af2b (study 2, "OK to merge"), 446b031c85 (this study).
