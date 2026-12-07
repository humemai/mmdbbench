#!/usr/bin/env bash
# core3_callsites.sh: the wiring check of the core3 merge result (read only): every native entry point that Python calls has a
# signature in the table, the new ones have a Java export and a Python call site; the new JVM reader methods have their callers.
set -uo pipefail
cd "$HOME/build-scratch/post4-core3-merge" || exit 2
LIB=src/arcadedb/_native/lib.py
echo "== every arcadedb_n_ name that Python code uses has a signature (or is a hasattr probe of one that has)"
grep -rhoE 'arcadedb_n_[a-z_0-9]+' src --include='*.py' | sort -u > "$HOME/build-scratch/post4-core3-names.txt"
total=$(wc -l < "$HOME/build-scratch/post4-core3-names.txt"); nosig=0
while read -r n; do
    if ! grep -q "\"$n\": \[" "$LIB"; then echo "NO SIGNATURE: $n"; nosig=$((nosig + 1)); fi
done < "$HOME/build-scratch/post4-core3-names.txt"
echo "names used: $total, without a signature: $nosig"
echo "== every signature has a Java export (CEntryPoint) in the native sources"
nojava=0
for n in $(grep -oE '"arcadedb_n_[a-z_0-9]+": \[' "$LIB" | grep -oE 'arcadedb_n_[a-z_0-9]+'); do
    if ! grep -rq "@CEntryPoint(name = \"$n\")" native/src; then echo "NO JAVA EXPORT: $n"; nojava=$((nojava + 1)); fi
done
echo "signatures without a Java export: $nojava"
echo "== arcadedb_n_gb_colp (#390): table, hasattr switch, Python call site, Java export"
grep -n '"arcadedb_n_gb_colp"' "$LIB" src/arcadedb/_native/bulk.py
grep -n 'lib, "arcadedb_n_gb_colp"' "$LIB"
grep -n 'create_vertices_columns' src/arcadedb/_native/*.py | grep -v '^src/arcadedb/_native/bulk.py.*def '
grep -n '@CEntryPoint(name = "arcadedb_n_gb_colp")' native/src/main/java/org/humemai/nativelib/NativeExtras.java
echo "== arcadedb_n_async_bin op create_records (#393): Python sender, Java op"
grep -n '"create_records"\|b"create_records"' src/arcadedb/_native/extras.py native/src/main/java/org/humemai/nativelib/*.java
grep -n '_ASYNC_DIRECT\|_ASYNC_FRAME_MIN\|_flush()' src/arcadedb/_native/extras.py | head -30
echo "== #395 JVM reader paths: ReaderCalls methods and their Python call sites"
grep -n 'static .* \(ridOf\|rid\|getRid\|vertexOf\|edgeOf\|elementOf\|[a-zA-Z]*Rid[a-zA-Z]*\)(' src/java/com/arcadedb/python/ReaderCalls.java | head -20
grep -n 'ReaderCalls' src/arcadedb/results.py src/arcadedb/graph.py src/arcadedb/*.py | sort -u | head -30
