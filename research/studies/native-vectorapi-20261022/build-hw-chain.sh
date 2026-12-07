#!/usr/bin/env bash
# Two native images for the question "does the Highway FFM provider give SIMD in the image once jvector#771 is applied?" (2026-10-22).
# Recipe = native-spike/scripts/preview-build.sh (CE 25.4.4.1.1, -O2, fastops.mode 1, -H:-VectorAPISupport, -march=compatibility, NativeVectorUtilSupport reflection entry present,
# engine 26.10.2 from Central) plus -H:-DeleteLocalSymbols so gdb can name frames. Worktrees (detached at wt-native-preview HEAD c095d3e795): wt-native-hwa = jvector 4.0.2 as released;
# wt-native-hwb = pom pins jvector 4.0.2-jvcall (= the 4.0.2 release jar with the patched NativeVectorUtilSupport*/MemorySegmentVectorFloat* classes of branch native-call-overhead overlaid,
# installed in ~/.m2 under that version; native kernels unchanged). libjvector-x86_64.so is shipped next to libarcadedb.so.
# One job after the other, each through quiet_build (NEED_GB=13 JOB_MEM_GB=14); no job STARTS after 01:30 KST. Markers: ~/build-scratch/native-lib/hw-{a,b}/build.done.
set -u
G=$HOME/build-scratch/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1
QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
export JAVA_HOME=$G PATH=$G/bin:$PATH
run() { # tag worktree
  tag=$1 WT=$HOME/build-scratch/$2; OUT=$HOME/build-scratch/native-lib/hw-$tag; mkdir -p "$OUT"; rm -f "$OUT/build.done" "$OUT/libarcadedb.so"
  h=$(date +%H%M); if [ "$h" -ge 0130 ] && [ "$h" -lt 0900 ]; then echo "hw-$tag not started: after 01:30 KST ($h)" > "$OUT/build.done"; return; fi
  export NATIVE_IMAGE_OPTIONS="-J-Dfastops.mode=1 -J-Xmx12g -H:-VectorAPISupport -H:-DeleteLocalSymbols -march=compatibility"
  cd "$WT"; rm -f native-spike/target/libarcadedb.so
  NEED_GB=13 JOB_MEM_GB=14 $QB taskset -c 12-15 ./mvnw -B --no-transfer-progress -f native-spike/pom.xml -DskipTests -Darcadedb.version=26.10.2 -Dgraalvm.version=25.4.4.1.1 -Dnative.opt=-O2 package > "$OUT/build.log" 2>&1
  rc=$?
  if [ $rc = 0 ]; then cp native-spike/target/libarcadedb.so "$OUT/"; unzip -p "$HOME/.m2/repository/io/github/jbellis/jvector/4.0.2/jvector-4.0.2.jar" META-INF/versions/22/libjvector-x86_64.so > "$OUT/libjvector-x86_64.so"; sha256sum "$OUT"/*.so > "$OUT/sha256.txt"; fi
  echo "hw-$tag rc=$rc $(grep -a 'Finished generating' "$OUT/build.log") $(grep -a -c 'GraalError' "$OUT/build.log") GraalError lines; jvector jar: $(grep -a -o 'jvector-4.0.2[-a-z]*\.jar' "$OUT/build.log" | sort -u | tr '\n' ' ')" > "$OUT/build.done"
}
run a wt-native-hwa
run b wt-native-hwb
