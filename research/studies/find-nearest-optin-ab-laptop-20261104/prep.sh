#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-optin-ab-laptop-20261104 study is finished. prep.sh (untimed, before every start; file operations only): (1) the wheel matches SHA_WHEEL_A and the overlay files match OVERLAYS;
# (2) the trees are built once and their hashes pinned in pinned.env: W = the unzipped wheel, A = W + overlay a (PR #203's schema_objects.py), B = A + overlay b (PR #204's new-head records.py, schema_objects.py, vector.py);
# (3) W's three files are the ones pinned in MAINFILES, every overlay a file differs from W's, every overlay b file differs from A's, libarcadedb.so is the SAME FILE (SO_SHA) in every tree, A differs from W in the overlay a files only and B differs from A in the overlay b files only;
# (4) data.sha256 matches the screen's .npy files; db.pins matches the two prebuilt native databases. Prints "trees ok" / "wheels ok" or exits 1.
# PIN=1 bash prep.sh: the first call writes pinned.env ONCE (refuses to overwrite it). TREES_ONLY=1: stop after the tree checks (no data or database needed).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
wheels_pinned || { echo "wheel pins are placeholders: stop"; exit 1; }
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
unz() { rm -rf "${2:?}"; mkdir -p "$2" && unzip -q "$1" -d "$2"; }
mkT() { # mkT OVERLAY SRCTREE DSTTREE: a copy of SRCTREE with only that overlay's files
  rm -rf "${3:?}"; mkdir -p "$(dirname "$3")" && cp -a "$2" "$3" && find "$3" -name __pycache__ -prune -exec rm -rf {} + || return 1
  while read -r o f h; do if [ "$o" = "$1" ]; then cp "$BASE/src/$o/$f" "$3/arcadedb/$f" || return 1; fi; done <<< "$OVERLAYS"; return 0; }
exc() { # exc OVERLAY: find arguments excluding that overlay's files
  EXC=(); while read -r o f h; do if [ "$o" = "$1" ]; then EXC+=(-not -path "./arcadedb/$f"); fi; done <<< "$OVERLAYS"; }
th_x() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' "${EXC[@]}" | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
[ -n "$WHEEL_A" ] && [ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] || { echo "wheel ${WHEEL_A:-<none in $WHEELBASE/wheels/main>} does not match $SHA_WHEEL_A: stop"; exit 1; }
while read -r o f h; do [ "$(sha "$BASE/src/$o/$f")" = "$h" ] || { echo "overlay $BASE/src/$o/$f does not match its pin $h: stop (pin_overlays.sh re-extracts it from the PR head)"; exit 1; }; done <<< "$OVERLAYS"
if [ -s "$H/pinned.env" ]; then
  [ -z "${PIN:-}" ] || { echo "pinned.env exists: refusing to pin again (delete it on purpose to re-pin)"; exit 1; }
  [ "$(th "$TREE_W" 2> /dev/null)" = "$TREE_SHA_W" ] || { unz "$WHEEL_A" "$TREE_W" || exit 1; [ "$(th "$TREE_W")" = "$TREE_SHA_W" ] || { echo "tree W does not match the pinned hash $TREE_SHA_W: stop"; exit 1; }; }
  [ "$(th "$TREE_A" 2> /dev/null)" = "$TREE_SHA_A" ] || { mkT a "$TREE_W" "$TREE_A" || exit 1; [ "$(th "$TREE_A")" = "$TREE_SHA_A" ] || { echo "tree A does not match the pinned hash $TREE_SHA_A: stop"; exit 1; }; }
  [ "$(th "$TREE_B" 2> /dev/null)" = "$TREE_SHA_B" ] || { mkT b "$TREE_A" "$TREE_B" || exit 1; [ "$(th "$TREE_B")" = "$TREE_SHA_B" ] || { echo "tree B does not match the pinned hash $TREE_SHA_B: stop"; exit 1; }; }
else
  [ "${PIN:-}" = 1 ] || { echo "no pinned.env: run PIN=1 TREES_ONLY=1 bash prep.sh once"; exit 1; }
  unz "$WHEEL_A" "$TREE_W" && mkT a "$TREE_W" "$TREE_A" && mkT b "$TREE_A" "$TREE_B" || exit 1
  printf 'TREE_SHA_W=%s\nTREE_SHA_A=%s\nTREE_SHA_B=%s\n' "$(th "$TREE_W")" "$(th "$TREE_A")" "$(th "$TREE_B")" > "$H/pinned.env.new" && mv -n "$H/pinned.env.new" "$H/pinned.env" || exit 1
  . "$H/pinned.env"; echo "pinned: $(tr '\n' ' ' < "$H/pinned.env")"
fi
while read -r f h; do [ "$(sha "$TREE_W/arcadedb/$f")" = "$h" ] || { echo "tree W $f is not main's pinned copy (MAINFILES): the wheel is not built from the pinned main: stop"; exit 1; }; done <<< "$MAINFILES"
while read -r o f h; do
  case $o in a) FROM=$TREE_W; T=$TREE_A;; b) FROM=$TREE_A; T=$TREE_B;; esac
  [ "$(sha "$T/arcadedb/$f")" = "$h" ] || { echo "tree of overlay $o: $f is not the overlay file: stop"; exit 1; }
  [ "$(sha "$FROM/arcadedb/$f")" != "$h" ] || { echo "overlay $o $f equals the file of the tree below it: the overlay changes nothing there: stop"; exit 1; }
done <<< "$OVERLAYS"
for T in "$TREE_W" "$TREE_A" "$TREE_B"; do [ "$(sha "$T/arcadedb/_native/libarcadedb.so")" = "$SO_SHA" ] || { echo "libarcadedb.so is not the pinned file in $T: stop"; exit 1; }; done
exc a; [ "$(th_x "$TREE_W")" = "$(th_x "$TREE_A")" ] || { echo "tree W and tree A differ in more than the overlay a files: stop"; exit 1; }
exc b; [ "$(th_x "$TREE_A")" = "$(th_x "$TREE_B")" ] || { echo "tree A and tree B differ in more than the overlay b files: stop"; exit 1; }
[ -z "${TREES_ONLY:-}" ] || { echo "trees ok (W $TREE_SHA_W, A $TREE_SHA_A, B $TREE_SHA_B; so $SO_SHA)"; exit 0; }
[ -s "$H/data.sha256" ] && ( cd "$FNN_DATA" && sha256sum -c --quiet "$H/data.sha256" ) || { echo "data.sha256 missing or the screen data changed: stop"; exit 1; }
[ -s "$H/db.pins" ] || { echo "db.pins missing (copy the native lines of ../vecparam-107-ab-laptop-20261028/db.pins)"; exit 1; }
for d in $DIMS; do U=native$d; want=$(grep "^$U " "$H/db.pins" | cut -d' ' -f2)
  got=$( [ -d "$DBDIR/$U" ] && cd "$DBDIR/$U" && find . -type f -printf '%P %s\n' | sort | sha256sum | cut -d' ' -f1 )
  [ -n "$want" ] && [ "$got" = "$want" ] || { echo "database $U missing or changed (db.pins): stop"; exit 1; }
done
echo "wheels ok (wheel, overlays, trees, one libarcadedb.so, data, databases)"
