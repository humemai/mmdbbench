#!/usr/bin/env bash
# REMOVE WHEN: the jvm-gb-shapes-ab-laptop-20261104 study is finished. prep.sh: unzip wheel A (dl/a) into tree A, copy it to tree B and replace ONLY the three $OVERLAY_FILES (the two Python files from `git show $PR_HEAD`, the bridge jar from wheel B = the branch's CI wheel, dl/b), then check that
# (1) pin.sh's identity proof holds, (2) tree A's overlay files are wheel A's and tree B's are the PR's (sha256 in pinned.env), (3) every OTHER jar of jars/ and the JRE are byte-identical in both trees (B is a copy of A; the bridge jar is the one jar that differs), (4) the trees differ in nothing but the three overlay files (__pycache__ and .pyc ignored).
# PIN=1 bash prep.sh: first call, writes pinned.env ONCE (refuses to overwrite) and SHA256SUMS. Later calls check the wheels and trees against pinned.env. Prints "trees ok" or exits 1. Untimed, no JVM start, no database.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
jars_sha() { ( cd "$1/arcadedb/jars" && find . -maxdepth 1 -type f -not -name arcadedb-python-bridge.jar | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
jre_sha() { ( cd "$1/arcadedb" && find jre -type f | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
rest() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' -not -path './arcadedb/graph_batch.py' -not -path './arcadedb/type_conversion.py' -not -path './arcadedb/jars/arcadedb-python-bridge.jar' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
bash "$H/pin.sh" || exit 1
WHEEL_A=$(ls "$BASE"/dl/a/arcadedb_jvm-*.whl | head -n 1); WHEEL_B=$(ls "$BASE"/dl/b/arcadedb_jvm-*.whl | head -n 1)
mk() { rm -rf "$TREE_A" "$TREE_B" "$BASE/x/b-wheel"; mkdir -p "$TREE_A" "$BASE/x/b-wheel" && unzip -q "$WHEEL_A" -d "$TREE_A" && unzip -q "$WHEEL_B" 'arcadedb/jars/arcadedb-python-bridge.jar' -d "$BASE/x/b-wheel" && cp -a "$TREE_A" "$TREE_B" || return 1
  local f; for f in graph_batch.py type_conversion.py; do git -C "$PRREPO" show "$PR_HEAD:src/arcadedb/$f" > "$TREE_B/arcadedb/$f.new" && mv "$TREE_B/arcadedb/$f.new" "$TREE_B/arcadedb/$f" || return 1; done
  cp "$BASE/x/b-wheel/arcadedb/jars/arcadedb-python-bridge.jar" "$TREE_B/arcadedb/jars/arcadedb-python-bridge.jar.new" && mv "$TREE_B/arcadedb/jars/arcadedb-python-bridge.jar.new" "$TREE_B/arcadedb/jars/arcadedb-python-bridge.jar"; }
if [ -s "$H/pinned.env" ]; then
  [ -z "${PIN:-}" ] || { echo "pinned.env exists: refusing to pin again (delete it on purpose to re-pin)"; exit 1; }
  [ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] && [ "$(sha "$WHEEL_B")" = "$SHA_WHEEL_B" ] || { echo "a wheel changed since the pin: stop"; exit 1; }
  if [ "$(th "$TREE_A" 2> /dev/null)" != "$TREE_SHA_A" ] || [ "$(th "$TREE_B" 2> /dev/null)" != "$TREE_SHA_B" ]; then mk || exit 1; fi
  [ "$(th "$TREE_A")" = "$TREE_SHA_A" ] && [ "$(th "$TREE_B")" = "$TREE_SHA_B" ] || { echo "a tree does not match its pinned hash: stop"; exit 1; }
else
  [ "${PIN:-}" = 1 ] || { echo "no pinned.env: run PIN=1 bash prep.sh once"; exit 1; }
  mk || exit 1
  printf 'SHA_WHEEL_A=%s\nSHA_WHEEL_B=%s\nSHA_BRIDGE_A=%s\nSHA_BRIDGE_B=%s\nJARS_SHA=%s\nJRE_SHA=%s\nTREE_SHA_A=%s\nTREE_SHA_B=%s\n' "$(sha "$WHEEL_A")" "$(sha "$WHEEL_B")" "$(sha "$TREE_A/arcadedb/jars/arcadedb-python-bridge.jar")" "$(sha "$TREE_B/arcadedb/jars/arcadedb-python-bridge.jar")" "$(jars_sha "$TREE_A")" "$(jre_sha "$TREE_A")" "$(th "$TREE_A")" "$(th "$TREE_B")" > "$H/pinned.env.new" && mv -n "$H/pinned.env.new" "$H/pinned.env" || exit 1
  . "$H/pinned.env"; echo "pinned: $(tr '\n' ' ' < "$H/pinned.env")"
  ( cd "$H" && sha256sum env.sh pin.sh prep.sh py.sh run_one.sh run_ab.sh to_jsonl.py score.py bench.py dry.sh dry_report.py release.sh pinned.env > SHA256SUMS.new && mv SHA256SUMS.new SHA256SUMS && echo "SHA256SUMS: $(wc -l < SHA256SUMS) files" )
fi
for f in $OVERLAY_FILES; do
  [ "$(sha "$TREE_A/$f")" != "$(sha "$TREE_B/$f")" ] || { echo "tree A and tree B hold the same $f: stop"; exit 1; }
done
[ "$(sha "$TREE_A/arcadedb/jars/arcadedb-python-bridge.jar")" = "$SHA_BRIDGE_A" ] && [ "$(sha "$TREE_B/arcadedb/jars/arcadedb-python-bridge.jar")" = "$SHA_BRIDGE_B" ] || { echo "a bridge jar is not its pinned copy: stop"; exit 1; }
[ "$(jars_sha "$TREE_A")" = "$JARS_SHA" ] && [ "$(jars_sha "$TREE_B")" = "$JARS_SHA" ] || { echo "the engine jars differ between the trees or from the pin: stop"; exit 1; }
[ "$(jre_sha "$TREE_A")" = "$JRE_SHA" ] && [ "$(jre_sha "$TREE_B")" = "$JRE_SHA" ] || { echo "the JRE differs between the trees or from the pin: stop"; exit 1; }
[ "$(rest "$TREE_A")" = "$(rest "$TREE_B")" ] || { echo "tree A and tree B differ in more than the three overlay files: stop"; exit 1; }
grep -q json_bulk_tagged_ok "$TREE_B/arcadedb/type_conversion.py" && ! grep -q json_bulk_tagged_ok "$TREE_A/arcadedb/type_conversion.py" || { echo "json_bulk_tagged_ok is not in B only: stop"; exit 1; }
echo "trees ok (A $TREE_SHA_A, B $TREE_SHA_B; engine jars $JARS_SHA; bridge A $SHA_BRIDGE_A B $SHA_BRIDGE_B)"
