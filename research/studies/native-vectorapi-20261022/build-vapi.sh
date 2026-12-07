#!/usr/bin/env bash
# Image with the Vector API ON (no -H:-VectorAPISupport) on GraalVM CE 25.4.4.1.1, -O2, -march=x86-64-v3, from worktree wt-native-vapi = native-perf8 minus the one reachability entry
# (jvector NativeVectorUtilSupport allPublicMethods) that triggers oracle/graal#14751. Heavy job: quiet_build, NEED_GB=13. Writes build.done when finished (rc and timing).
set -u
WT=$HOME/build-scratch/wt-native-vapi
G=$HOME/build-scratch/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1
QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
OUT=$HOME/build-scratch/native-lib/vapi; mkdir -p "$OUT"; rm -f "$OUT/build.done" "$OUT/libarcadedb.so"
export JAVA_HOME=$G PATH=$G/bin:$PATH
export NATIVE_IMAGE_OPTIONS="-J-Dfastops.mode=1 -J-Xmx12g -H:-DeleteLocalSymbols -march=x86-64-v3"
cd "$WT"; rm -f native-spike/target/libarcadedb.so
NEED_GB=13 JOB_MEM_GB=14 $QB taskset -c 12-15 ./mvnw -B --no-transfer-progress -f native-spike/pom.xml -DskipTests -Dgraalvm.version=25.4.4.1.1 -Dnative.opt=-O2 package > "$OUT/build.log" 2>&1
rc=$?
[ $rc = 0 ] && cp native-spike/target/libarcadedb.so "$OUT/" && cp "$HOME/build-scratch/native-lib/dir6/libjvector-x86_64.so" "$OUT/"
echo "vapi-on rc=$rc $(grep -a 'Finished generating' "$OUT/build.log") $(grep -a -c 'GraalError' "$OUT/build.log") GraalError lines" > "$OUT/build.done"
