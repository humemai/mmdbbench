<!-- REMOVE WHEN: 26.11.1.post4 is released and verified on PyPI and the housekeeping of step 12 is done, or post4 is dropped. WRITTEN 2026-11-15 (date read from the host). -->
# Runbook: 26.11.1.post4, from "H is green" to "both wheels verified on PyPI"

H is the commit of the integration branch (`post4/integration-v4` today) that the full CI matrix ran on and that holds exactly the candidates that go in. Every step below says what it needs, the command, what a good result looks like, and when to stop. The only publishing step is step 6 (the tag push). The owner authorized the tagging of post4 on 2026-11-15 ("you can do tagging which will do the release"); the gates below stay mine to check before I use that.

Repository `ArcadeData/arcadedb-python` (`origin`). Version `26.11.1.post4`, previous release `26.11.1.post3`, engine `26.11.1`. Tags are the bare version. Run shell steps under bash, with `export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh`. Folder of this runbook: `.notes/bench/repros/post4-release-20261115/` (called `$K` below).

GitHub budget: the shared REST limit is 5,000 an hour across all agents. A dry run costs about 20 calls, the after-tag verification about 40. `release_post4.sh` refuses below 1,500 left (`GH_MIN_LEFT`).

## The steps on one screen

| # | step | who or what | result that lets me go on |
|---|---|---|---|
| 0 | gates (below) | agent | every machine gate PASS, every manual gate recorded |
| 1 | pin H | agent | one SHA, the head of the integration branch, the commit of the green runs |
| 2 | `release_post4.sh` dry run | script | zero FAIL |
| 3 | `release_post4.sh --apply --head H --ack ...` | script | branches `release/26.11.1.post4` and `merge/release-26.11.1.post4-into-main` pushed, merge pull request open |
| 4 | preview of the release notes | script | notes read and judged |
| 5 | last check, no new commit on the branch | agent | head of integration branch is still H |
| 6 | the tag: `git tag 26.11.1.post4 H`, push the tag | authorized agent | both release workflows start |
| 7 | watch `release-jvm.yml` and `release-native.yml` | CI | both green, both publish jobs green |
| 8 | PyPI shows both packages at the version | read | file sets match post3 in shape |
| 9 | `after_tag_verify.sh` for both packages | script | zero FAIL on both |
| 10 | download the published linux x86_64 wheels, identity guard, draw check | agent | engine identical to 26.11.1, native wheel not a slow draw |
| 11 | GitHub Release exists, merge the merge pull request with a merge commit | CI, then agent | release page lists the version; tag is an ancestor of `main` |
| 12 | housekeeping: ten draft pull requests, #401 and #388 comments, docs pull request, mini reruns queued | agent | nothing left open that this release owns |

## Step 0: gates (ArcadeData/arcadedb-python#401)

Each gate has a check that I run and read. A gate is not met because a script printed PASS; I read the output.

