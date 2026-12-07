#!/usr/bin/env bash
# mk_tree_ap.sh WORKTREE OUT: a testable tree for ArcadeData/arcadedb-python (package `arcadedb`) = the jars and JRE of the unzipped main CI wheel of humemai (engine 26.11.1-SNAPSHOT)
# + the worktree's python sources + its java bridge classes compiled into a copy of the bridge jar.
set -eu
WT=$1; OUT=$2; BASE=$HOME/build-scratch/insert-many-temporal-ab
H=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/insert-many-temporal-ab-laptop-20261025; . $H/env.sh
rm -rf "$OUT"; mkdir -p "$OUT/arcadedb"; cp -a "$BASE/x/jvm-A/arcadedb_embedded/jars" "$BASE/x/jvm-A/arcadedb_embedded/jre" "$OUT/arcadedb/"
cp "$WT"/src/arcadedb/*.py "$OUT/arcadedb/"
[ -f "$OUT/arcadedb/_version.py" ] || cp "$BASE/x/jvm-A/arcadedb_embedded/_version.py" "$OUT/arcadedb/_version.py"
C=$OUT/.jbuild; mkdir -p "$C/classes"
"$JAVAC" --release 25 -nowarn -cp "$(ls "$OUT"/arcadedb/jars/*.jar | tr '\n' ':')" -d "$C/classes" "$WT"/src/java/com/arcadedb/python/*.java
( cd "$C/classes" && "$JARTOOL" --update --file "$OUT/arcadedb/jars/arcadedb-python-bridge.jar" com/arcadedb/python/*.class )
rm -rf "$C"; echo "tree ok: $OUT"
