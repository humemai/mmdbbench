#!/usr/bin/env bash
# Runs INSIDE the manylinux_2_28 container (root, /work = $B). Called by 02-build-graalvm.sh. Builds GraalVM CE (native-image + Truffle SVM macro) with mx from the
# pinned oracle/graal checkout, copies the home to /work/graalvm, then smoke-tests that Vector API code compiles (the #14751 crash) before the 30+ minute wait of
# 03 is spent. Every step fails loudly (set -e); the first failing command ends the container.
set -euo pipefail
W=/work
export HOME=$W/home MX_CACHE_DIR=$W/home/mx-cache JAVA_HOME=$W/jdk/home MX_PYTHON=/opt/python/cp312-cp312/bin/python PATH=$W/src/mx:$PATH
mkdir -p "$HOME" "$W/record" "$W/logs"
git config --global --add safe.directory '*'   # root in the container, sources owned by the host user: mx asks git about the suites
ldd --version | sed -n 1p; gcc --version | sed -n 1p; make --version | sed -n 1p; ld --version | sed -n 1p; nproc; free -g | sed -n 2p
# gcc-c++ / libstdc++-devel (2026-10-31): graal master builds the LLVM toolchain test (org.graalvm.toolchain.test), which links -lstdc++
if ! rpm -q zlib-devel unzip which gcc-c++ libstdc++-devel > /dev/null; then dnf install -y --disablerepo="epel*" --disablerepo="powertools" --setopt=install_weak_deps=False zlib-devel unzip which gcc-c++ libstdc++-devel > /dev/null; fi
"$JAVA_HOME/bin/java" -version 2>&1 | head -3
cd "$W/src/graal"
[ "$(git rev-parse HEAD)" = "$(sed -n 's/^GRAAL_SHA=\([0-9a-f]*\).*/\1/p' "/w/common.sh")" ]
mx version
echo "=== [$(date -Is)] mx build ($COMPONENTS)"
mx --primary-suite=substratevm --components=$COMPONENTS build 2>&1 | tee "$W/logs/02-mx-build.log" | tail -n 40
[ "${PIPESTATUS[0]}" = 0 ]
GH=$(mx --primary-suite=substratevm --components=$COMPONENTS graalvm-home 2> /dev/null | tail -n 1)
[ -x "$GH/bin/native-image" ] || { echo "no native-image in $GH" >&2; exit 4; }
echo "$GH" > "$W/record/graalvm-home-mxbuild.txt"
echo "=== [$(date -Is)] copy home -> /work/graalvm (symlinks kept; every one must resolve inside the copy)"
rm -rf "$W/graalvm"
# cp -a, not -aL (2026-10-31): graal master's bin/native-image is a link to ../lib/svm/bin/native-image, a bash launcher that finds java by a
# relative path; a dereferenced copy put it in bin/ and the path left the home (rc 127). The check below keeps the copy relocatable.
cp -a "$GH" "$W/graalvm"
G2=$W/graalvm
while IFS= read -r l; do case "$(readlink -f "$l")" in "$G2"/*) ;; *) echo "symlink $l points outside the copy" >&2; exit 4;; esac; done < <(find "$G2" -type l)
cp "$G2/release" "$W/record/graalvm-release.txt"
"$G2/bin/native-image" --version | tee "$W/record/native-image-version.txt"
grep -q 'GraalVM CE' "$W/record/native-image-version.txt" || { echo "native-image --version does not say GraalVM CE" >&2; exit 5; }
grep -qi 'oracle graalvm' "$W/record/native-image-version.txt" && { echo "Oracle GraalVM in the version string: licence rule" >&2; exit 5; }
[ -d "$G2/lib/static" ] || { echo "no lib/static in the home: static JDK libs missing (labsjdk static-libs)" >&2; exit 5; }
ls "$G2/lib/static/linux-amd64/glibc" | head -20
find "$G2" -name 'libz.a' | head -2
# the option exists in this builder, default on; recorded as evidence for the A/B (05 reads this file)
"$G2/bin/native-image" --expert-options-all 2>&1 | grep -n -B1 -A2 'VectorAPISupport' | tee "$W/record/builder-options-vectorapi.txt"
grep -q 'VectorAPISupport' "$W/record/builder-options-vectorapi.txt" || { echo "this builder has no VectorAPISupport option" >&2; exit 6; }
# the glibc floor of the builder itself: it must run in this container (it just did) and be linked against <= 2.28
for f in "$G2/bin/native-image" "$G2/lib/svm/bin/"*; do [ -f "$f" ] && [ -x "$f" ] && objdump -T "$f" 2> /dev/null | grep -Eo 'GLIBC_[0-9]+\.[0-9]+' | sort -uV | tail -n 1 | sed "s|^|$(basename "$f"): |" || true; done | tee "$W/record/builder-glibc.txt"
echo "=== [$(date -Is)] smoke 1: the #14751 reproducer (jvector 4.0.2 through VectorUtil, three providers), default VectorAPISupport"
S=$W/smoke; rm -rf "$S"; mkdir -p "$S/META/META-INF/native-image/repro" "$S/classes" && cd "$S"
cat > META/META-INF/native-image/repro/reachability-metadata.json <<'JEOF'
{
  "reflection": [
    { "type": "io.github.jbellis.jvector.vector.NativeVectorUtilSupport", "allPublicMethods": true }
  ]
}
JEOF
cat > JvAll.java <<'JEOF'
// from oracle/graal#14751 (our reproducer): jvector 4.0.2 through VectorUtil, the provider chosen at run time (args[0]: default | panama | native)
import io.github.jbellis.jvector.vector.VectorUtil;
import io.github.jbellis.jvector.vector.VectorizationProvider;
import io.github.jbellis.jvector.vector.types.VectorFloat;
import io.github.jbellis.jvector.vector.types.VectorTypeSupport;

public class JvAll {
  public static void main(String[] args) {
    if (args.length > 0) System.setProperty("jvector.vectorization_provider", args[0]);
    VectorizationProvider vp = VectorizationProvider.getInstance();
    VectorTypeSupport vts = vp.getVectorTypeSupport();
    int n = args.length > 1 ? Integer.parseInt(args[1]) : 128;
    float[] a = new float[n], b = new float[n];
    for (int i = 0; i < n; i++) { a[i] = i; b[i] = n - i; }
    VectorFloat<?> va = vts.createFloatVector(a), vb = vts.createFloatVector(b);
    System.out.println("provider=" + vp.getClass().getName() + " dot=" + VectorUtil.dotProduct(va, vb)
        + " l2=" + VectorUtil.squareL2Distance(va, vb) + " cos=" + VectorUtil.cosine(va, vb));
  }
}
JEOF
J=$W/jvall-jars; CP=META:$J/jvector-4.0.2.jar:$J/agrona-1.20.0.jar:$J/commons-math3-3.6.1.jar:$J/snakeyaml-2.4.jar
"$G2/bin/javac" --release 25 --add-modules jdk.incubator.vector -cp "$CP" -d classes JvAll.java
# exactly the repro's command (no -H:-VectorAPISupport); a GraalError "SIMD nodes in ConnectedComponent" here means #14786 did not fix this case
"$G2/bin/native-image" -O2 --no-fallback --add-modules=jdk.incubator.vector -J-Xmx12g -cp "classes:$CP" JvAll jvall > "$W/logs/02-jvall-build.log" 2>&1 ||
  { echo "JvAll (the #14751 reproducer) FAILED to build with this GraalVM:" >&2; grep -a -m5 -E 'GraalError|failed guarantee|Error' "$W/logs/02-jvall-build.log" >&2; tail -n 30 "$W/logs/02-jvall-build.log" >&2; exit 7; }
for p in default panama; do
  ./jvall "$p" | tee "$W/record/jvall-$p.txt"
  grep -q 'dot=349504.0 l2=' "$W/record/jvall-$p.txt" || { echo "JvAll provider $p printed a wrong dot product (expected 349504.0)" >&2; exit 8; }
done
grep -q 'PanamaVectorizationProvider' "$W/record/jvall-panama.txt" || { echo "JvAll panama arm did not use PanamaVectorizationProvider" >&2; exit 8; }
set +e; ./jvall native > "$W/record/jvall-native.txt" 2>&1; echo "jvall native rc=$? (informational: needs libjvector next to the binary)" | tee -a "$W/record/jvall-native.txt"; set -e
[ "$(grep -a -c -- "-H:-VectorAPISupport" "$W/logs/02-jvall-build.log" || true)" = 0 ]
echo "smoke done"
echo "graalvm done: $(cat "$W/record/native-image-version.txt" | sed -n 1p)"
echo "=== [$(date -Is)] smoke 2: JvAll again with -march=compatibility (the mode of the shipped wheel) and -march=x86-64-v3 explicitly"
for m in compatibility x86-64-v3; do
  "$G2/bin/native-image" -O2 --no-fallback --add-modules=jdk.incubator.vector -march=$m -J-Xmx12g -cp "classes:$CP" JvAll "jvall-$m" > "$W/logs/02-jvall-$m-build.log" 2>&1 ||
    { echo "JvAll with -march=$m FAILED to build:" >&2; grep -a -m5 -E 'GraalError|failed guarantee|Error' "$W/logs/02-jvall-$m-build.log" >&2; tail -n 30 "$W/logs/02-jvall-$m-build.log" >&2; exit 7; }
  "./jvall-$m" panama | tee "$W/record/jvall-panama-$m.txt"
  grep -q 'dot=349504.0 l2=' "$W/record/jvall-panama-$m.txt" || { echo "JvAll panama arm at -march=$m printed a wrong dot product" >&2; exit 8; }
done
echo "smoke 2 done"
