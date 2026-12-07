#!/usr/bin/env bash
# REMOVE WHEN: the python-gc-ingest-ab-laptop study is finished. prep.sh: copy each wheel once to $BASE/wheels (so a rebuild or clean-up of the source cannot change an arm), check its sha256, unzip it into the A tree, build the C tree
# (hard-linked copy of the A tree; the one file is un-linked and the minimal arm-C diff applied to it with patch --fuzz=0) and verify the four tree hashes pinned in env.sh. An empty pin prints "PIN <name> <hash>" (first preparation) and exits 1. Prints "trees ok" on success.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
bad=0
for k in jvm; do   # 2026-11-03: JVM only (the native wheel of the retired pair is not prepared; see env.sh)
  case $k in jvm) SRC=$JVM_SRC; W=$JVM_WHEEL; S=$SHA_JVM;; native) SRC=$NATIVE_SRC; W=$NATIVE_WHEEL; S=$SHA_NATIVE;; esac
  if [ "$(sha "$W")" != "$S" ]; then
    [ "$(sha "$SRC")" = "$S" ] || { echo "$k wheel source $SRC does not match $S: stop"; exit 1; }
    mkdir -p "$(dirname "$W")" && cp -f "$SRC" "$W" || exit 1
  fi
  [ "$(sha "$W")" = "$S" ] || { echo "$k wheel copy does not match its hash: stop"; exit 1; }
  TA=$BASE/x/$k-A; TC=$BASE/x/$k-C; eval "WA=\$TREE_SHA_${k}_A; WC=\$TREE_SHA_${k}_C; P=\$PATCH_$k; R=\$PATCH_REL_$k"
  if [ -z "$WA" ] || [ "$(th "$TA" 2> /dev/null)" != "$WA" ]; then
    rm -rf "$TA"; mkdir -p "$TA"; unzip -q "$W" -d "$TA" || exit 1
    if [ -z "$WA" ]; then echo "PIN TREE_SHA_${k}_A $(th "$TA")"; bad=1; elif [ "$(th "$TA")" != "$WA" ]; then echo "tree $k-A does not match the pinned hash: stop"; exit 1; fi
  fi
  if [ -z "$WC" ] || [ "$(th "$TC" 2> /dev/null)" != "$WC" ]; then
    rm -rf "$TC"; cp -al "$TA" "$TC" && cp --remove-destination "$TA/$R" "$TC/$R" && patch -s --fuzz=0 --no-backup-if-mismatch "$TC/$R" "$P" || { echo "$k: the arm-C diff does not apply to the wheel file $R: stop"; exit 1; }
    if [ -z "$WC" ]; then echo "PIN TREE_SHA_${k}_C $(th "$TC")"; bad=1; elif [ "$(th "$TC")" != "$WC" ]; then echo "tree $k-C does not match the pinned hash: stop"; exit 1; fi
  fi
done
[ $bad = 0 ] || exit 1
echo "trees ok"
