#!/usr/bin/env bash
# build.sh: compile the study's classes into ./classes with the compiler of GraalVM CE 25 (BUILD_JDK) against the BASE classpath (cp_for ENGINE_A), the flags of java-layer/build-main-layer.sh: the SEVEN jvgap harness sources,
# UNCHANGED (sha256 checked against MANIFEST-jvgap-614090f38f.txt), plus src/vq/AnswerCheck.java. Untimed: MEASURE 0 line, cores 14,15, NEED_GB=3 JOB_MEM_GB=4. The harness calls findNeighbors reflectively, so the classes run
# on either engine jar; the answer check and the dry run exercise them on BOTH before anything is timed. NOT RUN when written (no compile has happened; AnswerCheck.java has never been through a compiler).
set -euo pipefail; H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
[ -n "$ENGINE_A" ] || { echo "no base engine jar in $JARS_A" >&2; exit 4; }
S=$JL/src/main/java/vq; MJ=$JL/MANIFEST-jvgap-614090f38f.txt
( cd "$S" && grep -E '^[0-9a-f]{64}  [A-Za-z0-9]+\.java$' "$MJ" | sha256sum -c --quiet - ) || { echo "the harness sources differ from $MJ" >&2; exit 5; }
M2=${M2:-$HOME/.m2/repository/org/openjdk/jmh}; AP=$M2/jmh-generator-annprocess/1.37/jmh-generator-annprocess-1.37.jar; [ -f "$AP" ] || { echo "no JMH annotation processor jar: $AP" >&2; exit 4; }
PP=$AP; for j in "$JL"/target/lib/*.jar; do PP="$PP:$j"; done
rm -rf "${CLS:?}"; mkdir -p "$CLS"
"$BUILD_JDK/bin/javac" --release 25 --add-modules jdk.incubator.vector -encoding UTF-8 -processorpath "$PP" -d "$CLS" -cp "$(cp_for "$ENGINE_A")" \
  "$S/Layer1Main.java" "$S/Arms.java" "$S/U.java" "$S/JvArm.java" "$S/AdArm.java" "$S/QueryBench.java" "$S/BuildBench.java" "$H/src/vq/AnswerCheck.java"
for f in vq/Layer1Main.class vq/QueryBench.class vq/AdArm.class vq/JvArm.class vq/AnswerCheck.class META-INF/BenchmarkList; do [ -e "$CLS/$f" ] || { echo "compile produced no $f in $CLS" >&2; exit 5; }; done
{ echo "built $(date -u +%FT%TZ) on $(uname -r); classes $CLS; build JDK $("$BUILD_JDK/bin/javac" -version 2>&1); run JDK $(java -version 2>&1 | head -1)"
  echo "sources: the harness files as in $(basename "$MJ") (checked above), AnswerCheck.java sha256 $(sha256sum < "$H/src/vq/AnswerCheck.java" | cut -c1-64)"
  echo "classes (sha256 of the sorted per-file hashes): $( (cd "$CLS" && find . -name '*.class' | sort | xargs sha256sum) | sha256sum | cut -c1-64)"; } > "$H/MANIFEST-classes.txt"
cat "$H/MANIFEST-classes.txt"; echo "COMPILE ok"
