# DBBench name inventory, 2026-11-07

Scope: `$REPOS/humemai`, excluding `archive/`, `.git`, `node_modules`, `.venv`, `results/`, `*.jsonl`, `*.gz`, and `.notes/`. Match is case-insensitive on `dbbench` or `db-bench`. Read-only; no edits, no network.

## Totals per repo

Files matched and matched lines (grep -ci, one count per file).

| Repo | Files | Lines | Visibility |
|---|---|---|---|
| arcadedb-embedded-python | 77 | 462 | PUBLIC |
| humem.ai-p1 | 24 | 242 | PUBLIC (same remote as humem.ai; branch `dbbench-p1-switch`) |
| humem.ai | 24 | 176 | PUBLIC (branch `main`) |
| humemai-docs | 14 | 140 | PUBLIC |
| dbbench | 8 | 27 | PUBLIC |
| arcadedb-python | 4 | 6 | PUBLIC, owned by ArcadeData, not HumemAI |
| Total | 151 | 1053 | |

## Groups (heuristic, path and line text)

Each matched line is put in the first group whose rule it matches, in this order: e, d, a, b, c. The rules are text patterns, so the counts are approximate. Group e is an upper bound: the word "image" also matches Docker image lines in the experiments.

| Group | Meaning | Lines | Files |
|---|---|---|---|
| (a) repo name, URL, GitHub metadata | `github.com/humemai/dbbench`, `humemai/dbbench`, repo_name, repository-code, md-source/md-social links, the arcadedb-embedded-python repo description | 49 | 14 |
| (b) site pages and navigation | `humem.ai/research/dbbench`, `docs.humem.ai/dbbench`, all lines in humem.ai, humem.ai-p1, humemai-docs | 42 | 25 |
| (c) docs and README titles, prose | README, docs, mkdocs, prose in arcadedb docs and experiments | 297 | 72 |
| (d) CI, Docker image names and tags, package/module names, script and path names (expensive to rename) | see detail below | 397 | 97 |
| (e) image, alt, OG and Twitter tags | upper bound, see detail below | 268 | 39 |

## Detail for (d), the expensive-to-rename items

