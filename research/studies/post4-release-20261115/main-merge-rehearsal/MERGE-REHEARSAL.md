<!-- REMOVE WHEN: the release PR of 26.11.1.post4 into main is merged (or post4 is dropped). WRITTEN 2026-11-15. -->
# Rehearsal: merge of the post4 release line into main

There are two rehearsals in this file. The first (v2 head, all ten candidates, `main-merge-resolution.patch`) is the part below, and its patch is stale. The second, for the head `post4/integration-v5-core3` (#390, #393, #395), is the section "Rehearsal 2: the core3 head (2026-11-16)" at the end, with `main-merge-resolution-core3.patch`. `release_post4.sh` picks the patch by the integration branch name.

## Rehearsal 1: the v2 head (2026-11-15)

What was merged: `origin/post4/integration-v2` at `a4d34f7580` (H of the rehearsal) into `origin/main` at `41a8d69` (ArcadeData/arcadedb-python), with `git merge --no-ff --no-commit`, in the worktree `$BUILD_SCRATCH/post4-main-merge`. The merge base is the tag `26.11.1.post3` (`55b427a51d`). The release line has 62 commits that are not in the tag and not on `main`. Against `main` the merge changes 47 files (`git diff --shortstat origin/main`: 32,433 insertions, 300 deletions; most of that is new tests).

The release line is built on the tag, `main` is built on `main`, so the two disagree wherever the code of the tag and the code of `main` disagree. Three files conflicted. Nothing else did.

## The three conflicts and how each is resolved

| file | what conflicts | resolution |
|---|---|---|
| `src/arcadedb/_native/lib.py` | the signature table of `_load`, in two ways. (1) Git conflicts on one block: `main` added `arcadedb_n_facets` and the release line added `arcadedb_n_count` at the same place, and `arcadedb_n_cmd` differs by the alias of the C `int`. `main` and the post4 PR branches write `P, L, N, S = c_void_p, c_longlong, c_int, c_char_p`; the tag and the integration branch write `P, L, I, S = ...`. (2) Two entries of the release line merge cleanly but use the alias `I`, which `main` does not define: `arcadedb_n_gb_colp` and `arcadedb_n_vindex_bin`. Git does not report them; at import they would fail | keep both new entries (`arcadedb_n_facets` and `arcadedb_n_count`), keep `main`'s alias `N` everywhere, so `arcadedb_n_cmd` takes `N`, and `arcadedb_n_gb_colp` and `arcadedb_n_vindex_bin` change `I` to `N`. The check is the one of `tests/test_native_lib_signature_names.py` (d53301f): every token of every signature is an alias that the table defines (`P`, `L`, `N`, `S`); I ran its rule by script on the merge result: OK. `pyflakes` finds the same two lines as `undefined name 'I'` before the fix |
| `src/arcadedb/_native/extras.py` | one import line. `main` has `from . import interrupts, lib`, the release line `from . import bulk, columnar, interrupts, lib, not_yet`. `not_yet` is imported and never used in the release line's file, and `main`'s line no longer imports it | `from . import bulk, columnar, interrupts, lib` (the function `not_yet` stays in `_native/__init__.py`, and `tests/` references to it are none) |
| `docs/modules/ROOT/pages/how-to/bulk-loads.adoc` | `main` wrote the post3 docs (#399) in the same place where the release line added a paragraph on the typed-column route of the JVM `insert_many` | `main`'s block, then the release line's paragraph after its first paragraph |

The alias trap in one sentence: a change that was cherry-picked or branched from the tag uses `I`, a change that was branched from `main` uses `N`, and a merge of the two (or the release line into `main`) needs one name in the whole table. Merging the other way (`main` into the release line) would need the reverse. The release branch itself must keep `I`: the tag is built from the tested commit H, and no resolution may touch H (the merge commit is on a separate branch, `merge/release-26.11.1.post4-into-main`).

## Checks run on the resolved tree (light only; the pytest and the heavy legs run in CI on the pull request)

- no conflict marker in the tree (`git diff --check` on the staged result is clean once the three files are added)
- `compileall` of `src`: OK
- `pyflakes src`: zero `undefined name`
- the signature-table token check above: OK

## The saved resolution

`main-merge-resolution.patch` (70 lines) is a `diff -u` from the conflicted state of the three files (with markers) to the resolved state, with `a/` and `b/` repo-relative labels. Re-apply it in a fresh worktree:

```bash
git worktree add -b merge/release-26.11.1.post4-into-main <dir> origin/main
cd <dir>
git merge --no-ff --no-commit <H>          # exits 1 with three conflicted files
patch -p1 --no-backup-if-mismatch < <this folder>/main-merge-resolution.patch
git add src/arcadedb/_native/lib.py src/arcadedb/_native/extras.py docs/modules/ROOT/pages/how-to/bulk-loads.adoc
git diff --cached --check                  # no output
```

I re-applied it to freshly conflicted files (`git checkout --merge -- <file>` on the three paths) and the result is byte-identical to the resolution that I saved (`cmp`).

`release_post4.sh` does exactly this in its step 3 and refuses (FAIL) when the patch does not apply.

## When the patch is stale

The patch is tied to `main` at `41a8d69` and to H at `a4d34f7580`. It is regenerated, not patched, when either moves: (1) conflicts in other files appear, (2) the patch does not apply, or (3) the signature-table check fails. Then: redo the merge by hand, keep `main`'s alias, run the three checks above, and save a new patch with `diff -u` per file (conflicted to resolved) into this folder. A candidate that goes out of the release line (the candidates are not all decided yet, #405) changes the conflicts: for example without #398 the `arcadedb_n_vindex_bin` hunk is gone and the patch needs to be regenerated.

Two forks of the release line were built on `main` and not on the tag for this reason (`post4-fix-*` branches carry `N`); the integration branch cherry-picks them with `N` changed to `I` (8a3ed90 for #398). After the release the aliases of `main` and of the line are one set again.

## Rehearsal 2: the core3 head (2026-11-16)

What was merged: `origin/post4/integration-v5-core3` at `e83947e646614bd43f149a8ea0054c8f682dcf11` (H; the candidates #390, #393 and #395 on the tag) into `origin/main` at `4c95ed1d519f094c97ea2eb4c240967cc9ffb6fb` (the docs PR #408 on top of #403 and #399), with `git merge --no-ff --no-commit`, in the worktree `$BUILD_SCRATCH/post4-core3-merge` (a worktree of the clone `$BUILD_SCRATCH/post4-release/repo` that `release_post4.sh` uses). The merge base is the tag `26.11.1.post3` (`55b427a51d`). The release line has 28 commits that are not in the tag and not on `main`, and `main` has 48 that are not in the tag (among them the ruff and alias commit c90b3f9 of 2026-11-11, the facets of a result set, the dev-engine pin and the docs). Against `main` the merge changes 18 files (2,566 insertions, 147 deletions; nine of the files are test files, five of them new). `main` did move on the native side since the tag (`ArcadeNative.java` with the new `arcadedb_n_facets` entry point, the new `FacetsReply.java`, `Prefetched.java`, the native `pom.xml`, the wheel scripts), but in files that the release line does not touch: the release line changes `BulkOps.java`, `NativeExtras.java` and `ReaderCalls.java`, and `main`'s additions to `ArcadeNative.java` use nothing of them (`ArcadeNative` calls `BulkOps.insertColumns`, `insertColumnsReply`, `insertRows` and `SLOTS`, which are all still in the merged `BulkOps.java`). The Java of the merge result was not compiled here (no builds on this laptop); the pull request's CI does it.

### What conflicted: one file, and one more file that merged cleanly and is broken

| file | what happens | resolution |
|---|---|---|
| `src/arcadedb/_native/extras.py` | the one conflict, on one line. `main` has `from . import interrupts, lib` (c90b3f9 removed the unused `not_yet`, `Any`, `Iterable` and `_PLAIN` of this file for ruff F401), the release line `from . import bulk, columnar, interrupts, lib, not_yet`. The release line needs `bulk` and `columnar` (`bulk.create_vertices_columns`, `columnar.Declared`, `columnar.rows_to_columns`, `bulk._usable`), and it still does not use `not_yet` | `from . import bulk, columnar, interrupts, lib`: main's ruff-clean form plus the two modules of the release line. The release line's other changes (the async create frames of #393, the `_create_chunk` of #390) merged on top of main's formatting without a hunk of their own: git placed them, and the result differs from H by exactly main's own 2+/3- of this file |
| `src/arcadedb/_native/lib.py` | NO conflict reported, and a fault all the same (the alias trap of the first rehearsal). c90b3f9 renamed the C int alias `I` to `N` in the whole signature table of `main`; the release line adds one entry that uses `I`: `arcadedb_n_gb_colp` (#390). Git merges the two without a conflict because they touch different lines, and the table then uses `I`, which `_load` no longer defines: a `NameError` on the first load of the native library. `pyflakes` found it: `undefined name 'I'` in the dry run of 2026-11-16 | `arcadedb_n_gb_colp`: `[P, L, S, S, P, I, P, L]` becomes `[P, L, S, S, P, N, P, L]`. Nothing else in the table uses `I` |

Why this is smaller than rehearsal 1: #398 (`arcadedb_n_vindex_bin`, the second `I`) and #389 (`arcadedb_n_count`, the block that conflicted with `arcadedb_n_facets`) are not in this head. The release line has no change to `docs/`, so the docs conflict of rehearsal 1 (`bulk-loads.adoc`, against #399) is gone, and the docs PRs #402, #403 and #408 of `main` merge in with nothing to resolve. Everything else (the Java files `BulkOps.java`, `NativeExtras.java`, `ReaderCalls.java`, `bulk.py`, `columnar.py` and 8 test files) is identical to H after the merge. Auto-merged with changes of both sides and no conflict: `graph.py` (a comment of #395; `main` changed one line of the file), `results.py` (#395's reader paths; `main` added 152 lines to the file) and `tests/conftest.py` (the three new files of #390 and #393 collected away on the JVM build and the `NATIVE_NOT_APPLICABLE` entry of #395; `main` changed 9 lines), and each result equals H plus only `main`'s own lines of that file (`git diff` of the result against H shows `main`'s numstat of the file since the tag, 1+/1-, 152+/0- and 9+/1-).

### Checks run on the resolved tree (light only: no pytest, no build, no container; the pull request's CI runs the real tests)

| check | result |
|---|---|
| `git diff --cached --check`, no `<<<<<<<`, `=======`, `>>>>>>>` in the tree | clean |
| `compile(src, name, "exec")` of every `src/**/*.py` and `compileall` of `src` | 0 syntax errors, compileall OK |
| `uv run --no-project --with pyflakes python -m pyflakes src` | exit 1 with two findings, both `global ... is unused` notes that are on `main` too, byte for byte: `lib.py` `global _main_thread` and `extras.py` `global _upcall_ref`. No undefined name, and no unused import (H alone has 11 findings: unused imports that main's ruff commit removed, among them four in `extras.py`, and one `undefined name 'VectorIndex'` in `core.py` that `main` does not have). So "zero findings" is not reachable: "the same two as main" is. The script's rule is zero `undefined name` and zero syntax lines |
| signature table: `core3_sigcheck.py` (the rule of `tests/test_native_lib_signature_names.py` at d53301f, with its planted fault run first, and the entries compared across the tag, `main`, H and the result) | no undefined name; tag 36, main 37, H 37, result 38 entries; none missing, none extra; `arcadedb_n_facets` (main) and `arcadedb_n_gb_colp` (release line) both present; every entry has the signature of the side that changed it (I and N compared as one C int); RESULT: OK |
| wiring: `core3_callsites.sh` | 37 `arcadedb_n_*` names used by Python, 0 without a signature; 0 signatures without a Java `@CEntryPoint` export; `arcadedb_n_gb_colp` has its table entry (lib.py:264), its `hasattr` switch `GB_COLP` (lib.py:315), its call (`bulk.py:139`, reached through `bulk.create_vertices_columns` from `NativeGraphBatch._create_chunk`, extras.py:209) and its export (`NativeExtras.java:512`); the op `create_records` of `arcadedb_n_async_bin` (#393) has its sender (`extras.py:842`, through `_send_frame`) and its Java case (`NativeExtras.java:898`), and `_flush()` is called by `_op`, `wait_completion`, `close` and the address-table call; the four JVM reader methods of #395 (`ridOf`, `vertexOrNull`, `edgeOrNull`, `elementOrNull`) are in `ReaderCalls.java` and are called from `results.py` (`get_rid`, `_element_or_none`), and `Document.get_rid` stays on the plain path in `graph.py` |
| the repo's own static hooks that need no clone of a hook repository: `uvx ruff@0.17.4 check`, `uvx black@26.10.1 --check`, `uvx isort@9.0.2 --profile black --check-only` on the 15 changed Python files (the pins of `.pre-commit-config.yaml`), and `scripts/check_no_embedded_name.py` | ruff: All checks passed; black: 15 files unchanged; isort: clean; the name check: ok. `pre-commit` itself was not run (it clones its hook repositories from GitHub) |
| the tree of the merge | the worktree `post4-core3-merge` (resolved by hand) and the merge commit that `release_post4.sh` made in its own scratch worktree from the saved patch have the same tree: `37b760d27c3d83368042291c0ecc99b20708e2fa` |

### The saved resolution

`main-merge-resolution-core3.patch` (26 lines) is a `diff -u` with `a/` and `b/` repo-relative labels, one hunk per file: `extras.py` from the conflicted state (the file as `git checkout --merge` writes it, labels `ours` and `theirs`) to the resolved state, and `lib.py` from the cleanly merged state (what `git merge-file` produces from `main`, the tag and H, checked byte for byte) to the resolved state. Re-apply it in a fresh worktree:

```bash
git worktree add --detach <dir> origin/main
cd <dir>
git merge --no-ff --no-commit origin/post4/integration-v5-core3      # exits 1 with one conflicted file, extras.py
git checkout --merge -- src/arcadedb/_native/extras.py
patch -p1 --no-backup-if-mismatch < <this folder>/main-merge-resolution-core3.patch
git add src/arcadedb/_native/extras.py src/arcadedb/_native/lib.py   # lib.py too: it did not conflict, so git staged it already, but the patch changed it after
git diff --cached --check                                             # no output
```

Changes to `release_post4.sh` made with this rehearsal (2026-11-16):
- It picks the resolution file from the integration branch name: `main-merge-resolution-<name>.patch`, with `<name>` the part of the branch after the last `/` (`integration-v5-core3`), then its shorter tails by dash (`v5-core3`, `core3`), the first file that exists, and the file without a name (`main-merge-resolution.patch`, the v2 rehearsal) as the last resort. When no file exists, the FAIL line names every file that it looked for. When a file does not apply, the FAIL line names that file.
- It now stages every file that the patch names, not only the files that conflicted. The old script added only the conflicted files, and a plain `git commit` after `git merge --no-commit` commits the index: the fix of `lib.py`, a file that did not conflict, would have stayed in the working tree and out of the merge commit (the merge commit would then have carried the broken alias, and `pyflakes` would still have passed on the working tree).
- The text of the pull request body names the files that the resolution touches.

The dry run after these changes (`dry-run-v5-core3-b-20261116.out`): the patch applies, no unmerged path, `pyflakes` no undefined name, `compileall` OK, a scratch merge commit `4f5d86498b` (18 files, 2,566 insertions, 147 deletions against main), and the only FAIL line left is the gate line of `gen_post4_figures.py` (#390 and #393 "not decided"). The preflight, the two full-matrix runs on H (G1) and the identity facts (G6) pass.

### When this patch is stale

It is tied to `main` at `4c95ed1d51`, to H at `e83947e646` and to the set #390, #393, #395. Regenerate it, do not patch it, when `main` or H moves in a file that it touches (`extras.py` line 26, the `arcadedb_n_gb_colp` entry), when a candidate joins or leaves the head (#398 brings back the `arcadedb_n_vindex_bin` entry with an `I`, #389 the `arcadedb_n_count` block that conflicts with `arcadedb_n_facets`, the docs changes of the release line the `bulk-loads.adoc` conflict), or when the signature check fails. The command that shows it: `release_post4.sh --integration <branch>`, step 3. Every regeneration reruns `core3_sigcheck.py` (usage in its docstring) and `core3_callsites.sh` (it reads the worktree `~/build-scratch/post4-core3-merge`).

### Surprises

- The alias trap is a clean merge here, not a conflict, so the conflict list of the dry run (`extras.py` alone) hides it. Only `pyflakes` (or the signature check) shows it. Keep the pyflakes line in the script, and read "1 undefined names" in a dry run as this trap first.
- `pyflakes src` is never at zero on `main` (two `global` notes). The rule is no `undefined name` and no syntax line, as the script has it.
- `main` has moved on the native side too (the facets entry point), so the merged tree has Java from both lines; it was checked only by reading (the two sets of Java files do not overlap) and not compiled. The two native test legs of the pull request's CI are the check.
