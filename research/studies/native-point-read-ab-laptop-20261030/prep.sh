#!/usr/bin/env bash
# REMOVE WHEN: the native-point-read-ab-laptop study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR #147 and folded into DECISIONS. prep.sh: check the matched wheel against its pinned sha256, unzip it once to $TREE_A (tree hash pinned), make $TREE_B (hard-link copy of A with the four
# patched files copied over, tree hash pinned), and make sure the two databases exist ($DBS/dbs.ok; built by build_dbs.py with tree A, on cores 8-15, only when missing: build them BEFORE the queue reaches this study, through quiet_build). Prints "trees ok" or exits 1.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
[ "$(sha "$WHEEL")" = "$SHA_WHEEL" ] || { echo "wheel $WHEEL does not match $SHA_WHEEL: stop"; exit 1; }
if [ "$(th "$TREE_A" 2> /dev/null)" != "$TREE_SHA_A" ]; then
  rm -rf "$TREE_A"; mkdir -p "$TREE_A"; unzip -q "$WHEEL" -d "$TREE_A" || exit 1
  [ "$(th "$TREE_A")" = "$TREE_SHA_A" ] || { echo "tree A does not match the pinned hash $TREE_SHA_A: stop"; exit 1; }
fi
if [ "$(th "$TREE_B" 2> /dev/null)" != "$TREE_SHA_B" ]; then
  rm -rf "$TREE_B"; mkdir -p "$(dirname "$TREE_B")"; cp -al "$TREE_A" "$TREE_B" || exit 1
  for f in $PATCHED; do rm -f "$TREE_B/arcadedb/_native/$f"; cp "$H/patched/$f" "$TREE_B/arcadedb/_native/$f" || exit 1; done
  [ "$(th "$TREE_B")" = "$TREE_SHA_B" ] || { echo "tree B does not match the pinned hash $TREE_SHA_B: stop"; exit 1; }
fi
miss=; for d in docs graph; do [ -s "$DBS/$d.ok" ] || miss="$miss $d"; done
if [ -n "$miss" ]; then
  echo "databases missing:$miss: building them (cores 8-15; do this through quiet_build before the queue reaches this study)"
  mkdir -p "$DBS"; env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx6g" PYTHONPATH="$TREE_A" \
    taskset -c 8-15 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python "$H/build_dbs.py" "$DBS" $miss || { echo "build_dbs.py failed"; exit 1; }
fi
for d in docs graph; do [ -s "$DBS/$d.ok" ] || { echo "no $DBS/$d.ok: stop"; exit 1; }; done
[ "$(cd "$DBS" && find docs -type f -printf '%s %P\n' | sort | sha256sum | cut -d' ' -f1)" = "$DOCS_MANIFEST" ] || { echo "the docs database changed (file names + sizes differ from the pinned manifest $DOCS_MANIFEST): stop"; exit 1; }
echo "trees ok (A $TREE_SHA_A, B $TREE_SHA_B; databases $(cat "$DBS/docs.ok" "$DBS/graph.ok" | tr '\n' ' '))"
