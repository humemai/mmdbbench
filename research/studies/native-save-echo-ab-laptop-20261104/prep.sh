#!/usr/bin/env bash
# REMOVE WHEN: the native-save-echo-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python PR 246. prep.sh: check the main CI wheel (wheel.env) and the three overlay files against their pinned sha256, build the two trees once
# (A = the unzipped wheel with _native/records.py and _native/database.py of PR 194 head overlaid; B = a copy of A with ONLY _native/records.py replaced by PR 246's; tree hashes in pinned.env), check libarcadedb.so is the same file in both, and that the two trees differ in records.py and nothing else.
# Prints "trees ok" or exits 1. No workload and no engine: the behaviour checks are in save_echo_ab.py (CHECK ok nativesave).
# PIN=1 bash prep.sh: the first call, writes pinned.env ONCE (pin.sh calls it with TREES_ONLY=1).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
unz() { rm -rf "$2"; mkdir -p "$2" && unzip -q "$1" -d "$2"; }
N=arcadedb/_native
mkA() { unz "$WHEEL_A" "$TREE_A" && cp "$RECORDS_A_FILE" "$TREE_A/$N/records.py" && cp "$DATABASE_A_FILE" "$TREE_A/$N/database.py"; }
mkB() { rm -rf "$TREE_B"; mkdir -p "$(dirname "$TREE_B")" && cp -a "$TREE_A" "$TREE_B" && find "$TREE_B" -name __pycache__ -prune -exec rm -rf {} + && cp "$RECORDS_B_FILE" "$TREE_B/$N/records.py"; }
[ -n "${WHEEL_A:-}" ] || { echo "no wheel.env: run pin.sh WHEEL MAIN_SHA CI_RUN first (the main CI wheel is not pinned yet)"; exit 1; }
[ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] || { echo "wheel $WHEEL_A does not match $SHA_WHEEL_A: stop"; exit 1; }
[ "$(sha "$RECORDS_A_FILE")" = "$RECORDS_A" ] && [ "$(sha "$DATABASE_A_FILE")" = "$DATABASE_A" ] && [ "$(sha "$RECORDS_B_FILE")" = "$RECORDS_B" ] || { echo "an overlay file does not match its pinned sha256 (env.sh): stop"; exit 1; }
if [ -s "$H/pinned.env" ]; then
  [ -z "${PIN:-}" ] || { echo "pinned.env exists: refusing to pin again (delete it on purpose to re-pin)"; exit 1; }
  if [ "$(th "$TREE_A" 2> /dev/null)" != "$TREE_SHA_A" ]; then
    mkA || exit 1
    [ "$(th "$TREE_A")" = "$TREE_SHA_A" ] || { echo "tree A does not match the pinned hash $TREE_SHA_A: stop"; exit 1; }
  fi
  if [ "$(th "$TREE_B" 2> /dev/null)" != "$TREE_SHA_B" ]; then
    mkB || exit 1
    [ "$(th "$TREE_B")" = "$TREE_SHA_B" ] || { echo "tree B does not match the pinned hash $TREE_SHA_B: stop"; exit 1; }
  fi
else
  [ "${PIN:-}" = 1 ] || { echo "no pinned.env: run PIN=1 bash prep.sh once"; exit 1; }
  mkA && mkB || exit 1
  printf 'TREE_SHA_A=%s\nTREE_SHA_B=%s\n' "$(th "$TREE_A")" "$(th "$TREE_B")" > "$H/pinned.env.new" && mv -n "$H/pinned.env.new" "$H/pinned.env" || exit 1
  . "$H/pinned.env"
  echo "pinned: $(tr '\n' ' ' < "$H/pinned.env")"
fi
[ "$(sha "$TREE_A/$N/records.py")" = "$RECORDS_A" ] && [ "$(sha "$TREE_A/$N/database.py")" = "$DATABASE_A" ] || { echo "tree A's records.py or database.py is not PR 194's pinned file: stop"; exit 1; }
[ "$(sha "$TREE_B/$N/records.py")" = "$RECORDS_B" ] && [ "$(sha "$TREE_B/$N/database.py")" = "$DATABASE_A" ] || { echo "tree B's records.py is not PR 246's pinned file (or its database.py is not PR 194's): stop"; exit 1; }
[ "$RECORDS_A" != "$RECORDS_B" ] && [ "$RECORDS_MAIN" != "$RECORDS_A" ] && [ "$DATABASE_MAIN" != "$DATABASE_A" ] || { echo "an overlay equals its base: stop"; exit 1; }
[ "$(sha "$TREE_A/$N/libarcadedb.so")" = "$SO_SHA" ] && [ "$(sha "$TREE_B/$N/libarcadedb.so")" = "$SO_SHA" ] || { echo "libarcadedb.so is not the pinned file in both trees: stop"; exit 1; }
# the two trees differ in records.py and nothing else (file list and every other file's hash)
same() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' -not -path "./$N/records.py" | sort | xargs sha256sum | sha256sum ); }
[ "$(same "$TREE_A")" = "$(same "$TREE_B")" ] || { echo "tree A and tree B differ in more than records.py: stop"; exit 1; }
echo "trees ok (A $TREE_SHA_A, B $TREE_SHA_B; so $SO_SHA; records A $RECORDS_A (PR 194), B $RECORDS_B (PR 246); database $DATABASE_A (PR 194, both arms); main's records $RECORDS_MAIN, database $DATABASE_MAIN)"
