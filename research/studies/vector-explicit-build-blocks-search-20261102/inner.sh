#!/usr/bin/env bash
# inner.sh: runs INSIDE the eclipse-temurin container started by run.sh (mounts: /jars engine jars ro, /w this folder ro, /out results rw). Env: JDK N DIM.
# One fresh JVM. Raw log /out/jdkJDK.log; engine log lines end without a newline, run.sh extracts the markers afterwards.
set -u
T=/out/jdk$JDK
mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/ExplicitBuildBlocksSearch.java > "$T-javac.log" 2>&1 || exit 3
rm -f "$T-javac.log"
java -Xmx2g --add-modules jdk.incubator.vector -cp '/jars/*:/tmp/c' ExplicitBuildBlocksSearch /tmp/db "$N" "$DIM" > "$T.log" 2>&1
exit 0
