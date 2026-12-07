#!/usr/bin/env bash
# phase7-recheck.sh GRAALVM_HOME TAG: build JvAll (jvector 4.0.2 + meta reachability entry) with native-image -O2 + Vector API, as phase6-repro.sh does. 2026-10-22.
set -u
G=$1; TAG=$2
QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
SRC=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/native-spike-20261021/vapi-repro
L=$HOME/build-scratch/jars-7691-jv402/arcadedb-lib
REPRO_CP=$SRC/meta:$L/jvector-4.0.2.jar:$L/agrona-1.20.0.jar:$L/commons-math3-3.6.1.jar:$L/snakeyaml-2.4.jar
OUT=$HOME/build-scratch/native-lib/p7/$TAG; rm -rf "$OUT"; mkdir -p "$OUT/classes" "$OUT/rep"
export JAVA_HOME=$G PATH=$G/bin:$PATH
native-image --version > "$OUT/version.txt" 2>&1
javac --release 25 --add-modules jdk.incubator.vector -cp "$REPRO_CP" -d "$OUT/classes" "$SRC/JvAll.java" || exit 1
cd "$OUT/rep"; NEED_GB=14 $QB taskset -c 12-15 native-image -O2 --no-fallback --add-modules=jdk.incubator.vector -J-Xmx12g -H:-VectorAPISupport \
  -cp "$OUT/classes:$REPRO_CP" JvAll "$OUT/JvAll" > "$OUT/build.log" 2>&1
rc=$?
echo "$TAG rc=$rc"
[ $rc = 0 ] && "$OUT/JvAll" | tee "$OUT/run.log"
