#!/usr/bin/env bash
# run_java.sh LIBDIR WORKDIR args...: compile + run GavRestoreRepro against the jars in LIBDIR (a distribution lib dir); optional ENGINE_JAR env replaces the engine jar.
set -eu; D=$(cd "$(dirname "$0")" && pwd); LIB=$1; W=$2; shift 2; mkdir -p "$W/classes"
CP="$LIB/*"; [ -n "${ENGINE_JAR:-}" ] && CP="$ENGINE_JAR:$(ls "$LIB"/*.jar | grep -v 'arcadedb-engine-' | tr '\n' ':')"
JAVAC=${JAVAC:-$BUILD_SCRATCH/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1/bin/javac}
"$JAVAC" --release 21 -cp "$CP" -d "$W/classes" "$D/GavRestoreRepro.java"
java ${JOPTS:-} --add-modules jdk.incubator.vector -cp "$W/classes:$CP" GavRestoreRepro "$W/db" "$@" 2>&1 | grep -v "^WARNING: \|^[0-9-]* [0-9:.]* \(INFO\|WARNI\)"
