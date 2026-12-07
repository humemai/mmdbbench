#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md here) is finished.
# prep.sh [A|all]: copy each arm's wheel into $BASE/wheels/<arm>-<backend>/, check its sha256, unzip it to $BASE/x/<arm>-<backend>, record the tree hash in $BASE/x/<arm>-<backend>.treesha.
# `A` = only the two released wheels (the smoke test before a candidate exists); `all` (default) also needs the candidate variables (env.sh, candidate.env) and exits 4 naming what is missing.
# Idempotent: a tree that is already unpacked is only re-hashed. A tree hash that differs from the pin of an A arm stops with exit 1.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
MODE=${1:-all}
mkdir -p "$BASE/wheels" "$BASE/x"
unpack() { # unpack ARM BACKEND WHEEL SHA256 [PINNED_TREE_SHA]
  local arm=$1 be=$2 whl=$3 sha=$4 pin=${5:-} name dst got tsha
  name=$arm-$be; dst=$BASE/wheels/$name/$(basename "$whl")
  [ -f "$whl" ] || { echo "prep.sh: $name: no such wheel $whl" >&2; exit 1; }
  mkdir -p "$BASE/wheels/$name"
  [ -s "$dst" ] || cp "$whl" "$dst"
  got=$(sha256sum "$dst" | cut -d' ' -f1)
  [ "$got" = "$sha" ] || { echo "prep.sh: $name: sha256 of $dst is $got, pinned $sha" >&2; exit 1; }
  if [ ! -e "$BASE/x/$name.ok" ]; then rm -rf "${BASE:?}/x/$name"; mkdir -p "$BASE/x/$name"; unzip -q "$dst" -d "$BASE/x/$name" && : > "$BASE/x/$name.ok"; fi
  tsha=$(glue_tree_sha "$BASE/x/$name")
  [ -z "$pin" ] || [ "$tsha" = "$pin" ] || { echo "prep.sh: $name: tree hash $tsha differs from the pin $pin" >&2; exit 1; }
  printf '%s\n' "$tsha" > "$BASE/x/$name.treesha"
  echo "prep.sh: $name ok, wheel sha256 $got, tree $tsha"
}
unpack A native "$WHL_A_native" "$SHA_A_native" "$TREE_SHA_A_native"
unpack A jvm "$WHL_A_jvm" "$SHA_A_jvm" "$TREE_SHA_A_jvm"
if [ "$MODE" = all ]; then
  glue_load_candidate
  if ! prob=$(glue_candidate_check); then printf 'prep.sh: the candidate is not ready:\n%s\n' "$prob" >&2; exit 4; fi
  unpack B native "$GLUE_B_NATIVE_WHL" "$GLUE_B_NATIVE_SHA256"
  unpack B jvm "$GLUE_B_JVM_WHL" "$GLUE_B_JVM_SHA256"
fi
