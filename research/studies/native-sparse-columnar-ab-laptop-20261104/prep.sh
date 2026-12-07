#!/usr/bin/env bash
# REMOVE WHEN: the native-sparse-columnar-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python PR 232. prep.sh: check the two CI wheels (wheel.env) against their pinned sha256, unzip them into the two arm trees, pin the tree hashes, check the library facts (the two libarcadedb.so differ,
# B's has arcadedb_n_colp_lists and A's has not, B's lib.py knows COLP_LISTS and A's does not). There is no stored-value differential here: sc_ab.py reads sampled rows back (tokens equal, weights bit-equal as float32) in every timed run, and the PR's own tests pin the stored values against the JSON path.
# PIN=1 bash prep.sh: the first call, writes pinned.env ONCE (pin.sh calls it with TREES_ONLY=1). TREES_ONLY=1 is accepted and changes nothing (kept for pin.sh's call).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
unz() { rm -rf "${2:?}"; mkdir -p "$2" && unzip -q "$1" -d "$2"; }
[ -n "${WHEEL_A:-}" ] || { echo "no wheel.env: run pin.sh WHEEL_A MAIN_SHA RUN_A WHEEL_B PR_HEAD RUN_B first (the CI wheels are not downloaded and pinned yet)"; exit 1; }
[ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] || { echo "wheel $WHEEL_A does not match $SHA_WHEEL_A: stop"; exit 1; }
[ "$(sha "$WHEEL_B")" = "$SHA_WHEEL_B" ] || { echo "wheel $WHEEL_B does not match $SHA_WHEEL_B: stop"; exit 1; }
if [ -s "$H/pinned.env" ]; then
  [ -z "${PIN:-}" ] || { echo "pinned.env exists: refusing to pin again (delete it on purpose to re-pin)"; exit 1; }
  if [ "$(th "$TREE_A" 2> /dev/null)" != "$TREE_SHA_A" ]; then
    unz "$WHEEL_A" "$TREE_A" || exit 1
    [ "$(th "$TREE_A")" = "$TREE_SHA_A" ] || { echo "tree A does not match the pinned hash $TREE_SHA_A: stop"; exit 1; }
  fi
  if [ "$(th "$TREE_B" 2> /dev/null)" != "$TREE_SHA_B" ]; then
    unz "$WHEEL_B" "$TREE_B" || exit 1
    [ "$(th "$TREE_B")" = "$TREE_SHA_B" ] || { echo "tree B does not match the pinned hash $TREE_SHA_B: stop"; exit 1; }
  fi
else
  [ "${PIN:-}" = 1 ] || { echo "no pinned.env: run PIN=1 bash prep.sh once"; exit 1; }
  mkdir -p "$BASE/x" && unz "$WHEEL_A" "$TREE_A" && unz "$WHEEL_B" "$TREE_B" || exit 1
  printf 'TREE_SHA_A=%s\nTREE_SHA_B=%s\n' "$(th "$TREE_A")" "$(th "$TREE_B")" > "$H/pinned.env.new" && mv -n "$H/pinned.env.new" "$H/pinned.env" || exit 1
  . "$H/pinned.env"
  echo "pinned: $(tr '\n' ' ' < "$H/pinned.env")"
fi
[ "$(sha "$TREE_A/arcadedb/_native/libarcadedb.so")" = "$SO_SHA_A" ] || { echo "tree A libarcadedb.so is not the pinned file: stop"; exit 1; }
[ "$(sha "$TREE_B/arcadedb/_native/libarcadedb.so")" = "$SO_SHA_B" ] || { echo "tree B libarcadedb.so is not the pinned file: stop"; exit 1; }
[ "$SO_SHA_A" != "$SO_SHA_B" ] || { echo "libarcadedb.so is the same in A and B: stop"; exit 1; }
grep -a -q 'arcadedb_n_colp_lists' "$TREE_B/arcadedb/_native/libarcadedb.so" || { echo "tree B's library has no arcadedb_n_colp_lists: stop"; exit 1; }
grep -a -q 'arcadedb_n_colp_lists' "$TREE_A/arcadedb/_native/libarcadedb.so" && { echo "tree A's library has arcadedb_n_colp_lists: stop"; exit 1; }
grep -q 'COLP_LISTS' "$TREE_B/arcadedb/_native/lib.py" && ! grep -q 'COLP_LISTS' "$TREE_A/arcadedb/_native/lib.py" || { echo "lib.py: B must know COLP_LISTS and A must not: stop"; exit 1; }
grep -q "SOURCE_COMMIT = \"$MAIN_SHA\"" "$TREE_A/arcadedb/_build_info.py" && grep -q "SOURCE_COMMIT = \"$PR_HEAD\"" "$TREE_B/arcadedb/_build_info.py" || { echo "a tree's _build_info.py SOURCE_COMMIT is not its pinned commit: stop"; exit 1; }
echo "trees ok (A $TREE_SHA_A, B $TREE_SHA_B; so A $SO_SHA_A, B $SO_SHA_B)"
