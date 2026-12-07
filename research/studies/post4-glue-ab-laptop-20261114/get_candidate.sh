#!/usr/bin/env bash
# REMOVE WHEN: the post4-glue-ab-laptop study (README.md here) is finished.
# get_candidate.sh [--rebuild-of] PR [RUN_ID_NATIVE] [RUN_ID_JVM]:  (--rebuild-of PR = README amendment 7: the SECOND (-rb), third (-rb2) ... CI build of the SAME commit of PR's branch: picks the newest successful run of the branch head that cand/PR*.env does not use yet, writes cand/PR-rb.env; the first build must exist and the branch head must still be its commit; dispatch Test native again before it. Run it as GLUE_CAND=PR-rb GLUE_CANARY_ONLY=1 bash run_ab.sh for the canary, or without GLUE_CANARY_ONLY for the full unit set.)
# get_candidate.sh PR [RUN_ID_NATIVE] [RUN_ID_JVM]: for a PER-CANDIDATE run (README section 2): download the CI-built wheel(s) of ONE candidate branch from its Test native / Test JVM dispatch run and write cand/<PR>.env.
# It never starts a build. Dispatch first when no run exists (the draft PRs skip the platform legs):  gh workflow run "Test native (arcadedb)" -R ArcadeData/arcadedb-python --ref <branch>   and   gh workflow run "Test JVM (arcadedb-jvm)" -R ArcadeData/arcadedb-python --ref <branch> -f arcadedb-tag=26.11.1   (the tag input is REQUIRED for the JVM build: without it the workflow takes the jars from the moving `latest` image, a different engine from the released post3 wheel, and prep.sh refuses the pair at the identity guard; the native build links the 26.11.1 engine by default).
# Artifacts: native = `native-wheel-linux-x86_64` of the Test native run; JVM = `wheel-linux-amd64` of the Test JVM run (the names the post3 gate used). The run must be a successful run of the branch HEAD (the script checks headSha against the branch head).
# Which wheels a PR needs: native-only PRs 389 390 393 397 398; JVM-only 391 392 395 396; both 394. Not run by the session that wrote it (it downloads from GitHub only; it starts no benchmark).
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); RB=0; if [ "${1:-}" = --rebuild-of ]; then RB=1; shift; fi; PR=${1:?PR number}; RN=${2:-}; RJ=${3:-}
declare -A BR=([389]=perf/388-native-count [390]=perf/388-native-graph-batch-frame [391]=perf/388-jvm-graph-batch-typed [392]=perf/388-jvm-insert-many-typed [393]=perf/388-native-async-create-batch [394]=perf/388-frame-rid-list-kinds [395]=perf/388-residual-jvm-reader-rid [396]=perf/388-residual-jvm-new-edge [397]=perf/388-residual-native-reply-tail [398]=perf/388-native-vindex-bin)
declare -A BE=([389]=native [390]=native [391]=jvm [392]=jvm [393]=native [394]="native jvm" [395]=jvm [396]=jvm [397]=native [398]=native)
# the pre-registered unit set of each candidate: its own units plus the guard units of the cells that can touch its path (README section 2)
declare -A UN=([389]="n_count n_g_l1" [390]="n_gb n_g_l1 n_g_l2 n_g_e2 n_g_l3" [391]="j_gb j_g_l2 j_g_e2 j_g_l3" [392]="j_im j_g_l1" [393]="n_async n_g_l1" [394]="n_col j_col n_g_l1" [395]="j_rid j_g_l1 j_g_l2" [396]="j_ne j_g_l2" [397]="n_rep n_g_l1 n_g_l2 n_g_l3 n_sv" [398]="n_vidx n_g_l3 n_g_l1")
B=${BR[$PR]:?unknown PR $PR}; REPO=ArcadeData/arcadedb-python
head=$(gh api "repos/$REPO/git/ref/heads/$B" --jq .object.sha)
TAG=""; used=$(cat "$H"/cand/"$PR".env "$H"/cand/"$PR"-rb*.env 2> /dev/null | grep -o 'actions/runs/[0-9]*' | cut -d/ -f3 | sort -u | tr '\n' ' ' || true)   # the CI runs that already supplied a build of this PR
if [ "$RB" = 1 ]; then   # a rebuild: another CI run of the SAME commit, written to cand/PR-rb.env (-rb2, -rb3 for later ones)
  [ -f "$H/cand/$PR.env" ] || { echo "get_candidate.sh: no cand/$PR.env: the first build comes first" >&2; exit 4; }
  TAG=-rb; k=1; while [ -f "$H/cand/$PR$TAG.env" ]; do k=$((k + 1)); TAG=-rb$k; done
  first=$(sed -n 's/^GLUE_B_COMMIT=//p' "$H/cand/$PR.env" | head -1)
  [ "$first" = "$head" ] || { echo "get_candidate.sh: the branch head $head is not the commit of the first build ($first): a rebuild is another build of the SAME commit" >&2; exit 4; }
