#!/usr/bin/env bash
# mk_tree.sh WORKTREE OUT: a testable JVM-wheel tree = the unzipped main CI wheel (78e97b1cff, bindings/python/src identical to main b940d5790a)
# + the worktree's python sources + its DocumentBatcher compiled into a copy of the bridge jar. Untimed; a few seconds of javac.
set -eu
WT=$1; OUT=$2; BASE=$HOME/build-scratch/insert-many-temporal-ab
H=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/insert-many-temporal-ab-laptop-20261025; . $H/env.sh
rm -rf "$OUT"; mkdir -p "$OUT"; cp -a "$BASE/x/jvm-A/." "$OUT/"
cp "$WT"/bindings/python/src/arcadedb_embedded/*.py "$OUT/arcadedb_embedded/"
# keep _version.py of the wheel
cp "$BASE/x/jvm-A/arcadedb_embedded/_version.py" "$OUT/arcadedb_embedded/_version.py"
C=$OUT/.jbuild; mkdir -p "$C/classes"
"$JAVAC" --release 25 -nowarn -cp "$(ls "$OUT"/arcadedb_embedded/jars/*.jar | tr '\n' ':')" -d "$C/classes" "$WT"/bindings/python/src/java/com/arcadedb/python/*.java
J=$OUT/arcadedb_embedded/jars/arcadedb-python-bridge.jar
( cd "$C/classes" && "$JARTOOL" --update --file "$J" com/arcadedb/python/*.class )
rm -rf "$C"; echo "tree ok: $OUT"
