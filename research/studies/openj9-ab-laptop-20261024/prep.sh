#!/usr/bin/env bash
# REMOVE WHEN: the openj9-ab-laptop study is finished. prep.sh: unzip the two pinned wheels into $TREE/A and $TREE/B (once; unzip keeps the exec bits of jre/bin) and verify the tree hashes of env.sh. Exit 1 on any mismatch.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
for arm in A B; do
  w=WHEEL_$arm; t=TREE_SHA_$arm; d=$TREE/$arm
  [ "$(th "$d" 2>/dev/null)" = "${!t}" ] && continue
  rm -rf "$d"; mkdir -p "$d"; unzip -q "${!w}" -d "$d" || exit 1
  [ "$(th "$d")" = "${!t}" ] || { echo "tree $arm does not match the pinned hash: stop"; exit 1; }
done
echo "trees ok"
