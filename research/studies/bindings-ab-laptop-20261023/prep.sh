#!/usr/bin/env bash
# REMOVE WHEN: the bindings speed study (README.md here) is finished. prep.sh: make sure both pinned wheels are in place under $BASE/wheels (copied once from their source if missing, so a later clean-up cannot change an arm), match their sha256,
# and are unzipped into $BASE/x/<package> with the pinned tree hash. Prints "trees ok (jvm native)" on success, exits 1 otherwise. Same as ../wrapper-vs-dsl-load-ab-laptop-20261026/prep.sh with this folder's BASE.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
one() { local n=$1 f=$2 src=$3 want=$4 tree=$5 wtree=$6
  if [ "$(sha "$f")" != "$want" ]; then
    [ "$(sha "$src")" = "$want" ] || { echo "$n wheel source $src does not match $want: stop"; return 1; }
    mkdir -p "$(dirname "$f")" && cp -f "$src" "$f" || return 1
  fi
  [ "$(sha "$f")" = "$want" ] || { echo "$n wheel copy does not match its hash: stop"; return 1; }
  if [ "$(th "$tree" 2> /dev/null)" != "$wtree" ]; then
    rm -rf "$tree"; mkdir -p "$tree"; unzip -q "$f" -d "$tree" || return 1
    [ "$(th "$tree")" = "$wtree" ] || { echo "tree $n does not match the pinned hash $wtree: stop"; return 1; }
  fi; }
one jvm "$JVM_FILE" "$JVM_SRC" "$JVM_SHA" "$TREE_JVM" "$JVM_TREE_SHA" || exit 1
one native "$NATIVE_FILE" "$NATIVE_SRC" "$NATIVE_SHA" "$TREE_NATIVE" "$NATIVE_TREE_SHA" || exit 1
echo "trees ok (jvm native)"
