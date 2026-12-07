#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-native-ab-laptop-20261103 study is finished. prep.sh (untimed, before every start; pattern of ../native-save-token-ab-laptop-20261101/prep2.sh): (1) the wheel is pinned (not a placeholder) and matches SHA_WHEEL_A; the overlay files match OVERLAYS;
# (2) the three trees are built once (A = the unzipped wheel; B of nd = A with ONLY _native/schema_objects.py of PR #203's head; B of lz = A with ONLY _native/records.py, _native/schema_objects.py and vector.py of PR #204's head) and their hashes are pinned in pinned.env;
# (3) main's three files in tree A are the ones pinned in MAINFILES (so each overlay file is main + the PR's change), every overlay file differs from main's, libarcadedb.so is the SAME FILE (SO_SHA) in every tree, and each tree B differs from tree A in the overlaid files and nothing else;
# (4) data.sha256 matches the screen's .npy files; db.pins matches the two prebuilt native databases (file names and sizes). Prints "trees ok" / "wheels ok" or exits 1.
# PIN=1 bash prep.sh: the first call writes pinned.env ONCE (refuses to overwrite it). TREES_ONLY=1: stop after the tree checks (no data or database needed).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
wheels_pinned || { echo "wheel pins are placeholders: stop"; exit 1; }
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
unz() { rm -rf "${2:?}"; mkdir -p "$2" && unzip -q "$1" -d "$2"; }
mkB() { # mkB STUDY TREE: a copy of tree A with only that study's overlay files
  rm -rf "${2:?}"; mkdir -p "$(dirname "$2")" && cp -a "$TREE_A" "$2" && find "$2" -name __pycache__ -prune -exec rm -rf {} + || return 1
  while read -r s f h; do if [ "$s" = "$1" ]; then cp "$BASE/src/$s/$f" "$2/arcadedb/$f" || return 1; fi; done <<< "$OVERLAYS"; return 0; }
[ -n "$WHEEL_A" ] && [ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] || { echo "wheel ${WHEEL_A:-<none in $BASE/wheels/main>} does not match $SHA_WHEEL_A: stop"; exit 1; }
while read -r s f h; do [ "$(sha "$BASE/src/$s/$f")" = "$h" ] || { echo "overlay $BASE/src/$s/$f does not match its pin $h: stop (pin_wheels.sh re-extracts it from the PR head)"; exit 1; }; done <<< "$OVERLAYS"
if [ -s "$H/pinned.env" ]; then
  [ -z "${PIN:-}" ] || { echo "pinned.env exists: refusing to pin again (delete it on purpose to re-pin)"; exit 1; }
  [ "$(th "$TREE_A" 2> /dev/null)" = "$TREE_SHA_A" ] || { unz "$WHEEL_A" "$TREE_A" || exit 1; [ "$(th "$TREE_A")" = "$TREE_SHA_A" ] || { echo "tree A does not match the pinned hash $TREE_SHA_A: stop"; exit 1; }; }
  for s in nd lz; do eval "T=\$TREE_$(echo $s | tr a-z A-Z); W=\$TREE_SHA_$(echo $s | tr a-z A-Z)"
    [ "$(th "$T" 2> /dev/null)" = "$W" ] || { mkB $s "$T" || exit 1; [ "$(th "$T")" = "$W" ] || { echo "tree B of $s does not match the pinned hash $W: stop"; exit 1; }; }
  done
else
  [ "${PIN:-}" = 1 ] || { echo "no pinned.env: run PIN=1 TREES_ONLY=1 bash prep.sh once"; exit 1; }
  unz "$WHEEL_A" "$TREE_A" && mkB nd "$TREE_ND" && mkB lz "$TREE_LZ" || exit 1
  printf 'TREE_SHA_A=%s\nTREE_SHA_ND=%s\nTREE_SHA_LZ=%s\n' "$(th "$TREE_A")" "$(th "$TREE_ND")" "$(th "$TREE_LZ")" > "$H/pinned.env.new" && mv -n "$H/pinned.env.new" "$H/pinned.env" || exit 1
  . "$H/pinned.env"; echo "pinned: $(tr '\n' ' ' < "$H/pinned.env")"
fi
while read -r f h; do [ "$(sha "$TREE_A/arcadedb/$f")" = "$h" ] || { echo "tree A $f is not main's pinned copy (MAINFILES): main moved since the pin or the wheel is not built from it: stop (re-merge the PR branches, re-pin)"; exit 1; }; done <<< "$MAINFILES"
while read -r s f h; do eval "T=\$TREE_$(echo $s | tr a-z A-Z)"
  [ "$(sha "$T/arcadedb/$f")" = "$h" ] || { echo "tree B of $s: $f is not the overlay file: stop"; exit 1; }
  [ "$(sha "$TREE_A/arcadedb/$f")" != "$h" ] || { echo "overlay $s $f equals main's file: the PR changes nothing there: stop"; exit 1; }
done <<< "$OVERLAYS"
for s in nd lz; do eval "T=\$TREE_$(echo $s | tr a-z A-Z)"
  [ "$(sha "$TREE_A/arcadedb/_native/libarcadedb.so")" = "$SO_SHA" ] && [ "$(sha "$T/arcadedb/_native/libarcadedb.so")" = "$SO_SHA" ] || { echo "libarcadedb.so is not the pinned file in tree A and tree B of $s: stop"; exit 1; }
  EXC=(); while read -r s2 f h; do if [ "$s2" = "$s" ]; then EXC+=(-not -path "./arcadedb/$f"); fi; done <<< "$OVERLAYS"
  [ "$(cd "$TREE_A" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' "${EXC[@]}" | sort | xargs sha256sum | sha256sum)" = "$(cd "$T" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' "${EXC[@]}" | sort | xargs sha256sum | sha256sum)" ] || { echo "tree A and tree B of $s differ in more than the overlaid files: stop"; exit 1; }
done
[ -z "${TREES_ONLY:-}" ] || { echo "trees ok (A $TREE_SHA_A, B nd $TREE_SHA_ND, B lz $TREE_SHA_LZ; so $SO_SHA)"; exit 0; }
[ -s "$H/data.sha256" ] && ( cd "$FNN_DATA" && sha256sum -c --quiet "$H/data.sha256" ) || { echo "data.sha256 missing or the screen data changed: stop"; exit 1; }
[ -s "$H/db.pins" ] || { echo "db.pins missing (copy the native lines of ../vecparam-107-ab-laptop-20261028/db.pins)"; exit 1; }
for d in $DIMS; do U=native$d; want=$(grep "^$U " "$H/db.pins" | cut -d' ' -f2)
  got=$( [ -d "$DBDIR/$U" ] && cd "$DBDIR/$U" && find . -type f -printf '%P %s\n' | sort | sha256sum | cut -d' ' -f1 )
  [ -n "$want" ] && [ "$got" = "$want" ] || { echo "database $U missing or changed (db.pins): stop"; exit 1; }
done
echo "wheels ok (wheel, overlays, trees, one libarcadedb.so, data, databases)"
