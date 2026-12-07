#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-native-ab-laptop-20261103 study is finished. dispatch.sh: build the ONE native wheel of the study (main) in GitHub CI by workflow_dispatch of test-native.yml (the PR heads need no wheel: their changed src files are overlaid on main's tree, env.sh).
# Run it by hand once the engine is on Maven Central, read the printed run id, download the artifact, then ./pin_wheels.sh (README "Release plan"). ENGINE is required (empty = the workflow's default, which is not 26.11.1 yet).
# The repo line of PINS says which main was studied: dispatch refuses when main moved from it (then re-merge the PR branches, re-pin PINS, env.sh MAINFILES and OVERLAYS, README). Alternative: take main's nightly wheel once the workflow's default engine is 26.11.1 (same checks in prep.sh).
set -eu
R=ArcadeData/arcadedb-python; ENGINE=${ENGINE:?set ENGINE to the engine release, e.g. ENGINE=26.11.1}; VERSION=${VERSION:-26.11.1.dev0}
H=$(cd "$(dirname "$0")" && pwd)
want_main=$(awk '$1=="repo"{print $3}' "$H/PINS"); [ -n "$want_main" ] || { echo "dispatch.sh: no repo line in PINS"; exit 1; }
[ "$(gh api "repos/$R/commits/main" --jq .sha)" = "$want_main" ] || { echo "dispatch.sh: main is not at the pinned $want_main: stop (re-merge the PR branches, re-pin)"; exit 1; }
gh workflow run test-native.yml -R "$R" --ref main -f version="$VERSION" -f engine="$ENGINE"
sleep 20
gh run list -R "$R" -w test-native.yml -e workflow_dispatch -L 3 --json databaseId,headBranch,headSha,status --jq '.[]|[.databaseId,.headBranch,.headSha[0:10],.status]|@tsv'
echo "when green: gh run download <id> -R $R -n native-wheel-linux-x86_64 -D ~/build-scratch/find-nearest-native-ab/wheels/main   then ./pin_wheels.sh"
