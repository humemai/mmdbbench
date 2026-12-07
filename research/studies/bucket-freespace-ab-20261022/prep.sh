#!/usr/bin/env bash
# REMOVE WHEN: the bucket-freespace-ab study (README in this folder) is finished and its figures are in the report. prep.sh PIN TREE: unpack the pinned wheel once, then TREE-A and TREE-B = hardlink copies (cp -al) with the engine jar of that arm. Idempotent (TREE-X/.prepared holds the jar's sha256).
set -eu; PIN=$1; TREE=$2; WHL=$(ls "$PIN"/wheel/*.whl)
for X in A B; do
  JAR=$(ls "$PIN"/engine-$X/arcadedb-engine-*.jar); want=$(sha256sum "$JAR" | cut -d' ' -f1)
  [ -f "$TREE-$X/.prepared" ] && [ "$(cat "$TREE-$X/.prepared")" = "$want" ] && { echo "prep: tree $X ready (engine sha256 $want)"; continue; }
  rm -rf "$TREE-$X" "$TREE-$X.wheel"; mkdir -p "$TREE-$X.wheel"; unzip -q "$WHL" -d "$TREE-$X.wheel"; cp -al "$TREE-$X.wheel" "$TREE-$X"
  rm -f "$TREE-$X"/arcadedb_embedded/jars/arcadedb-engine-*.jar; cp "$JAR" "$TREE-$X/arcadedb_embedded/jars/arcadedb-engine-26.11.1-SNAPSHOT.jar"
  [ "$(ls "$TREE-$X"/arcadedb_embedded/jars/arcadedb-engine-*.jar | wc -l)" = 1 ] || { echo "prep: not exactly one engine jar in tree $X"; exit 1; }
  [ "$(sha256sum "$TREE-$X"/arcadedb_embedded/jars/arcadedb-engine-26.11.1-SNAPSHOT.jar | cut -d' ' -f1)" = "$want" ] || { echo "prep: jar sha mismatch in tree $X"; exit 1; }
  echo "$want" > "$TREE-$X/.prepared"; echo "prep: tree $X ready (engine sha256 $want)"
done
