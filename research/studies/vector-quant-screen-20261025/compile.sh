#!/usr/bin/env bash
# compile.sh [JvScreen|JvInt8]: javac of the Java harness against the wheel's jvector 4.0.1 jar (JvScreen) or the #665 branch jar (JvInt8, see README). javac is not on the host: docker amazoncorretto:25.
set -euo pipefail; . "$(dirname "$0")/env.sh"
CLS=${1:-JvScreen}; CP=$(jcp)
if [ "$CLS" = JvInt8 ]; then CP=${INT8_JAR:?set INT8_JAR=the built jvector-base jar of datastax/jvector int8-support}:$(echo "$CP" | cut -d: -f2-); CLASSES=$SC/classes-int8; mkdir -p "$CLASSES"; fi
if command -v javac >/dev/null; then javac -nowarn -cp "$CP" -d "$CLASSES" "$HERE/$CLS.java"
else EXTRA=(); [ -n "${INT8_JAR:-}" ] && EXTRA=(-v "$(dirname "$INT8_JAR"):$(dirname "$INT8_JAR"):ro")
  docker run --rm --user "$(id -u):$(id -g)" -v "$SC:$SC" -v "$HERE:$HERE:ro" "${EXTRA[@]}" amazoncorretto:25 javac -nowarn -cp "$CP" -d "$CLASSES" "$HERE/$CLS.java"; fi
echo "COMPILE ok $CLS"
