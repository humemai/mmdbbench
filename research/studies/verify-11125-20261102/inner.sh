#!/usr/bin/env bash
# inner.sh: runs INSIDE the eclipse-temurin container started by run.sh (mounts: /jars engine jars ro, /w this folder ro, /out results rw). Env: ARM S JDK N DIM NQ REPS.
# One fresh JVM per step. Raw logs /out/ARM-S-jdkJDK-STEP.log; engine log lines end without a newline, run.sh extracts the markers afterwards.
set -u
T=/out/$ARM-$S-jdk$JDK
mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/Verify11125.java || { echo "javac failed" > "$T-javac.log"; exit 3; }
R() { local x=$1; shift; java -Xmx"$x" --add-modules jdk.incubator.vector -cp '/jars/*:/tmp/c' Verify11125 "$@"; }
R 1g timer /tmp/db-timer > "$T-timer.log" 2>&1
R 1g shape /tmp/db-shape > "$T-shape.log" 2>&1
R 3g build /tmp/ridonly INT8 "$N" "$DIM" > "$T-rid-0.log" 2>&1
for rep in $(seq 1 "$REPS"); do
  R 3g query /tmp/ridonly api INT8 "$N" "$DIM" "$NQ" > "$T-rid-${rep}a.log" 2>&1
  R 3g query /tmp/ridonly sql-rid INT8 "$N" "$DIM" "$NQ" > "$T-rid-${rep}b.log" 2>&1
done
exit 0