| gate | what it means | check |
|---|---|---|
| G1 full matrix | the full CI matrix, both wheels, is green on H. The runs are dispatched, because a draft pull request skips the heavy legs | `gh run list -R ArcadeData/arcadedb-python --branch post4/integration-v4 --workflow test-native.yml --event workflow_dispatch --limit 20 --json databaseId,headSha,status,conclusion` and the same for `test-jvm.yml`; the run for H must be `completed` and `success`, and no job may be anything but `success` or `skipped`. `release_post4.sh` does this check. Dispatch if missing: `gh workflow run test-native.yml -R ArcadeData/arcadedb-python --ref post4/integration-v4 -f version=26.11.1.post4 -f engine=26.11.1` and `gh workflow run test-jvm.yml -R ArcadeData/arcadedb-python --ref post4/integration-v4 -f arcadedb-tag=26.11.1`. The JVM input is not optional: without it the JVM wheels carry the engine of the `latest` image and every identity check fails |
| G2 parity | the stored data and the returned values are identical between the arms, per figure | `uv run --no-project python -I $K/post4-docs-draft/gen_post4_figures.py --gates`: "runs without CHECK ok: 0" and equal parity digests for every figure of every candidate that is in |
| G3 no slower figure | a candidate with a figure slower than post3 stays out, unless the figure carries a recorded waiver | the same command; a REGRESSION or SLOWER row without a waiver in `in-out.json` is a FAIL. The pre-fix #390 row `n_gb_v_1` (1.626) is the known case: the 64 row floor fix replaces it, so the A/B of the fix has to be scored and `score_dir` of #390 in `in-out.json` has to point at it |
| G4 wheels as a whole | the CI-built wheels of H, measured as a whole (the gate run, as for post3), plus the figures of the benchmark cells as a regression guard | queue the gate run on the laptop per `repros/post4-glue-ab-laptop-20261114/README.md`; record the result in #401 and in `in-out.json` (`facts`) |
| G5 side by side | the CI-built wheels and the published 26.11.1, post2 and post3 measured side by side, solo on the mini, before the cherry-pick to `main`; every candidate in or out with the figure that decided it (#405) | `post4-glue-ab-mini-20261115/compare_hosts.py <PR>` and the #405 comparison; write the decision into `in-out.json` (`decision`, `decided_by`) |
| G6 engine identity | the engine of the CI-built wheels equals the engine of the released 26.11.1 wheels | step 10 does it on the published wheels; before the tag I do it on the CI-built wheels: `gh run download <native-run> -R ArcadeData/arcadedb-python -n native-wheel-linux-x86_64 -D <dir>`, `gh run download <jvm-run> -R ArcadeData/arcadedb-python -n wheel-linux-amd64 -D <dir>`, the released wheels from PyPI (see step 10), then `uv run --no-project python -I .notes/bench/tools/post1_identity_check.py RELEASED CANDIDATE`; exit 0 for both packages; record the run ids and the result lines in `in-out.json` `facts.identity_ci_jvm` and `facts.identity_ci_native` |
| G7 #400 | the 26 percent slowdown of a single-record `UPDATE` through `command()` in a begin and commit pair is understood, and either fixed in post4 or named as open in the release notes | read #400; decide; the notes text of step 4 carries the sentence |
| G8 docs | the docs describe what the tag contains and only the figures that were measured | `uv run --no-project python -I $K/post4-docs-draft/gen_post4_figures.py --strict --docs-root <docs/modules/ROOT/pages of main>`; no INCOMPLETE line; read `generated/figures-report.md` |
| INOUT | every candidate is decided, and the integration branch holds exactly the candidates marked in | `gen_post4_figures.py --gates` has no "is not decided" line; compare with `git log --merges --format=%s 26.11.1.post3..H` |

State of the head, 2026-11-15 21:50 KST (read from the dry run `dry-run-v4-20261115.out`): `post4/integration-v4` at 0423735a383b holds all ten candidates (#389 to #398), G1 passes on it (ArcadeData Test native run 43704185726, 27 jobs, and Test JVM run 43704188082, 24 jobs; the tae898 full matrix with `release=true` on the same source also passed, 33 of 33 and 24 of 24 jobs), G6 on the CI-built wheels is recorded in `in-out.json`, the merge into main applies with the saved resolution. WHAT IS OPEN: the in or out decision of each candidate (INOUT), G4, G5, G7, G8. WRITTEN BEFORE THE RESULTS: if a candidate is decided OUT, H is not v4, because v4 contains it. Then I build `post4/integration-v5` from the post3 tag with the candidates that are in (same merge order, same fix commit), dispatch G1 on the new head, and run the gate again on the v5 wheels (G4), because the gate measures the whole integration; I do not reason from the v4 gate to a different set of code. If every candidate stays in, H = v4 and the wheels measured by the gates are the wheels CI built from H. The released wheels are built again by the release workflows from the tag: a different build draw of the same source (ArcadeData/arcadedb-python#404), which step 10 checks.

UPDATE 2026-11-15 23:58 KST: #391, #392, #396 and #397 are decided OUT (in-out.json, the rule of #401: no IMPROVED figure on the first laptop runs; #391 also regresses on the mini). So H is NOT v4. H will be `post4/integration-v5`: the candidates that are in, same merge order and fix commits, built on the post3 tag. Pending for the in-set: the fix re-runs of #390, #393 and #395, and the reads of #389, #394 and #398. The gate (G4) runs on the v5 wheels on both hosts; the mini's v4 gate that already runs is evidence for the paths of the in-set, not the gate of H.

The release preflight (`scripts/release_preflight.py 26.11.1.post4`) is run by the script in step 2. It checks: the upstream engine release `26.11.1` (GitHub, Maven Central, Docker Hub for amd64 and arm64), that `check_version.py` accepts the version for both packages, that the latest runs of Test native, Test JVM and Test Python Examples on `main` are green, that the workflows derive the version and the engine from the tag, and that `ARCADEDB_NATIVE_READINESS_BAR_MET` is true. A SKIP on the variable means the login cannot read it, and then I read it.

## Step 1: pin H

```bash
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
H=$(git ls-remote git@github.com:ArcadeData/arcadedb-python.git refs/heads/post4/integration-v4 | cut -f1)   # 40 hex
printf '%s\n' "$H"
```

H must be the commit of the green runs of G1. If the branch moved after the runs, H is not it: the matrix has to run again on the new head.

## Step 2: dry run

```bash
bash $K/release_post4.sh --integration post4/integration-v4
```

It reads GitHub, clones the repository into `~/build-scratch/post4-release` (objects borrowed from the existing clone, read only), runs G1, G2, G3, the preflight at H, merges H into `main` in a scratch worktree (with the saved resolution, `main-merge-rehearsal/`), runs pyflakes and compileall on the result, writes the pull request body to `~/build-scratch/post4-release/pr-body.md`, and PRINTS the three writes it would do. The exit code is the number of FAIL lines. No push, no pull request, no tag.

## Step 3: the two branches and the pull request

```bash
bash $K/release_post4.sh --apply --head "$H" --ack G4,G5,G7,G8,INOUT
```

It refuses unless every machine gate is PASS and every manual gate is acknowledged. It does exactly three writes: push `H` as the branch `release/26.11.1.post4`, push the merge commit as the branch `merge/release-26.11.1.post4-into-main`, and `gh pr create` of that branch into `main`. It cannot tag, merge or force (`run_push` refuses `--tags`, `--force`, `--delete`, `refs/tags/`).

Why a pull request from a separate merge branch, and why a MERGE COMMIT and not a squash. The release line branched from the tag `26.11.1.post3` and `main` has moved on (post3 docs, other work), so merging H into `main` conflicts in three files (`MERGE-REHEARSAL.md`). The merge is done on its own branch so that H stays byte-identical to what CI tested and the tag points at H, not at the merge result. The release tag has to stay an ancestor of `main` (as `26.11.1.post3` is, since #387); a squash or a rebase would copy the changes into new commits and the tag would no longer be an ancestor. The repository allows merge commits. This follows the post3 precedent (#387, merge commit `dcf81e1`).

## Step 4: preview the release notes (read-only)

```bash
cd <a checkout of H> && uv run --no-project python -I scripts/release_notes.py 26.11.1.post4 --dry-run
```

For a `postN` the notes list the pull requests found through the commits between `26.11.1.post3` and the tag. The candidates are draft pull requests that were merged into the integration branch by `git merge`, not by GitHub, so the list may be empty or incomplete. If it is, I fix the text of the release after the workflow has created it (`gh release edit 26.11.1.post4 -R ArcadeData/arcadedb-python --notes-file <file>`), with the candidates in and out, the engine statement, the #400 sentence (G7), and the measured figures only. Release notes text follows the same rule as the docs: figures come from `figures-report.md`, never typed.

## Step 5: last check, then step 6: the tag

```bash
git ls-remote git@github.com:ArcadeData/arcadedb-python.git refs/heads/post4/integration-v4 refs/heads/release/26.11.1.post4   # both must print $H
git ls-remote --tags git@github.com:ArcadeData/arcadedb-python.git refs/tags/26.11.1.post4                                      # must print nothing
git fetch git@github.com:ArcadeData/arcadedb-python.git "$H" && git tag 26.11.1.post4 "$H" && git push git@github.com:ArcadeData/arcadedb-python.git refs/tags/26.11.1.post4
```

One tag starts both release workflows (`release-jvm.yml` and `release-native.yml`, triggers: tags `[0-9]*`). The environments `pypi` and `pypi-jvm` accept tags `[0-9]*` only. This is the only publishing step. There is no undo for a file once PyPI has it (a yanked file keeps its name): so nothing is pushed before steps 0 to 5 are done.

## Step 7: watch both release workflows

```bash
gh run list -R ArcadeData/arcadedb-python --branch 26.11.1.post4 --json databaseId,workflowName,status,conclusion,createdAt
# wait for both; do not poll with a model: one shell loop that ends when both runs are completed
```

Each takes about 1.5 hours for post3 (full matrix: linux x86_64 and aarch64, macOS arm64, Windows x64; Python 3.11 to 3.14, plus 3.15 and the free-threaded 3.14t legs on linux x86_64). If a publish job fails on the upload only, re-run only that job (`gh run rerun <id> -R ArcadeData/arcadedb-python --job <job id>`); a failed leg before it is a stop: read the log, fix on the release branch is NOT allowed (the tag is H); decide with the owner whether to drop the release or to cut `post5` from a new H. The first native release of post1 failed in this way, and its native wheel was never on PyPI, so post1 is not a comparison point.

## Step 8: PyPI

```bash
for p in arcadedb arcadedb-jvm; do curl -fsS https://pypi.org/pypi/$p/26.11.1.post4/json | python3 -c 'import json,sys; d=json.load(sys.stdin); print("'$p'", d["info"]["version"], len(d["urls"]), "files")'; done
```

Both must list the version. Step 9 compares the file sets with post3.

## Step 9: after-tag verification of both packages

```bash
# run ids: gh run list -R ArcadeData/arcadedb-python --branch 26.11.1.post4
bash scripts/after_tag_verify.sh 26.11.1.post4 26.11.1.post3 <jvm-run-id>
PACKAGE=native bash scripts/after_tag_verify.sh 26.11.1.post4 26.11.1.post3 <native-run-id>
```

Set `TMPDIR` or `WORK` to a disk (about 0.6 GB per run), never `/tmp`. It checks the publish step of the run, the file set and sizes against post3, the sha256 of every file against the wheels the workflow checked, and a fresh `uv run --with` install on Python 3.12 and 3.14 that opens a database and runs one SQL and one openCypher query. Exit code = number of FAIL; zero on both is the bar. For the JVM package pass `<expected-engine-jar-sha256> <expected-engine-buildNumber>` as the 4th and 5th arguments when I have them from the released 26.11.1 wheel.

## Step 10: published wheels, identity guard, draw check

```bash
K=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/post4-release-20261115
G=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/post1_identity_check.py
bash $K/fetch_published.sh 26.11.1 ~/build-scratch/post4-pub/released          # one manylinux x86_64 wheel per package, sha256 checked against PyPI
bash $K/fetch_published.sh 26.11.1.post4 ~/build-scratch/post4-pub/post4
cd ~/build-scratch/post4-pub
uv run --no-project python -I $G released/arcadedb_jvm-26.11.1-*.whl post4/arcadedb_jvm-26.11.1.post4-*.whl
uv run --no-project python -I $G released/arcadedb-26.11.1-*.whl post4/arcadedb-26.11.1.post4-*.whl
```

(`fetch_published.sh --list VERSION` prints the file names and sha256 without downloading; it was run against post3 and finds exactly one manylinux x86_64 wheel for each package.) Exit 0 for both. The bridge jar of the JVM wheel and the library of the native wheel are EXPECTED to differ; the guard reports them and does not fail on them. Record the result lines in #401.

Draw check of the published native wheel (#404): the native library is not built reproducibly, so one build can be about 35 percent slower on a figure than another build of the same source. The 30-minute check runs the published native wheel on the mini against the CI-built wheel of H on the same figure set, solo, on the P pair 4,6; a published wheel that is a slow draw is reported, not hidden, before the reruns start (the paper figures would carry the draw).

## Step 11: GitHub Release, then the merge pull request

`release-notes.yml` runs when both release workflows have succeeded and creates the GitHub Release (a `postN` is a normal release marked latest). Read the page. Then merge the pull request of step 3 with a MERGE COMMIT when its checks are all SUCCESS (parse the list; `skipping` is fine; a glob over the check state is not a check):

```bash
gh api repos/ArcadeData/arcadedb-python/pulls/<N> --jq '[.mergeable, .mergeable_state, .head.sha]'
gh api --method PUT repos/ArcadeData/arcadedb-python/pulls/<N>/merge -f merge_method=merge -f sha=<head sha>
git merge-base --is-ancestor 26.11.1.post4 origin/main && echo "tag is an ancestor of main"   # after git fetch origin main
```

Pinning `sha` to the head of the pull request makes the call fail if the branch moved. Never `--squash`, never `--rebase`, and not `gh pr merge --squash --delete-branch` for this pull request.

## Step 12: housekeeping

- The ten draft pull requests #389 to #398: the ones that are in the release are closed with a pointer to the merge pull request and the tag (their content is in `main` through the merge); the ones that are out stay open as drafts with the figure that decided it, or are closed with the same pointer if dropped. Only pull requests that we raised.
- #401: tick the gates with the evidence (run ids, the identity result lines, the in/out table). #388: one comment with what shipped.
- The docs pull request to `main` (like #399 for post3): the pages from `post4-docs-draft/generated/pages/` plus the version lines of `generated/version-lines.txt`, on a branch from `main`, ready after the merge pull request is in. The figures are copied from the generated files, not retyped.
- Delete the merged merge branch; keep `release/26.11.1.post4` (it is the line the tag is on).
- Mini work after the release: the draw check (step 10), then the solo graph-load reruns on both wheels (about 8 hours) at the published post4, then landing numbers v5 (rehearse, then promote). Paper deadline 2026-11-24 11:59 PM AoE.
- `OPEN-ITEMS.md` and the memory note `post4-glue-wave2-plan.md`: update. Remove the files of this folder that carry a REMOVE WHEN line once it is true.

## If something goes wrong

| symptom | meaning | action |
|---|---|---|
| a gate prints FAIL | the release is not ready | fix the cause, run the gate again; never `--ack` a gate that is not met |
| H moved after the green runs | the runs are for another commit | dispatch the matrix again on the new head, new H |
| a release workflow fails before the publish job | nothing is on PyPI for that package | read the log; the tag is H and may not be edited; decide with the owner: drop the tag (a tag that published nothing may be deleted by the owner), or `post5` from a new H |
| the publish job fails on the upload | the wheels are checked and held as artifacts | re-run only the publish job |
| one package is published and the other is not | the GitHub Release waits for both | fix the failing one and re-run its workflow; do not touch the published one |
| the merge pull request has conflicts | `main` moved | regenerate the resolution (`main-merge-rehearsal/MERGE-REHEARSAL.md`, "When the patch is stale") and push the merge branch again |
| the GitHub rate limit is spent | all reads fail closed | wait for the reset, never retry in a loop |
