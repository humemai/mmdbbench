#!/usr/bin/env bash
# REMOVE WHEN: the jvm-reader-crossings-ab-laptop-20261104 study is finished. prep.sh: unzip wheel A into tree A and wheel B into tree B, then check that
# (1) pin.sh's identity proof holds; (2) the trees hash to the values in pinned.env; (3) every jar of jars/ except the bridge jar is byte-identical in both trees (same engine, same dependencies), and the bridge jars differ;
# (4) the JRE is the same JDK build: jre/lib/modules and the java launcher are byte-identical (the whole jre/ hash is recorded in pinned.env; a build that differs in other jre files is reported, not refused);
# (5) (dist-info RECORD excluded: it lists the file hashes, so it differs whenever a file does; 2026-11-04) the files that differ between the trees are exactly the Python files the PR changes (graph.py, results.py) plus the bridge jar (and _version.py when the versions differ); everything else is byte-identical.
# PIN=1 bash prep.sh: first call, writes pinned.env ONCE (refuses to overwrite) and SHA256SUMS. Later calls check against pinned.env. Prints "trees ok" or exits 1. Untimed, no JVM start, no database.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
jars_sha() { ( cd "$1/arcadedb/jars" && find . -maxdepth 1 -type f ! -name arcadedb-python-bridge.jar | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
jre_sha() { ( cd "$1/arcadedb" && find jre -type f | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
bash "$H/pin.sh" || exit 1
mk() { rm -rf "$TREE_A" "$TREE_B"; mkdir -p "$TREE_A" "$TREE_B" && unzip -q "$WHEEL_A" -d "$TREE_A" && unzip -q "$WHEEL_B" -d "$TREE_B"; }
if [ -s "$H/pinned.env" ]; then
  [ -z "${PIN:-}" ] || { echo "pinned.env exists: refusing to pin again (delete it on purpose to re-pin)"; exit 1; }
  if [ "$(th "$TREE_A" 2> /dev/null)" != "$TREE_SHA_A" ] || [ "$(th "$TREE_B" 2> /dev/null)" != "$TREE_SHA_B" ]; then mk || exit 1; fi
  [ "$(th "$TREE_A")" = "$TREE_SHA_A" ] && [ "$(th "$TREE_B")" = "$TREE_SHA_B" ] || { echo "a tree does not match its pinned hash: stop"; exit 1; }
else
  [ "${PIN:-}" = 1 ] || { echo "no pinned.env: run PIN=1 bash prep.sh once"; exit 1; }
  mk || exit 1
  printf 'SHA_WHEEL_A=%s\nSHA_WHEEL_B=%s\nJARS_SHA=%s\nBRIDGE_SHA_A=%s\nBRIDGE_SHA_B=%s\nJRE_SHA=%s\nTREE_SHA_A=%s\nTREE_SHA_B=%s\n' "$(sha "$WHEEL_A")" "$(sha "$WHEEL_B")" "$(jars_sha "$TREE_A")" "$(sha "$TREE_A/arcadedb/jars/arcadedb-python-bridge.jar")" "$(sha "$TREE_B/arcadedb/jars/arcadedb-python-bridge.jar")" "$(jre_sha "$TREE_A")" "$(th "$TREE_A")" "$(th "$TREE_B")" > "$H/pinned.env.new" && mv -n "$H/pinned.env.new" "$H/pinned.env" || exit 1
  . "$H/pinned.env"; echo "pinned: $(tr '\n' ' ' < "$H/pinned.env")"
  ( cd "$H" && sha256sum env.sh pin.sh prep.sh fetch.sh py.sh run_one.sh run_ab.sh to_jsonl.py score.py bench.py dry.sh dry_report.py release.sh pinned.env > SHA256SUMS.new && mv SHA256SUMS.new SHA256SUMS && echo "SHA256SUMS: $(wc -l < SHA256SUMS) files" )
fi
[ "$(jars_sha "$TREE_A")" = "$JARS_SHA" ] && [ "$(jars_sha "$TREE_B")" = "$JARS_SHA" ] || { echo "the engine jars differ between the trees or from the pin (the two CI builds took different images?): stop"; exit 1; }
[ "$(sha "$TREE_A/arcadedb/jars/arcadedb-python-bridge.jar")" = "$BRIDGE_SHA_A" ] && [ "$(sha "$TREE_B/arcadedb/jars/arcadedb-python-bridge.jar")" = "$BRIDGE_SHA_B" ] && [ "$BRIDGE_SHA_A" != "$BRIDGE_SHA_B" ] || { echo "the bridge jars do not match the pin or do not differ: stop"; exit 1; }
for f in jre/lib/modules jre/bin/java; do [ -s "$TREE_A/arcadedb/$f" ] && [ "$(sha "$TREE_A/arcadedb/$f")" = "$(sha "$TREE_B/arcadedb/$f")" ] || { echo "the JRE differs between the trees ($f): stop"; exit 1; }; done
[ "$(jre_sha "$TREE_A")" = "$JRE_SHA" ] && [ "$(jre_sha "$TREE_B")" = "$JRE_SHA" ] || echo "NOTE: the whole jre/ hash of a tree differs from the pin (lib/modules and bin/java are identical)"
diffs=$(diff -rq "$TREE_A" "$TREE_B" -x '*.pyc' -x __pycache__ -x RECORD | sed -e "s#^Files $TREE_A/##" -e 's# and .*##' | sort | tr '\n' ' ' | sed 's/ $//')
okset="arcadedb/graph.py arcadedb/jars/arcadedb-python-bridge.jar arcadedb/results.py"; okset2="arcadedb/_version.py $okset"; okset2=$(printf '%s\n' $okset2 | sort | tr '\n' ' ' | sed 's/ $//'); okset=$(printf '%s\n' $okset | sort | tr '\n' ' ' | sed 's/ $//')
{ [ "$diffs" = "$okset" ] || [ "$diffs" = "$okset2" ]; } || { echo "the trees differ in [$diffs], expected only [$okset] (and _version.py): stop"; exit 1; }
echo "trees ok (A $TREE_SHA_A, B $TREE_SHA_B; engine jars $JARS_SHA; trees differ only in: $diffs)"