- `dbbench/pyproject.toml:2`: `name = "dbbench"` (the PyPI-style package name).
- `dbbench/.github/workflows/deploy-docs.yml`: `--deploy-prefix dbbench` (3 lines). The workflow name itself is "Deploy MkDocs to GitHub Pages" and does not contain dbbench.
- `dbbench/mkdocs.yml`: `site_url: https://docs.humem.ai/dbbench/`, `repo_url`, `repo_name: humemai/dbbench`.
- Docker image prefix `dbbench:` in `arcadedb-embedded-python/benchmarks/experiments/` (Dockerfile.*, build_images.sh, docker-conf/*, runner.py and the lane scripts). Counts of the token: `dbbench:arcadedb` 114, `dbbench:client` 95, `dbbench:pg-age` 29, `dbbench:dense` 20, `dbbench:arcadedb-` 20, `dbbench:mongo-search` 18, `dbbench:duckdb` 13, `dbbench:composed` 10, `dbbench:arcadedb-26102` 4. Across 237 files and 582 lines the string `dbbench:` appears, and this includes prose colons.
- Credential-like default string `dbbenchpass` (70 occurrences, 18 files, all in `benchmarks/experiments/` and `docker-conf/`). Value not printed here. Rename-sensitive, and it is a default in compose and container config, not a secret to publish.
- `runner.py` and the run lock: `dbbench-runner.lock` (5), `dbbench.runner` (6).
- humem.ai code identifiers and paths: `src/lib/dbbench/{config,lanes,payload,results}.ts`, `src/lib/projects/items/dbbench.ts`, `src/app/research/dbbench/` (page.tsx and `[lane]/page.tsx`), `DBBENCH_INDEXABLE` and `DBBENCH_LISTED` in `config.ts`, `dbbenchLanes`, `dbbenchRepoUrl`, `dbbenchIssuesUrl`, `dbbenchMethodologyUrl`, `dbbenchEnginesUrl`, `dbbenchDocsUrl`, `dbbenchRobots`.
- Data file `src/data/dbbench-benchmarks.json` (9 mentions, humem.ai-p1 and the README), written by `refresh_web_page.py` in arcadedb-embedded-python.
- Bibtex key `kim2026dbbench` (humem.ai and humem.ai-p1 items/dbbench.ts).
- `humem.ai/scripts/legacy-urls.json` (18 redirects, same in humem.ai-p1) and `next.config.ts` (12 lines).
- `humemai-docs/dbbench/2026-11-dev/` is a generated MkDocs build committed to the repo (9 HTML and JSON files, including `search/search_index.json` and `sitemap.xml`). Rename means regenerating it.
- `arcadedb-bench` and `arcadedb-bench-` tokens (20) in experiments, not part of the name itself.

## Detail for (e), image, alt and OG tags

- `humem.ai/src/lib/projects/items/dbbench.ts:111-112`: `src: "/images/projects/project-dbbench.png"`, `alt: "Illustration for DBBench, an open benchmark of database engines"`. Same in humem.ai-p1.
- `humem.ai/src/app/research/dbbench/page.tsx:13-17` and `[lane]/page.tsx:32-39`: `title: "DBBench"`, `openGraph.images` with `dbbench.image.alt`, `twitter.card: summary_large_image`. Same in humem.ai-p1.
- `humem.ai/docs/design/image-specs.json` (id `dbbench-project`, out `public/images/projects/project-dbbench.png`) and `docs/design/generated-prompts/dbbench-project.txt`. Same in humem.ai-p1.
- `humem.ai/docs/design/image-generation.md:17` names the output PNG path.
- The PNG itself is `public/images/projects/project-dbbench.png`, not in the grep (binary).
- `humem.ai/src/lib/projects/items/dbbench.ts` also has the bibtex title `DBBench: an independent, open benchmark of database engines`.

## Top 15 most important files

1. `dbbench/pyproject.toml`: package name `dbbench`.
2. `dbbench/mkdocs.yml`: site_url, repo_url, repo_name.
3. `dbbench/.github/workflows/deploy-docs.yml`: `--deploy-prefix dbbench` (3).
4. `dbbench/README.md`: title, results link, citation URL.
5. `dbbench/CITATION.cff`: repository-code and url.
6. `humem.ai/src/lib/projects/shared.ts`: `dbbenchRepoUrl`, `dbbenchIssuesUrl`, methodology URL.
7. `humem.ai/src/lib/projects/items/dbbench.ts`: project card, image, alt, bibtex.
8. `humem.ai/src/app/research/dbbench/[lane]/page.tsx`: lane routes, metadata, OG.
9. `humem.ai/src/app/research/dbbench/page.tsx`: landing metadata and OG.
10. `humem.ai/src/lib/dbbench/config.ts` and `lanes.ts`: flags and lane slugs.
11. `humem.ai/scripts/legacy-urls.json` and `humem.ai/next.config.ts`: redirects.
12. `humem.ai-p1/` (whole tree): duplicate of humem.ai on branch `dbbench-p1-switch`.
13. `humemai-docs/dbbench/2026-11-dev/index.html` and `humemai-docs/index.html` (card at line 93): generated docs and landing card.
14. `arcadedb-embedded-python/benchmarks/experiments/runner.py` (143 lines), `make_2611_stages.py`, `test_engine_pin.py`: `dbbench:` image prefix, `dbbenchpass`, lock names.
15. `arcadedb-embedded-python/benchmarks/experiments/build_images.sh`, `Dockerfile.composed`, `Dockerfile.mongosearch`, `Dockerfile.pgage`, `docker-conf/composed-entrypoint.sh`: `dbbench:` image tags.

Also important: `arcadedb-embedded-python/benchmarks/README.md`, `arcadedb-embedded-python/bindings/python/docs/benchmarks/index.md`, and the GitHub repo description of arcadedb-embedded-python ("...until they move to humemai/dbbench").

## Public links and external pages

- GitHub repo visibility: dbbench, humem.ai, humemai-docs, arcadedb-embedded-python are PUBLIC. arcadedb-python is PUBLIC and owned by ArcadeData; the dbbench mentions in its examples are not ours to edit.
- Links to `humem.ai/research/dbbench` inside the humemai repos: arcadedb-embedded-python docs (`bindings/python/docs/index.md:184`, `docs/examples/03_vector_search.md:160`, `23_server_mode_http_access.md:62`, `26_cross_model_transaction_atomicity.md:15`, `docs/benchmarks/index.md`, `protocol.md:19`, `results.md:145`, `equivalence.md:146,153`), `benchmarks/README.md:14`, and `experiments/publish_results_asset.py` (82, 106), which writes the link into published assets.
- Links to `github.com/humemai/dbbench`: `dbbench/README.md`, `mkdocs.yml`, `CITATION.cff`, `docs/contribute.md`, `humemai-docs/dbbench/2026-11-dev/*` (repository links in the header and footer of every page), `humem.ai/src/lib/projects/shared.ts`.
- `arcadedb-embedded-python/bindings/python/deprecation/MIGRATION.md:44` links the issue tracker to ArcadeData and says benchmarks stay with HumemAI.
- Not checked: pages outside these repos (the live site, other sites, external posts). This needs network access, which the scope excludes. The `gh repo view` metadata only covers GitHub.

## Caveats

- Counts are grep line and file counts from the working tree at this date, not occurrence counts, except the docker token figures, which are `grep -o` occurrence counts.
- The e group over-counts because "image" matches Docker image lines.
- humem.ai-p1 is a second clone on branch `dbbench-p1-switch`, so its counts double the humem.ai site files.
- `dbbench:` counts include prose colons.
- The `.notes` directories and `archive/` were excluded as requested. `archive/` may hold more dbbench references.
