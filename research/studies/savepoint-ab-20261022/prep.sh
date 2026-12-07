#!/usr/bin/env bash
# REMOVE WHEN: the savepoint-ab study is finished. prep.sh PIN TREE: unpack the pinned wheel, hardlink-copy it to TREE (cp -al, as gav-restore bisect.sh), replace the engine jar with the pinned one. Idempotent (TREE/.prepared holds the jar's sha256).
set -eu; PIN=$1; TREE=$2; REQ=${REQUIRE_SAVEPOINT:-1}
WHL=$(ls "$PIN"/wheel/*.whl); JAR=$(ls "$PIN"/engine/arcadedb-engine-*.jar); want=$(sha256sum "$JAR" | cut -d' ' -f1)
has=$(python3 -I -c 'import sys,zipfile; print("com/arcadedb/database/StatementSavepoint.class" in zipfile.ZipFile(sys.argv[1]).namelist())' "$JAR")
[ "$REQ" = 0 ] || [ "$has" = True ] || { echo "prep: $JAR has no StatementSavepoint class (not a PR-head build); REQUIRE_SAVEPOINT=0 only for the laptop smoke"; exit 1; }
[ -f "$TREE/.prepared" ] && [ "$(cat "$TREE/.prepared")" = "$want" ] && { echo "prep: tree ready (engine sha256 $want)"; exit 0; }
rm -rf "$TREE" "$TREE.wheel"; mkdir -p "$TREE.wheel"; unzip -q "$WHL" -d "$TREE.wheel"; cp -al "$TREE.wheel" "$TREE"
rm -f "$TREE"/arcadedb_embedded/jars/arcadedb-engine-*.jar; cp "$JAR" "$TREE/arcadedb_embedded/jars/arcadedb-engine-26.11.1-SNAPSHOT.jar"
[ "$(ls "$TREE"/arcadedb_embedded/jars/arcadedb-engine-*.jar | wc -l)" = 1 ] || { echo "prep: not exactly one engine jar in the tree"; exit 1; }
[ "$(sha256sum "$TREE"/arcadedb_embedded/jars/arcadedb-engine-26.11.1-SNAPSHOT.jar | cut -d' ' -f1)" = "$want" ] || { echo "prep: jar sha mismatch"; exit 1; }
echo "$want" > "$TREE/.prepared"; echo "prep: tree $TREE ready (engine sha256 $want, StatementSavepoint class: $has)"
