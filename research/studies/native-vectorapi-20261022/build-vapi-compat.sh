#!/usr/bin/env bash
# Same as build-vapi.sh but -march=compatibility (the shipped baseline). Image with the Vector API ON (no -H:-VectorAPISupport) on GraalVM CE 25.4.4.1.1, -O2, -march=compatibility, from worktree wt-native-vapi-compat = native-perf8 minus the one reachability entry
# (jvector NativeVectorUtilSupport allPublicMethods) that triggers oracle/graal#14751. Heavy job: quiet_build, NEED_GB=13. Writes build.done when finished (rc and timing).
set -u
# waits for the x86-64-v3 build (vapi/build.done) so the two jobs run one after the other
while [ ! -f $HOME/build-scratch/native-lib/vapi/build.done ]; do sleep 20; done
WT=$HOME/build-scratch/wt-native-vapi-compat
G=$HOME/build-scratch/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1
QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
OUT=$HOME/build-scratch/native-lib/vapi-compat; mkdir -p "$OUT"; rm -f "$OUT/build.done" "$OUT/libarcadedb.so"
export JAVA_HOME=$G PATH=$G/bin:$PATH
export NATIVE_IMAGE_OPTIONS="-J-Dfastops.mode=1 -J-Xmx12g -H:-DeleteLocalSymbols -march=compatibility"
cd "$WT"; rm -f native-spike/target/libarcadedb.so
NEED_GB=13 JOB_MEM_GB=14 $QB taskset -c 12-15 ./mvnw -B --no-transfer-progress -f native-spike/pom.xml -DskipTests -Dgraalvm.version=25.4.4.1.1 -Dnative.opt=-O2 package > "$OUT/build.log" 2>&1
rc=$?
[ $rc = 0 ] && cp native-spike/target/libarcadedb.so "$OUT/" && cp "$HOME/build-scratch/native-lib/dir6/libjvector-x86_64.so" "$OUT/"
echo "vapi-compat rc=$rc $(grep -a 'Finished generating' "$OUT/build.log") $(grep -a -c 'GraalError' "$OUT/build.log") GraalError lines" > "$OUT/build.done"
