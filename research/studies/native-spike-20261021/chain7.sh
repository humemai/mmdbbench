#!/usr/bin/env bash
# phase 7 chain, unattended: same-session table on img1 + toggles + GC + gdb profile, then the extra image builds (build-time provider, forced inlining, MemorySegment probe) and their runs.
cd "$(dirname "$0")"
B=$HOME/build-scratch/native-lib; P=$B/p7perf; OLD=$B/p5/p6bin/libarcadedb.so; I1=$P/img1/libarcadedb.so
PH=$HOME/build-scratch/wt-native-perf/native-spike/scripts/phase7-build.sh
G=$HOME/build-scratch/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1
step() { echo "[$(date +%T)] $*"; }
step jpype-a;  ./vc7.sh jpype-a jpype -
step old-a;    ./vc7.sh old-a native $OLD
step jpype-b;  ./vc7.sh jpype-b jpype -
step img1-a;   ./vc7.sh img1-a native $I1
step img1-b;   ./vc7.sh img1-b native $I1
step img1-nolazy; ./vc7.sh img1-nolazy native $I1 ARCADEDB_NATIVE_LAZY_CMD=0
step img1-nobin;  ./vc7.sh img1-nobin native $I1 ARCADEDB_NATIVE_BIN_REPLY=0
step img1-bulk;   ./vc7.sh img1-bulk native $I1 VC_LOAD=bulk
step jpype-bulk;  ./vc7.sh jpype-bulk jpype - VC_LOAD=bulk VC_TOLIST=1
step img1-gc-print; ./vc7.sh img1-gc-print native $I1 "ARCADEDB_NATIVE_ISOLATE_ARGS=-XX:+PrintGC"
step img1-gc-xmn;   ./vc7.sh img1-gc-xmn native $I1 "ARCADEDB_NATIVE_ISOLATE_ARGS=-Xmn1g"
step img1-gc-xmn4g; ./vc7.sh img1-gc-xmn4g native $I1 "ARCADEDB_NATIVE_ISOLATE_ARGS=-Xmn4g -Xmx12g"
step gdb-profile
rm -f /tmp/vc7.pid; ./gdbprof7.sh /tmp/vc7.pid gdb-prof-img1.txt 45 40 &
./vc7.sh img1-prof native $I1 VC_PTRACE=1 VC_PIDFILE=/tmp/vc7.pid; wait
python3 gdbagg7.py gdb-prof-img1.txt > gdb-prof-img1.agg.txt 2>&1
step build-img2 ; $PH img2 -J-Djvector.vectorization_provider=default --initialize-at-build-time=io.github.jbellis.jvector.vector.VectorizationProvider,io.github.jbellis.jvector.vector.VectorizationProvider\$Holder,io.github.jbellis.jvector.vector.VectorUtil,io.github.jbellis.jvector.vector.DefaultVectorizationProvider,io.github.jbellis.jvector.vector.DefaultVectorUtilSupport,io.github.jbellis.jvector.vector.ArrayVectorProvider,io.github.jbellis.jvector.vector.ArrayVectorFloat,io.github.jbellis.jvector.vector.ArrayByteSequence,io.github.jbellis.jvector.vector.VectorSimilarityFunction
step build-img3 ; $PH img3 "-H:PriorityForceInline=io.github.jbellis.jvector.vector.VectorUtil.squareL2Distance,io.github.jbellis.jvector.vector.VectorSimilarityFunction*.compare,io.github.jbellis.jvector.graph.similarity.DefaultSearchScoreProvider*.similarityTo,io.github.jbellis.jvector.vector.NativeVectorUtilSupport.squareDistance,io.github.jbellis.jvector.vector.cnative.FastOps.call,io.github.jbellis.jvector.vector.MemorySegmentVectorFloat.get"
step build-msprobe
export JAVA_HOME=$G PATH=$G/bin:$PATH; mkdir -p $P/ms; $G/bin/javac --release 25 -d $P/ms/classes ms-probe/MsProbe.java
QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
NEED_GB=8 $QB taskset -c 12-15 native-image -O2 --no-fallback --enable-native-access=ALL-UNNAMED -J-Xmx6g -cp $P/ms/classes MsProbe $P/ms/MsProbe > $P/ms/build.log 2>&1
taskset -c 12,13 $P/ms/MsProbe > vector-p7-msprobe.log 2>&1; cat vector-p7-msprobe.log
for t in img2 img3; do step run-$t-a; ./vc7.sh $t-a native $P/$t/libarcadedb.so; done
step run-img2-b; ./vc7.sh img2-b native $P/img2/libarcadedb.so
step run-img3-b; ./vc7.sh img3-b native $P/img3/libarcadedb.so
echo CHAIN7_DONE
