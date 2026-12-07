#!/usr/bin/env bash
# REMOVE WHEN: the vector-wheels-ab-laptop study is finished. prep.sh: make sure both wheels are in place and match their pinned sha256 (copied once from $SRC_MERGED, the CI download, so a later clean-up cannot change an arm),
# unzip each once into its tree ($TREE_NAT, $TREE_JVM) and verify the tree hash pinned in env.sh. Prints "trees ok (native + jvm)" on success.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
one() { # name wheel want_sha tree want_tree src
  local n=$1 w=$2 ws=$3 tr=$4 ts=$5 src=$6
  if [ "$(sha "$w")" != "$ws" ]; then
    [ "$(sha "$src")" = "$ws" ] || { echo "$n wheel source $src does not match $ws: stop"; return 1; }
    mkdir -p "$(dirname "$w")" && cp -f "$src" "$w" || return 1
  fi
  [ "$(sha "$w")" = "$ws" ] || { echo "$n wheel copy does not match its hash: stop"; return 1; }
  if [ "$(th "$tr" 2> /dev/null)" != "$ts" ]; then
    rm -rf "$tr"; mkdir -p "$tr"; unzip -q "$w" -d "$tr" || return 1
    [ "$(th "$tr")" = "$ts" ] || { echo "tree $n does not match the pinned hash $ts: stop"; return 1; }
  fi
}
one native "$NAT_WHEEL" "$NAT_SHA" "$TREE_NAT" "$NAT_TREE_SHA" "$SRC_MERGED/native/$NAT_WHEEL_NAME" || exit 1
one jvm "$JVM_WHEEL" "$JVM_SHA" "$TREE_JVM" "$JVM_TREE_SHA" "$SRC_MERGED/jvm/$JVM_WHEEL_NAME" || exit 1
# the SIFT files of the 128-d units: pinned by data.sha256 (written once by dry.sh inside quiet_build; absent = the dry run has not been made yet = stop)
[ -s "$H/data.sha256" ] || { echo "data.sha256 missing: the dry run (dry.sh) writes it; stop"; exit 1; }
( cd "$SIFT_DIR" && nice -n 19 sha256sum -c --quiet "$H/data.sha256" ) || { echo "SIFT data does not match data.sha256: stop"; exit 1; }
echo "trees ok (native + jvm), data ok"
