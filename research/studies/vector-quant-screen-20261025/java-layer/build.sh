#!/usr/bin/env bash
# build.sh: compile java-layer (Maven, javac of GraalVM CE 25) against the wheel's jars and write MANIFEST.txt (which jars, their sha256, JDK, JMH). Heavy-ish (a minute): through quiet_build.
#   NEED_GB=3 bash ../../../tools/quiet_build.sh bash $PWD/build.sh
set -euo pipefail; . "$(dirname "$0")/env.sh"
[ -d "$WHEEL_JARS" ] || { echo "no wheel jars dir (uv sync --project .. --frozen first): $WHEEL_JARS" >&2; exit 4; }
cd "$JL"
JAVA_HOME=$BUILD_JDK "$MVN" -q -B -o -Dwheel.jars="$WHEEL_JARS" package || JAVA_HOME=$BUILD_JDK "$MVN" -q -B -Dwheel.jars="$WHEEL_JARS" package
{ echo "# java-layer MANIFEST: what the layer-1 numbers were built and run against"
  echo "built $(date -u +%FT%TZ) on $(uname -r)"; echo "wheel jars dir: $WHEEL_JARS"
  echo "wheel: $(ls -d "$WHEEL_JARS"/../../arcadedb_embedded-*.dist-info 2> /dev/null | head -1 | xargs -n1 basename 2> /dev/null)"
  echo "engine and jvector jars (sha256):"; ( cd "$WHEEL_JARS" && sha256sum arcadedb-engine-*.jar jvector-*.jar agrona-*.jar lz4-java-*.jar slf4j-api-*.jar )
  echo "run JDK: $(java -version 2>&1 | head -1)"; echo "build JDK: $("$BUILD_JDK/bin/javac" -version 2>&1)"; echo "JMH libs:"; ls target/lib | grep -E 'jmh|jopt|math3' | sed 's/^/  /'
  echo "int8 (#665) jar: $(ls "$HOME"/build-scratch/jvector-int8-src/jvector-base/target/jvector-base-4.0.3-SNAPSHOT.jar 2> /dev/null && sha256sum "$HOME"/build-scratch/jvector-int8-src/jvector-base/target/jvector-base-4.0.3-SNAPSHOT.jar | cut -c1-64 || echo absent) (NOT on the classpath: the INT8 arm prints SKIP)"
} > MANIFEST.txt
cat MANIFEST.txt; echo "BUILD ok"
