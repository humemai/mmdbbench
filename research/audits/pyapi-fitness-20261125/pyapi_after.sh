#!/usr/bin/env bash
# Prepare the AFTER build of the Python API fitness study once the CI wheels of its head exist. No model call, no key, one build at a time.
#   bash pyapi_after.sh [HEAD_SHA]      default: the head named in the addendum (the newest commit of main that holds all five merged pull requests)
# Steps: record the CI state of the head (pyapi_after_ci.json), stop with exit 2 if Test JVM and Test native are not both completed with success;
# download the two linux x86-64 wheel artifacts read-only into ~/build-scratch/pyapi-fitness/downloads; record sha256, size, run ids and head with
# `pyapi_prepare.py wheels after`; copy the documentation of the head; resolve the environments; build the store templates; run the standard gold check on the
# two after cells (34 of 34 each, results in gold_results_after.json) and the extra variants (pyapi_gold_after.py); write the addendum texts.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PYTHONDONTWRITEBYTECODE=1
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
REPO=ArcadeData/arcadedb-python
HEAD=${1:-edf6786bbde1326e40231869710f6f22d8db3a21}
SHORT=${HEAD:0:7}

pick() {  # pick WORKFLOW -> "id status conclusion" of the newest run of that workflow on main for HEAD, or empty
  gh run list -R "$REPO" --branch main --workflow "$1" --limit 40 --json databaseId,headSha,status,conclusion,createdAt \
    --jq "[.[] | select(.headSha==\"$HEAD\")] | sort_by(.createdAt) | reverse | .[0] | select(. != null) | \"\\(.databaseId) \\(.status) \\(.conclusion)\""
}
read -r jvm_id jvm_status jvm_conc <<<"$(pick 'Test JVM (arcadedb-jvm)')" || true
read -r nat_id nat_status nat_conc <<<"$(pick 'Test native (arcadedb)')" || true
printf '{"head": "%s", "checked_utc": "%s", "jvm": {"run": "%s", "status": "%s", "conclusion": "%s"}, "native": {"run": "%s", "status": "%s", "conclusion": "%s"}}\n' \
  "$HEAD" "$(date -u +%FT%TZ)" "${jvm_id:-}" "${jvm_status:-none}" "${jvm_conc:-}" "${nat_id:-}" "${nat_status:-none}" "${nat_conc:-}" > pyapi_after_ci.json
cat pyapi_after_ci.json
if [ "${jvm_conc:-}" != success ] || [ "${nat_conc:-}" != success ]; then
  echo "not ready: Test JVM is ${jvm_status:-none}/${jvm_conc:-} and Test native is ${nat_status:-none}/${nat_conc:-} for ${SHORT}; run this script again when both are completed with success" >&2
  uv run --no-project --python 3.12 python pyapi_make_addendum.py
  exit 2
fi

DL="$HOME/build-scratch/pyapi-fitness/downloads/after-$SHORT"
mkdir -p "$DL/jvm" "$DL/native"
[ -n "$(ls -A "$DL/jvm")" ] || gh run download "$jvm_id" -R "$REPO" -n wheel-linux-amd64 -D "$DL/jvm"
[ -n "$(ls -A "$DL/native")" ] || gh run download "$nat_id" -R "$REPO" -n native-wheel-linux-x86_64 -D "$DL/native"
jvm_whl=$(find "$DL/jvm" -name 'arcadedb_jvm-*manylinux*x86_64.whl' | head -1)
nat_whl=$(find "$DL/native" -name 'arcadedb-*manylinux*x86_64.whl' | head -1)
[ -f "$jvm_whl" ] && [ -f "$nat_whl" ] || { echo "no linux x86-64 wheel found under $DL" >&2; exit 3; }
chmod a-w "$jvm_whl" "$nat_whl"
sha256sum "$jvm_whl" "$nat_whl"

bash pyapi.sh prepare wheels after --native "$nat_whl" --jvm "$jvm_whl" --commit "$HEAD" \
  --note "CI wheels of main head $HEAD (the merge of the last of the five pull requests): Test JVM run $jvm_id (artifact wheel-linux-amd64), Test native run $nat_id (artifact native-wheel-linux-x86_64)"
bash pyapi.sh docs arcadedb after "$HEAD"
bash pyapi.sh prepare envs arcadedb-after arcadedb-jvm-after
bash pyapi.sh prepare templates arcadedb-after arcadedb-jvm-after
bash pyapi.sh gold --cells arcadedb-after,arcadedb-jvm-after --show-failures --out gold_results_after.json
nice -n 19 uv run --no-project --python 3.12 python pyapi_gold_after.py --cells arcadedb-after,arcadedb-jvm-after --variants new_api,bare
uv run --no-project --python 3.12 python pyapi_make_addendum.py
echo "the after build is prepared: $SHORT"
