# Release checklist: bindings 26.10.1 (rehearsed 2026-10-06 in a scratch clone, nothing pushed)

Everything here was executed once in `$BUILD_SCRATCH/release-rehearsal-26101/repo` (a clone of the local repository with `origin` pushing disabled). The real run repeats the same commands in a fresh clone of GitHub, never in the shared checkout. Run every command under `bash`, not zsh. Every long job on the laptop starts with `taskset -c 4-5`.

Contents: 0 decisions for the maintainer, 1 what the rehearsal found, 2 prepare, 3 release edits, 4 build and gates, 5 push main, 6 tag and release, 7 after the tag push, 8 upstream pull request lane, 9 after the release, 10 rollback, 11 the live campaign, 12 evidence.

## 0. Decisions that need the maintainer (nothing below is decided for you)

1. Release body wording: `release-body.md` keeps your staged text. Read `release-body-changes.md` (each edit made, each addition proposed) and `release-body-unverified.md` (claims that could not be checked against the wheel). Strike what you do not want.
2. Known-issues page: `release-edits.patch` removes the 22 entries marked "Fixed in 26.10.1" (the page's own rule: entries leave when the fix ships in a release the bindings package). Say yes or no. The entry for #8872 had no "Fixed" marker although PR #8877 is in the release (stale), and it is removed too.
3. `sync-upstream.sh` allowlist: the sync prunes your own `.github/workflows/build-engine-jars.yml` because it was never put on `FORK_GITHUB_ALLOWLIST` (first sync since #141). The rehearsal adds one allowlist line as its own commit. Draft PR #164 carries the same line (and `verify-engine-jars.yml`); decide whether to land the line first or let #164 do it.
4. Landing while the campaign runs: recommended yes, with the guardrails in section 11. The post-release sync to upstream's tip (section 9) is not part of the release and should wait for a quiet moment because it touches 100 or more files outside `benchmarks/`.
5. Upstream pull request (section 8): independent of the tag; at 26.8.1 it was opened 50 minutes after our release, at 26.9.1 none followed. Decide when. Two fork-only items cross in it (section 8, findings 1 and 2).
6. Wheel size: the five Linux x86_64 wheels measured 72.76 MB each, the other 15 are projected at 68.0 to 71.6 MB (policy ceiling 100 MB decimal). No action needed; the release workflow has no size gate of its own (section 4 proposes one).
7. Draft PR #164 (release gate comparing the official jars with a source build): not merged, so this release has no such gate in the workflow. The rehearsal checked the same thing by hand (section 4, step 4.2): the 17 ArcadeDB jars from Maven Central are byte-identical to the image's.

## 1. What the rehearsal found (read before executing)

1. Sync target: `./sync-upstream.sh --until f8cd5c0364` (upstream's "Set release version to 26.10.1", full SHA `f8cd5c03647cbb1a716275620fd8b3728d9a6c6c`). Reason: `docs/development/release.md` step 1 says a stable release is built from a sync that stops at that commit. Upstream's tip is 10 commits later and starts with "Set next development version to 26.11.1-SNAPSHOT", which would make `pom.xml` read a SNAPSHOT of the next release and fail the workflow's tag-versus-pom check.
2. There is no version bump to make. The wheel version comes from the root `pom.xml`, which the sync brings (`26.10.1`). The only files that carry the number are upstream's (28 `pom.xml`, `server.json`, `studio/package.json`, `studio/package-lock.json`); our `pyproject.toml` says `0.0.0` and `_version.py` is generated at build time. `CITATION.cff` has no version.
3. The merge stops on conflicts, as 26.9.1 did, but with more of them: 23 modify/delete conflicts under `.github/` (files an earlier sync pruned and upstream changed since) and one content conflict in `.gitignore`. Resolution is in section 2. After the merge the prune removes one more upstream file (`reuse-compliance.yml`, new upstream workflow) and, without the allowlist line, one of ours (`build-engine-jars.yml`).
4. `.gitignore` will conflict again on any later sync in which upstream appends a line at the end of the file, because our results allowlist is also at the end.
5. Official engine: the wheel jars come from the `arcadedata/arcadedb:26.10.1` image (what `build.sh` and the release workflow do without `JAR_LIB_DIR`). The image was built from `d36b4ca3ae4c170abc73598e0dffa2bb58e06621`, the parent of upstream's release commit; the two trees differ only in version strings (31 files, 33 lines). All 17 ArcadeDB jars on Maven Central (`com.arcadedb:*:26.10.1`) are byte-identical to the image's.
6. Tests on the official wheel: 799 passed, 3 skipped, 9 xfailed, 0 failed (109 s, cores 4-5). The 9 xfails are the strict tripwires for upstream #9277 (4), #9278 (2), and #9281 (3), all still open upstream and all still failing as expected. No tripwire fired.
7. Preview of the post-release sync (section 9): the suite on upstream's tip snapshot gives the same 799 passed, 3 skipped, 9 xfailed; no tripwire flips yet.
8. `docs/development/release.md` disagrees with how releases are really made: it says `--title "Python release X.Y.Z"`; the real releases of 26.9.1, 26.8.1, 26.6.1, and 26.5.1.post1 are titled with the bare version, have no assets, and carry the tag message as the body. It also never says `-R`, and the default repository of `gh` in the checkout is upstream's. The doc fix is in `release-edits.patch` (section 3).
9. Section 8 findings: `tests/test_jvm_payload.py` crosses into the upstream pull request and always skips there (it needs `benchmarks/experiments`, and names internal filing numbers); two workflow comments cite fork issue numbers that resolve to unrelated upstream issues.

## 2. Prepare the merge (fresh clone, laptop)

Where: the laptop, in a new directory under your home (the scratch area is on disk; `/tmp` is tmpfs). Never in `$REPOS/humemai/arcadedb-embedded-python`: the sync script runs `git checkout upstream-main`, `git reset --hard`, and `git checkout main`, which would move the shared tree that other agents use.

```bash
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh          # id_rsa has a passphrase; do not switch to HTTPS
export REL=$BUILD_SCRATCH/release-26101       # empty or new directory
UP=f8cd5c03647cbb1a716275620fd8b3728d9a6c6c           # upstream's "Set release version to 26.10.1"
mkdir -p "$REL" && cd "$REL"
git clone --no-tags git@github.com:humemai/arcadedb-embedded-python.git repo && cd repo
git remote add upstream https://github.com/ArcadeData/arcadedb.git
git config remote.upstream.tagopt --no-tags            # right after adding the remote (tag names collide with ours)
git config remote.upstream.pushurl DISABLED            # optional: upstream can never be pushed to from here
git fetch --no-tags upstream main
git config user.name >/dev/null && git config user.email >/dev/null && echo "identity set"
test -z "$(git tag -l)" && echo "no tags in this clone"
git fetch --no-tags origin main && git rev-parse HEAD origin/main && git status -sb | head -1   # HEAD = origin/main, clean
git log upstream/main --oneline --grep "Set release version to 26.10.1"                           # f8cd5c0364
test "$(gh api repos/ArcadeData/arcadedb/git/ref/tags/26.10.1 --jq .object.sha)" = "$UP" && echo "upstream tag peels to $UP"
PRE=$(git rev-parse HEAD); echo "$PRE" > "$REL/PRE_SYNC_HEAD"                                      # the pre-merge commit
```

Check what the merge will bring (read-only):

```bash
./sync-upstream.sh --status --until "$UP"     # "main is behind f8cd5c03647c by N commit(s)"; N was 468 when rehearsed
./sync-upstream.sh --dry-run --until "$UP"
grep -m1 '<version>' pom.xml                  # 26.10.1-SNAPSHOT before the merge
```

Run the sync (the script asks `Continue with merge? [y/N]`; there is no flag to skip it):

```bash
printf y | ./sync-upstream.sh --until "$UP"; echo "exit=$?"
```

Expected, exactly as rehearsed: exit 1 and "Merge failed with conflicts" after `Automatic merge failed`. The script stops before its fork-owned restore and `.github` prune. The conflicts:

```bash
git diff --name-only --diff-filter=U | grep -v '^\.github/'    # .gitignore, and nothing else
git diff --name-only --diff-filter=U | grep -c '^\.github/'    # 23 (modify/delete: deleted in HEAD, modified upstream)
```

If the list differs (a file outside `.github/` and `.gitignore`, or a `.github` file that is on the allowlist), stop and read it; do not paste the commands below over a conflict you have not read.

Resolve (each step is the one `docs/development/sync-upstream.md` prescribes; the `.gitignore` merge keeps both sides, upstream's `/chats` line first so our results allowlist stays at the end of the file):

```bash
# a pruned .github file: resolve as a deletion
for p in $(git diff --name-only --diff-filter=U | grep '^\.github/'); do git rm --cached -q -- "$p" && rm -f -- "$p"; done
python3 $BUILD_SCRATCH/release-rehearsal-26101/resolve-gitignore.py && git add .gitignore
git diff --name-only --diff-filter=U | wc -l                   # 0
GIT_EDITOR=true git merge --continue                           # commit "Merge branch 'upstream-main'"
```

Then do what the script skipped (restore fork-owned files and CLAUDE.md, prune `.github`). The helper reuses the script's own arrays and functions, so the lists cannot drift:

```bash
cat $BUILD_SCRATCH/release-rehearsal-26101/post-conflict-steps.sh      # read it: 6 lines
bash $BUILD_SCRATCH/release-rehearsal-26101/post-conflict-steps.sh "$PRE"
# expected output: "pruned upstream file: .github/workflows/build-engine-jars.yml" and "...reuse-compliance.yml"
```

Keep our own `build-engine-jars.yml` (decision 3): restore it and put it on the allowlist as its own commit, so the next sync does not prune it either:

```bash
git restore --source="$PRE" --staged --worktree -- .github/workflows/build-engine-jars.yml
git rm --cached -q .github/workflows/reuse-compliance.yml 2>/dev/null; git status --short                # D reuse-compliance.yml only
git commit -m "sync: prune foreign .github files and restore fork-owned files after the 26.10.1 merge"      # add the trailer lines of this session
python3 - <<'PY'
p = "sync-upstream.sh"
s = open(p).read()
old = '    ".github/workflows/test-python-examples.yml"     # ours; upstream has a copy, we diverge\n'
new = old + '    ".github/workflows/build-engine-jars.yml"        # ours; not upstream (workflow_dispatch: builds the engine jars from any commit)\n'
assert s.count(old) == 1
open(p, "w").write(s.replace(old, new))
PY
bash -n sync-upstream.sh && git add sync-upstream.sh && git commit -m "sync-upstream.sh: allowlist build-engine-jars.yml, which the first sync since #141 would have pruned"
```

Verify the sync (all of these were green in the rehearsal):

```bash
./sync-upstream.sh --status --until "$UP"                      # "main already contains f8cd5c03647c"
grep -m1 '<version>' pom.xml                                   # <version>26.10.1</version>
python3 bindings/python/scripts/extract_version.py             # 26.10.1
test -z "$(git diff "$PRE" HEAD -- README.md pyproject.toml uv.lock .python-version make-upstream-pr-branch.sh CLAUDE.md)" && echo "fork-owned files unchanged"
test ! -e CLAUDE.md && echo "CLAUDE.md absent"
git ls-files .github | sort                                    # the 6 workflows we own, nothing else
git diff --stat "$PRE" HEAD -- benchmarks | wc -l              # 0: the sync touches nothing under benchmarks/
```

The version bump: none. `git diff "$PRE" HEAD --stat -- pom.xml server.json studio` shows the only files that carry the number, all arriving from upstream's release commit.

## 3. Release edits (docs only; one commit)

What changes: the known-issues page loses the 22 entries marked "Fixed in 26.10.1" (and the stale #8872 entry), five pointers to removed entries are cut, and `release.md` is corrected (title, `-R`, size gate, tag checks). `git apply` the patch from the rehearsal; if it does not apply because main moved, run the two scripts and edit `release.md` by hand from the patch.

```bash
cd "$REL/repo"
P=$BUILD_SCRATCH/release-rehearsal-26101/release-edits.patch
git apply --check "$P" && git apply "$P"
# fallback when the patch does not apply:
#   python3 $BUILD_SCRATCH/release-rehearsal-26101/known_issues_release_edit.py "+A SQL decimal literal keeps only the digits a double holds"    # prints removed and kept entries
#   python3 $BUILD_SCRATCH/release-rehearsal-26101/docs_pointer_edits.py            # each replacement must match exactly once
git diff --stat
git commit -am "docs: known issues fixed in 26.10.1 leave the page with the release; release.md matches how releases are made"   # add the trailer lines
```

Expected: `removed 23, kept 3` from the script (with the #8872 entry removed), the page keeps the Ctrl-C entry, #9277/#9278, and #9281. Remaining test docstrings that say "(known-issues.md)" in `tests/test_*_known_issues.py` refer to entries that left the page; they are comments and do not need to change for the release.

## 4. Build and gates (laptop, cores 4-5, one container or JVM job at a time)

Before every launch: `grep MemAvailable /proc/meminfo` and keep MemAvailable minus the memory cap at or above 8 GB (the laptop had about 14 GB; caps below are 4 GB).

### 4.1 Build the wheel from the official image

Without a third argument `build.sh` takes the jars from `arcadedata/arcadedb:<pom version>` (Docker Hub), which is what the release workflow does. The rehearsal wraps `docker` so `docker build` gets `--cpuset-cpus 4-5 --memory 4g` and the shared local image tags `arcadedb-python-package*` are not retagged (other agents use them): the wrapper is `$BUILD_SCRATCH/release-rehearsal-26101/shim/docker`. `CI=1` skips the last step of `build.sh`, `uv lock` and `uv sync` at the repository root, which would install torch and the other default groups (several GB) and rewrite the tracked `uv.lock`.

```bash
docker pull arcadedata/arcadedb:26.10.1
docker image inspect arcadedata/arcadedb:26.10.1 --format '{{index .RepoDigests 0}}'    # arcadedata/arcadedb@sha256:01506549bcb4a6d16af678ee43718850eba605430a3720a6b0398cb0470c710d
cd "$REL/repo/bindings/python"
CI=1 PATH=$BUILD_SCRATCH/release-rehearsal-26101/shim:$PATH taskset -c 4-5 ./scripts/build.sh linux/amd64 > "$REL/build.log" 2>&1; echo "exit=$?"
grep -a -E 'Using ArcadeDB image jars|JAR count|Python package version|Wheel file created' "$REL/build.log"       # 86 -> 63 jars, version 26.10.1
ls -l dist/*.whl && sha256sum dist/*.whl                                              # record both
git -C "$REL/repo" status --short                                                     # clean: dist/ and local-jars/ are ignored
```

About three minutes with the base images cached. The wheel is `arcadedb_embedded-26.10.1-cp312-cp312-manylinux_2_34_x86_64.whl`. It is not bit-reproducible (the bridge jar and file times differ per build), so its sha256 will not match the rehearsal's or the one CI builds; the engine jars inside will.

### 4.2 Gate: the engine in the wheel is the official one

```bash
taskset -c 4-5 bash $BUILD_SCRATCH/release-rehearsal-26101/verify-wheel-engine.sh "$REL/repo/bindings/python/dist/arcadedb_embedded-26.10.1-cp312-cp312-manylinux_2_34_x86_64.whl" 26.10.1
# PASS 63 wheel jars byte-identical to the image's; PASS 17 arcadedb jars of the image byte-identical to Maven Central's
# engine jar sha256 e2e98691a6c399f439d52f441536abf551e76d6b809d2c835d5e60061a84dc2a, buildNumber d36b4ca3ae4c170abc73598e0dffa2bb58e06621
```

The engine jar's `buildNumber` is the parent of upstream's release commit; the two trees differ only in version strings (`git diff --stat d36b4ca3ae f8cd5c0364` is 31 files, 33 insertions, 33 deletions, none under `engine/src`). Draft PR #164 would make the workflow do a source-build comparison; until it lands this hand check is the gate.

### 4.3 Gate: every wheel is under 100 MB (decimal)

```bash
for w in "$REL"/repo/bindings/python/dist/*.whl; do s=$(stat -c%s "$w"); if [ "$s" -lt 100000000 ]; then echo "OK   $s bytes  $(basename "$w")"; else echo "TOO BIG $s bytes  $(basename "$w")"; exit 1; fi; done
```

The local wheel is 72,762,547 bytes (72.76 MB), 1,688,454 bytes (2.4 percent) above 26.9.1's same wheel. The other 19 wheels are built by CI; read their sizes before you tag (section 5.3). The release workflow's `Verify wheels` step prints no size limit, so a proposed one-line gate for `release-python-packages.yml` (not applied; your call) is:

```bash
          for WHEEL_FILE in dist/*.whl; do [ "$(stat -c%s "$WHEEL_FILE")" -lt 100000000 ] || { echo "❌ $WHEEL_FILE is 100 MB or more"; exit 1; }; done
```

### 4.4 Gate: the full test suite on that wheel, in one process

The suite shares one JVM and global configuration, so always run all of it after any change. Use `python -m pytest` (`uv run pytest` hides `importorskip` skips). The dependency list is CI's.

```bash
cd "$REL" && uv venv --python 3.12 venv-test
UV_CONCURRENT_DOWNLOADS=2 taskset -c 4-5 uv pip install --python venv-test/bin/python repo/bindings/python/dist/*.whl pytest pytest-cov requests numpy "psycopg[binary]" redis neo4j pyarrow pandas "adbc-driver-postgresql>=1.12"   # add --no-config if uv complains about a find-links directory
cd repo/bindings/python
OMP_NUM_THREADS=2 systemd-run --user --scope -q -p MemoryHigh=3800M -p MemoryMax=4500M taskset -c 4-5 \
  "$REL/venv-test/bin/python" -m pytest tests/ -v --tb=short -rsxX -p no:cacheprovider --junitxml="$REL/test-results.xml" 2>&1 | tee "$REL/pytest-full.log" | tail -25
grep -c 'could not import' "$REL/test-results.xml"        # 0: CI fails the build on any skip for a missing import
```

Expected, as rehearsed: `799 passed, 3 skipped, 9 xfailed` in about 110 seconds. The skips are `test_export_graphml` and `test_export_graphson` (the wheel does not bundle `arcadedb-gremlin`) and `test_faulthandler_is_off_on_windows`. The 9 xfails are `test_count_pushdown_known_issues.py` (#9277 x4, #9278 x2, #9281 x3). Anything else, or an XPASS, is a finding: a strict tripwire that fires means the engine fixed that bug, and its known-issues entry and the test change in the same commit.

### 4.5 Gate: the examples that CI runs

The extracted steps of `test-python-examples.yml` ("Download datasets" and "Run all examples", unmodified except that `uv pip install --system` is dropped) run against the wheel in a second venv with torch (CPU), `sentence-transformers`, `tqdm`, `py7zr`, and `lxml`. Start it with `taskset -c 4-5` around the whole runner and thread caps (`OMP_NUM_THREADS=2`, `TOKENIZERS_PARALLELISM=false`), because torch and the tokenizers start their own pools:

```bash
cd $BUILD_SCRATCH/release-rehearsal-26101
systemd-run --user --scope -q --unit=rehearsal26101-examples -p MemoryHigh=4G -p MemoryMax=5G -p MemorySwapMax=0 bash -c './run-examples-pinned.sh > logs/examples-full.log 2>&1'
for p in $(cat /sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service/app.slice/rehearsal26101-examples.scope/cgroup.procs); do taskset -cp $p; done   # a few seconds after the start, and again later: every PID 4,5
```

Result in the rehearsal (cores 4-5, official wheel, Python 3.12): **26 of 26 examples passed, 0 failed, 0 skipped** (`Total: 26, Passed: 26, Failed: 0, Skipped: 0`); all three datasets were reachable (`SKIPPED_DATASETS=[]`). The dataset step took 24 minutes (embedding the Stack Overflow vectors on two cores) and the examples 37 minutes (12:53 to 13:31 on 2026-10-06); on CI's four-core runners 26.9.1's jobs took 16 to 38 minutes in all. Example 10 passed its answer check against the `python_memory` reference (`compare_query_hashes.py`). Read the example logs, not only the summary: example 13's log carries two `SEVERE ... Attempt to close channel` lines and one `ParallelTypeScan ... InterruptedIOException` warning where a cancelled parallel scan interrupted a page read; the example passed and the database closed, so it is log noise, not a failure (upstream fixed the close hang, #8944), but it is new with 26.10.1's parallel scan and worth a look upstream if it grows.

### 4.6 Gate: documentation builds strictly, links resolve

```bash
cd "$REL/repo"
uv venv --python 3.12 "$REL/venv-docs" && uv pip install --python "$REL/venv-docs/bin/python" mkdocs mkdocs-material mkdocs-git-revision-date-localized-plugin mkdocs-macros-plugin mike
nice -n 10 taskset -c 4-5 "$REL/venv-docs/bin/python" -m mkdocs build --strict -f bindings/python/mkdocs.yml -d "$REL/site"   # "Documentation built in ~30 seconds", exit 0
```

This is the link check the project uses (`documentation.md` and `release.md` name it); it covers internal links and anchors. The rehearsal also fetched all 85 external URLs found in the docs sources: 85 answered 200 (one local `127.0.0.1` URL skipped). Material for MkDocs prints a warning banner about MkDocs 2.0; it is not a build warning.

### 4.7 Gate: workflow hygiene and formatting (the checks upstream runs and we did not)

```bash
cd "$REL/repo"
python3 $BUILD_SCRATCH/release-rehearsal-26101/check-sha-pins.py .github/workflows/*.yml          # 0 not pinned
mapfile -t F < <(git ls-files 'bindings/python/**'); nice -n 10 taskset -c 4-5 uvx pre-commit run --files "${F[@]}"   # all Passed or Skipped, no file modified
```

(`mapfile` or an array is required: in zsh an unquoted `$(git ls-files ...)` is one word and pre-commit reports "no files to check" for every hook while exiting 0.)

## 5. Push main and let CI prove it (GitHub)

Freeze main for the window between the last fetch and the tag: if one of your PRs merges in between, `git push origin main` is rejected as non-fast-forward, and the fix is a merge of `origin/main` plus a re-run of 4.4 and 4.6 (the likely collision is `known-issues.md`, where a new entry meets the removal).

```bash
cd "$REL/repo"
git fetch --no-tags origin main && test -z "$(git log HEAD..origin/main --oneline)" && echo "origin/main has nothing we lack"
git push origin main                    # fast-forward; no force, ever
test "$(git ls-remote origin refs/heads/main | cut -f1)" = "$(git rev-parse HEAD)" && echo "origin/main = our HEAD"
```

The push triggers `Test Python Bindings` (path-filtered to `bindings/python/**`, which the merge touches through `scripts/Dockerfile.build` and `scripts/jar_exclusions.txt`), `Test Python Examples`, and `Lint Workflows`. Nothing on mini reacts to a push.

```bash
gh run list -R humemai/arcadedb-embedded-python --branch main --limit 6 --json databaseId,workflowName,status,conclusion,headSha,createdAt
RUN_B=<id of "Test Python Bindings">; RUN_E=<id of "Test Python Examples">
gh run watch "$RUN_B" -R humemai/arcadedb-embedded-python --exit-status      # about 5 minutes (20 test jobs plus bandit and the floor audit)
gh run watch "$RUN_E" -R humemai/arcadedb-embedded-python --exit-status      # about 35 minutes (20 example jobs; 26.9.1 took 16 to 38 minutes per job)
```

"Green" is not enough: read that the examples ran. In the examples run, every job's step summary must say `Skipped: 0` (a dataset host outage prints a warning and skips the examples that need it):

```bash
gh run view "$RUN_E" -R humemai/arcadedb-embedded-python --log 2>/dev/null | grep -a -E 'Skipped: |dataset .* unavailable|SKIP ' | sort | uniq -c
```

### 5.3 Read the sizes of all 20 wheels before the tag

The push run of `Test Python Bindings` builds the 20 wheels from the same official image the release run will use (the pom reads `26.10.1` now), and keeps them as artifacts for 7 days:

```bash
cd "$REL" && rm -rf ci-wheels && mkdir ci-wheels
gh run download "$RUN_B" -R humemai/arcadedb-embedded-python -p 'wheel-*-py*' -D ci-wheels
ls ci-wheels/*/*.whl | wc -l                                                            # 20
for w in ci-wheels/*/*.whl; do s=$(stat -c%s "$w"); printf '%12d %s\n' "$s" "$(basename "$w")"; done | sort -n | tail -3
for w in ci-wheels/*/*.whl; do [ "$(stat -c%s "$w")" -lt 100000000 ] || { echo "TOO BIG: $w"; exit 1; }; done && echo "all 20 under 100 MB"
```

Projection from 26.9.1's PyPI sizes plus the jars' growth (+1.69 MB, platform independent): macOS arm64 about 68.0 MB, Windows about 69.3 to 69.7 MB, Linux aarch64 about 71.6 MB, Linux x86_64 72.76 MB (measured locally: the projection method gave 72.76 MB for the same wheel). Anything at or above 95 MB is a stop: see the drop list in the evidence section.

## 6. Tag, check, and release (GitHub; this is the point of no return for PyPI)

Our tag has the same name as upstream's (`26.10.1`) but peels to a different commit: upstream's peels to `f8cd5c03647cbb1a716275620fd8b3728d9a6c6c`; ours will be the tested HEAD, a commit that has it as an ancestor (the sync merge sits below it) but is not it (compare: ours `26.9.1` peels to `8a58669e59693c8c2d4e688dc052ba5c65555b41`, upstream's `26.9.1` to `b6a92623554bb332d7564de19fbd9fdbc2d1d45e`). If upstream's tag were ever in this clone, `git tag -a` would refuse while `git push origin 26.10.1` would still publish upstream's commit and trigger a release of the wrong tree. Never fetch upstream tags: always `git fetch --no-tags upstream main`, and keep `git config remote.upstream.tagopt --no-tags` (section 2).

```bash
cd "$REL/repo"
BODY=$BUILD_SCRATCH/release-rehearsal-26101/release-body.md      # the maintainer's reviewed copy
UP=f8cd5c03647cbb1a716275620fd8b3728d9a6c6c
HEADSHA=$(git rev-parse HEAD)
test "$HEADSHA" = "$(git ls-remote origin refs/heads/main | cut -f1)" && echo "HEAD is the commit CI tested"

# immediately before `git tag -a`
test -z "$(git tag -l 26.10.1)"                    && echo "no local tag 26.10.1"
test -z "$(git ls-remote --tags origin 26.10.1)"   && echo "no remote tag 26.10.1"
git remote get-url upstream; git config remote.upstream.tagopt                                   # --no-tags

git tag -a 26.10.1 -F "$BODY"

# after tagging, before the push
git cat-file -t 26.10.1                                                       # tag (annotated, not lightweight)
test "$(git rev-parse '26.10.1^{}')" =  "$HEADSHA" && echo "tag peels to the tested HEAD"
test "$(git rev-parse '26.10.1^{}')" != "$UP"      && echo "tag does NOT peel to upstream's release commit"
git merge-base --is-ancestor "$UP" '26.10.1^{}'     && echo "upstream's release commit is an ancestor (not equal: checked above)"
git tag -l --format='%(refname:short) %(taggername) %(objecttype)' 26.10.1
```

Every `echo` above must print. If one of the three checks after tagging fails, `git tag -d 26.10.1` and find out why before anything else. A tag message given with `-F` loses its lines that start with `#`: our 26.9.1 tag message has no `##` headings while its release body has them; add `--cleanup=verbatim` to `git tag -a` if you want them identical. Then:

```bash
git push origin 26.10.1                                                       # triggers release-python-packages.yml and deploy-python-docs.yml
git ls-remote origin 'refs/tags/26.10.1^{}' | cut -f1                         # = HEADSHA
# ALWAYS -R: the default repository of gh in a checkout of this project is ArcadeData/arcadedb, and a release or tag created there is a disaster
gh release create 26.10.1 -R humemai/arcadedb-embedded-python --verify-tag --title "26.10.1" --notes-file "$BODY"
gh release view 26.10.1 -R humemai/arcadedb-embedded-python --json name,tagName,assets,isPrerelease,isDraft,targetCommitish,url
```

Real format of our releases (26.9.1, 26.8.1): name is the bare version, `assets` is empty, not a prerelease, `targetCommitish` is `main`, and the body is the same text as the annotated tag message. `release.md` used to say `--title "Python release X.Y.Z"`; the edit in section 3 fixes that.

What the tag push triggers: `Build and Release Python Packages to PyPI` (`release-python-packages.yml`: validate version, run both test workflows on all 20 platform and Python combinations with `BUILD_VERSION=26.10.1`, then `publish` to PyPI, which has `continue-on-error: true`) and `Deploy MkDocs to GitHub Pages` (`deploy-python-docs.yml`, under a minute, deploys the docs of the tagged commit as `26.10.1` and `latest`; it does not wait for the release). The release workflow took 41.2 minutes for 26.9.1 and 44.9 to 51.7 minutes for the 26.8.1 line (48.8 for the tag itself); the docs run took 0.8 minutes each time. Plan for 45 to 55 minutes.

Dry-run of the version check the first job does, rehearsed in the clone with the tag in place:

```bash
cd bindings/python && TAG=26.10.1; POM=$(python3 scripts/extract_version.py --format=docker)
test "$(echo "$TAG" | sed -E 's/\.(dev|post|rc|a|b)[0-9]+$//')" = "$(echo "$POM" | sed 's/-SNAPSHOT$//' | sed 's/-RC.*//')" && echo "validate-version would pass ($TAG vs pom $POM)"
```

## 7. After the tag push

Everything here is read-only against GitHub and PyPI. `$BUILD_SCRATCH/release-rehearsal-26101/after-tag-verify.sh` runs (b) to (e) in one go and prints PASS or FAIL per check (rehearsed against 26.9.1: file set, sizes, and `pip download` for four platforms pass; the artifact comparison fails there only because 26.9.1's artifacts are older than the 7-day retention, and the known-issues page did not exist in 26.9.1). The commands it contains are spelled out below so each can be run alone.

### (a) Watch the release workflow and read the publish job's own conclusion

The `publish` job has `continue-on-error: true`, so the run turns green even when the PyPI upload fails. Read the job and its step, not the run.

```bash
R=humemai/arcadedb-embedded-python
gh run list -R $R --workflow release-python-packages.yml --limit 3 --json databaseId,headBranch,status,conclusion,createdAt   # headBranch is the tag, 26.10.1
RUN=<databaseId whose headBranch is 26.10.1>
gh run watch "$RUN" -R $R --exit-status                                       # 45 to 55 minutes; ctrl-C leaves the run alone
gh api "repos/$R/actions/runs/$RUN/jobs" --paginate --jq '.jobs[] | select(.name|startswith("Publish")) | {name, status, conclusion, steps: [.steps[] | {name, conclusion}]}'
# required: status completed, conclusion success, and the step "Publish to PyPI" conclusion success
```

Also check the other jobs did their work: `gh run view $RUN -R $R --json jobs --jq '[.jobs[] | select(.conclusion != "success")] | length'` is 0, and `Validate Version Compatibility` printed `Version compatibility check passed!`.

### (b) The PyPI file set against the 26.9.1 set

26.9.1 has exactly 20 files: `cp310` to `cp314` times `macosx_11_0_arm64`, `manylinux_2_34_aarch64`, `manylinux_2_34_x86_64`, and `win_amd64`, 63.2 to 67.96 MiB (66.3 to 71.1 MB) each.

```bash
curl -fsS https://pypi.org/pypi/arcadedb-embedded/26.10.1/json -o new.json
curl -fsS https://pypi.org/pypi/arcadedb-embedded/26.9.1/json  -o old.json
python3 - <<'PY'
import json
new, old = json.load(open("new.json")), json.load(open("old.json"))
want = {u["filename"].replace("26.9.1", "26.10.1") for u in old["urls"]}
have = {u["filename"]: u for u in new["urls"]}
print(len(have), "files;", "missing:", sorted(want - set(have)), "extra:", sorted(set(have) - want))
print("largest:", max(u["size"] for u in have.values()) / 1e6, "MB; yanked:", [f for f, u in have.items() if u["yanked"]])
PY
```

Required: 20 files, nothing missing or extra, largest under 100 MB (projected 72.8 MB), nothing yanked.

### (c) Each file's sha256 on PyPI against the artifact the workflow built

```bash
gh run download "$RUN" -R $R -p 'wheel-*-py*' -D dl          # the 20 wheels (artifacts live 7 days)
python3 - <<'PY'
import json, hashlib, pathlib
new = json.load(open("new.json")); art = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in pathlib.Path("dl").rglob("*.whl")}
bad = [u["filename"] for u in new["urls"] if art.get(u["filename"]) != u["digests"]["sha256"]]
print(len(new["urls"]), "PyPI files,", len(art), "artifacts, mismatches:", bad)
PY
```

### (d) A fresh install from PyPI works, on every platform it resolves for

```bash
for plat in manylinux_2_34_x86_64 manylinux_2_34_aarch64 macosx_11_0_arm64 win_amd64; do
  uvx pip download --no-deps --only-binary=:all: --platform $plat --python-version 3.12 arcadedb-embedded==26.10.1 -d "pipdl-$plat" >/dev/null && echo "resolves: $plat"
done
for py in 3.12 3.14; do
  uv venv --python $py "v$py" && uv pip install --no-cache --python "v$py/bin/python" arcadedb-embedded==26.10.1
  taskset -c 4-5 "v$py/bin/python" - <<'PY'
import hashlib, pathlib, tempfile, os, zipfile
import arcadedb_embedded as adb
assert adb.__version__ == "26.10.1", adb.__version__
eng = pathlib.Path(adb.__file__).parent / "jars" / "arcadedb-engine-26.10.1.jar"
sha = hashlib.sha256(eng.read_bytes()).hexdigest()
props = zipfile.ZipFile(eng).read("com/arcadedb/arcadedb.properties").decode()
build = [l.split("=", 1)[1].strip() for l in props.splitlines() if l.startswith("buildNumber")][0]
assert sha == "e2e98691a6c399f439d52f441536abf551e76d6b809d2c835d5e60061a84dc2a", sha          # the official engine jar (Maven Central and the image)
assert build == "d36b4ca3ae4c170abc73598e0dffa2bb58e06621", build                              # upstream commit the engine was built from
with tempfile.TemporaryDirectory() as d, adb.create_database(os.path.join(d, "smoke"), jvm_kwargs={"heap_size": "1g"}) as db:
    db.command("sql", "CREATE VERTEX TYPE P")
    with db.transaction():
        db.command("sql", "CREATE VERTEX P SET name = 'Ada'")
    assert db.query("sql", "SELECT name FROM P").to_list()[0]["name"] == "Ada"
    assert db.query("opencypher", "MATCH (n:P) RETURN n.name AS name").to_list()[0]["name"] == "Ada"
print("SMOKE OK", adb.__version__, sha[:12], build[:10])
PY
done
```

A resolve for `manylinux`, `macosx`, and `win_amd64` proves each platform's wheel exists and satisfies pip's tag rules; only a Linux x86_64 host can import the Linux wheel. The Linux aarch64, macOS, and Windows wheels are exercised by the release workflow's own test jobs on native runners (see (a)).

### (e) Documentation deployment

```bash
gh run list -R $R --workflow deploy-python-docs.yml --limit 2 --json databaseId,headBranch,conclusion,createdAt      # headBranch 26.10.1, success (about 1 minute)
curl -fsS https://docs.humem.ai/arcadedb/versions.json | python3 -c 'import json,sys; v=json.load(sys.stdin); print(v[0]); assert v[0]["version"]=="26.10.1" and "latest" in v[0]["aliases"]'
curl -fsS -o /dev/null -w '%{http_code}\n' https://docs.humem.ai/arcadedb/26.10.1/guide/known-issues/     # 200
curl -fsS -o /dev/null -w '%{http_code}\n' https://docs.humem.ai/arcadedb/latest/guide/known-issues/       # 200 (the release body links this URL)
```

The version selector reads the same `versions.json`. Also open the live page once: the release notes link must not 404.

### (f) A wheel is missing, or the upload failed

The `publish` step is `pypa/gh-action-pypi-publish@release/v1` with no `skip-existing`, with `environment: pypi` and trusted publishing (`id-token: write`, no token). Consequences:

1. Re-running the publish job alone (`gh run rerun $RUN -R $R --job <publish job id>`) works only if no file was uploaded: with files already on PyPI the action fails on "File already exists" (PyPI never lets a filename be reused), and nothing new is uploaded.
2. For a partial upload (some of the 20 present), do not re-run the whole workflow; add `with: skip-existing: true` to the publish step in a commit on `main` and re-run the failed job from a ref that has it, or upload the missing wheels from the run's artifacts with `uvx twine upload --skip-existing dl/*/*.whl`. Both need credentials only you can supply: a PyPI token for `twine`, or the trusted publisher entry (repository `humemai/arcadedb-embedded-python`, workflow `release-python-packages.yml`, environment `pypi`), which accepts only that workflow on that environment.
3. A wheel that PyPI rejects for size or content leaves the release incomplete for that platform; fix the cause, publish `26.10.1.post1` (never reuse the filename), and say so in the release notes.
4. Check the `pypi` environment's required reviewers, if any: the publish job waits for approval and the run shows "waiting".

### (g) Rolling back

Can be rolled back: the GitHub release (`gh release delete 26.10.1 -R $R --yes`, or edit it and tick "Set as a pre-release"), the pushed tag (`git push origin :refs/tags/26.10.1` plus `git tag -d 26.10.1`; it does not stop a workflow already running, and `gh run cancel $RUN -R $R` before `publish` starts does), and the docs: `latest` and the version (commands in `release.md`, "Rolling Back a Release": `mike delete ... 26.10.1` and `mike alias --update-aliases ... 26.9.1 latest` from a `humemai-docs/` checkout, which pushes to `humemai/humemai-docs`).

Cannot be rolled back: PyPI files. They are immutable and filenames are never reusable. The only remedy is to yank (Manage, the release, Options, Yank): a yanked release stays installable for pinned installs and is skipped by unpinned ones; then ship `26.10.1.post1`. Nor can main be rolled back by force (never force-push main; mini pulls it): a bad merge is repaired with a new commit or `git revert -m 1`.

Before the tag push everything is local or on `main` only: delete the clone and nothing is lost; if `main` was already pushed, the repair is forward.

## 8. The upstream pull request lane (`python-bindings` branch to ArcadeData/arcadedb)

Rehearsed in the same clone. The branch is regenerated from `main` on top of the `upstream-main` mirror and never edited by hand (`upstream-pr.md`); the pushing form of the script force-pushes `python-bindings` to `origin`, so run only `--no-push` until you have read the result. Run it in the release clone, not in the shared checkout: it runs `git checkout -B python-bindings upstream-main` and moves the working tree.

```bash
cd "$REL/repo"
git status --short                                     # empty: the script refuses to run with tracked changes
git branch --show-current                              # main
./sync-upstream.sh --status --until f8cd5c03647cbb1a716275620fd8b3728d9a6c6c     # upstream-main sits at the release commit after step 2
./make-upstream-pr-branch.sh --no-push                 # "93 files changed, 8847 insertions(+), 1477 deletions(-)" when rehearsed (94 and 8934 before the `test_jvm_payload.py` exclusion below); no "New top-level entries" warning
git branch --show-current                              # main again (the script returns to it)
```

What crosses (inspect before anything is pushed):

```bash
git diff --name-status upstream-main python-bindings | awk '{print $NF}' | grep -v '^bindings/python/'     # exactly the two test workflows
git diff --name-status upstream-main python-bindings | awk '{print $1}' | sort | uniq -c                    # 69 M, 24 A, no D
git diff --name-status upstream-main python-bindings | awk '{print $NF}' | grep '^bindings/python/' | cut -d/ -f3 | sort | uniq -c    # examples 24, pyproject.toml 1, README.md 1, scripts 2, src 18, tests 45
comm -13 <(git ls-tree --name-only upstream-main bindings/python/ | LC_ALL=C sort) <(git ls-tree --name-only python-bindings bindings/python/ | LC_ALL=C sort)   # empty: no new top-level entry, the script's warning stayed silent
git ls-tree -r --name-only python-bindings | grep -E '^(benchmarks|\.notes|bindings/python/(docs|mkdocs|dist|local-jars|log|site))' ; echo "rc=$? (1 = nothing)"
```

Findings in what crosses (decisions for you; the rehearsal changed nothing in the real tree):

1. `bindings/python/tests/test_jvm_payload.py` (new, 2 tests) crosses. It imports the checker from `benchmarks/experiments/jvm_payload_check.py`, which never crosses, so upstream's CI skips both tests with "benchmarks/experiments is not checked out" (CI's skip guard only fails on "could not import", so it stays green), and its docstring names internal filing numbers (`BUGS F116, F117, F118`). Fix in the clone for the rehearsal (commit `57733affc4`, `pr-lane-fix.patch`): add `bindings/python/tests/test_jvm_payload.py` to `EXCLUDE_PATHS` in `make-upstream-pr-branch.sh`. The real fix goes through our own PR; the figures in this section are with the fix.
2. Two crossing workflows cite fork issue numbers in comments (`issue #10` for the Windows capture, `#12` for example 10, `#6889`) that read as links to unrelated upstream issues. Cosmetic; reword in our own PR if you care.
3. Nothing else: no benchmark harness, notes, result archives, `docs/`, `mkdocs.yml`, or fork tooling crossed (checked with the `git ls-tree` line above and a scan of the added lines for `BUGS F`, `benchmarks/experiments`, `.notes`, `~`; the only hits are in finding 1).

Run the suite on the branch's own tree (the layout upstream will use) and upstream's own checks over everything that crosses (their pre-commit configuration is in the branch; the doc's command, with an array because zsh does not split):

```bash
git worktree add ../prbranch python-bindings && cd ../prbranch
(cd bindings/python && OMP_NUM_THREADS=2 taskset -c 4-5 "$REL/venv-test/bin/python" -m pytest tests/ -q -rs -p no:cacheprovider)   # 790 passed, 10 skipped, 9 xfailed when rehearsed: the 7 skips are tests/test_docs_examples.py "bindings/python/docs is not present on this branch" (as upstream has always seen them), 2 GraphML, 1 Windows
mapfile -t F < <(git ls-files 'bindings/python/**' .github/workflows/test-python-bindings.yml .github/workflows/test-python-examples.yml)
nice -n 10 taskset -c 4-5 uvx pre-commit run --files "${F[@]}"          # 129 files: helmlint, whitespace, EOF, line endings, credentials, private key, yaml, black, isort, shfmt Passed; json, xml, actionlint, yaml formatter, prettier Skipped (no files)
python3 $BUILD_SCRATCH/release-rehearsal-26101/check-sha-pins.py .github/workflows/test-python-bindings.yml .github/workflows/test-python-examples.yml   # 29 uses: lines, 0 not pinned (the rule of zgosalvez/github-actions-ensure-sha-pinned-actions)
nice -n 10 taskset -c 4-5 uvx reuse lint                                # upstream's new REUSE gate (their PR #9106): 7852 of 7852 files compliant
git status --short                                                      # empty: no hook modified a file
```

No finding: every hook passed or skipped and none rewrote a file. Note for the record: upstream's `prettier` hook has `types: [java, xml]`, which pre-commit reads as "both", so it never matches a file; the Java bridge source is not format-checked by it. The same command run over all 307 tracked `bindings/python` files on `main` (what our own `pre-commit` job runs) also passes.

What upstream's CI will run on the pull request (their workflows, `on: pull_request`): our two test workflows (path filter `bindings/python/**` matches), `Java CI - test` (`mvn-test.yml`; it ignores a PR that touches only `bindings/python/**`, but this PR also touches `.github/workflows/test-python-*.yml`, so it runs; on the last bindings PR, #6889, it ran build-and-package, builder-tests, coverage-report, ha-integration-tests, and the C# and Go e2e jobs), `REUSE Compliance`, `Meterian`, Codacy, CodeRabbit, `claude-review`, and Mergify. On #6889 `CI Status`, `claude-review`, `coverage-report`, and `ha-integration-tests` were red and unrelated to bindings, and the PR merged. The test workflows run on the merge of the branch into upstream's `main`, so they download `arcadedata/arcadedb:<pom version of upstream's tip>`: 26.11.1-SNAPSHOT today (the image exists, built 2026-10-06 02:34 UTC from `44bf861349`). That is the engine the pull request is tested against, not 26.10.1: see section 9 for what that does to the strict tripwires.

Draft of the title and body: `$BUILD_SCRATCH/release-rehearsal-26101/upstream-pr-body.md` (written by hand in plain sentences, no private benchmark work). To open it, after pushing the branch:

```bash
./make-upstream-pr-branch.sh                            # the pushing form: git push -f origin python-bindings (ours, not upstream's)
gh pr create -R ArcadeData/arcadedb --base main --head humemai:python-bindings --title "<first line of the draft>" --body-file <the draft without its first line>     # a GitHub write to upstream: yours to run
```

When, relative to the release: independent in mechanics (a different branch, no tag involved, the release never waits for it and it never waits for the release), and in practice after. History: 26.8.1 was released on our side at 2026-08-03 22:49Z and upstream PR #5807 ("Update Python bindings for 26.8.1") was opened at 23:39Z, 50 minutes later, saying "everything here has been shipping on PyPI as arcadedb-embedded, most recently 26.8.1"; it merged the next day. For 26.9.1 (released 2026-09-06 02:52Z) no pull request followed: the last one, #6889, was opened and merged on 2026-08-29, before the release, and the `python-bindings` branch on GitHub still points at that regeneration (`a9f813ffd3`, 2026-08-29). So the lane is optional per release; the draft body assumes it runs after the release is on PyPI. Regenerate the branch after any later sync (the script is idempotent), because it is built on whatever `upstream-main` is.

## 9. After the release: return `main` to upstream's development line (not part of the release; hold until the campaign is done)

`release.md` step 6: a normal sync brings the next `-SNAPSHOT` version; there is no version bump to make.

```bash
cd "$REL/repo"
git fetch --no-tags upstream main
./sync-upstream.sh --status                         # upstream tip: 44bf861349 when rehearsed, 10 commits after the release commit
printf y | ./sync-upstream.sh                       # expect conflicts again if upstream touched pruned .github files or appended to .gitignore: section 2
```

What this brings (rehearsed by reading `git log f8cd5c0364..upstream/main`): `Set next development version to 26.11.1-SNAPSHOT` (so `pom.xml` reads a SNAPSHOT and a wheel built after it is `26.11.1.dev0`), `Update package-lock.json`, `chore: disabled headless and minimal releases`, PR #9284 (a rewrite of the LSQB Q9 anti-join count push-down and merged-view caches, #9282), and a license allowlist change.

Preview of what this sync will do to the tripwires (rehearsed, nothing in the clone's `main` touched): the Docker Hub image `arcadedata/arcadedb:26.11.1-SNAPSHOT` (digest `sha256:0c3dd4b0b47650e5e99f1cfd2fca83c20dcb8eaa002250e07eaa7524b7714c19`, built 2026-10-06 02:34 UTC from upstream's tip `44bf861349769ce7d7a7567258bd0d6ee9d5d818`, the same commit this sync would reach) was unpacked, its jars filtered by `jar_exclusions.txt`, and swapped into a copy-mode venv of the 26.10.1 wheel (same bridge jar). The full suite there gave **799 passed, 3 skipped, 9 xfailed in 202 s**, the same counts as on the official engine: no strict tripwire fired, including #9277 and #9278, although PR #9284 (#9282) rewrote the count anti-join push-down the day after the release. So the post-release sync and the upstream pull request's CI (which tests against that same moving image) should be green, but the image changes every night: run the suite again on the day, and when a tripwire does fire, the engine fixed that bug and its known-issues entry and test change in the same commit. (A jar swap is not a source build; the check that the snapshot engine, not the 26.10.1 jars, ran is that the jar names in the venv were `arcadedb-engine-26.11.1-SNAPSHOT.jar` and friends.)

Then build against the snapshot image (`build.sh` without a third argument pulls `arcadedata/arcadedb:26.11.1-SNAPSHOT`, a moving image), run the full suite, and push only if it is green; the same applies to `python-bindings` for the upstream pull request (section 8), whose CI will meet the same snapshot.

## 10. Rollback summary

| Point reached | What exists | How to undo | Cannot be undone |
| --- | --- | --- | --- |
| Clone only (sections 2 to 4) | local commits in `$REL/repo` | delete the clone | nothing |
| `main` pushed (5) | one fast-forward of `origin/main`; CI runs; mini may have pulled it | add a repair commit or `git revert -m 1 <merge>`; never force-push | the push itself (mini pulls main) |
| Tag pushed (6) | tag, `release-python-packages.yml`, `deploy-python-docs.yml` | cancel the run before `publish`: `gh run cancel $RUN -R humemai/arcadedb-embedded-python`; delete the tag: `git push origin :refs/tags/26.10.1` and `git tag -d 26.10.1` | nothing yet if `publish` has not started |
| GitHub release created | release page | `gh release delete 26.10.1 -R humemai/arcadedb-embedded-python --yes`, or mark it a pre-release | nothing (no assets) |
| Docs deployed | `26.10.1` and `latest` on docs.humem.ai | `mike delete` and `mike alias --update-aliases 26.9.1 latest` from a `humemai-docs/` checkout (commands in `release.md`) | cached copies, for a few minutes |
| PyPI files uploaded (7) | up to 20 immutable files | yank in the PyPI web interface (Manage, release, Options, Yank); ship `26.10.1.post1` for a fix | the files and their names: a filename is never reusable |

## 11. Interaction with the live campaign on mini (recommendation: the release can land now)

Facts, checked in the rehearsal clone against the pre-merge main (`3bbd734fb1`):

1. The sync changes 532 files (169 added, 363 modified), none of them under `benchmarks/`: `git diff --stat "$PRE" HEAD -- benchmarks` is empty, and so is `git diff --stat main..<result> -- benchmarks/experiments`. Top-level counts: `engine` 271, `server` 56, `ha-raft` 43, `gremlin` 23, `mongodbw` 17, `bolt` 17, `studio` 15, `postgresw` 14, `redisw` 13, `e2e-csharp` 9, `network` 7, `e2e-go` 6, then single digits for the other Maven modules, plus 7 root files (`.gitignore`, `.pre-commit-config.yaml`, `ATTRIBUTIONS.md`, `REUSE.toml`, `pom.xml`, `server.json`, and our `sync-upstream.sh`). `.notes/` is not tracked in this repository (it has its own local git and no remote), so nothing there moves.
2. Under `bindings/python` the sync itself changes two files by 3 lines each (SPDX headers in `scripts/Dockerfile.build` and `scripts/jar_exclusions.txt`, from upstream's REUSE commit). The release edits (section 3) touch only `docs/`. Anything else under `bindings/python` that mini receives comes from your own merged PRs, which land with or without the release.
3. `.gitignore` gains one line (`/chats`). The results allowlist (`benchmarks/experiments/results/**` with its few named exceptions) is untouched, so no raw result becomes trackable and `runs.jsonl` stays ignored. The old failure (a checkout reverting a tracked `runs.jsonl` mid-campaign) cannot recur through this change: nothing the campaign writes is tracked, and the release is built in a separate clone, never in a checkout that holds live data.
4. What the campaign reads from the checkout: its own scripts under `benchmarks/experiments` and the pinned wheel and images. The only references into `bindings/python` are `build_c25_wheel.sh`, `verify_pair_c25.sh`, and `make_october_stages.py`, which read `bindings/python/scripts/build.sh` and `bindings/python/dist/*.whl` (`dist/` is untracked, so a pull cannot touch it), and `jvm_payload_check.py`, a static lint. The October arms run the local wheel `arcadedb_embedded-26.10.1.dev0` and a pinned image; `build_images.sh` pins `arcadedb-embedded==26.8.1` for older arms. No script installs `arcadedb-embedded` unpinned from PyPI, so publishing `26.10.1` changes nothing a stage resolves. (A later re-pin built from a main whose pom reads `26.10.1` will name its wheel `26.10.1`, not `26.10.1.dev0`; that is the re-pin's business, not this release's.)
5. Mini's `git pull --ff-only` at the start of a stage is a fast-forward if mini's `main` is an ancestor of the release commit (the merge commit has the old main as its first parent). It adds 169 files under Maven module directories; it fails only if an untracked file sits at one of those paths. Read-only check for your session on mini, after a `git fetch`: `comm -12 <(git status --porcelain | sed -n 's/^?? //p' | sort) <(git diff --name-only --diff-filter=A HEAD origin/main | sort)` must print nothing. It also fetches the new tag `26.10.1` (ours; harmless).

Recommendation: land the release (sections 2 to 7) while the campaign runs: no tracked path the campaign reads changes. Keep to these guardrails:

1. Build and push from the fresh clone only. Never run `sync-upstream.sh`, `git checkout`, or `git reset` in a checkout that a stage uses.
2. Push once (one fast-forward of `main`) and do not force-push.
3. Hold the post-release sync of section 9 until after the last stage's ALL-DONE (expected about 2026-10-12): it moves `main` onto upstream's tip, 100 or more files outside `benchmarks/`, and a changed instrument or engine mid-run is the thing the campaign avoids. The upstream pull request lane (section 8) never touches `main`, so it can run any time.
4. Do not re-pin the campaign for this release. The official 26.10.1 wheel arrives in the campaign only at the planned re-pin.

## 12. Evidence from the rehearsal (2026-10-06, laptop, cores 4-5)

Base and targets: GitHub `main` at rehearsal start `3bbd734fb1c6f51f2e4e2cb50ca72d1d242dd05b` (the local checkout was 5 commits behind it; the clone fast-forwarded to it, which the real run does with its fresh clone); upstream release commit `f8cd5c03647cbb1a716275620fd8b3728d9a6c6c` (tag `26.10.1` is a lightweight tag on it, `gh api repos/ArcadeData/arcadedb/git/ref/tags/26.10.1`); upstream tip at the time `44bf861349769ce7d7a7567258bd0d6ee9d5d818`.

Clone commits (all local to `$BUILD_SCRATCH/release-rehearsal-26101/repo`, never pushed; push URLs of `origin` and `upstream` are set to `DISABLED`):

| Commit | What |
| --- | --- |
| `234cd3eb8297393a0b6a52e90b925d7bb3c1c888` | `Merge branch 'upstream-main'` (the sync merge, conflicts resolved) |
| `b7b437702936098166579c14760a8b68bcff3ac5` | prune of `reuse-compliance.yml` after the merge |
| `d5980246fc1542f392eba5f68732aa55243f93b8` | `sync-upstream.sh` allowlists `build-engine-jars.yml` |
| `865ec86eda251e9fb38a7e6a1c8bc94e4e45e70f` | release edits (docs only) |
| `57733affc4d0998bf40c33c9506b937dc3c4c0b8` | `make-upstream-pr-branch.sh` keeps `test_jvm_payload.py` in the fork (the HEAD that was tagged) |
| tag `26.10.1` (annotated, clone only) | object `314cbf4bd2e63d77cd4d95a6d6a330b0b01e5386`, peels to `57733affc4`, not to upstream's commit; output in `logs/tag-hygiene.log` |
| branch `python-bindings` (clone only) | `4bd3dc06e6c56c4bcf7e707f6e987c483387f33f` on `upstream-main` = `f8cd5c0364` |

Official engine: `arcadedata/arcadedb:26.10.1`, index digest `sha256:01506549bcb4a6d16af678ee43718850eba605430a3720a6b0398cb0470c710d` (amd64 manifest `sha256:9d2ddf7c42f52c54465edb2d4dbd73081fd8f13372e3fad12ffe97574b472980`, arm64 `sha256:cd29e2cca0ecf41e721e0c70f7e225bde9dbf0839c44bfdbe9821a7d12310bb1`), created 2026-10-05T19:52:57Z, 86 jars in `/home/arcadedb/lib` (sha256 of each in `artifacts/image-lib.sha256`). Engine jar `arcadedb-engine-26.10.1.jar` sha256 `e2e98691a6c399f439d52f441536abf551e76d6b809d2c835d5e60061a84dc2a`, `arcadedb.properties`: `buildNumber = d36b4ca3ae4c170abc73598e0dffa2bb58e06621` (parent of the release commit; trees differ only in version strings), `timestamp = 1791229620009` (2026-10-05T19:47:00Z), `branch = main`. Integration jar `f6e5b206046faeaff77fcaff11f898031a1aa301f6739d3f2d4e1ea8d1920fec`. All 17 `arcadedb-*` jars of the image are byte-identical to Maven Central (`com.arcadedb:*:26.10.1`).

Wheels built (Linux x86_64, `build.sh linux/amd64 <python>`, jars from the image; none is reproducible bit for bit, the bridge jar and file times change per build):

| Wheel | Bytes | MB | sha256 |
| --- | --- | --- | --- |
| cp310 | 72,762,546 | 72.76 | `294e2f5cb841157c286b512728b083b75d60ba20c6e0a994dff75e24dac6cec1` |
| cp311 | 72,762,546 | 72.76 | `919a6ecb2a888d0dd2c8a36fc279fa12e447cfad45a8e27fd1b36d0bd2630686` |
| cp312 | 72,762,547 | 72.76 | `3a142fdae8735643f48e7377b921d8f15dc4b17068be1063e326c8b5ba1aa9ad` |
| cp313 | 72,762,546 | 72.76 | `c1d130daeabbcdeff6b26aafbc81ca42f68a42837770d780063bcfef2c66ec7c` |
| cp314 | 72,762,546 | 72.76 | `ea6c501ec3959760ed5e773c283d5a04cf742f3a1d07cb9c4e52c8e12f136bc5` |

All five are under 100,000,000 bytes (gate in 4.3 printed OK for each); the cp312 and cp314 wheels passed the engine gate in 4.2 (63 jars identical to the image's, 17 identical to Maven Central). Other artifacts: the extracted bridge jar (cp312) `9a832aed2c33ea1f532546ef932bda1f19367f9e649c491b5ac94b247211ec84`, the docs site built from the final tree (`site-final/`, strict build 40 s), `release-edits.patch` (sha256 `1ad4ac32f2a0...`), `pr-lane-fix.patch`, and the helper scripts listed below.

Size comparison and breakdown against 26.9.1 (the PyPI wheel `arcadedb_embedded-26.9.1-cp312-cp312-manylinux_2_34_x86_64.whl`, 71,074,093 bytes, sha256 `7e96f6205d726ca8675d49197d0d0ad252f2e768248b93216d0259dc3a031371`, equal to PyPI's digest): +1,688,454 bytes (+2.4 percent) from the jars (+1,670,190), none from the JRE (-1,648). Full table, the projection for the platforms that cannot be built here, and the drop list: `wheel-size-report.md`.

Order note: in the rehearsal the wheel, the suite, and the examples ran at `d5980246fc` (the synced commit), and the two later commits change only `bindings/python/docs/` and `make-upstream-pr-branch.sh` (`git diff --stat d5980246fc HEAD`: 6 files); in the real run section 3 comes before section 4, so the tested HEAD is the tagged HEAD.

Tests: full suite on the official cp312 wheel, one process, `python -m pytest tests/`: **799 passed, 3 skipped, 9 xfailed, 0 failed** in 109 s (`results/test-results.xml`, `logs/pytest-full.log`); zero skips for a missing import. On the upstream pull request's tree layout (the `python-bindings` branch, no `docs/`, no benchmarks): 790 passed, 10 skipped (7 docs-example tests skipped because `bindings/python/docs` is absent, which is how upstream has always run them; 2 GraphML; 1 Windows), 9 xfailed, 0 failed (`logs/pytest-prbranch.log`). On the 26.11.1-SNAPSHOT image (section 9): 799 passed, 3 skipped, 9 xfailed in 202 s. The same four known-issues test files on 26.9.1 from PyPI: 52 failed, 28 passed (`results/old-wheel-known-issue-tests.txt`), so the tests are not vacuous.

Examples: 26 of 26 passed (section 4.5). Docs: strict build passes; 85 of 85 external links answer 200. Pre-commit (upstream's config) over what crosses: passes; REUSE: 7852 of 7852; SHA pins: 29 of 29.

Failing tests and their cause: none failed. Three things went wrong during the rehearsal itself and are fixed in the commands above: the first `pre-commit` call passed the file list as one word under zsh and reported "no files to check" for every hook (use an array, `mapfile`); the first examples run was not pinned to cores 4-5 (torch spread over all 16 cores until it was re-pinned from outside; it was killed and restarted under `taskset -c 4-5` with thread caps and a bounded re-pin watchdog, `repin-watchdog.sh`); and a first probe of #8814 used `db.query` for an `UPDATE`, which the engine refuses as not idempotent (use `db.command`).

Helper files in `$BUILD_SCRATCH/release-rehearsal-26101/`: `RELEASE-CHECKLIST.md` (this file), `release-body.md` (the release body and the text of the tag message), `release-body-changes.md`, `release-body-unverified.md`, `known-issues-audit.md`, `upstream-pr-body.md`, `wheel-size-report.md`, `release-edits.patch`, `pr-lane-fix.patch`, `after-tag-verify.sh`, `verify-wheel-engine.sh`, `post-conflict-steps.sh`, `resolve-gitignore.py`, `known_issues_release_edit.py`, `docs_pointer_edits.py`, `check-sha-pins.py`, `probes.py` with `results/probes.jsonl`, `shim/docker`, `run-examples.sh`, `run-examples-pinned.sh`, `repin-watchdog.sh`, `build_release_body.py`, `lint_prose.py`, and `logs/`. The clone `repo/` and the venvs are kept (the two worktrees used for the pre-commit runs were removed).
