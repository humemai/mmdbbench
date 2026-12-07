#!/usr/bin/env bash
# REMOVE WHEN: the jvm-gc-ab-laptop study is finished. prep.sh [wheel]: make sure the JVM wheel is in place and matches its pinned sha256 (copied once from $WHEEL_SRC, the locally built wheel of the 2026-10-29 re-pin), unzip it once into $TREE
# and verify the tree hash pinned in env.sh; unless the argument is `wheel`, also verify the read-phase template database $TPL (tree hash WANT_DB, or only manifest.json when WANT_DB is empty: dry runs). Prints "trees ok (jvm)" on success.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
mkdir -p "$BASE"
if [ "$(sha "$WHEEL_FILE")" != "$WANT_SHA" ]; then
  mkdir -p "$(dirname "$WHEEL_FILE")"
  [ "$(sha "$WHEEL_SRC")" = "$WANT_SHA" ] || { echo "wheel source $WHEEL_SRC does not match $WANT_SHA: stop"; exit 1; }
  cp -f "$WHEEL_SRC" "$WHEEL_FILE" || exit 1
fi
[ "$(sha "$WHEEL_FILE")" = "$WANT_SHA" ] || { echo "wheel copy does not match its hash: stop"; exit 1; }
if [ "$(th "$TREE" 2> /dev/null)" != "$WANT_TREE" ]; then
  rm -rf "$TREE"; mkdir -p "$TREE"; unzip -q "$WHEEL_FILE" -d "$TREE" || exit 1
  [ "$(th "$TREE")" = "$WANT_TREE" ] || { echo "tree $WHEEL does not match the pinned hash $WANT_TREE: stop"; exit 1; }
fi
if [ "${1:-}" != wheel ]; then
  [ -s "$TPL/manifest.json" ] || { echo "read-phase template $TPL missing (build_template.sh builds it, untimed, through quiet_build): stop"; exit 1; }
  if [ -n "$WANT_DB" ]; then [ "$(th "$TPL")" = "$WANT_DB" ] || { echo "template $TPL does not match the pinned hash $WANT_DB: stop"; exit 1; }; fi
fi
echo "trees ok ($WHEEL)"
