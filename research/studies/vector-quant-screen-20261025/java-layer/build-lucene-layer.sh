#!/usr/bin/env bash
# build-lucene-layer.sh: compile java-layer in the lucene Maven profile (target-lucene/: the default classes plus LuArm, lucene-core 10.5.2 from ../lucene-ref's jar) and write MANIFEST-lucene.txt. The default target/ is not touched.
# Heavy-ish (Maven): through quiet_build:   NEED_GB=3 HEAVY_CPUS=14,15 bash ../../../tools/quiet_build.sh bash $PWD/build-lucene-layer.sh
# REMOVE WHEN: the lucene and build timed studies are decided in ../../../DECISIONS.md.
set -euo pipefail; export L1LUCENE=1; . "$(dirname "$0")/env.sh"
[ -d "$WHEEL_JARS" ] || { echo "no wheel jars dir: $WHEEL_JARS" >&2; exit 4; }
[ -f "$LUCENE_JAR" ] || { echo "no lucene-core jar: $LUCENE_JAR" >&2; exit 4; }
cd "$JL"
mvnx() { JAVA_HOME=$BUILD_JDK "$MVN" -q -B "$@" -Plucene -Dwheel.jars="$WHEEL_JARS" -Dlucene.jar="$LUCENE_JAR" package; }
mvnx -o || mvnx
[ -e "$JL/target-lucene/classes/vq/LuArm.class" ] || { echo "LuArm not compiled" >&2; exit 5; }
{ echo "# java-layer MANIFEST, lucene variant: what the Lucene arms and the build time study were built and run against (jvector 4.0.1 and the engine of the pinned wheel, plus lucene-core)"
  echo "built $(date -u +%FT%TZ) on $(uname -r)"; echo "classes: $JL/target-lucene/classes (Maven profile lucene)"
  echo "lucene jar (sha256): $LUCENE_JAR"; sha256sum "$LUCENE_JAR"
  echo "wheel jars dir: $WHEEL_JARS"; ( cd "$WHEEL_JARS" && sha256sum arcadedb-engine-*.jar jvector-*.jar agrona-*.jar lz4-java-*.jar slf4j-api-*.jar )
  echo "run JDK: $(java -version 2>&1 | head -1)"; echo "build JDK: $("$BUILD_JDK/bin/javac" -version 2>&1)"
} > MANIFEST-lucene.txt
cat MANIFEST-lucene.txt; echo "BUILD ok"
