#!/usr/bin/env bash
# build-main-layer.sh: compile java-layer for the MAIN variant (L1MAIN=<sha10>, default f8ae3a8e7f; README "Main variant") with javac of GraalVM CE 25 against the jars of upstream main (~/build-scratch/jars-<sha10>/arcadedb-lib:
# engine 26.11.1-SNAPSHOT + jvector 4.0.2) into target-main-<sha10>/classes, with the JMH annotation processor (QueryBench / BuildBench), and write MANIFEST-main-<sha10>.txt. No Maven: Maven's target/ (queued studies) and the
# int8 / lucene trees are never touched; JvInt8Arm and LuArm are not compiled. Heavy-ish: through quiet_build:
#   NEED_GB=3 JOB_MEM_GB=4 HEAVY_CPUS=14,15 bash ../../../tools/quiet_build.sh bash $PWD/build-main-layer.sh
# REMOVE WHEN: the main variant's timed lines are DONE in ../../../DECISIONS.md.
set -euo pipefail; export L1MAIN=${L1MAIN:-f8ae3a8e7f}; . "$(dirname "$0")/env.sh"
[ -d "$MJARS" ] || { echo "no jars dir (repros/<folder>/ copy of regression-watch/template/jars.sh $L1MAIN <fullsha> first): $MJARS" >&2; exit 4; }
M2=${M2:-$HOME/.m2/repository/org/openjdk/jmh}; AP=$M2/jmh-generator-annprocess/1.37/jmh-generator-annprocess-1.37.jar
[ -f "$AP" ] || { echo "no JMH annotation processor jar: $AP" >&2; exit 4; }
PP=$AP; for j in "$JL"/target/lib/*.jar; do PP="$PP:$j"; done
S=$JL/src/main/java/vq; mkdir -p "$CLS"
"$BUILD_JDK/bin/javac" --release 25 --add-modules jdk.incubator.vector -encoding UTF-8 -processorpath "$PP" -d "$CLS" -cp "$(l1_cp)" \
  "$S/Layer1Main.java" "$S/Arms.java" "$S/U.java" "$S/JvArm.java" "$S/AdArm.java" "$S/QueryBench.java" "$S/BuildBench.java"
for f in vq/Layer1Main.class vq/QueryBench.class vq/AdArm.class vq/JvArm.class META-INF/BenchmarkList; do [ -e "$CLS/$f" ] || { echo "compile produced no $f in $CLS" >&2; exit 5; }; done
[ ! -e "$CLS/vq/LuArm.class" ] && [ ! -e "$CLS/vq/JvInt8Arm.class" ] || { echo "LuArm / JvInt8Arm must not be in the main variant" >&2; exit 5; }
{ echo "# java-layer MANIFEST, main variant: what the main-variant numbers were built and run against (upstream ArcadeData/arcadedb main commit $L1MAIN: the ArcadeDB arms AND jvector 4.0.2 of that build)"
  echo "built $(date -u +%FT%TZ) on $(uname -r)"; echo "classes: $CLS (javac + JMH annotation processor, no Maven)"
  echo "jars dir: $MJARS"; echo "engine commit (BUILD-INFO.txt): $(sed -n 's/^commit: //p' "$MJARS/../BUILD-INFO.txt" 2> /dev/null || echo unknown)"
  echo "engine and jvector jars (sha256):"; ( cd "$MJARS" && sha256sum arcadedb-engine-*.jar arcadedb-network-*.jar jvector-*.jar agrona-*.jar lz4-java-*.jar slf4j-api-*.jar )
  echo "JMH libs (target/lib, read only):"; ls "$JL/target/lib" | grep -E 'jmh|jopt|math3' | sed 's/^/  /'
  echo "run JDK: $(java -version 2>&1 | head -1)"; echo "build JDK: $("$BUILD_JDK/bin/javac" -version 2>&1)"
  echo "classpath jars: $(l1_cp | tr ':' '\n' | grep -c '\.jar$')"
  echo "sources (sha256, ../src/main/java/vq, the default build's files, no overlay: fusedPQ stays at main's default, off):"; ( cd "$S" && sha256sum Layer1Main.java Arms.java U.java JvArm.java AdArm.java QueryBench.java BuildBench.java )
} > "$JL/$MANIFEST"
cat "$JL/$MANIFEST"; echo "COMPILE ok"
