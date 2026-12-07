#!/usr/bin/env bash
# REMOVE WHEN: the native-commitsize-ab-laptop study is finished. prep.sh: make sure both wheels are in place and match their pinned sha256 (the colstr one is copied from the build dir once, so a later rebuild of
# that dir cannot change the arm), unzip the selected one ($WHEEL, env.sh) into $TREE once and verify the tree hash. Prints "trees ok" or exits 1.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
if [ "$(sha "$WHEEL_COLSTR")" != "$SHA_COLSTR" ]; then
  [ "$(sha "$WHEEL_COLSTR_SRC")" = "$SHA_COLSTR" ] || { echo "colstr wheel source $WHEEL_COLSTR_SRC does not match $SHA_COLSTR: stop"; exit 1; }
  mkdir -p "$(dirname "$WHEEL_COLSTR")" && cp -f "$WHEEL_COLSTR_SRC" "$WHEEL_COLSTR" || exit 1
fi
[ "$(sha "$WHEEL_COLSTR")" = "$SHA_COLSTR" ] || { echo "colstr wheel copy does not match its hash: stop"; exit 1; }
[ "$(sha "$WHEEL_DEV1")" = "$SHA_DEV1" ] || { echo "dev1 wheel $WHEEL_DEV1 does not match $SHA_DEV1: stop"; exit 1; }
if [ "$(th "$TREE" 2> /dev/null)" != "$WANT_TREE" ]; then
  rm -rf "$TREE"; mkdir -p "$TREE"; unzip -q "$WHEEL_FILE" -d "$TREE" || exit 1
  [ "$(th "$TREE")" = "$WANT_TREE" ] || { echo "tree $WHEEL does not match the pinned hash $WANT_TREE: stop"; exit 1; }
fi
echo "trees ok ($WHEEL)"
