#!/usr/bin/env bash
# REMOVE WHEN: the native-opt-ab-laptop study is finished. build_arm.sh ARM (B | C | D | Z): build the arm's native image with the recipe of the shipped dev1 image (native-spike/scripts/preview-build.sh at the wheel's SOURCE_COMMIT: GraalVM CE 25.4.4.1.1,
# -J-Dfastops.mode=1, -H:-VectorAPISupport, engine 26.10.2 from Maven Central, Serial GC) with ONLY `-Dnative.opt` and `-march` changed (env.sh arm_flags). Then smoke-test the image through the Python tree (opt_ab.py warm at toy sizes: loads the
# image, SQL lookup, group-by, openCypher two-hop, mixed threads, mapped-library check). Run it ONLY through tools/quiet_build.sh (start_stage1.sh does): NEED_GB=13 JOB_MEM_GB=14 HEAVY_CPUS=8-15.
# Output in $IMG/<ARM>/: libarcadedb.so, libjvector-x86_64.so, build.log, info.txt (key=value: build_s, size_bytes, sha256, opt_level, target_machine, smoke), build.done (last line, rc 0 only), NOOP when the build log's
# `optimization level:` is not the requested one (README rule N: CE then treats -O3 as -O2 and the arm is dropped). Exit 0 = image built and smoke ok (or NOOP), 1 = failed (the first lines of the log say why).
set -eu
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; ARM=$1
read -r NOPT MARCH <<< "$(arm_flags "$ARM")"; OUT=$IMG/$ARM; mkdir -p "$OUT"
rm -f "$OUT"/libarcadedb.so "$OUT"/libjvector-x86_64.so "$OUT"/build.done "$OUT"/NOOP "$OUT"/info.txt
if [ ! -d "$WT/native-spike" ]; then git -C "$HOME/build-scratch/wt-native-preview" worktree add --detach "$WT" "$SOURCE_COMMIT" || exit 1; fi
[ "$(git -C "$WT" rev-parse HEAD)" = "$SOURCE_COMMIT" ] || { echo "worktree $WT is not at $SOURCE_COMMIT: stop"; exit 1; }
export JAVA_HOME=$G PATH=$G/bin:$PATH
export NATIVE_IMAGE_OPTIONS="-J-Dfastops.mode=1 -J-Xmx12g -H:-VectorAPISupport -march=$MARCH"
cd "$WT"; rm -f native-spike/target/libarcadedb.so; s=$SECONDS
./mvnw -B --no-transfer-progress -f native-spike/pom.xml -DskipTests -Darcadedb.version=26.10.2 -Dgraalvm.version=25.4.4.1.1 -Dnative.opt="$NOPT" package > "$OUT/build.log" 2>&1 || { echo "arm $ARM: mvn failed (rc $?), see $OUT/build.log"; exit 1; }
bs=$((SECONDS - s)); grep -a -q "Finished generating 'libarcadedb'" "$OUT/build.log" || { echo "arm $ARM: no 'Finished generating' in $OUT/build.log"; exit 1; }
cp native-spike/target/libarcadedb.so "$OUT/"
JV=$HOME/.m2/repository/io/github/jbellis/jvector/4.0.2/jvector-4.0.2.jar
unzip -p "$JV" "$(unzip -l "$JV" | awk '/libjvector-x86_64.so/{print $4}' | head -1)" > "$OUT/libjvector-x86_64.so"
[ "$(sha256sum "$OUT/libjvector-x86_64.so" | cut -d' ' -f1)" = "$SHIPPED_JV_SHA" ] || { echo "arm $ARM: libjvector differs from the shipped one: stop"; exit 1; }
lvl=$(sed -n 's/.*optimization level: \([0-9a-z]*\), target machine: \(.*\)$/\1 \2/p' "$OUT/build.log" | head -1); level=${lvl%% *}; machine=${lvl#* }
[ "$machine" = "$MARCH" ] || { echo "arm $ARM: build log says target machine '$machine', wanted '$MARCH': stop"; exit 1; }
{ echo "arm=$ARM"; echo "flags=$NOPT -march=$MARCH"; echo "build_s=$bs"; echo "size_bytes=$(stat -c %s "$OUT/libarcadedb.so")"; echo "sha256=$(sha256sum "$OUT/libarcadedb.so" | cut -d' ' -f1)"
  echo "opt_level=$level"; echo "target_machine=$machine"; echo "native_image_options=$(grep -a -m1 'Picked up NATIVE_IMAGE_OPTIONS' "$OUT/build.log")"; echo "resources=$(grep -a -m1 -E 'GB of memory|of memory' "$OUT/build.log")"; } > "$OUT/info.txt"
if [ "$level" != "${NOPT#-O}" ]; then echo "$level" > "$OUT/NOOP"; echo "arm $ARM: asked $NOPT, the build log says optimization level $level: NOOP marker written (README rule N)"; fi
# smoke: the image loads through the wheel's Python tree and answers (toy sizes, off the timed cores)
SM=$(env -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB="$OUT/libarcadedb.so" ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$TREE" BENCH_WORK="$WORK/smoke-$ARM" \
  WARM_N=20000 WARM_NV=2000 WARM_NE=10000 WARM_LOOK=300 WARM_STARTS=40 WARM_PASSES=2 WARM_WARMUPS=1 WARM_MIX_OPS=300 \
  uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python "$PROG" warm "$ARM" 2>&1 < /dev/null | grep -a -E "^(CHECK|Traceback)|lib_ok=|Error" || true)
echo "smoke=$(echo "$SM" | tr '\n' ' ')" >> "$OUT/info.txt"
echo "$SM" | grep -a -q "^CHECK ok warm" || { echo "arm $ARM: smoke failed: $SM"; exit 1; }
echo "arm $ARM done: $(grep -a 'Finished generating' "$OUT/build.log"); level $level, machine $machine, build_s $bs, size $(stat -c %s "$OUT/libarcadedb.so")" | tee "$OUT/build.done"
