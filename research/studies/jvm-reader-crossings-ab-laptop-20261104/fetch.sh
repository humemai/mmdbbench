#!/usr/bin/env bash
# REMOVE WHEN: the jvm-reader-crossings-ab-laptop-20261104 study is finished. fetch.sh: download the two wheels of the pinned CI runs ONCE (artifact wheel-linux-amd64 of RUN_A and RUN_B, retention 7 days) into $BASE/dl/a and $BASE/dl/b, after checking that
# each run's headSha is the commit env.sh names and that it concluded success. Network and file copy only; no JVM, no database. Refuses to overwrite a wheel already there. Needs `gh` with SSH_AUTH_SOCK exported by the caller.
set -eu
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
get() { local run=$1 want=$2 dir=$3 got
  got=$(gh run view "$run" --repo "$REPO_GH" --json headSha,conclusion --jq '.headSha + " " + .conclusion')
  [ "$got" = "$want success" ] || { echo "fetch.sh: run $run is [$got], expected [$want success]: stop"; exit 1; }
  ls "$dir"/arcadedb_jvm-*.whl > /dev/null 2>&1 && { echo "fetch.sh: $dir already holds a wheel: kept"; return 0; }
  mkdir -p "$dir" && gh run download "$run" --repo "$REPO_GH" -n wheel-linux-amd64 -D "$dir" && ls "$dir"/arcadedb_jvm-*.whl; }
get "$RUN_A" "$MAIN_SHA" "$BASE/dl/a"; get "$RUN_B" "$PR_HEAD" "$BASE/dl/b"
