<!-- REMOVE WHEN: 26.11.1.post4 is released and its housekeeping is done, or post4 is dropped. WRITTEN 2026-11-15. -->
# post4 release prep (2026-11-15)

Everything for the release of `26.11.1.post4` of ArcadeData/arcadedb-python, prepared so that the release is a sequence of checked steps. Nothing here tags, merges or publishes by itself.

| file | what it is |
|---|---|
| `RELEASE-RUNBOOK.md` | the ordered steps from "H is green" to "both wheels verified on PyPI", the gates of #401 with their checking commands, what to do when a step fails |
| `release_post4.sh` | dry run by default; `--apply --head <SHA40> --ack ...` pushes the release branch and the merge branch and opens the pull request into `main`; never tags, merges or forces |
| `fetch_published.sh` | lists or downloads the published manylinux x86_64 wheels of both packages and checks their sha256 against PyPI (runbook step 10) |
| `main-merge-rehearsal/` | `MERGE-REHEARSAL.md` (the three conflicts of merging the release line into `main`, how each is resolved, when the saved patch is stale) and `main-merge-resolution.patch` |
| `post4-docs-draft/` | `gen_post4_figures.py` (figures and draft pages from the scored A/B studies, no typed numbers), `in-out.json` (the in or out decision of each candidate), `templates/` (the text of each page), `generated/` (output: `figures-report.md` and `pages/`) |

The decision of each candidate lives in one file, `post4-docs-draft/in-out.json`: `decision` (`in`, `out` or `pending`) and `decided_by` (the figure that decided it, #405). The gates, the pages and the pull request all read it. All ten are `pending` now.
