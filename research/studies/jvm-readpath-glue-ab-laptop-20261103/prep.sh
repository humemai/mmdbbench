#!/usr/bin/env bash
# REMOVE WHEN: the jvm-readpath-glue-ab-laptop-20261103 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 214 and folded into DECISIONS.
# prep.sh: unzip the CI wheel of main (dl/a) into tree A and the CI wheel of PR 214 (dl/b) into tree B, and check that (1) core.py, results.py and graph.py of each tree are the files of main 413f54ffe1 / PR head bfe397b0c2 (sha256 in env.sh),
# (2) the engine jars (every jar of jars/ except arcadedb-python-bridge.jar) and the JRE are byte-identical in the two trees (one image, one toolchain), (3) the trees differ in nothing else than those three files, the bridge jar, the dist-info RECORD and __pycache__,
# (4) the bridge jar of B has DbCalls.lookupFirstKey and RowAccess.upToTwoAndClose and the one of A has neither (read from the jar with unzip -p / javap-free: class bytes grepped for the method name).
# PIN=1 bash prep.sh: first call, writes pinned.env ONCE (refuses to overwrite). Later calls check the wheels and trees against it. Prints "trees ok" or exits 1. Untimed, no JVM start, no database.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
jars_sha() { ( cd "$1/arcadedb/jars" && ls | grep -v '^arcadedb-python-bridge.jar$' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
jre_sha() { ( cd "$1/arcadedb" && find jre -type f | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
rest() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' -not -path './arcadedb/core.py' -not -path './arcadedb/results.py' -not -path './arcadedb/graph.py' -not -path './arcadedb/jars/arcadedb-python-bridge.jar' -not -path './*.dist-info/RECORD' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
[ -n "$WHEEL_A" ] && [ -s "$WHEEL_A" ] && [ -n "$WHEEL_B" ] && [ -s "$WHEEL_B" ] || { echo "no wheel in $BASE/dl/a and $BASE/dl/b (README, section Wheels): stop"; exit 1; }
mk() { rm -rf "$TREE_A" "$TREE_B"; mkdir -p "$TREE_A" "$TREE_B" && unzip -q "$WHEEL_A" -d "$TREE_A" && unzip -q "$WHEEL_B" -d "$TREE_B"; }
if [ -s "$H/pinned.env" ]; then
  [ -z "${PIN:-}" ] || { echo "pinned.env exists: refusing to pin again (delete it on purpose to re-pin)"; exit 1; }
  [ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] && [ "$(sha "$WHEEL_B")" = "$SHA_WHEEL_B" ] || { echo "a wheel changed since the pin: stop"; exit 1; }
  if [ "$(th "$TREE_A" 2> /dev/null)" != "$TREE_SHA_A" ] || [ "$(th "$TREE_B" 2> /dev/null)" != "$TREE_SHA_B" ]; then mk || exit 1; fi
  [ "$(th "$TREE_A")" = "$TREE_SHA_A" ] && [ "$(th "$TREE_B")" = "$TREE_SHA_B" ] || { echo "a tree does not match its pinned hash: stop"; exit 1; }
else
  [ "${PIN:-}" = 1 ] || { echo "no pinned.env: run PIN=1 bash prep.sh once"; exit 1; }
  mk || exit 1
  printf 'SHA_WHEEL_A=%s\nSHA_WHEEL_B=%s\nJARS_SHA=%s\nJRE_SHA=%s\nTREE_SHA_A=%s\nTREE_SHA_B=%s\n' "$(sha "$WHEEL_A")" "$(sha "$WHEEL_B")" "$(jars_sha "$TREE_A")" "$(jre_sha "$TREE_A")" "$(th "$TREE_A")" "$(th "$TREE_B")" > "$H/pinned.env.new" && mv -n "$H/pinned.env.new" "$H/pinned.env" || exit 1
  . "$H/pinned.env"; echo "pinned: $(tr '\n' ' ' < "$H/pinned.env")"
fi
for f in core results graph; do
  a=PYSHA_A_$f; b=PYSHA_B_$f
  [ "$(sha "$TREE_A/arcadedb/$f.py")" = "${!a}" ] || { echo "tree A $f.py is not main ${MAIN_SHA:0:10} (the wheel was built from another main): stop"; exit 1; }
  [ "$(sha "$TREE_B/arcadedb/$f.py")" = "${!b}" ] || { echo "tree B $f.py is not PR 214 head ${PR_HEAD:0:10}: stop"; exit 1; }
done
[ "$(jars_sha "$TREE_A")" = "$JARS_SHA" ] && [ "$(jars_sha "$TREE_B")" = "$JARS_SHA" ] || { echo "the engine jars differ between the trees or from the pin (the two CI runs took different arcadedb images?): stop"; exit 1; }
[ "$(jre_sha "$TREE_A")" = "$JRE_SHA" ] && [ "$(jre_sha "$TREE_B")" = "$JRE_SHA" ] || { echo "the JRE differs between the trees or from the pin: stop"; exit 1; }
[ "$(rest "$TREE_A")" = "$(rest "$TREE_B")" ] || { echo "tree A and tree B differ in more than core.py, results.py, graph.py, the bridge jar and RECORD: stop"; exit 1; }
has() { unzip -p "$1/arcadedb/jars/arcadedb-python-bridge.jar" "$2" 2> /dev/null | grep -a -c "$3"; }
[ "$(has "$TREE_B" com/arcadedb/python/DbCalls.class lookupFirstKey)" -ge 1 ] && [ "$(has "$TREE_B" com/arcadedb/python/RowAccess.class upToTwoAndClose)" -ge 1 ] || { echo "bridge jar of B lacks the new entry points: stop"; exit 1; }
[ "$(has "$TREE_A" com/arcadedb/python/DbCalls.class lookupFirstKey)" = 0 ] && [ "$(has "$TREE_A" com/arcadedb/python/RowAccess.class upToTwoAndClose)" = 0 ] || { echo "bridge jar of A already has the new entry points: stop"; exit 1; }
echo "trees ok (A $TREE_SHA_A, B $TREE_SHA_B; engine jars $JARS_SHA)"
