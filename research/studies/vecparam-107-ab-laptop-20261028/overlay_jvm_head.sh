#!/usr/bin/env bash
# REMOVE WHEN: the vecparam-107-ab-laptop study is finished. overlay_jvm_head.sh: builds the JVM HEAD arm = the JVM BASE CI wheel (run 40447464163) with ONLY the PR head's Python package files overlaid, so that both JVM wheels carry byte-identical jars
# (the two CI JVM wheels were built on different days and differ in engine, server, micrometer jars; PR #107 changes no Java file of the JVM wheel: src/java is untouched, the bridge jar differs only in jar metadata).
# Inputs: ~/build-scratch/vecparam-107-ab/wheels/jvm-base/*.whl (CI base) and wheels/jvm-head-ci/*.whl (CI PR head, run 40530399463, sha256 2b1d295d...). Checks first that the CI base and CI head differ in exactly the expected paths (below),
# unpacks both with `uvx wheel unpack`, copies the head's two changed .py files into the base tree, repacks with `uvx wheel pack` (RECORD recomputed, version string kept) into wheels/jvm-head/ and prints the sha256 (pinned in env.sh).
set -eu
B=$HOME/build-scratch/vecparam-107-ab; U=$B/uw; D=arcadedb_jvm-26.11.1.dev0; rm -rf "$U"; mkdir -p "$U" "$B/wheels/jvm-head"
cd "$U"; uvx wheel unpack "$B"/wheels/jvm-base/*.whl -d base > /dev/null; uvx wheel unpack "$B"/wheels/jvm-head-ci/*.whl -d head > /dev/null
PY="arcadedb/_native/codec.py arcadedb/type_conversion.py"
GOT=$(diff -rq base/$D head/$D | grep -v -E '__pycache__|dist-info/RECORD' | sed -E 's/^Files base[^ ]*\/(arcadedb\/[^ ]*) and .*$/PY \1/; s/^Only in (.*): (.*)$/ONLY \1\/\2/' | sed -E 's|base/[^/]*/||; s|head/[^/]*/||' | sort)
echo "CI base vs CI head differ in:"; echo "$GOT" | sed 's/^/  /'
for f in $PY; do echo "$GOT" | grep -q "^PY $f$" || { echo "expected difference missing: $f"; exit 1; }; done
echo "$GOT" | grep -v -E "^PY (arcadedb/_native/codec.py|arcadedb/type_conversion.py)$|arcadedb/jars/(arcadedb-engine-|arcadedb-server-|arcadedb-python-bridge.jar|micrometer-)" && { echo "unexpected difference above: stop"; exit 1; }
# the bridge jar must be the same classes (jar metadata aside)
python3 -I - "base/$D/arcadedb/jars/arcadedb-python-bridge.jar" "head/$D/arcadedb/jars/arcadedb-python-bridge.jar" <<'PY' || { echo "bridge jar differs in content: the PR is not Python-only: stop"; exit 1; }
import hashlib, sys, zipfile
a, b = (zipfile.ZipFile(p) for p in sys.argv[1:3])
h = lambda z: {n: hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if not n.endswith("/")}
sys.exit(0 if h(a) == h(b) else 1)
PY
cp -a base overlay; for f in $PY; do cp "head/$D/$f" "overlay/$D/$f"; done
rm -f "$B"/wheels/jvm-head/*.whl; uvx wheel pack "overlay/$D" -d "$B/wheels/jvm-head" > /dev/null
W=$(ls "$B"/wheels/jvm-head/*.whl); echo "overlay wheel: $W"; sha256sum "$W"
