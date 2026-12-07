#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md here) is finished.
# prep.sh: arm A = copy the released JVM wheel into $BASE/wheels/A-jvm/, check its sha256, unzip to $BASE/x/A-jvm, check the tree hash against the pin of env.sh. Arm B = copy the fix tree SRC_B (env.sh) to $BASE/x/B-jvm, check the tree hash
# against the pin (the copy is the study's own: a later sync of SRC_B changes nothing here), then run verify_fix_tree.sh (every python file byte-identical to the fix commit). Both write $BASE/x/<arm>-jvm.treesha.
# Idempotent: a tree that is already in place is only re-hashed. A tree hash that differs from its pin stops with exit 1; a python file that differs from the commit stops with exit 1 (exit 3 of verify_fix_tree.sh = the commit is not in the local repo: a warning, the pin stands).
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
copy_tree() { # copy_tree ARM SRC TREE_SHA256
  local name=$1-jvm src=$2 pin=$3 tsha
  [ -d "$src/arcadedb" ] || { echo "prep.sh: $name: no wheel tree at $src" >&2; exit 1; }
  if [ ! -e "$BASE/x/$name.ok" ]; then
    rm -rf "${BASE:?}/x/$name"; mkdir -p "$BASE/x/$name"
    cp -a "$src/." "$BASE/x/$name/"   # copies, never links
    find "$BASE/x/$name" -name __pycache__ -prune -exec rm -rf {} +
    : > "$BASE/x/$name.ok"
  fi
  tsha=$(glue_tree_sha "$BASE/x/$name")
  [ "$tsha" = "$pin" ] || { echo "prep.sh: $name: tree hash $tsha differs from the pin $pin" >&2; exit 1; }
  printf '%s\n' "$tsha" > "$BASE/x/$name.treesha"
  echo "prep.sh: $name ok, tree $tsha (copied from $src)"
}
unpack A "$WHL_A" "$SHA_A" "$TREE_SHA_A"
copy_tree B "$SRC_B" "$TREE_SHA_B"
rc=0; bash "$H/verify_fix_tree.sh" "$BASE/x/B-jvm" || rc=$?
case $rc in 0) ;; 3) echo "prep.sh: WARNING: the fix commit is not in $FIX_REPO; the tree hash pin stands, the per-file comparison was not possible" >&2;; *) echo "prep.sh: verify_fix_tree.sh failed (rc $rc)" >&2; exit 1;; esac
