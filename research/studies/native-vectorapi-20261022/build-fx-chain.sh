#!/usr/bin/env bash
# Vector API ON images with the force-inline workaround for oracle/graal#14751 (maintainer lead 2026-10-22): no -H:-VectorAPISupport, -H:+EnableFallbackCompilation as safety net,
# NativeVectorUtilSupport reflection entry removed (Panama provider), native-image.properties in the app's META-INF/native-image/org.humemai/arcadedb-native-lib/ with
# Args = -H:PriorityForceInline=io.github.jbellis.jvector.vector.PanamaVectorUtilSupport.fromVectorFloat (CE 25.4 has no -H:AlwaysInline; PriorityForceInline is the MethodFilter-based force-inline).
# Recipe otherwise = build-hw-chain.sh (CE 25.4.4.1.1, -O2, fastops.mode 1, engine 26.10.2, -H:-DeleteLocalSymbols). Worktrees (detached at c095d3e795 + the entry removal + properties file):
# wt-native-fxi (-march=x86-64-v3), wt-native-fxc (-march=compatibility). Waits for hw-b/build.done; each job through quiet_build NEED_GB=13 JOB_MEM_GB=14; no job STARTS after 01:30 KST.
# Markers: ~/build-scratch/native-lib/fx-{i,c}/build.done (also reports whether dotProductPreferred still fell back and whether the properties Args show in the log).
set -u
G=$HOME/build-scratch/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1
QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
export JAVA_HOME=$G PATH=$G/bin:$PATH
while [ ! -f $HOME/build-scratch/native-lib/hw-b/build.done ]; do sleep 20; done
run() { # tag worktree march
  tag=$1 WT=$HOME/build-scratch/$2 march=$3; OUT=$HOME/build-scratch/native-lib/fx-$tag; mkdir -p "$OUT"; rm -f "$OUT/build.done" "$OUT/libarcadedb.so"
  h=$(date +%H%M); if [ "$h" -ge 0130 ] && [ "$h" -lt 0900 ]; then echo "fx-$tag not started: after 01:30 KST ($h)" > "$OUT/build.done"; return; fi
  export NATIVE_IMAGE_OPTIONS="-J-Dfastops.mode=1 -J-Xmx12g -H:-DeleteLocalSymbols -H:+EnableFallbackCompilation -march=$march"
  cd "$WT"; rm -f native-spike/target/libarcadedb.so
  NEED_GB=13 JOB_MEM_GB=14 $QB taskset -c 12-15 ./mvnw -B --no-transfer-progress -f native-spike/pom.xml -DskipTests -Darcadedb.version=26.10.2 -Dgraalvm.version=25.4.4.1.1 -Dnative.opt=-O2 package > "$OUT/build.log" 2>&1
  rc=$?
  if [ $rc = 0 ]; then cp native-spike/target/libarcadedb.so "$OUT/"; unzip -p "$HOME/.m2/repository/io/github/jbellis/jvector/4.0.2/jvector-4.0.2.jar" META-INF/versions/22/libjvector-x86_64.so > "$OUT/libjvector-x86_64.so"; sha256sum "$OUT"/*.so > "$OUT/sha256.txt"; fi
  grep -a -i -n -E "fallback|PriorityForceInline|GraalError" "$OUT/build.log" | cut -c1-300 > "$OUT/fallbacks.txt"
  echo "fx-$tag march=$march rc=$rc $(grep -a 'Finished generating' "$OUT/build.log"); $(grep -a -c 'GraalError' "$OUT/build.log") GraalError lines; $(grep -a -c 'retrying in fallback mode' "$OUT/build.log") 'retrying in fallback mode' lines; PriorityForceInline in log: $(grep -a -c 'PriorityForceInline' "$OUT/build.log") lines" > "$OUT/build.done"
}
run i wt-native-fxi x86-64-v3
run c wt-native-fxc compatibility
