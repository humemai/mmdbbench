#!/usr/bin/env bash
# Vector API ON images with -H:+EnableFallbackCompilation (retry failing compilations with fewer optimisations), CE 25.4.4.1.1, -O2, from wt-native-vapi
# (native-perf8 HEAD minus the NativeVectorUtilSupport reflection entry). Runs two heavy jobs one after the other, each through quiet_build (NEED_GB=13, JOB_MEM_GB=14):
# 1. vapi-fb (-march=x86-64-v3), 2. vapi-compat-fb (-march=compatibility). Waits for the earlier compat build (vapi-compat/build.done) first; no job STARTS after 01:30 KST.
set -u
WT=$HOME/build-scratch/wt-native-vapi
G=$HOME/build-scratch/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1
QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
export JAVA_HOME=$G PATH=$G/bin:$PATH
while [ ! -f $HOME/build-scratch/native-lib/vapi-compat/build.done ]; do sleep 20; done
run() { # tag march
  tag=$1 march=$2; OUT=$HOME/build-scratch/native-lib/$tag; mkdir -p "$OUT"; rm -f "$OUT/build.done" "$OUT/libarcadedb.so"
  h=$(date +%H%M); if [ "$h" -ge 0130 ] && [ "$h" -lt 0900 ]; then echo "$tag not started: after 01:30 KST ($h)" > "$OUT/build.done"; return; fi
  export NATIVE_IMAGE_OPTIONS="-J-Dfastops.mode=1 -J-Xmx12g -H:-DeleteLocalSymbols -H:+EnableFallbackCompilation -march=$march"
  cd "$WT"; rm -f native-spike/target/libarcadedb.so
  NEED_GB=13 JOB_MEM_GB=14 $QB taskset -c 12-15 ./mvnw -B --no-transfer-progress -f native-spike/pom.xml -DskipTests -Dgraalvm.version=25.4.4.1.1 -Dnative.opt=-O2 package > "$OUT/build.log" 2>&1
  rc=$?
  [ $rc = 0 ] && cp native-spike/target/libarcadedb.so "$OUT/" && cp "$HOME/build-scratch/native-lib/dir6/libjvector-x86_64.so" "$OUT/"
  echo "$tag march=$march rc=$rc $(grep -a 'Finished generating' "$OUT/build.log") $(grep -a -c 'GraalError' "$OUT/build.log") GraalError lines" > "$OUT/build.done"
}
run vapi-fb x86-64-v3
run vapi-compat-fb compatibility
