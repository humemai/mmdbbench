#!/usr/bin/env bash
# REMOVE WHEN: the bulk-delete-reuse-10709-laptop study is finished. prep.sh: make sure both wheels are in place and match their pinned sha256 (copied once from ~/build-scratch/merged-wheels-e60a748617 if missing, so a later
# clean-up cannot change an arm), unzip each once into $BASE/x/<wheel> and verify the tree hash pinned in env.sh. Prints "trees ok (native jvm)" on success, exits 1 otherwise.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
for w in $WHEELS; do
  W=$(echo "$w" | tr a-z A-Z); eval "file=\$WHEEL_FILE_$W src=\$SRC_$W want=\$SHA_$W tree=\$TREE_$W wtree=\$TREE_SHA_$W"
  if [ "$(sha "$file")" != "$want" ]; then
    [ "$(sha "$src")" = "$want" ] || { echo "$w wheel source $src does not match $want: stop"; exit 1; }
    mkdir -p "$(dirname "$file")" && cp -f "$src" "$file" || exit 1
  fi
  [ "$(sha "$file")" = "$want" ] || { echo "$w wheel copy does not match its hash: stop"; exit 1; }
  if [ "$(th "$tree" 2> /dev/null)" != "$wtree" ]; then
    rm -rf "$tree"; mkdir -p "$tree"; unzip -q "$file" -d "$tree" || exit 1
    [ "$(th "$tree")" = "$wtree" ] || { echo "tree $w does not match the pinned hash $wtree: stop"; exit 1; }
  fi
done
echo "trees ok ($WHEELS)"
