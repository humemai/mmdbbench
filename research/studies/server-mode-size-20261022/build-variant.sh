#!/usr/bin/env bash
# build-variant.sh VARIANT (with|without): phase7-build.sh's image build (same GraalVM, -O2, same options) from the worktree
# ~/build-scratch/wt-server-size-VARIANT,. Queued through quiet_build.sh (memory gate NEED_GB=14, cores 12-15).
set -u
V=$1
WT=$HOME/build-scratch/wt-server-size-$V
G=${GRAALVM_HOME_P5:-$HOME/build-scratch/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1}
QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
OUT=$HOME/build-scratch/native-lib/server-size; mkdir -p "$OUT/$V"
export JAVA_HOME=$G PATH=$G/bin:$PATH
export NATIVE_IMAGE_OPTIONS="-J-Dfastops.mode=1 -J-Xmx12g -H:-DeleteLocalSymbols -H:-VectorAPISupport"
cd "$WT"
NEED_GB=14 $QB taskset -c 12-15 ./mvnw -B --no-transfer-progress -f native-spike/pom.xml -DskipTests -Dgraalvm.version=25.4.4.1.1 -Dnative.opt=-O2 package > "$OUT/build-$V.log" 2>&1
rc=$?
cp native-spike/target/libarcadedb.so "$OUT/$V/" 2>/dev/null; cp "$HOME/build-scratch/native-lib/dir6/libjvector-x86_64.so" "$OUT/$V/"
echo "$V rc=$rc $(grep -a 'Finished generating' "$OUT/build-$V.log")" > "$OUT/build-$V.done"
