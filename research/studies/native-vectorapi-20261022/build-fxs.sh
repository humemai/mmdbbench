#!/usr/bin/env bash
# fx-s (2026-10-22): scalar image with the distance path force-inlined. -H:-VectorAPISupport, NO NativeVectorUtilSupport reflection entry (MemorySegmentVectorFloat should be unreachable),
# -march=compatibility, -H:-DeleteLocalSymbols, CE 25.4.4.1.1 -O2, engine 26.10.2. native-image.properties in worktree ~/build-scratch/wt-native-fxs:
# -H:PriorityForceInline=<comma list of fully qualified Class.method filters> for ArrayVectorFloat.length/.get, VectorUtil.squareL2Distance, DefaultVectorUtilSupport.squareDistance/.squareDistanceUnrolled.
# Waits for fx-c/build.done; quiet_build NEED_GB=13 JOB_MEM_GB=14; not started after 01:30 KST. Marker ~/build-scratch/native-lib/fx-s/build.done (rc, GraalErrors, PriorityForceInline log lines,
# and how many symbols of MemorySegmentVectorFloat / NativeVectorUtilSupport / FfmKernels remain in the image: reachability proxy, from nm since local symbols are kept).
set -u
G=$HOME/build-scratch/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1
QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
export JAVA_HOME=$G PATH=$G/bin:$PATH
while [ ! -f $HOME/build-scratch/native-lib/fx-c/build.done ]; do sleep 20; done
WT=$HOME/build-scratch/wt-native-fxs; OUT=$HOME/build-scratch/native-lib/fx-s; mkdir -p "$OUT"; rm -f "$OUT/build.done" "$OUT/libarcadedb.so"
h=$(date +%H%M); if [ "$h" -ge 0130 ] && [ "$h" -lt 0900 ]; then echo "fx-s not started: after 01:30 KST ($h)" > "$OUT/build.done"; exit 0; fi
export NATIVE_IMAGE_OPTIONS="-J-Dfastops.mode=1 -J-Xmx12g -H:-VectorAPISupport -H:-DeleteLocalSymbols -march=compatibility"
cd "$WT"; rm -f native-spike/target/libarcadedb.so
NEED_GB=13 JOB_MEM_GB=14 $QB taskset -c 12-15 ./mvnw -B --no-transfer-progress -f native-spike/pom.xml -DskipTests -Darcadedb.version=26.10.2 -Dgraalvm.version=25.4.4.1.1 -Dnative.opt=-O2 package > "$OUT/build.log" 2>&1
rc=$?
if [ $rc = 0 ]; then cp native-spike/target/libarcadedb.so "$OUT/"; unzip -p "$HOME/.m2/repository/io/github/jbellis/jvector/4.0.2/jvector-4.0.2.jar" META-INF/versions/22/libjvector-x86_64.so > "$OUT/libjvector-x86_64.so"; sha256sum "$OUT"/*.so > "$OUT/sha256.txt"
  nm -C "$OUT/libarcadedb.so" 2>/dev/null | grep -a -E "MemorySegmentVectorFloat|NativeVectorUtilSupport|FfmKernels|ArrayVectorFloat" | sed 's/^[0-9a-f]* . //' | sort > "$OUT/symbols-jvector.txt"; fi
grep -a -i -n -E "PriorityForceInline|GraalError" "$OUT/build.log" | cut -c1-400 > "$OUT/fallbacks.txt"
echo "fx-s rc=$rc $(grep -a 'Finished generating' "$OUT/build.log"); $(grep -a -c 'GraalError' "$OUT/build.log") GraalError lines; PriorityForceInline in log: $(grep -a -c 'PriorityForceInline' "$OUT/build.log") lines; image symbols: MemorySegmentVectorFloat $(grep -c MemorySegmentVectorFloat "$OUT/symbols-jvector.txt" 2>/dev/null) NativeVectorUtilSupport $(grep -c NativeVectorUtilSupport "$OUT/symbols-jvector.txt" 2>/dev/null) FfmKernels $(grep -c FfmKernels "$OUT/symbols-jvector.txt" 2>/dev/null) ArrayVectorFloat $(grep -c ArrayVectorFloat "$OUT/symbols-jvector.txt" 2>/dev/null)" > "$OUT/build.done"
