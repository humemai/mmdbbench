#!/usr/bin/env bash
# REMOVE WHEN: the native-gc-ingest-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python PR 240. prep.sh: check the main CI wheel (wheel.env) and PR 240's database.py against their pinned sha256, build the two trees once (A = the unzipped wheel, B = a copy of A with ONLY _native/database.py replaced; tree hashes in pinned.env),
# check libarcadedb.so is the same file in both, database.py differs, B's database.py is A's plus added lines only, and that the two trees differ in database.py and nothing else. Prints "trees ok" or exits 1. No workload and no engine: the behaviour checks are in gc_native_ab.py (CHECK ok nativegc).
# PIN=1 bash prep.sh: the first call, writes pinned.env ONCE (pin.sh calls it with TREES_ONLY=1).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
unz() { rm -rf "$2"; mkdir -p "$2" && unzip -q "$1" -d "$2"; }
mkB() { rm -rf "$TREE_B"; mkdir -p "$(dirname "$TREE_B")" && cp -a "$TREE_A" "$TREE_B" && find "$TREE_B" -name __pycache__ -prune -exec rm -rf {} + && cp "$DATABASE_B_FILE" "$TREE_B/arcadedb/_native/database.py"; }
[ -n "${WHEEL_A:-}" ] || { echo "no wheel.env: run pin.sh WHEEL MAIN_SHA CI_RUN first (the main CI wheel is not pinned yet)"; exit 1; }
[ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] || { echo "wheel $WHEEL_A does not match $SHA_WHEEL_A: stop"; exit 1; }
[ "$(sha "$DATABASE_B_FILE")" = "$DATABASE_B" ] || { echo "$DATABASE_B_FILE does not match $DATABASE_B: stop"; exit 1; }
if [ -s "$H/pinned.env" ]; then
  [ -z "${PIN:-}" ] || { echo "pinned.env exists: refusing to pin again (delete it on purpose to re-pin)"; exit 1; }
  if [ "$(th "$TREE_A" 2> /dev/null)" != "$TREE_SHA_A" ]; then
    unz "$WHEEL_A" "$TREE_A" || exit 1
    [ "$(th "$TREE_A")" = "$TREE_SHA_A" ] || { echo "tree A does not match the pinned hash $TREE_SHA_A: stop"; exit 1; }
  fi
  if [ "$(th "$TREE_B" 2> /dev/null)" != "$TREE_SHA_B" ]; then
    mkB || exit 1
    [ "$(th "$TREE_B")" = "$TREE_SHA_B" ] || { echo "tree B does not match the pinned hash $TREE_SHA_B: stop"; exit 1; }
  fi
else
  [ "${PIN:-}" = 1 ] || { echo "no pinned.env: run PIN=1 bash prep.sh once"; exit 1; }
  unz "$WHEEL_A" "$TREE_A" && mkB || exit 1
  printf 'TREE_SHA_A=%s\nTREE_SHA_B=%s\n' "$(th "$TREE_A")" "$(th "$TREE_B")" > "$H/pinned.env.new" && mv -n "$H/pinned.env.new" "$H/pinned.env" || exit 1
  . "$H/pinned.env"
  echo "pinned: $(tr '\n' ' ' < "$H/pinned.env")"
fi
[ "$(sha "$TREE_A/arcadedb/_native/database.py")" = "$DATABASE_A" ] || { echo "tree A database.py is not the wheel's (main): stop"; exit 1; }
[ "$(sha "$TREE_B/arcadedb/_native/database.py")" = "$DATABASE_B" ] || { echo "tree B database.py is not $LABEL_B: stop"; exit 1; }
[ "$DATABASE_A" != "$DATABASE_B" ] || { echo "database.py is the same in A and B: stop"; exit 1; }
[ "$(sha "$TREE_A/arcadedb/_native/libarcadedb.so")" = "$SO_SHA" ] && [ "$(sha "$TREE_B/arcadedb/_native/libarcadedb.so")" = "$SO_SHA" ] || { echo "libarcadedb.so is not the pinned file in both trees: stop"; exit 1; }
# B's database.py is A's plus added lines only (diff exits 1 when the files differ: its status is not read; a '<' line would be a removed or changed line)
removed=$(diff "$TREE_A/arcadedb/_native/database.py" "$TREE_B/arcadedb/_native/database.py" | grep -c '^<')
[ "$removed" = 0 ] || { echo "B's database.py removes or changes $removed line(s) of A's: stop"; exit 1; }
# the two trees differ in database.py and nothing else (file list and every other file's hash)
same() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' -not -path './arcadedb/_native/database.py' | sort | xargs sha256sum | sha256sum ); }
[ "$(same "$TREE_A")" = "$(same "$TREE_B")" ] || { echo "tree A and tree B differ in more than database.py: stop"; exit 1; }
echo "trees ok (A $TREE_SHA_A, B $TREE_SHA_B; so $SO_SHA; database A $DATABASE_A, B $DATABASE_B; B = A plus added lines only)"
