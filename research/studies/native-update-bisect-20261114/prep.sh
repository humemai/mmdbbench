#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md here) is finished.
# prep.sh [all|record]: copy each arm's wheel (A B C D; Z = A) into $BASE/wheels/<arm>/, check its sha256 against env.sh, unzip it to $BASE/x/<arm> and record the tree hash in $BASE/x/<arm>.treesha.
# `record` (first run only) prints the four TREE_SHA_* lines to paste into env.sh and checks nothing else; `all` (default) stops (exit 4) while a tree pin is still FILL_TREE, stops (exit 1) on a tree hash that differs from its pin,
# and then runs the engine identity guard (tools/post1_identity_check.py, DECISIONS #297) for A against B, C and D: the engine part of every wheel must equal the one of 26.11.1, so only the glue differs.
# The .ok marker holds the sha256 of the wheel the tree was unpacked from, and the tree is unpacked again when it differs (the lesson of the post3 glue study's first gate run, which measured a stale tree).
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
MODE=${1:-all}
mkdir -p "$BASE/wheels" "$BASE/x"
unpack() { # unpack ARM
  local arm=$1 whl sha dst got tsha pin v
  whl=$(nub_whl "$arm"); sha=$(nub_sha "$arm"); dst=$BASE/wheels/$arm/$(basename "$whl")
  [ -f "$whl" ] || { echo "prep.sh: $arm: no such wheel $whl (run fetch.sh first)" >&2; exit 1; }
  mkdir -p "$BASE/wheels/$arm"
  [ -s "$dst" ] || cp "$whl" "$dst"
  got=$(sha256sum "$dst" | cut -d' ' -f1)
  [ "$got" = "$sha" ] || { echo "prep.sh: $arm: sha256 of $dst is $got, pinned $sha" >&2; exit 1; }
  if [ "$(cat "$BASE/x/$arm.ok" 2>/dev/null)" != "$got" ]; then rm -rf "${BASE:?}/x/$arm"; mkdir -p "$BASE/x/$arm"; unzip -q "$dst" -d "$BASE/x/$arm" && printf '%s\n' "$got" > "$BASE/x/$arm.ok"; fi
  tsha=$(nub_tree_sha "$BASE/x/$arm")
  v=TREE_SHA_$arm; pin=${!v}
  if [ "$MODE" = record ]; then echo "TREE_SHA_$arm=$tsha"; else [ "$tsha" = "$pin" ] || { echo "prep.sh: $arm: tree hash $tsha differs from the pin $pin" >&2; exit 1; }; fi
  printf '%s\n' "$tsha" > "$BASE/x/$arm.treesha"
  [ "$MODE" = record ] || echo "prep.sh: $arm ok, wheel sha256 $got, tree $tsha"
}
for arm in A B C D; do unpack "$arm"; done
if [ "$MODE" = all ]; then
  if ! prob=$(nub_pin_check); then printf 'prep.sh: tree pins missing:\n%s\n' "$prob" >&2; exit 4; fi
  for arm in B C D; do
    uv run --no-project python -I "$H/../../tools/post1_identity_check.py" "$(nub_whl A)" "$(nub_whl $arm)" || { echo "prep.sh: the engine identity guard failed for A against $arm (rc $?): the wheel changes the engine, not only the glue" >&2; exit 1; }
  done
fi
