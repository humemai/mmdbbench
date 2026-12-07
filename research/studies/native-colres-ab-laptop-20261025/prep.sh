#!/usr/bin/env bash
# REMOVE WHEN: the native-colres-ab-laptop study is finished. prep.sh: make sure the three pinned inputs are in place and match their hashes: (1) the image (libarcadedb.so + libjvector-x86_64.so, copied once from
# $LIB_SRC after checking its exit.code is 0), (2) the Python tree (built once from $SRC_TREE without __pycache__, *.orig and the old image), (3) the database template (built by build_template.sh; prep.sh never builds it:
# building is heavy and untimed and must not run on the timed cores). Prints "inputs ok" or exits 1. PIN=1 prints the hashes of (2) and (3) instead of comparing (authoring only).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
if [ "$(sha "$LIB")" != "$LIB_SHA" ] || [ "$(sha "$LIB_DIR/libjvector-x86_64.so")" != "$JV_SHA" ]; then
  [ "$(cat "$LIB_SRC/exit.code" 2> /dev/null)" = 0 ] || { echo "$LIB_SRC/exit.code is not 0: the image build did not finish cleanly: stop"; exit 1; }
  [ "$(sha "$LIB_SRC/libarcadedb.so")" = "$LIB_SHA" ] && [ "$(sha "$LIB_SRC/libjvector-x86_64.so")" = "$JV_SHA" ] || { echo "image in $LIB_SRC does not match the pinned hashes: stop"; exit 1; }
  mkdir -p "$LIB_DIR" && cp -f "$LIB_SRC/libarcadedb.so" "$LIB_SRC/libjvector-x86_64.so" "$LIB_DIR/" || exit 1
fi
[ "$(sha "$LIB")" = "$LIB_SHA" ] && [ "$(sha "$LIB_DIR/libjvector-x86_64.so")" = "$JV_SHA" ] || { echo "image copy in $LIB_DIR does not match its hashes: stop"; exit 1; }
if [ -n "${PIN:-}" ] || [ "$(th "$TREE" 2> /dev/null)" != "$TREE_SHA" ]; then
  if [ -z "${PIN:-}" ] || [ ! -d "$TREE" ]; then
    [ -d "$SRC_TREE/arcadedb_embedded" ] || { echo "Python tree source $SRC_TREE missing and $TREE does not match $TREE_SHA: stop"; exit 1; }
    [ "$(git -C "$WT" rev-parse HEAD)" = "$PR_HEAD" ] && [ -z "$(git -C "$WT" status --porcelain)" ] || { echo "worktree $WT is not clean at $PR_HEAD: stop"; exit 1; }
    rm -rf "$TREE"; mkdir -p "$TREE"
    ( cd "$SRC_TREE" && tar cf - --exclude='__pycache__' --exclude='*.pyc' --exclude='*.orig' --exclude='libarcadedb.so' --exclude='libjvector-x86_64.so' arcadedb_embedded ) | tar xf - -C "$TREE" || exit 1
  fi
  [ -n "${PIN:-}" ] || [ "$(th "$TREE")" = "$TREE_SHA" ] || { echo "Python tree does not match the pinned hash $TREE_SHA: stop"; exit 1; }
fi
if [ -n "${PIN:-}" ]; then echo "TREE_SHA=$(th "$TREE")"; echo "TEMPLATE_SHA=$(th "$(dirname "$TEMPLATE")" 2> /dev/null)"; exit 0; fi
[ -d "$TEMPLATE" ] || { echo "database template $TEMPLATE missing: run build_template.sh (through quiet_build, untimed) first: stop"; exit 1; }
[ "$(th "$(dirname "$TEMPLATE")")" = "$TEMPLATE_SHA" ] || { echo "database template does not match the pinned hash $TEMPLATE_SHA: rebuild it (build_template.sh) or re-pin: stop"; exit 1; }
echo "inputs ok (image $LIB_SHA, tree $TREE_SHA, template $TEMPLATE_SHA)"
