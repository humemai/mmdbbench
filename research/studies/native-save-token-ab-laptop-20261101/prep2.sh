#!/usr/bin/env bash
# REMOVE WHEN: the native-save-token-ab-laptop study (README in this folder, section "Second run, OUT=ab2") is finished and its verdict is posted on ArcadeData/arcadedb-python PR 194 and folded into DECISIONS.
# prep2.sh: check the CI wheel (second run main 87ecaf0 = 6ed82ec, third run main 317ae30: see env2.sh) and the PR 194 files (second run head 3492acb, third run 200309d) records.py and database.py against their pinned sha256, build the two trees once (A = the unzipped wheel, B = a copy of A with ONLY _native/records.py and _native/database.py replaced; tree hashes pinned in pinned2.env),
# check that libarcadedb.so is the same file in both (SO_SHA) and records.py and database.py differ, then make sure the three databases exist ($DBS/{docs_small,docs_medium,graph}.ok; build-dbs2.sh, a MEASURE-QUEUE line, BEFORE the queue reaches this study)
# and are unchanged (file names + sizes, $DBS/manifest.sha). Prints "trees ok" or exits 1.
# PIN=1 bash prep2.sh: the first call: writes pinned2.env ONCE (refuses to overwrite it). TREES_ONLY=1: stop after the tree checks (no database needed).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env2.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
unz() { rm -rf "$2"; mkdir -p "$2" && unzip -q "$1" -d "$2"; }
mkB() { rm -rf "$TREE_B"; mkdir -p "$(dirname "$TREE_B")" && cp -a "$TREE_A" "$TREE_B" && find "$TREE_B" -name __pycache__ -prune -exec rm -rf {} + && cp "$RECORDS_B_FILE" "$TREE_B/arcadedb/_native/records.py" && cp "$DATABASE_B_FILE" "$TREE_B/arcadedb/_native/database.py"; }
manifest() { ( cd "$DBS" && find docs_small docs_medium graph -type f -printf '%s %P\n' | sort | sha256sum | cut -d' ' -f1 ); }
[ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] || { echo "wheel $WHEEL_A does not match $SHA_WHEEL_A: stop"; exit 1; }
[ "$(sha "$RECORDS_B_FILE")" = "$RECORDS_B" ] || { echo "$RECORDS_B_FILE does not match $RECORDS_B: stop"; exit 1; }
[ "$(sha "$DATABASE_B_FILE")" = "$DATABASE_B" ] || { echo "$DATABASE_B_FILE does not match $DATABASE_B: stop"; exit 1; }
if [ -s "$H/pinned2.env" ]; then
  [ -z "${PIN:-}" ] || { echo "pinned2.env exists: refusing to pin again (delete it on purpose to re-pin)"; exit 1; }
  if [ "$(th "$TREE_A" 2> /dev/null)" != "$TREE_SHA_A" ]; then
    unz "$WHEEL_A" "$TREE_A" || exit 1
    [ "$(th "$TREE_A")" = "$TREE_SHA_A" ] || { echo "tree A does not match the pinned hash $TREE_SHA_A: stop"; exit 1; }
  fi
  if [ "$(th "$TREE_B" 2> /dev/null)" != "$TREE_SHA_B" ]; then
    mkB || exit 1
    [ "$(th "$TREE_B")" = "$TREE_SHA_B" ] || { echo "tree B does not match the pinned hash $TREE_SHA_B: stop"; exit 1; }
  fi
else
  [ "${PIN:-}" = 1 ] || { echo "no pinned2.env: run PIN=1 bash prep2.sh once"; exit 1; }
  unz "$WHEEL_A" "$TREE_A" && mkB || exit 1
  printf 'TREE_SHA_A=%s\nTREE_SHA_B=%s\n' "$(th "$TREE_A")" "$(th "$TREE_B")" > "$H/pinned2.env.new" && mv -n "$H/pinned2.env.new" "$H/pinned2.env" || exit 1
  . "$H/pinned2.env"
  echo "pinned: $(tr '\n' ' ' < "$H/pinned2.env")"
fi
[ "$(sha "$TREE_A/arcadedb/_native/records.py")" = "$RECORDS_A" ] || { echo "tree A records.py is not the wheel's (main): stop"; exit 1; }
[ "$(sha "$TREE_A/arcadedb/_native/database.py")" = "$DATABASE_A" ] || { echo "tree A database.py is not the wheel's (main): stop"; exit 1; }
[ "$(sha "$TREE_B/arcadedb/_native/records.py")" = "$RECORDS_B" ] || { echo "tree B records.py is not $LABEL_B: stop"; exit 1; }
[ "$(sha "$TREE_B/arcadedb/_native/database.py")" = "$DATABASE_B" ] || { echo "tree B database.py is not $LABEL_B: stop"; exit 1; }
[ "$(sha "$TREE_A/arcadedb/_native/libarcadedb.so")" = "$SO_SHA" ] && [ "$(sha "$TREE_B/arcadedb/_native/libarcadedb.so")" = "$SO_SHA" ] || { echo "libarcadedb.so is not the pinned file in both trees: stop"; exit 1; }
# the two trees differ in records.py and database.py and nothing else (file list and every other file's hash)
[ "$(cd "$TREE_A" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' -not -path './arcadedb/_native/records.py' -not -path './arcadedb/_native/database.py' | sort | xargs sha256sum | sha256sum)" = "$(cd "$TREE_B" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' -not -path './arcadedb/_native/records.py' -not -path './arcadedb/_native/database.py' | sort | xargs sha256sum | sha256sum)" ] || { echo "tree A and tree B differ in more than records.py and database.py: stop"; exit 1; }
[ -z "${TREES_ONLY:-}" ] || { echo "trees ok (A $TREE_SHA_A, B $TREE_SHA_B; so $SO_SHA; records A $RECORDS_A, B $RECORDS_B; database A $DATABASE_A, B $DATABASE_B)"; exit 0; }
for d in docs_small docs_medium graph; do [ -s "$DBS/$d.ok" ] || { echo "no $DBS/$d.ok (run build-dbs2.sh through quiet_build first): stop"; exit 1; }; done
[ -s "$DBS/manifest.sha" ] || { echo "no $DBS/manifest.sha: stop"; exit 1; }
[ "$(manifest)" = "$(cat "$DBS/manifest.sha")" ] || { echo "a database changed (file names + sizes differ from $DBS/manifest.sha): stop"; exit 1; }
echo "trees ok (A $TREE_SHA_A, B $TREE_SHA_B; databases $(cat "$DBS/docs_small.ok" "$DBS/docs_medium.ok" "$DBS/graph.ok" | tr '\n' ' '))"
