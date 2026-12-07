#!/usr/bin/env bash
# REMOVE WHEN: the study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 202 and folded into DECISIONS.
# prep.sh: unzip the CI wheel of main into tree A, check its _native/database.py and records.py against main 317ae30766, build tree B (A + the two files of PR 202 head 3256b013e5), check the two trees differ in those two files and nothing else, and that libarcadedb.so is the same file in both.
# PIN=1 bash prep.sh: first call, writes pinned.env ONCE (refuses to overwrite). Prints "trees ok" or exits 1. No database is needed: bench.py builds its own.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
rest() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' -not -path './arcadedb/_native/records.py' -not -path './arcadedb/_native/database.py' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
[ -n "$WHEEL_A" ] && [ -s "$WHEEL_A" ] || { echo "no wheel in $BASE/dl (README, section Wheels): stop"; exit 1; }
[ "$(sha "$H/pr/database.py")" = "$DB_B" ] && [ "$(sha "$H/pr/records.py")" = "$REC_B" ] || { echo "pr/ files do not match the pinned PR head sha256: stop"; exit 1; }
mk() { rm -rf "$TREE_A" "$TREE_B"; mkdir -p "$TREE_A" && unzip -q "$WHEEL_A" -d "$TREE_A" || return 1
  mkdir -p "$(dirname "$TREE_B")" && cp -a "$TREE_A" "$TREE_B" && find "$TREE_B" -name __pycache__ -prune -exec rm -rf {} + && cp "$H/pr/database.py" "$TREE_B/arcadedb/_native/database.py" && cp "$H/pr/records.py" "$TREE_B/arcadedb/_native/records.py"; }
if [ -s "$H/pinned.env" ]; then
  [ -z "${PIN:-}" ] || { echo "pinned.env exists: refusing to pin again (delete it on purpose to re-pin)"; exit 1; }
  [ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] || { echo "wheel A changed since the pin: stop"; exit 1; }
  if [ "$(th "$TREE_A" 2> /dev/null)" != "$TREE_SHA_A" ] || [ "$(th "$TREE_B" 2> /dev/null)" != "$TREE_SHA_B" ]; then mk || exit 1; fi
  [ "$(th "$TREE_A")" = "$TREE_SHA_A" ] && [ "$(th "$TREE_B")" = "$TREE_SHA_B" ] || { echo "a tree does not match its pinned hash: stop"; exit 1; }
else
  [ "${PIN:-}" = 1 ] || { echo "no pinned.env: run PIN=1 bash prep.sh once"; exit 1; }
  mk || exit 1
  printf 'SHA_WHEEL_A=%s\nSO_SHA=%s\nTREE_SHA_A=%s\nTREE_SHA_B=%s\n' "$(sha "$WHEEL_A")" "$(sha "$TREE_A/arcadedb/_native/libarcadedb.so")" "$(th "$TREE_A")" "$(th "$TREE_B")" > "$H/pinned.env.new" && mv -n "$H/pinned.env.new" "$H/pinned.env" || exit 1
  . "$H/pinned.env"; echo "pinned: $(tr '\n' ' ' < "$H/pinned.env")"
fi
[ "$(sha "$TREE_A/arcadedb/_native/database.py")" = "$DB_A" ] && [ "$(sha "$TREE_A/arcadedb/_native/records.py")" = "$REC_A" ] || { echo "tree A database.py/records.py is not main 317ae30766 (the wheel was built from another main): stop"; exit 1; }
[ "$(sha "$TREE_B/arcadedb/_native/database.py")" = "$DB_B" ] && [ "$(sha "$TREE_B/arcadedb/_native/records.py")" = "$REC_B" ] || { echo "tree B is not PR 202 head 3256b013e5: stop"; exit 1; }
[ "$(sha "$TREE_A/arcadedb/_native/libarcadedb.so")" = "$SO_SHA" ] && [ "$(sha "$TREE_B/arcadedb/_native/libarcadedb.so")" = "$SO_SHA" ] || { echo "libarcadedb.so is not the pinned file in both trees: stop"; exit 1; }
[ "$(rest "$TREE_A")" = "$(rest "$TREE_B")" ] || { echo "tree A and tree B differ in more than database.py and records.py: stop"; exit 1; }
echo "trees ok (A $TREE_SHA_A, B $TREE_SHA_B; so $SO_SHA)"
