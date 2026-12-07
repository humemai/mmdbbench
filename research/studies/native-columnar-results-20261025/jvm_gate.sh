#!/usr/bin/env bash
# JVM-side gate before the one image build: compile ColResult against the engine jars of the JVM wheel, answer queries through it on a JVM, decode every
# reply with the Python decoder and compare with the old JSON text of the same batch. Through quiet_build:
#   HEAVY_CPUS=8-15 NEED_GB=3 JOB_MEM_GB=4 bash ../../tools/quiet_build.sh bash jvm_gate.sh
set -eu
G=$HOME/build-scratch/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1/bin
R=$(cd "$(dirname "$0")" && pwd); W=$HOME/build-scratch/wt-ncolres; PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python
J=$HOME/build-scratch/native-json-transport/jvm-branch/arcadedb_embedded/jars; S=$HOME/.m2/repository/org/graalvm/sdk
CP="$J/*"; for a in nativeimage word collections graal-sdk; do CP="$CP:$(ls $S/$a/*/$a-*.jar 2>/dev/null | grep -v sources | sort -V | tail -1)"; done
B=$HOME/build-scratch/ncolres-gate; rm -rf "$B"; mkdir -p "$B/classes"
"$G/javac" -nowarn -d "$B/classes" -cp "$CP" -sourcepath "$W/native-spike/src/main/java" "$W/native-spike/src/main/java/org/humemai/nativelib/ColResult.java" "$R/ColResultCheck.java"
"$G/java" -Xmx2g -cp "$B/classes:$CP" org.humemai.nativelib.ColResultCheck "$B/db" "$B/out" 2>&1 | grep -v "^SLF4J\|WARNING" | tail -40
$PY -I "$R/check_frames.py" "$W/bindings/python/src" "$B/out"
