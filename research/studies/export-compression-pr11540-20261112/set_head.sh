#!/usr/bin/env bash
# set_head.sh FULL_HEAD_SHA [FULL_BASE_SHA]: move the PR 11540 verification to a new PR head (lvca pushed again), and optionally a new base (the PR was rebased). Edits
# HEAD10/HEAD_FULL (and BASE10/BASE_FULL) in common.sh and the PR head in PINS, each through FILE.new + bash -n + mv (never in place), and refuses while a line of this study
# is running. The queue lines need no edit: they name scripts, not shas. After it: delete ~/build-scratch/measure-queue/pr11540-*.{done,fail,stale} of the lines that must run
# again, remove ~/build-scratch/export-compression-pr11540/smoke.OK and its units/ markers, and edit the sha in README.md by hand (section 1).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
NEW=${1:?full 40-character head sha}
NEWBASE=${2:-}
[[ "$NEW" =~ ^[0-9a-f]{40}$ ]] || { echo "need a full 40-character sha" >&2; exit 2; }
if [ -n "$NEWBASE" ]; then [[ "$NEWBASE" =~ ^[0-9a-f]{40}$ ]] || { echo "the base needs a full 40-character sha" >&2; exit 2; }; fi
if ls "${MQ:-$HOME/build-scratch/measure-queue}"/pr11540-*.running > /dev/null 2>&1; then echo "a pr11540 line is running: not now" >&2; exit 3; fi
cp "$HERE/common.sh" "$HERE/common.sh.new"
sed -i -e "s/^HEAD10=.*/HEAD10=${NEW:0:10}/" -e "s/^HEAD_FULL=\([0-9a-f]*\)\(.*\)/HEAD_FULL=$NEW\2/" "$HERE/common.sh.new"
if [ -n "$NEWBASE" ]; then
  sed -i -e "s/^BASE10=.*/BASE10=${NEWBASE:0:10}/" -e "s/^BASE_FULL=\([0-9a-f]*\)\(.*\)/BASE_FULL=$NEWBASE\2/" "$HERE/common.sh.new"
fi
grep -q "^HEAD10=${NEW:0:10}\$" "$HERE/common.sh.new" && grep -q "^HEAD_FULL=$NEW " "$HERE/common.sh.new" || { echo "common.sh edit did not apply" >&2; rm -f "$HERE/common.sh.new"; exit 4; }
if [ -n "$NEWBASE" ]; then
  grep -q "^BASE10=${NEWBASE:0:10}\$" "$HERE/common.sh.new" && grep -q "^BASE_FULL=$NEWBASE " "$HERE/common.sh.new" || { echo "common.sh base edit did not apply" >&2; rm -f "$HERE/common.sh.new"; exit 4; }
fi
bash -n "$HERE/common.sh.new"
sed -e "s/^\(pr ArcadeData\/arcadedb#11540 open \)[0-9a-f]*/\1${NEW:0:10}/" -e "s/^checked .*/checked $(date +%F)/" "$HERE/PINS" > "$HERE/PINS.new"
grep -q "open ${NEW:0:10}\$" "$HERE/PINS.new" || { echo "PINS edit did not apply" >&2; rm -f "$HERE/common.sh.new" "$HERE/PINS.new"; exit 5; }
mv "$HERE/common.sh.new" "$HERE/common.sh" && mv "$HERE/PINS.new" "$HERE/PINS"
echo "head is now $NEW${NEWBASE:+, base $NEWBASE}; also edit the sha in README.md (section 1), and re-run jars_ci.sh through its queue line"
