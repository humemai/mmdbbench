#!/usr/bin/env bash
# REMOVE WHEN: the post4-glue-ab-laptop study (README.md here) is finished.
# get_candidate_fix.sh PRFIX [RUN_ID_NATIVE]: PRFIX = 390fix or 393fix (README amendment 9). The same as `get_candidate.sh PR` (same artifact `native-wheel-linux-x86_64`, same layout of the env file, same check that the run is a successful run of the branch HEAD) for the FIX head of a native-only PR, written as its own script because get_candidate.sh keys its tables and its output file by the bare PR number (a first build of 390 would overwrite cand/390.env, which the first per-candidate run already used).
# It never starts a build: dispatch first (gh workflow run "Test native (arcadedb)" -R ArcadeData/arcadedb-python --ref <branch>). It refuses to overwrite an existing cand/<PRFIX>.env. Afterwards run the engine identity guard on the pair as prep.sh does (the line it prints).
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); PF=${1:?PRFIX, 390fix or 393fix}; RN=${2:-}
declare -A BR=([390fix]=perf/388-native-graph-batch-frame [393fix]=perf/388-native-async-create-batch)
declare -A PR=([390fix]=390 [393fix]=393)
# the pre-registered unit set is the one of the first per-candidate run of the PR (get_candidate.sh), unchanged
declare -A UN=([390fix]="n_gb n_g_l1 n_g_l2 n_g_e2 n_g_l3" [393fix]="n_async n_g_l1")
B=${BR[$PF]:?unknown PRFIX $PF}; REPO=ArcadeData/arcadedb-python; N=${PR[$PF]}
[ ! -e "$H/cand/$PF.env" ] || { echo "get_candidate_fix.sh: cand/$PF.env exists already" >&2; exit 4; }
head=$(gh api "repos/$REPO/git/ref/heads/$B" --jq .object.sha)
wf="Test native (arcadedb)"; art=native-wheel-linux-x86_64
id=${RN:-$(gh run list -R "$REPO" -b "$B" -w "$wf" -L 30 --json databaseId,headSha --jq ".[] | select(.headSha==\"$head\") | .databaseId" | head -n 1)}
[ -n "$id" ] || { echo "get_candidate_fix.sh: no successful $wf run of $B at $head (dispatch one)" >&2; exit 4; }
rh=$(gh run view "$id" -R "$REPO" --json headSha --jq .headSha); [ "$rh" = "$head" ] || { echo "get_candidate_fix.sh: run $id is of $rh, the branch head is $head" >&2; exit 4; }
# the wheel for the laptop and the mini (linux x86_64) is the artifact of the job `Image and wheel (linux-x86_64)`: that job has to have concluded success; the run itself may still wait on the macOS or Windows legs (recorded in the env file)
rs=$(gh run view "$id" -R "$REPO" --json status,conclusion --jq '.status + " " + .conclusion'); js=$(gh run view "$id" -R "$REPO" --json jobs --jq '.jobs[] | select(.name == "Image and wheel (linux-x86_64)") | .conclusion')
[ "$js" = success ] || { echo "get_candidate_fix.sh: the job Image and wheel (linux-x86_64) of run $id is not success (\"$js\")" >&2; exit 4; }
D=$HOME/build-scratch/post4-cand/$PF; mkdir -p "$D/native"
gh run download "$id" -R "$REPO" -n "$art" -D "$D/native"
[ "$(ls "$D"/native/*.whl | wc -l)" = 1 ] || { echo "get_candidate_fix.sh: expected one wheel in $D/native" >&2; exit 4; }
whl=$(ls "$D"/native/*.whl)
mkdir -p "$H/cand"
{ echo "# written by get_candidate_fix.sh for PR #$N (the fix head, README amendment 9), branch $B at $head"; echo "# CI run $id was '${rs% }' when the wheel was taken; its job 'Image and wheel (linux-x86_64)' had concluded success, and the wheel is that job's artifact $art (the run still waited on its other platform legs)"; echo
  echo "GLUE_B_NATIVE_WHL=$whl"; echo "GLUE_B_NATIVE_SHA256=$(sha256sum "$whl" | cut -d' ' -f1)"
  echo "GLUE_B_COMMIT=$head"; echo "GLUE_B_CI_RUNS=\"https://github.com/$REPO/actions/runs/$id \""
  echo "BACKENDS=\"native\""; echo "GLUE_CAND_PRS=$N"; echo "UNITS=\"$(for u in ${UN[$PF]}; do printf '%s:ABZ ' "$u"; done)\""; } > "$H/cand/$PF.env"
echo "wrote $H/cand/$PF.env"
echo "identity guard: GLUE_CAND=$PF bash -c '. $H/env.sh; uv run --no-project python -I $H/../../tools/post1_identity_check.py \"\$WHL_A_native\" \"\$GLUE_B_NATIVE_WHL\"'"
