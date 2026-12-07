#!/usr/bin/env bash
# REMOVE WHEN: the jvm-aot-default-ab-laptop study is finished. prep.sh: (1) copy the main wheel once to $WHEEL_FILE and check its sha256, (2) unzip it once to $TREE and check the tree hash, (3) build the small graph DB of the cold runs once
# ($COLDDB, READY marker; untimed, ARCADEDB_AOT unset). Needs no night_take lock (nothing is timed; the only caller is run_ab.sh, which sources night_lib.sh), run at low priority by run_ab.sh. The AOT cache is NOT made here: run_ab.sh makes it under the timed lock (mkcache). Prints "prep ok" or exits 1.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
if [ "$(sha "$WHEEL_FILE")" != "$WANT_SHA" ]; then
  [ "$(sha "$WHEEL_SRC")" = "$WANT_SHA" ] || { echo "wheel source $WHEEL_SRC does not match $WANT_SHA: stop"; exit 1; }
  mkdir -p "$(dirname "$WHEEL_FILE")" && cp -f "$WHEEL_SRC" "$WHEEL_FILE" || exit 1
fi
[ "$(sha "$WHEEL_FILE")" = "$WANT_SHA" ] || { echo "wheel copy does not match its hash: stop"; exit 1; }
if [ "$(th "$TREE" 2> /dev/null)" != "$WANT_TREE" ]; then
  rm -rf "$TREE"; mkdir -p "$TREE"; unzip -q "$WHEEL_FILE" -d "$TREE" || exit 1
  [ "$(th "$TREE")" = "$WANT_TREE" ] || { echo "tree does not match the pinned hash $WANT_TREE (got $(th "$TREE")): stop"; exit 1; }
fi
if [ ! -s "$COLDDB.READY" ]; then
  rm -rf "$COLDDB" "$COLDDB.READY"; mkdir -p "$(dirname "$COLDDB")"
  CPUS=${CPUS:-6,7} CS_FROM_RUN_AB=1 "$H/run_one.sh" A mkdb "$COLDDB" | tee "$COLDDB.log" | grep -a -q "^CHECK ok mkdb" || { echo "cold DB build failed (see $COLDDB.log): stop"; exit 1; }
  date '+%F %T' > "$COLDDB.READY"
fi
echo "prep ok"
