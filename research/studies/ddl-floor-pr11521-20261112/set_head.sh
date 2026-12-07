#!/usr/bin/env bash
# set_head.sh FULL_SHA: move the PR 11521 pre-verification to a new PR head (lvca pushed again). Edits the sha in common.sh and PINS,
# each through FILE.new + bash -n + mv (never in place), and refuses while a line of this study is running or queued-to-start.
# The queue lines need no edit: they name scripts, not shas. After it: delete ~/build-scratch/measure-queue/pr11521-*.{done,fail,stale}
# of the lines that must run again, and remove ~/build-scratch/ddl-pr11521/smoke.OK (the smoke compiles and runs the new jars).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
NEW=${1:?full 40-character sha}
[[ "$NEW" =~ ^[0-9a-f]{40}$ ]] || { echo "need a full 40-character sha" >&2; exit 2; }
if ls "$HOME/build-scratch/measure-queue"/pr11521-*.running > /dev/null 2>&1; then echo "a pr11521 line is running: not now" >&2; exit 3; fi
cp "$HERE/common.sh" "$HERE/common.sh.new"
sed -i -e "s/^HEAD10=.*/HEAD10=${NEW:0:10}/" -e "s/^HEAD_FULL=\([0-9a-f]*\)\(.*\)/HEAD_FULL=$NEW\2/" "$HERE/common.sh.new"
grep -q "^HEAD10=${NEW:0:10}\$" "$HERE/common.sh.new" && grep -q "^HEAD_FULL=$NEW " "$HERE/common.sh.new" || { echo "common.sh edit did not apply" >&2; rm -f "$HERE/common.sh.new"; exit 4; }
bash -n "$HERE/common.sh.new"
sed -e "s/^\(pr ArcadeData\/arcadedb#11521 open \)[0-9a-f]*/\1${NEW:0:10}/" -e "s/^checked .*/checked $(date +%F)/" "$HERE/PINS" > "$HERE/PINS.new"
grep -q "open ${NEW:0:10}\$" "$HERE/PINS.new" || { echo "PINS edit did not apply" >&2; rm -f "$HERE/common.sh.new" "$HERE/PINS.new"; exit 5; }
mv "$HERE/common.sh.new" "$HERE/common.sh" && mv "$HERE/PINS.new" "$HERE/PINS"
echo "head is now $NEW; also edit the sha in README.md and DRAFT-COMMENT.md, and re-run jars_ci.sh through its queue line"
