#!/usr/bin/env bash
# REMOVE WHEN: the jvector native-call-overhead PR (JVECTOR-PR-DRAFT.md) is opened, merged or dropped.
# prof_head.sh: UNTIMED async-profiler run of the same workload as prof.sh (JvBuild NONE, 50k x 128-d SIFT, ArcadeDB 7691ae7571 libs, Highway default) with the patched jvector jar swapped in for jvector-4.0.2.jar.
# Output prof/uhead.collapsed (compare with prof/u402.collapsed.gz via prof_share.py). docker cpuset 12,13 (E-cores, like the "before" profile), nice 10, 2g heap. Explains, claims no times.
H=$(cd "$(dirname "$0")" && pwd); N=${N:-50000}; AP=$(echo ~/build-scratch/asprof-dl/x/*/lib/libasyncProfiler.so); O=$H/prof; mkdir -p "$O" ~/build-scratch/jv402-prof
LIB=$HOME/build-scratch/jv-head-lib; rm -rf "$LIB"; cp -r $HOME/build-scratch/jars-7691-jv402/arcadedb-lib "$LIB"; # patched jar = the 4.0.2 release jar with the changed classes of the head build overlaid (META-INF/versions/22/...); the native kernels are unchanged
python3 -I - "$HOME/build-scratch/jv402-dl/jvector-4.0.2.jar" "$LIB/jvector-4.0.2.jar" "${CLASSES:-$HOME/build-scratch/jvector-call-wt-head/jvector-native/target/classes}" <<'PY'
import sys, zipfile, os
src, dst, cls = sys.argv[1:]
over = {}
for n in os.listdir(cls + "/io/github/jbellis/jvector/vector"):
    if n.startswith(("MemorySegmentVectorFloat", "NativeVectorUtilSupport")): over["META-INF/versions/22/io/github/jbellis/jvector/vector/" + n] = open(f"{cls}/io/github/jbellis/jvector/vector/{n}", "rb").read()
with zipfile.ZipFile(src) as zi, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zo:
    for i in zi.infolist():
        zo.writestr(i, over.pop(i.filename, None) or zi.read(i.filename))
    for n, b in over.items(): zo.writestr(n, b)
print("overlaid", len(over), "new classes")
PY
arm=uhead; W=$(mktemp -d ~/build-scratch/jv402-prof/XXXX)
docker run --rm --name jv402prof-$arm --cpuset-cpus 12,13 -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$W:/d" -v $LIB:/al:ro -v "$H:/src:ro" -v "$O:/o" -v "$AP:/ap/libasyncProfiler.so:ro" \
  -v $HOME/bench-data/dense1m:/data/dense1m:ro eclipse-temurin:25-jdk nice -n 10 java -Xmx2g -XX:+UseCompactObjectHeaders -XX:+UnlockDiagnosticVMOptions -XX:+DebugNonSafepoints \
  -agentpath:/ap/libasyncProfiler.so=start,event=itimer,interval=1ms,collapsed,file=/o/$arm.collapsed \
  --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/al/*' /src/JvBuild.java /d/db NONE $N 2>&1 | grep -a -E "^RESULT|Exception|rror|Highway|Native|Profiling" > $O/$arm.txt
rm -rf "${W:?}"; echo PROFDONE > $O/PROFDONE-head
