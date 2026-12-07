#!/usr/bin/env bash
# build-ext-layer.sh: compile the reopen / update / filter studies' variant: assembles src-ext-build/ (the UNCHANGED sources of src/main/java/vq plus src-ext/vq), runs Maven on pom-ext.xml into target-ext/, writes MANIFEST-ext.txt.
# The default pom.xml, target/, target-int8/, target-lucene/ are not touched. Heavy-ish (Maven): through quiet_build:   NEED_GB=3 JOB_MEM_GB=4 HEAVY_CPUS=14,15 bash ../../../tools/quiet_build.sh bash $PWD/build-ext-layer.sh
# REMOVE WHEN: the reopen, update and filter studies are decided in ../../../DECISIONS.md.
set -euo pipefail; . "$(dirname "$0")/env-ext.sh"
[ -d "$WHEEL_JARS" ] || { echo "no wheel jars dir: $WHEEL_JARS" >&2; exit 4; }
[ -f "$LUCENE_JAR" ] || { echo "no lucene-core jar: $LUCENE_JAR" >&2; exit 4; }
cd "$JL"
rm -rf src-ext-build target-ext; mkdir -p src-ext-build/vq; cp src/main/java/vq/*.java src-ext-build/vq/; cp src-ext/vq/*.java src-ext-build/vq/
for f in src/main/java/vq/*.java; do cmp -s "$f" "src-ext-build/vq/$(basename "$f")" || { echo "copy differs: $f" >&2; exit 6; }; done
mvnx() { JAVA_HOME=$BUILD_JDK "$MVN" -q -B -f pom-ext.xml "$@" -Dwheel.jars="$WHEEL_JARS" -Dlucene.jar="$LUCENE_JAR" package; }
mvnx -o || mvnx
[ -e "$JL/target-ext/classes/vq/ExtMain.class" ] && [ -e "$JL/target-ext/classes/vq/ExtReopenBench.class" ] || { echo "Ext classes not compiled" >&2; exit 5; }
{ echo "# java-layer MANIFEST, ext variant: what the reopen / update / filter studies were built and run against (jvector 4.0.1 and the engine of the pinned wheel, lucene-core; sources = src/main/java unchanged + src-ext)"
  echo "built $(date -u +%FT%TZ) on $(uname -r)"; echo "classes: $JL/target-ext/classes (pom-ext.xml)"
  echo "lucene jar (sha256): $LUCENE_JAR"; sha256sum "$LUCENE_JAR"
  echo "wheel jars dir: $WHEEL_JARS"; ( cd "$WHEEL_JARS" && sha256sum arcadedb-engine-*.jar jvector-*.jar agrona-*.jar lz4-java-*.jar slf4j-api-*.jar )
  echo "sources (sha256):"; sha256sum src-ext/vq/*.java
  echo "run JDK: $(java -version 2>&1 | head -1)"; echo "build JDK: $("$BUILD_JDK/bin/javac" -version 2>&1)"
} > MANIFEST-ext.txt
cat MANIFEST-ext.txt; echo "BUILD ok"
