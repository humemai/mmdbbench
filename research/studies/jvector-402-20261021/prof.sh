#!/usr/bin/env bash
# REMOVE WHEN: the jvector 4.0.2 bump to ArcadeDB is decided (PR opened or dropped).
# prof.sh: UNTIMED async-profiler (itimer, 1 ms) of JvBuild on ArcadeDB 7691ae7571 libs, jvector 4.0.2 default (Highway) vs 4.0.2 native off. Explains, claims no times.
# Env: N=50000 DIM_SET=sift (JvBuild, 128-d). Output: prof/<arm>.collapsed, prof/<arm>.txt. docker cpuset 12,13, nice 10, 2g heap, -m 3g.
H=$(cd "$(dirname "$0")" && pwd); N=${N:-50000}; AP=$(echo ~/build-scratch/asprof-dl/x/*/lib/libasyncProfiler.so); O=$H/prof; mkdir -p "$O" ~/build-scratch/jv402-prof
LIB=$HOME/build-scratch/jars-7691-jv402/arcadedb-lib
for arm in ${ARMS:-u402 u402off}; do
  opt=""; [ $arm = u402off ] && opt="-Djvector.enable_native_vectorization=false"
  W=$(mktemp -d ~/build-scratch/jv402-prof/XXXX)
  docker run --rm --name jv402prof-$arm --cpuset-cpus 12,13 -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$W:/d" -v $LIB:/al:ro -v "$H:/src:ro" -v "$O:/o" -v "$AP:/ap/libasyncProfiler.so:ro" \
    -v $HOME/bench-data/dense1m:/data/dense1m:ro eclipse-temurin:25-jdk nice -n 10 java -Xmx2g -XX:+UseCompactObjectHeaders -XX:+UnlockDiagnosticVMOptions -XX:+DebugNonSafepoints $opt \
    -agentpath:/ap/libasyncProfiler.so=start,event=itimer,interval=1ms,collapsed,file=/o/$arm.collapsed \
    --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/al/*' /src/JvBuild.java /d/db NONE $N 2>&1 | grep -a -E "^RESULT|Exception|rror|Highway|Native|Profiling" > $O/$arm.txt
  rm -rf "${W:?}"
done
echo PROFDONE > $O/PROFDONE
