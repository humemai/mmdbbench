# Bindings move: what ArcadeData/arcadedb-python still lacks (2026-10-23)

Read only. Their main is fe08d64 (base: ArcadeData/arcadedb ee04bd202a plus port of c0f9647, PR #2). Our `bindings/python` is their repo root. Compared with `git archive` of our origin/main (421d8829c9), `native-preview` (67e7d7ed14) and `native-inline` (178de4de2c). Our delta is measured against upstream 416a64a1e8, the last engine commit our main merged, with no upstream `bindings/python` change between it and ee04bd2 (so the delta is also our delta over their base). Applying that patch to their tree leaves 138 rejected hunks in 39 files, mostly from their black/isort pass, jar-derived version and standalone `build.sh`. Port by hand per group, do not apply wholesale.

## Missing in their repo

| What | Ours (commit / branch) | Size | Risk |
|---|---|---|---|
| Studio jar out of wheels, ApexCharts licence (ArcadeData/arcadedb#10579): `jar_exclusions.txt`, `verify_wheel_no_studio.py`, `test_wheel_no_studio.py`, release-job guard | 12e8359f34 (#476), main | 4 files, about 200 lines | High: their `jar_exclusions.txt` has no Studio line, so their wheels ship a non-open-source library |
| Release workflow `release-python-packages.yml`: tag check `X.Y.Z(.devN\|.postN)`, 4-platform build, wheel count and size policy, PyPI trusted publish, `after_tag_verify.sh` (accepts X.Y.Z engine jar in X.Y.Z.postN wheel) | 77c3b24cc5 (#472), 421d8829c9 (#479), main | 233 + 147 lines | High: they have no release workflow at all (spec non-goal); ours reads `pom.xml`, theirs reads the engine jar name, so it must be rewritten |
| JRE trim (-13 MB/wheel), Jackson/snappy/commons-math3 shipped, jar closure and payload tests | aebf4373b5 (#452), bc93f97a67 (#409), main | `jre_module_exclusions.txt`, build scripts, 2 tests, about 700 lines | Medium: touches `build.sh`, `build-native.sh`, `Dockerfile.build`, which Roberto's PRs #11, #12, #16 edit |
| Python runtime fixes: free-threaded `start_jvm()`, heap default 50 percent, log dir, XML limits, Ctrl-C to KeyboardInterrupt, read-only open, async executor | dc18278e6f, b0e415ef42, 7f91307c67, 086614dc6e, 5b6ed21c0a; `src/arcadedb_embedded` | 13 files, +1600/-85 | Medium: `jvm.py` +269, `core.py` +380; reject-heavy after black |
| Features: Python functions in SQL/Cypher and record events (`callbacks.py`, `PythonFunctions.java`, `PythonRecordEvents.java`), DataFrame/Arrow/Polars ingest (`dataframe.py`), PRODUCT quantization, vector SQL options | b02bf8c155, 643b80b1e0, 23fb23c121, 2ce529756c | about 1,300 lines src + 2 Java files | Medium: needs new extras (polars, pyarrow) in `pyproject.toml` |
| Tests (30 files, +5,719) and examples 27, 28 plus edits to 11 examples | many; equivalence (7dbacf28a2), guides (aaa06ba16e), free-threading, server on free ports (fe4aa860b6) | +5,700 / +380 | Low-medium: new test deps duckdb, ladybug, networkx; our `requires-python` is >=3.11 and JPype floor 1.5.0, theirs >=3.10 |
| Docs: `mkdocs.yml`, 107 files under `docs/`, `docs-build.yml`, `deploy-python-docs.yml`, `lint-workflows.yml` | main | +25,000 lines | Medium: they have no docs site; hosting (docs.humem.ai/arcadedb) is a decision, not a port |
| Native wheel: `native-wheel/`, `_native/` package (9 modules), `native-preview.yml`, `native-alias.yml`, `test_native_udf.py`, conftest switch | native-preview (64 commits behind main, merge-base 782c50fa8c); native-inline = native-preview + 2 commits (workflow gate, one doc line) | +10,400 lines, of which 3,629 are THIRD_PARTY_NOTICES | High: needs GraalVM CE image build on 4 platforms; rebase on main first |
| Bench tooling in `bindings/python`: `examples/scripts` matrix runners, `scripts/profile-python`, `render_ab_tables.py`, `AGENTS.md`, `CLAUDE.md` | main | about 12,000 lines | None: stays with us (benchmarks), do not port |

## In their repo, not in ours

Standalone layout and `README`, `REUSE.toml`, `LICENSE`, `.pre-commit-config.yaml`, `.github/dependabot.yml`, `actionlint.yaml`; version from the `arcadedb-engine-<v>.jar` name (not `pom.xml`); CI on `arcadedata/arcadedb:latest` with nightly cron, bandit and dependency-floors jobs; vendored importer fixtures; `test_extract_version.py`, `test_temporal_writers_agree.py`; ArcadeData/arcadedb#10564 port (c0f9647); black/isort over all sources. Open PRs by robfrank: #10 `arcadedb-tag` input, #11 to #16 build/version fixes. They duplicate fixes we also carry (`build.sh` symlink, #463).

## Order of work (PRs into their repo, smallest first)

1. Let #10 to #16 land; rebase our groups on them (they touch `build.sh`, `extract_version.py`).
2. Studio exclusion and guard (licence, smallest).
3. JRE trim and jar closure.
4. Runtime fixes (`src/`) with their tests; run black/isort on the port.
5. Features, extras and examples 27, 28.
6. Remaining tests and test dependencies.
7. Release workflow (jar-derived version, tag check, `after_tag_verify.sh`); first tag only after PyPI step A.
8. Docs and docs workflows, once hosting is decided.
9. Native: rebase native-preview on main, then port; `native-spike.yml` stays behind.
10. When 7 has shipped one tag from their repo, archive ours: stop tagging in humemai, keep benchmarks there.

## PyPI

PyPI ties a trusted publisher to owner, repo name, workflow file and environment. A repo rename after registering breaks it, so rename (`arcadedb-python` requested) first, then register.

| Step | Who |
|---|---|
| A. `arcadedb-embedded` (owner Taewoon): add publisher ArcadeData/<final repo>, `release-python-packages.yml`, environment `pypi`; keep the humemai one until the first release from the new repo works, then remove it | project owner (Taewoon) |
| B. `arcadedb-embedded-native`, `arcadedb-native`: add publishers for `native-preview.yml` and `native-alias.yml`, environment `pypi-native` (needs step 9) | project owner (Taewoon) |
| C. Create GitHub environments `pypi`, `pypi-native` in their repo (optional required reviewers); allow `id-token: write` | ArcadeData admin |
| D. Project `arcadedb` is ArcadeData's 0.0.1 placeholder: publisher for it, or add us as maintainers | ArcadeData |
| Until cutover | we keep publishing from humemai with the present publishers; nothing changes |

Findings that contradict the brief: PyPI `arcadedb` has only the 0.0.1 placeholder (no alias of ours is published); `arcadedb-native` is ours (26.10.2.dev1); `arcadedb-python` on PyPI is an unrelated third-party driver (0.4.0, Reiner, Rosales, ExtReMLapin), so the repo can be renamed but that PyPI name is not usable. The repo is not renamed yet (`ArcadeData/arcadedb-python` returns 404).

## Questions for Roberto

1. Final repo name and date; PyPI names to publish (`arcadedb-embedded` kept, `arcadedb`, both)? Module name `arcadedb_embedded` stays?
2. May we add the release workflow, given the spec says no PyPI publishing? Who holds the PyPI projects and who may add trusted publishers?
3. Studio: will they take the exclusion until ArcadeData/arcadedb#10579 is fixed?
4. Python floor 3.10 or 3.11 (JPype 1.5.0 floor and extras we added)?
5. Docs: host mkdocs in this repo, or elsewhere?
6. Native-image wheels in the same repo and workflows, with free runners only?
7. Review capacity: are PRs of 500 to 1,500 lines per group fine, and do they want our fixes upstream first or here only?
8. Should CI keep `arcadedb-tag` pinned or `latest`, and do they want our `build-engine-jars.yml` (engine from source for sync testing)?
