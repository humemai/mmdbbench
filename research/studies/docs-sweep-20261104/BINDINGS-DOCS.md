<!-- REMOVE WHEN: the merge batch for ArcadeData/arcadedb-python has landed with these docs applied (OPEN-ITEMS 114), or the 2026-11-10 freeze passes. Written 2026-11-04 by the docs sweep agent; report only, nothing pushed or commented. -->
# arcadedb-python docs audit, 2026-11-04

Read against `origin/main` 3dfdf68 (after #248) and the open PR heads listed below (fetched 2026-11-04). Verdicts from DECISIONS #238 (with addenda to 13:52 KST), #239, #240 and OPEN-ITEMS 114. All open PRs are by tae898. Line numbers of `main` files are for 3dfdf68, of PR files for the head shown. No tests, builds or examples were run: the patches were checked with `git apply`, `compile()` and pyflakes only.

## 1. Open PRs: docs the verdict requires

Rule used: memory best-practices-apply-repo-wide (reminder 2026-11-04) and #239: a SHIP or adopted default carries docs, docstrings and examples in the same PR before merge; a PR pinned by another study gets them in a follow-up right after the merge.

| PR | Head | Verdict (DECISIONS) | Docs present (files) | Missing (file:line) | Action |
|---|---|---|---|---|---|
| 194 native save() conflict check | ea2b429 | reads SHIP, save ACCEPTABLE (correctness, no speed claim), merge in batch | none (PR touches `_native/database.py`, `_native/records.py` only) | `concurrency.adoc` (new subsection after line 89, plus line 80), `_native/records.py:302` `save()` docstring, `graph.py:126` JVM `Document.save()` docstring | Apply `DOCS-PR194.md` Edits 1 to 4 on the branch in the batch window, before merge. Still applicable, see 1a |
| 203 native find_nearest query as one float32 buffer | 02103b5 | SHIP | none (only `_native/schema_objects.py`) | `vectors.adoc:160`, `databases-and-queries.adoc:227-233`, `vector.py:601` and `:786`, `which-package.adoc:76` | By design a follow-up docs PR right after the merge (the #204 opt-in study pins this head). `DOCS-FOLLOWUP-203.md` still applicable, see 1b |
| 204 find_nearest `include_vector` | c91a828 | opt-in chosen by the user; opt-in study pre-registered, no verdict yet | `vectors.adoc` (signature at :160 and new "Hits without the vector" section), `vector.py` docstring for `include_vector` (both builds) | The measured figures (after the verdict, by script from its score file) | Wait for the verdict. It edits the same `vectors.adoc:160` sentence and the same `vector.py` Args as the 203 follow-up, so merge the follow-up first, then rebase 204 and resolve there |
| 216 JVM Vertex.new_edge on a stale vertex | e7ddf18 | parity fix, merges after #214 ab3 | `databases-and-queries.adoc` (paragraph after :247), `graph.py` `new_edge` docstring | none | none |
| 218 native insert_many tagged values | ab207e6 | parity only, no speed claim | none (PR touches `_native/database.py`) | One sentence in `bulk-loads.adoc` that both packages accept date-times, Decimals, bytes, numpy scalars and pandas NA/NaT on the bulk path and store what the JVM build stores (no page on main states the opposite, so nothing is stale) | Add the sentence on the branch before merge (parity fix, no figures) |
| 223 native to_json_list untagged + RID JSON fix | 7c17592 | SHIP | `databases-and-queries.adoc` (RID paragraph, exception for `to_json_list()`), `results.py` docstring | none | none |
| 224 native GraphBatch binary vectors | 8e04007 | SHIP | `vectors.adoc` (paragraph after :112 with the figures 0.517, 0.218, 0.271 and control 1.009, which match #238), `_native/extras.py` docstring | `vectors.adoc` after :112: the JVM build already sends equal-length float32 vectors of `create_vertices` as one binary matrix (`graph_batch.py:191`, `:246` on main), and OPEN-ITEMS 114 asks for this sentence ("on both builds") | Add one JVM sentence on the branch before merge. Do not claim the JVM JArray path of #221 (GRAY, not shipped) |
| 226 native transaction glue | 9212432 | SHIP (adopted) | none | none needed: no user-visible change, and no page on main mentions the crossing counts | none (optionally leave as is) |
| 230 native point-op glue | 2c1aa6a | SHIP (adopted) | none | none needed, same reason | none |
| 236 JVM insert_many GC pause (TA-2) | fdc16ea | SHIP, C on JVM (adopted) | `bulk-loads.adoc` (new section, `:description:`), `core.py` `insert_many` docstring; figures match #238 (0.860 [0.819, 0.903], 0.876 [0.861, 0.923]); native paragraph matches the closed #240 | none | Conflict with 244: both rewrite `bulk-loads.adoc:2` (`:description:`) and insert at :70. The second to merge needs a manual rebase that keeps both sentences in the description |
| 241 JVM async proxy cache | 02ae1f6 | no verdict | none | none known (internal) | Decide after its verdict |
| 242 native iter_json_batches streaming | 255a7b3 | SHIP (adopted), merge after #223 | `databases-and-queries.adoc` (new bullet after :241 with the figures 0.286, 0.010, 0.958), `results.py` docstring, `_native/database.py` `_iter_dict_batches` docstring | none in docs. The tests half of the #238 note (buffer-bound test that fails on main; the `_tagged` one-liner after #223) is not a docs item | After 223 merges, rebase: 223 edits `databases-and-queries.adoc:244` and 242 adds lines after :241 (adjacent hunks) |
| 244 JVM GraphBatch tagged shapes (TA-6) | 4d6c9c0 | SHIP (adopted), merge with its docs | `bulk-loads.adoc` (new section, table matches #238 figures), `graph_batch.py` docstring for `new_edges` | none | Head moved from the measured 690d014 to 4d6c9c0: the only change is the docs commit plus a docstring in `graph_batch.py` (checked with `git diff 690d014 origin/...`), so the measured code is unchanged. See the 236 conflict |
| 246 native save() merges only changed values (TA-5) | 324e41d | no verdict (study pending), stacked on 194 | none | If it ships: the cost paragraph of `DOCS-PR194.md` Edit 1 (1.241 and 1.426) is superseded by the 246 study; one sentence that a save that changes nothing still runs its UPDATE so update events fire (`records.py` comment on 246) | After the TA-5 verdict, regenerate the figures by script. Edits 1 to 4 of DOCS-PR194 stay true under 246 (checked in the 246 diff) |
| 232 native sparse columnar insert_many | f91cf14 | first run GRAY, ab2 queued, no non-speed reason | none | none until ab2: a GRAY ends with no adoption and no docs | none now |
| 234 native append_samples binary | 8c5f106 | no verdict | none | none known (no time series page on main) | Decide after its verdict |
| 233 JVM reader crossings | 3403dd2 | no verdict | none | none known (internal) | Decide after its verdict |
| 214 JVM read crossings (TA-3) | bfe397b | WEAK, ab3 queued | none | none known (internal) | Decide after ab3 |
| 221 JVM create_vertices JArray (draft) | 15a11ef | GRAY final, stays draft | none | none (no adoption) | none |
| 105 copyright line | 3c30d90 | chore | none | none | none |

### 1a. DOCS-PR194.md against head ea2b429

Still applicable; the branch head has not moved. Checked: `concurrency.adoc:80` ends with the text of Edit 2; the closing `----` of the `run_in_transaction` example is line 89 and `[[retry-loop]]` is line 91 (the note says 88 to 91, harmless); `records.py` `def save(self):` is line 302 followed by `db = self._db` (Edit 3 old text matches); `_save_update` is at 318, not 311 (the note's line only); `graph.py:126-130` `Document.save()` carries the Edit 4 `Raises:` text. The figures were regenerated from `ab4/score.out` here: save small 1.241 [1.239, 1.244], medium 1.426 [1.412, 1.437], 14 read figures from 0.991 to 1.004 of main. Not checked: that the JVM build raises `ConcurrentModificationException` from `Document.save()` (the note says it does; the note's checklist already asks to verify the JVM docstring line). The `.adoc` text has no em dash and no `pip install`.

### 1b. DOCS-FOLLOWUP-203.md against main

Still applicable. Anchors found on 3dfdf68: `vectors.adoc:160` (find_nearest paragraph), `databases-and-queries.adoc:227` heading and `:231-233` bullets (the float32 advice stays), `vector.py:601` and `:786` (`query_vector:` Args lines), `which-package.adoc:76` (vector-search row, figures labelled `26.11.1.dev0`). Two additions: (1) `vector.py` also gains `include_vector` Args text in 204, so apply item 3 before rebasing 204; (2) no example in `examples/` calls `find_nearest`, so no example sweep is needed.

### 1c. PR-to-PR merge conflicts in docs (all in the batch window)

- 236 and 244: `bulk-loads.adoc:2` and the insertion point at :70.
- 223 and 242: `databases-and-queries.adoc` :241 to :244.
- 203 follow-up and 204: `vectors.adoc:160`, `vector.py` Args.

## 2. Main docs against merged PRs and best practices

Scope: `README.md`, `examples/README.md`, `docs/modules/ROOT/pages/**` (11 pages), `src/arcadedb/` docstrings, the last 15 merged PRs (#187 to #248, all docs or native glue).

| # | Finding | Where | Severity | Fix |
|---|---|---|---|---|
| M1 | Native-vs-JVM vector query medians (1.22 to 1.87 times) were measured before PR 203 changes the native query path | `which-package.adoc:76` | stale once 203 merges | `DOCS-FOLLOWUP-203.md` item 4 |
| M2 | `pip install` in an internal plan (not a published page: the Antora component builds only `modules/ROOT`) | `docs/superpowers/plans/2026-10-22-python-bindings-move.md:265` | low, rule breach in a tracked file | Delete the superseded plan, or rewrite the line with `uv`; the parent decides (delete-superseded-artifacts) |
| M3 | No page says which query language to use. `databases-and-queries.adoc` shows both languages but never gives the guidance; examples 02, 05 and 06 lead graph queries with SQL `MATCH {...}`, `out()`, `outE()` | `databases-and-queries.adoc:89`; `examples/02_social_network_graph.py:376-384, 388-522`; `05_csv_import_graph.py:1650-1730, 1927-2010`; `06_vector_search_recommendations.py:280-326` | decided guidance missing | Patches 01 to 04 below |

Checks that found nothing:

- User-facing `pip install`: 0 in README, `examples/README.md`, the 11 pages and `src/arcadedb` (word search for `pip`, `pip3`, `python -m pip`, `uv pip`). The only hit is M2.
- Dead internal links: 0. Script over every `xref:` (page and anchor, resolved from the module `pages/` root as Antora does), `<<anchor>>`, `nav.adoc` entries and relative links in the two READMEs. It also passes on the patched tree. External URLs were not fetched.
- Stale version numbers: none. The transition note (first release 26.11.1, only `26.11.1.devN` on PyPI) is still true (tags `26.11.1.dev0` to `dev2`, no final). Figures labelled with the build they ran on (`26.10.2.post1` in `quickstart.adoc:24` and `concurrency.adoc:15`, `26.11.1.dev0` in `installation.adoc:188`, `26.11.1.dev2` in `installation.adoc:103`) are history, not claims about now. `quickstart.adoc:24` says its scripts ran on `26.10.2.post1`: re-running them on the current dev build is optional.
- Contradiction with merged PRs: none found. #248 matches DECISIONS (TA-7 KEEP OPT-IN): cold figure 0.653 [0.648, 0.658], 41,529,344 bytes, 4.5 s training, opt-in wording; only those figures and the opt-in wording were compared, not every table row. #202 (record ids as a parameter) is stated at `databases-and-queries.adoc:246`. #196 and #201 have no page that says the old thing.
- Advice made obsolete by a verdict: none left. No `gc.disable()`/`gc.freeze()` around `insert_many`, no manual float32 conversion advice for `find_nearest`, no "avoid transactions for speed" in README, pages, examples or docstrings.
- Examples using `find_nearest` or `.save()` (for the 194/203/204 sweeps): none.
- Other graph examples using the older syntax, left alone because SQL is their topic: `21_graph_analytical_view_sql.py` (lines 580, 598, 618), `29_hybrid_memory_retrieval.py` (hops inside one SQL statement), `26_cross_model_transaction_atomicity.py` (one use). `05` also keeps `SELECT out('RATED').size()` in the validation helper (about line 1269, a count check).
- Em dashes or `pip install` added by the seven open PRs that carry docs: 0.

## 3. Language-guidance patches (not applied, not pushed)

Applied 2026-11-05 13:45 KST: patches 01 and 02 as ArcadeData/arcadedb-python#264 (issue #263), with one wording change in 01 (openCypher described as shared by many databases and close to ISO GQL, ISO/IEC 39075, instead of "a standard graph pattern language"). Patches 03 and 04 still wait for the run on the small dataset.

Files in `patches/` next to this report. All four apply cleanly to `origin/main` 3dfdf68 with `git apply` (checked in a scratch copy), the three examples still pass `compile()`, pyflakes reports nothing new, and the docs link check still reports 0. No em dash, serial comma, no `pip install`. The text follows python-docs-scope (the languages are linked in the main manual, not re-documented) and avoids any claim about agent fluency (no measurement yet, per agent-operated-databases-favor-standard-languages).

| Patch | Change | Risk |
|---|---|---|
| `01-databases-and-queries-which-language.diff` | New `=== Which query language` paragraph at the top of `== Write and query` (Cypher for patterns and traversals, SQL for documents and tables, the older SQL graph syntax supported but not recommended for new code, links to the main SQL and openCypher references); the script that followed gets its own `=== Write and read` heading | Docs only. The Docs CI job builds the page; no anchor that other pages use changes |
| `02-example-02-lead-with-cypher.diff` | Docstring and printed text lead with openCypher; `demonstrate_graph_queries` runs the Cypher section first; "when to use each" says Cypher for graph patterns, SQL MATCH older and not recommended, plain SQL for document and table queries. The SQL section keeps its plain-SQL queries (aggregate, IS NULL). Also two lines of `examples/README.md` | No query text changes; only order and wording |
| `03-example-05-lead-with-cypher.diff` | Queries 1, 2, 6 and 7 become openCypher with the same output columns; query names updated in all three places each (the two baseline lists and the results list). Queries 3, 4, 5 and 8 (aggregates) stay SQL | Medium. The row counts of the baseline (14990 for query 6, 478 for query 7, and the counts of 1 and 2) must come out identical: run example 05 on the tiny dataset (the examples CI does) before applying. Untested here |
| `04-example-06-lead-with-cypher.diff` | The collaborative-filtering query (fast and full mode) becomes openCypher with `$movieId` and `$limit`; docstring line updated. The title lookup and the vector query stay SQL | Medium-high. Fast mode samples 25,000 rows with `WITH o, r2 LIMIT 25000`, which may sample different rows than the nested SQL `LIMIT`; compare the top-k of both modes against main on the tiny dataset and re-measure the "100-300x speedup" claim in the docstring before applying. Untested here |

Apply order in the batch window: 01, 02, then 03 and 04 only after their run; none touches a file pinned by a PR branch (patches go to a docs PR from `main`, so no pinned head moves).

## Dated note 2026-11-04 22:17 KST (after the 16:30 to 22:30 changes; the table above is NOT regenerated)
- Row 246 (TA-5): GRAY final, PR 246 is CLOSED with the measurements on issue 245. The "if it ships" items do not apply: the `DOCS-PR194.md` cost figures (1.241 and 1.426) stand, no #246 supersession, and no docs line for 246 is needed.
- Row 214 (TA-3): "WEAK, ab3 queued" is out of date. ab3 ended WEAK at round 36 and the study stopped with nothing reported; the PR is adopted on the TA-10 SHIP (concurrency, 2 threads 0.489 [0.475, 0.499], posted on PR 214) and joins the merge batch. NEW docs item: a line for the concurrency claim (threads or performance page of the bindings docs, the figure with its interval, generated from `repros/jvm-crossings-concurrency-ab-laptop-20261104/ab/ab-score.md`, claim scoped to a mixed window at 2 Python threads) must go into PR 214 before its merge. Row 15 (216, "merges after #214 ab3"): the ordering now follows PR 214's slot in the batch, not an ab3 result.
- Row 241 (TA-4): "no verdict" still true: the first timed run was INVALID, ab-r2 is queued; still no docs item.
