#!/usr/bin/env bash
# REMOVE WHEN: the jvm-commitsize-ab-laptop study is finished. prep.sh: make sure the JVM wheel is in place and matches its pinned sha256 (copied once from $WHEEL_SRC, the locally built wheel of the 2026-10-29 re-pin, if missing, so a later clean-up
# of that directory cannot change the arm), unzip it once into $TREE and verify the tree hash pinned in env.sh. An empty pin prints "PIN WANT_TREE <hash>" (first preparation) and exits 1. Prints "trees ok (jvm)" on success.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
if [ "$(sha "$WHEEL_FILE")" != "$WANT_SHA" ]; then
  [ "$(sha "$WHEEL_SRC")" = "$WANT_SHA" ] || { echo "wheel source $WHEEL_SRC does not match $WANT_SHA: stop"; exit 1; }
  mkdir -p "$(dirname "$WHEEL_FILE")" && cp -f "$WHEEL_SRC" "$WHEEL_FILE" || exit 1
fi
[ "$(sha "$WHEEL_FILE")" = "$WANT_SHA" ] || { echo "wheel copy does not match its hash: stop"; exit 1; }
if [ -z "$WANT_TREE" ] || [ "$(th "$TREE" 2> /dev/null)" != "$WANT_TREE" ]; then
  rm -rf "$TREE"; mkdir -p "$TREE"; unzip -q "$WHEEL_FILE" -d "$TREE" || exit 1
  if [ -z "$WANT_TREE" ]; then echo "PIN WANT_TREE $(th "$TREE")"; exit 1; fi
  [ "$(th "$TREE")" = "$WANT_TREE" ] || { echo "tree $WHEEL does not match the pinned hash $WANT_TREE: stop"; exit 1; }
fi
echo "trees ok ($WHEEL)"