fi
D=$HOME/build-scratch/post4-cand/$PR$TAG
pick() { # pick WORKFLOW -> the id of the newest successful run of the branch head that supplied no build of this PR yet
  gh run list -R "$REPO" -b "$B" -w "$1" -L 30 --json databaseId,headSha,conclusion --jq ".[] | select(.headSha==\"$head\" and .conclusion==\"success\") | .databaseId" | while read -r i; do case " $used " in *" $i "*) ;; *) echo "$i"; break;; esac; done || true; }
env_lines=""
for be in ${BE[$PR]}; do
  if [ "$be" = native ]; then wf="Test native (arcadedb)"; art=native-wheel-linux-x86_64; id=${RN:-$(pick "$wf")}; else wf="Test JVM (arcadedb-jvm)"; art=wheel-linux-amd64; id=${RJ:-$(pick "$wf")}; fi
  [ -n "$id" ] && [ "$id" != null ] || { echo "get_candidate.sh: no successful $wf run of $B at $head that is not used yet (dispatch one)" >&2; exit 4; }
  case " $used " in *" $id "*) [ "$RB" = 0 ] || { echo "get_candidate.sh: run $id already supplied a build of PR $PR: a rebuild needs another run" >&2; exit 4; };; esac
  mkdir -p "$D/$be"; gh run download "$id" -R "$REPO" -n "$art" -D "$D/$be"
  whl=$(ls "$D/$be"/*.whl); [ "$(ls "$D/$be"/*.whl | wc -l)" = 1 ] || { echo "get_candidate.sh: expected one wheel in $D/$be" >&2; exit 4; }
  BU=${be^^}; env_lines="$env_lines
GLUE_B_${BU}_WHL=$whl
GLUE_B_${BU}_SHA256=$(sha256sum "$whl" | cut -d' ' -f1)
RUNS_$BU=https://github.com/$REPO/actions/runs/$id"
done
mkdir -p "$H/cand"
{ echo "# written by get_candidate.sh for PR #$PR (${TAG:-first build}), branch $B at $head"; printf '%s\n' "$env_lines" | grep -v '^RUNS_'
  echo "GLUE_B_COMMIT=$head"; echo "GLUE_B_CI_RUNS=\"$(printf '%s\n' "$env_lines" | grep '^RUNS_' | cut -d= -f2- | tr '\n' ' ')\""
  echo "BACKENDS=\"${BE[$PR]}\""; echo "GLUE_CAND_PRS=$PR"; echo "UNITS=\"$(for u in ${UN[$PR]}; do printf '%s:ABZ ' "$u"; done)\""; } > "$H/cand/$PR$TAG.env"
echo "wrote $H/cand/$PR$TAG.env; run: GLUE_CAND=$PR$TAG GLUE_CANARY_ONLY=1 bash run_ab.sh (the canary, 6 rounds of n_g_l1), then without GLUE_CANARY_ONLY for the full unit set (through the queue, README section 9)"
