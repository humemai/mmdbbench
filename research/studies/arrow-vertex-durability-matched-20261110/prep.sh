#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md here) is finished.
# prep.sh: copy the two JVM wheels (A released, B candidate-4) into $BASE/wheels/<arm>-jvm/, check each sha256, unzip to $BASE/x/<arm>-jvm, check the tree hash against the pin of env.sh, write $BASE/x/<arm>-jvm.treesha.
# Idempotent: a tree that is already unpacked is only re-hashed. A tree hash that differs from its pin stops with exit 1.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
mkdir -p "$BASE/wheels" "$BASE/x"
unpack() { # unpack ARM WHEEL SHA256 TREE_SHA256
  local name=$1-jvm whl=$2 sha=$3 pin=$4 dst got tsha
  [ -f "$whl" ] || { echo "prep.sh: $name: no such wheel $whl" >&2; exit 1; }
  dst=$BASE/wheels/$name/$(basename "$whl")
  mkdir -p "$BASE/wheels/$name"
  [ -s "$dst" ] || cp "$whl" "$dst"
  got=$(sha256sum "$dst" | cut -d' ' -f1)
  [ "$got" = "$sha" ] || { echo "prep.sh: $name: sha256 of $dst is $got, pinned $sha" >&2; exit 1; }
  if [ ! -e "$BASE/x/$name.ok" ]; then rm -rf "${BASE:?}/x/$name"; mkdir -p "$BASE/x/$name"; unzip -q "$dst" -d "$BASE/x/$name" && : > "$BASE/x/$name.ok"; fi
  tsha=$(glue_tree_sha "$BASE/x/$name")
  [ "$tsha" = "$pin" ] || { echo "prep.sh: $name: tree hash $tsha differs from the pin $pin" >&2; exit 1; }
  printf '%s\n' "$tsha" > "$BASE/x/$name.treesha"
  echo "prep.sh: $name ok, wheel sha256 $got, tree $tsha"
}
unpack A "$WHL_A" "$SHA_A" "$TREE_SHA_A"
unpack B "$WHL_B" "$SHA_B" "$TREE_SHA_B"
