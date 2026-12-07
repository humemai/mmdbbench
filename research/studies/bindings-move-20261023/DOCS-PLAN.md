# Docs move: bindings/python/docs (MkDocs) into ArcadeData/arcadedb-docs (Antora), 2026-10-23

Decision (user): use ArcadeDB's docs system, not ours. Issue: ArcadeData/arcadedb-docs#502. First PR: ArcadeData/arcadedb-docs#503. Tracking: ArcadeData/arcadedb-python#19.

Source: 107 files under `bindings/python/docs`, MkDocs Material. The API pages are hand-written Markdown (no mkdocstrings, no `:::` blocks anywhere in `docs/api/`), 14 files, 8,050 lines.

## Inventory

| Our section | Files / lines | Kind | Goes to |
|---|---|---|---|
| index, getting-started/installation | 1 + 1 | user | `how-to/connectivity/python-embedded.adoc` (PR #503: install, open, query, embedded vs HTTP). Install details (wheel sizes, JVM options, log dirs) go to `how-to/python-embedded/jvm-and-logging.adoc` later |
| getting-started/quickstart | 1 / 525 total with installation | user | `tutorials/python-embedded-quickstart.adoc` |
| api-access-methods | 1 / 341 | user | folded into the landing page ("embedded vs server vs HTTP"); the server part into `how-to/python-embedded/server-mode.adoc` |
| guide/core (database, queries, transactions) | 3 / 1,600 | user | `how-to/python-embedded/databases-and-queries.adoc`, `transactions.adoc` |
| guide: graphs, graph-analytics, vectors, timeseries, import, server, operations, performance | 8 / 3,100 | user | one how-to page each under `how-to/python-embedded/` (operations -> jvm-and-logging) |
| guide/known-issues | 1 / 149 | user | `how-to/python-embedded/known-issues.adoc` (entries leave when the fix ships; versioned with the engine release) |
| api/* | 14 / 8,050 | user, reference | `reference/python-api/` (see API reference below) |
| examples 01-06, 17-19, 22, 27, 28 (pick 5 or 6) | about 6 | user | short how-to pages or sections of the guide pages |
| examples 07-16, 20, 21, 23-26, download_data, index | about 24 | mixed: benchmark-style and long | stay in the bindings repo (`examples/` plus README) |
| java-api-coverage | 1 / 271 | internal-ish | stays in the bindings repo |
| development/* | 12 / 4,519 | internal | stays Markdown in the bindings repo (build, CI, release, upstream sync, testing) |
| benchmarks/* | 5 / 880 | internal | stays in the benchmark repo (humemai) |
| brand/, stylesheets/, mkdocs.yml | n/a | tooling | dropped; Antora uses their UI bundle |

JVM vs native choice: no page of its own yet. The native wheel (`arcadedb-embedded-native`, PyPI 26.10.2.dev1, "PREVIEW") gets one paragraph on the landing page now (done in #503, no performance claim). A "JVM or native" how-to waits until the choice is measured and the preview ends (about 26.11.1); then it goes to `how-to/python-embedded/jvm-or-native.adoc`.

## Nav

`scripts/generate-nav.py`, group Python under Languages & Drivers: "Embedded bindings" (landing, done in #503), then quickstart, how-tos, reference. If it grows past about ten entries, split into a "Python -- Embedded" group like "Java -- Embedded".

## Their conventions (read from the repo)

- Edit only `src/main/asciidoc/`; CI runs `scripts/migrate.sh` (it wipes and rebuilds `docs/modules/ROOT/`). Pages are authored at `====` (promote-headings shifts them).
- File names and anchors: lowercase with hyphens; one `[[anchor]]` at the top of the page. Cross references: `xref:path.adoc[text]` in recent pages, `<<anchor,text>>` in older ones.
- `docs-validator.py` counts only `<<...>>` references for orphan detection, so xref-only pages show up as orphans; the existing driver pages do too. It is red on main already.
- New nav entries go into `scripts/generate-nav.py` (it feeds sidebar and PDF). No `chapter.adoc` edit for `how-to/connectivity/`.
- Install snippets unpinned; version numbers only in one compatibility table (native-drivers design decision 4). Code samples are run before they ship (decision 6).
- Docs follow one site version (`version.adoc` revnumber, 26.10.1 now). The bindings ship with the engine release, so a page states "from 26.x" only where behaviour differs.
- Voice: American spelling, uppercase SQL keywords, sparing em dashes.
- Local check: `uv run python docs-validator.py`; `npm ci && bash scripts/migrate.sh && npm run build` builds the page (done for #503, PDF not built).

## API reference: recommendation

Generate AsciiDoc from the docstrings in the bindings repo CI and commit the result to `reference/python-api/` by a PR per release (pages marked generated). Why: Antora has no autodoc; our 8k lines of hand-written Markdown already drift from the code, and a hand-written AsciiDoc port doubles that. A short hand-written page would drop most of the reference. Needs: a small generator (inspect or griffe, emit `.adoc`, one page per area), docstring review first (the Markdown pages hold content the docstrings may lack, such as Raises and examples), and their agreement on generated files in their repo (question asked in #502). Fallback if they refuse: a short hand-written page with the module functions and the Database essentials, linking to the repository.

## Order of PRs into arcadedb-docs

1. #503: landing page, quickstart box, Languages & Drivers, nav.
2. Quickstart tutorial and `databases-and-queries`, `transactions`.
3. Guide pages by area (vectors, graphs, time series, import, server, JVM and logging, known issues).
4. Generated reference and its CI job in the bindings repo.
5. A few worked examples. Then archive the MkDocs site (docs.humem.ai/arcadedb redirects to docs.arcadedb.com) once pages 1-4 are live.
