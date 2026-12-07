#!/usr/bin/env bash
# REMOVE WHEN: the durability-wal-ab-laptop study is finished. prep.sh: make sure both wheels are in place (private copies in $BASE/wheels, copied once from $SRC), match their pinned sha256, unzip each once into
# $TREE_JVM / $TREE_NATIVE and verify the tree hashes pinned in env.sh. Prints "trees ok (jvm native)" on success, exits 1 otherwise.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
for w in jvm native; do
  case $w in jvm) F=$WHEEL_JVM; S=$SHA_JVM; T=$TREE_JVM; TS=$TREE_SHA_JVM;; native) F=$WHEEL_NATIVE; S=$SHA_NATIVE; T=$TREE_NATIVE; TS=$TREE_SHA_NATIVE;; esac
  if [ "$(sha "$F")" != "$S" ]; then
    sd=$w; [ "$w" = jvm ] && sd=jvm; src=$SRC/$sd/$(basename "$F"); [ "$(sha "$src")" = "$S" ] || { echo "$w wheel source $src does not match $S: stop"; exit 1; }
    mkdir -p "$(dirname "$F")" && cp -f "$src" "$F" || exit 1
  fi
  [ "$(sha "$F")" = "$S" ] || { echo "$w wheel copy does not match its hash: stop"; exit 1; }
  if [ "$(th "$T" 2> /dev/null)" != "$TS" ]; then
    rm -rf "$T"; mkdir -p "$T"; unzip -q "$F" -d "$T" || exit 1
    [ "$(th "$T")" = "$TS" ] || { echo "tree $w does not match the pinned hash $TS: stop"; exit 1; }
  fi
done
echo "trees ok (jvm native)"
