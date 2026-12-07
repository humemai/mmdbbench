# verify-10863-20261101

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; correctness check: the verdict does not depend on JVM flags.

Verification of ArcadeData/arcadedb#10863 (openCypher: multi-label indexes, `WITH` filter properties, dimension-less vector index, `'standard'` analyzer; follow-up of #10678), closed by lvca's PR #10916 (squash merge `b0d8940567`, 2026-10-29 13:12:56Z). Our verification was promised on OPEN-ITEMS row 77 and never posted (checked 2026-11-01: no comment by tae898 on #10863 or #10916; robfrank's closing comment is the only human one). Nothing has been posted from here.

## What the fix claims (PR body ledger)

1. Several labels (`FOR (n:A|B)`): NOT fixed here, split to #10914 (since merged by #10994).
2. `CREATE VECTOR INDEX ... WITH [n.a, n.b]`: accepted, builds the same index (node and relationship patterns); `SEARCH ... WHERE` filters on any property with or without the declaration.
3. Vector index without `vector.dimensions`: the dimension is the length of the first vector the property already holds (non-vectors skipped, other-length vectors left out as with a named dimension); SHOW INDEXES lists it, so its statement recreates the index; a label holding no vector is still refused with a message naming that. The schema-before-data case is split to #10915 (since merged by #10992).
4. `fulltext.analyzer: 'standard'`: maps to the new `StandardEnglishStopWordsAnalyzer` (tokenizer, lower-case, English stop words, no stemming); SHOW INDEXES lists it back as `'standard'`.

## What is checked (`Verify10863.java`, IDs as in comment.md)

| id | check |
|---|---|
| W1-W3 | node index `WITH [n.lang, n.year]` accepted, index on `e` only, dimension 2; `SEARCH ... WHERE lang = 'en'` returns `[a, c]`, `year > 2020 LIMIT 1` returns `[b]` |
| W4 | control, independent of the fix: `SEARCH ... WHERE` on an index declared without `WITH` returns `[a, c]` (must pass on the parent too) |
| W5 | relationship index `WITH [r.kind]` accepted, `REL` carries it |
| D1-D3 | no OPTIONS: dimension 3 from the data, COSINE; `queryNodes` finds the nearest; SHOW INDEXES statement names `vector.dimensions: 3` and round-trips |
| D4 | scalar, string, list of strings, empty list before the first vector are skipped (dimension 4) |
| D5 | OPTIONS (similarity euclidean) without dimensions: dimension 2, EUCLIDEAN |
| D6 | mixed lengths: first vector decides (3), the 2-d record is left out |
| N1 | label with no vector: refused naming `vector.dimensions` and `no vector`, no index and no property left behind (parent, merge). On main #10992 creates the index unsized: reported as a NOTE, not a check |
| A1-A3 | `'standard'` accepted and listed back; `the` dropped by it, kept by the default analyzer; the listed statement runs as is |
| D7 | NOTE only: parent type with the vector held by a subtype (the PR says the scan is polymorphic) |

## Expected result if the fix works

- merge (`b0d8940567`) and main (`bc35db341d`): every check `ok` on JDK 21 and 25 (N1 on main is a NOTE).
- parent (`2dca48e54d`): W4 `ok` (control), every other check FAIL, each with the engine's refusal printed (`WITH [...] ... is not supported`, `needs the number of dimensions`, `fulltext.analyzer` unsupported).
- make_comment.py exits 2 and writes `comment.unexpected.md` if merge or main has a FAIL, or the parent's W4 fails; that is a finding, not a comment to post.

## Commits (ArcadeData/arcadedb, `shas.sh`)

- parent `2dca48e54d15a5aced01ebb2be32adb706f21e2a` (first parent of the squash merge; the PR's own base was `cb43e8dac8`)
- merge `b0d894056755380867a0ef0c580b36d20e59c7b7`
- main `bc35db341dbcb27b959d8143437cf6957c06f29d` (2026-11-01 10:47Z). Later commits touching the same code: #10992 (`670eafefd1`, CypherIndexOptions, schema before data), #10994 (`3bbb4e5abc`, several labels), #11039 (`e5b00e907d`, CI fix). They add behaviour; none reverts #10916, but N1 differs on main.

## How to run

1. `bash jars.sh > ~/build-scratch/verify-10863-20261101/jars.out 2>&1` (create the folder first). Dispatches three `build-engine-jars.yml` runs on GitHub (no laptop cores, up to 45 min each, staggered); reuses `~/build-scratch/jars-<sha10>` when present. None of the three exists today.
2. `bash run.sh parent|merge|main` (MEASURE-QUEUE lines in the hand-back): javac and java in `eclipse-temurin:{21,25}-jdk`, cores 8-11 (`CPUS=` overrides), `-m 2g`, `-Xmx1g`; output `~/build-scratch/verify-10863-20261101/ROLE-SHA10-jdkN.{log,txt}`.
3. `uv run --no-project python -I make_comment.py` writes `comment.md`; post it on #10863 (closed issue) naming both SHAs, or on #10916.

Not yet compiled or run (no javac allowed when this was written): the first queue line is also the compile check; a compile error shows as `empty run` with the javac output in the log, and costs seconds.
