#!/usr/bin/env bash
# REMOVE WHEN: the result-transport-ab-laptop study is finished. prep.sh: (1) both wheels are in place and match their pinned sha256 (copied once from ~/build-scratch/merged-wheels-pair-4d012f3114-e353330c5c if missing), (2) both trees are unzipped once and match the pinned tree hash,
# (3) every width's template database exists (built untimed by build_template.sh when missing) and matches the hash written when it was built. Prints "prep ok" on success; an empty tree pin in env.sh prints "PIN ..." and exits 1.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
dh() { ( cd "$1" && find . -type f | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
for k in J N; do
  eval "W=\$WHEEL_$k S=\$SHA_$k SRCW=\$SRC_$k T=\$TREE_$k TS=\$TREE_SHA_$k"
  if [ "$(sha "$W")" != "$S" ]; then mkdir -p "$(dirname "$W")" && cp -f "$SRCW" "$W" || { echo "cannot copy $SRCW: stop"; exit 1; }; fi
  [ "$(sha "$W")" = "$S" ] || { echo "wheel $W does not match its pinned hash $S: stop"; exit 1; }
  if [ -z "$TS" ] || [ "$(th "$T" 2> /dev/null)" != "$TS" ]; then
    rm -rf "$T"; mkdir -p "$T"; unzip -q "$W" -d "$T" || exit 1
    [ -n "$TS" ] || { echo "PIN TREE_SHA_$k $(th "$T")"; exit 1; }
    [ "$(th "$T")" = "$TS" ] || { echo "tree $T does not match the pinned hash $TS: stop"; exit 1; }
  fi
done
mkdir -p "$TMPL" "$WORK"
for wl in $WIDTHS; do
  [ -s "$TMPL/$wl.sha256" ] && [ -d "$TMPL/$wl/db" ] || { echo "template $wl missing: building it (untimed, nice, cores ${BUILD_CPUS:-14,15})"; bash "$H/build_template.sh" "$wl" || exit 1; }
  [ "$(dh "$TMPL/$wl/db")" = "$(cat "$TMPL/$wl.sha256")" ] || { echo "template $wl changed since it was built: stop"; exit 1; }
done
echo "prep ok"
