#!/usr/bin/env bash
# compile_java.sh CLASSES_DIR: compile QuantScreen.java against the jars of the arcadedb-jvm wheel QS_WHEEL. Prints the jars dir on the last line (QS_JARS for run_cell.sh).
set -euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
OUT=${1:?classes dir}
JARS=$(bash "$HERE/jars_dir.sh")
[ -d "$JARS" ] && ls "$JARS"/arcadedb-engine-*.jar > /dev/null || { echo "no engine jar in '$JARS'" >&2; exit 4; }
CP=$(ls "$JARS"/*.jar | grep -v 'arcadedb-python-bridge' | tr '\n' ':')
mkdir -p "$OUT"
if command -v javac > /dev/null; then JAVAC=(javac); else JAVAC=(java -m jdk.compiler/com.sun.tools.javac.Main); fi
"${JAVAC[@]}" -nowarn --add-modules jdk.incubator.vector -cp "$CP" -d "$OUT" "$HERE/QuantScreen.java" 1>&2
[ -e "$OUT/QuantScreen.class" ] || { echo "no QuantScreen.class" >&2; exit 4; }
echo "$JARS"
