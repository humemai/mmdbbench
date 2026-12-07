#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md here) is finished.
# prep_spread.sh [all|record] (README amendment 6): as prep.sh, for the arm set of the variant "spread": copy each wheel (arms A P B E F G H; Z = A) into $BASE/wheels/<arm>/, check its sha256 against the pin, unzip it to $BASE/x/<arm>, check the tree hash against the pin and record it in $BASE/x/<arm>.treesha.
# `record` prints the TREE_SHA_* lines and checks nothing else. `all` (default) also runs the engine identity guard (tools/post1_identity_check.py, DECISIONS #297) for A against every other wheel (P B E F G H): the engine part of every wheel must equal the one of 26.11.1, so only the glue and the library build differ.
# With NUB_SPREAD_FAKE (dry runs) the wheels are fake and the identity guard is skipped, said out loud. The .ok marker holds the sha256 of the wheel the tree was unpacked from.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); export NUB_ENV_VARIANT=env-spread.sh; . "$H/env.sh"
MODE=${1:-all}
mkdir -p "$BASE/wheels" "$BASE/x"
unpack() { # unpack ARM
  local arm=$1 whl sha dst got tsha pin v
  whl=$(nub_whl "$arm"); sha=$(nub_sha "$arm"); dst=$BASE/wheels/$arm/$(basename "$whl")
  [ -f "$whl" ] || { echo "prep_spread.sh: $arm: no such wheel $whl (fetch-spread.sh on the laptop, mini_deploy.sh increment for the mini)" >&2; exit 1; }
  mkdir -p "$BASE/wheels/$arm"
  [ -s "$dst" ] || cp "$whl" "$dst"
  got=$(sha256sum "$dst" | cut -d' ' -f1)
  [ "$got" = "$sha" ] || { echo "prep_spread.sh: $arm: sha256 of $dst is $got, pinned $sha" >&2; exit 1; }
  if [ "$(cat "$BASE/x/$arm.ok" 2>/dev/null)" != "$got" ]; then rm -rf "${BASE:?}/x/$arm"; mkdir -p "$BASE/x/$arm"; unzip -q "$dst" -d "$BASE/x/$arm" && printf '%s\n' "$got" > "$BASE/x/$arm.ok"; fi
  tsha=$(nub_tree_sha "$BASE/x/$arm")
  v=TREE_SHA_$arm; pin=${!v}
  if [ "$MODE" = record ]; then echo "TREE_SHA_$arm=$tsha"; else [ "$tsha" = "$pin" ] || { echo "prep_spread.sh: $arm: tree hash $tsha differs from the pin $pin" >&2; exit 1; }; fi
  printf '%s\n' "$tsha" > "$BASE/x/$arm.treesha"
  [ "$MODE" = record ] || echo "prep_spread.sh: $arm ok, wheel sha256 $got, tree $tsha"
}
for arm in $SPREAD_TREE_ARMS; do unpack "$arm"; done
if [ "$MODE" = all ]; then
  if [ -n "${NUB_SPREAD_FAKE:-}" ]; then echo "prep_spread.sh: FAKE wheels: the engine identity guard is skipped"; else
    for arm in $SPREAD_TREE_ARMS; do
      [ "$arm" = A ] && continue
      uv run --no-project python -I "$H/../../tools/post1_identity_check.py" "$(nub_whl A)" "$(nub_whl "$arm")" || { echo "prep_spread.sh: the engine identity guard failed for A against $arm (rc $?): the wheel changes the engine, not only the glue and the library build" >&2; exit 1; }
    done
  fi
fi
