#!/usr/bin/env bash
# REMOVE WHEN: datastax/jvector#771 is closed and the figures of this study are posted there (or the reply is dropped).
# jv771-main: pin the kit. Everything lands in ~/build-scratch/jv771: a clone of datastax/jvector at COMMIT_MAIN, the jar of main built
# from it WITH ITS OWN libjvector-x86_64.so (GCC 13 on Ubuntu 24.04, the release compiler of 4.0.2), jvector 4.0.2 and the libraries from
# Maven Central, a Temurin 25 from the Adoptium release, the data files, and one class tree per jvector jar. Then writes config.env,
# artifacts.sha256, BUILD-INFO.txt and SHA256SUMS. Each step is skipped when its output exists (remove the output to redo it).
# It is a build: run it as
#   flock ~/build-scratch/heavy-N.lock flock -s -w 600 ~/build-scratch/laptop-timed.lock nice -n 19 taskset -c 12-15 bash pin.sh
# never while a timed study runs. The Maven build runs in docker on cpus 12-15, nice 19, 6 GB cap.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
W=$HOME/build-scratch/jv771
REPO_URL=https://github.com/datastax/jvector.git
COMMIT_MAIN=1d3995ba1b9ff4bab419270d5c801075c5469e9a
MVN_IMG=maven@sha256:93b8a14ea2f412782e4e842651273b4d903e35cc496284f178fbbe2d67d00976
JDK_RUNTIME=25.0.5+8-LTS
JDK_TGZ=OpenJDK25U-jdk_x64_linux_hotspot_25.0.5_8.tar.gz
JDK_URL=https://github.com/adoptium/temurin25-binaries/releases/download/jdk-25.0.5%2B8/$JDK_TGZ
CENTRAL=https://repo1.maven.org/maven2
NUMPY=2.5.5
SIFT_DIR=$HOME/build-scratch/pin138/data/dense
# the sizes of the study (a change is a new study)
N128=100000 Q128=10000 N768=30000 Q768=2000 NGT=1000
export PATH="$HOME/.local/bin:$PATH"
mkdir -p "$W/dist/deps" "$W/dl" "$W/m2"

# 1. source at the pinned commit
[ -d "$W/src/.git" ] || git clone -q "$REPO_URL" "$W/src"
git -C "$W/src" cat-file -e "$COMMIT_MAIN^{commit}" 2>/dev/null || git -C "$W/src" fetch -q origin
git -C "$W/src" checkout -q --detach "$COMMIT_MAIN"
[ "$(git -C "$W/src" rev-parse HEAD)" = "$COMMIT_MAIN" ] || { echo "src is not at $COMMIT_MAIN" >&2; exit 1; }
[ -z "$(git -C "$W/src" status --porcelain)" ] || { echo "$W/src has changes" >&2; exit 1; }

# 2. jars from Maven Central, each checked against the .sha1 published beside it
central() { # central DEST group/path artifact version
    local dest=$1 url="$CENTRAL/$2/$3/$4/$3-$4.jar" want
    [ -s "$dest" ] && return 0
    curl -fsS --retry 3 -o "$dest.part" "$url"
    want="$(curl -fsS --retry 3 "$url.sha1" | cut -c1-40)"
    [ "$(sha1sum <"$dest.part" | cut -c1-40)" = "$want" ] || { echo "sha1 of $url differs" >&2; exit 1; }
    mv "$dest.part" "$dest"
}
central "$W/dist/jvector-4.0.2.jar" io/github/jbellis jvector 4.0.2
D=$W/dist/deps
central "$D/agrona-1.20.0.jar" org/agrona agrona 1.20.0
central "$D/slf4j-api-2.0.16.jar" org/slf4j slf4j-api 2.0.16
central "$D/commons-math3-3.6.1.jar" org/apache/commons commons-math3 3.6.1
central "$D/jmh-core-1.37.jar" org/openjdk/jmh jmh-core 1.37
central "$D/jmh-generator-annprocess-1.37.jar" org/openjdk/jmh jmh-generator-annprocess 1.37
central "$D/jopt-simple-5.0.4.jar" net/sf/jopt-simple jopt-simple 5.0.4

# 3. the JDK that runs every arm, from the Adoptium release, checked against its published sum
if [ ! -x "$W/jdk25/bin/java" ]; then
    curl -fsSL --retry 3 -o "$W/dl/$JDK_TGZ" "$JDK_URL"
    curl -fsSL --retry 3 -o "$W/dl/$JDK_TGZ.sha256.txt" "$JDK_URL.sha256.txt"
    [ "$(sha256sum <"$W/dl/$JDK_TGZ" | cut -c1-64)" = "$(cut -c1-64 <"$W/dl/$JDK_TGZ.sha256.txt")" ] || { echo "the JDK tarball differs from its sum" >&2; exit 1; }
    rm -rf "$W/jdk25.part"
    mkdir "$W/jdk25.part"
    tar -xzf "$W/dl/$JDK_TGZ" -C "$W/jdk25.part" --strip-components=1
    mv "$W/jdk25.part" "$W/jdk25"
fi
grep -qF "JAVA_RUNTIME_VERSION=\"$JDK_RUNTIME\"" "$W/jdk25/release" || { echo "$W/jdk25 is not $JDK_RUNTIME" >&2; exit 1; }

# 4. main: Java and native library from the same checkout, in a container (the library by build_native_lib.sh, which Maven runs)
if [ ! -s "$W/dist/jvector-main.jar" ]; then
    cat >"$W/build-main.sh.new" <<'IN'
#!/usr/bin/env bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends g++ meson ninja-build git ca-certificates >/dev/null
{ grep PRETTY_NAME /etc/os-release; g++ --version | head -1; meson --version; ninja --version; dpkg-query -W g++-13 libstdc++-13-dev meson ninja-build; } >/out/toolchain.txt
run() { setpriv --reuid="$BUID" --regid="$BGID" --clear-groups env HOME=/tmp/h "$@"; }
mkdir -p /tmp/h && chown "$BUID:$BGID" /tmp/h
cd /src
run nice -n 19 mvn -B -ntp -Dmaven.repo.local=/m2 -DskipTests -pl jvector-base,jvector-twenty,jvector-native,jvector-multirelease -am clean package
run java -version 2>>/out/toolchain.txt
run mvn -version >>/out/toolchain.txt
chown "$BUID:$BGID" /out/toolchain.txt
IN
    mv "$W/build-main.sh.new" "$W/build-main.sh"
    rm -rf "$W/out-main"
    mkdir -p "$W/out-main"
    docker run --rm --name "jv771-build-$$" --cpuset-cpus 12-15 -m 6g --memory-swap 6g -e BUID="$(id -u)" -e BGID="$(id -g)" \
        -v "$W/src:/src" -v "$W/m2:/m2" -v "$W/out-main:/out" -v "$W/build-main.sh:/build-main.sh:ro" "$MVN_IMG" \
        nice -n 19 bash /build-main.sh >"$W/build-main.log" 2>&1 || { echo "BUILD FAILED" >&2; tail -40 "$W/build-main.log" >&2; exit 1; }
    jar="$(find "$W/src/jvector-multirelease/target" -maxdepth 1 -name 'jvector-*.jar' ! -name '*sources*' ! -name '*javadoc*')"
    [ "$(printf '%s\n' "$jar" | wc -l)" = 1 ] && [ -s "$jar" ] || { echo "not exactly one main jar: $jar" >&2; exit 1; }
    printf 'jar %s\n' "$(basename "$jar")" >>"$W/out-main/toolchain.txt"
    cp "$jar" "$W/dist/jvector-main.jar.part"
    mv "$W/dist/jvector-main.jar.part" "$W/dist/jvector-main.jar"
fi
[ -z "$(git -C "$W/src" status --porcelain)" ] || { echo "the build left changes in $W/src" >&2; git -C "$W/src" status --short >&2; exit 1; }

# the library each jar carries (exactly one entry for x86-64), and for main the proof that it is the one just built
libsum() { # libsum JAR: "ENTRY SHA256"
    local e
    e="$(unzip -Z1 "$1" | grep -E '(^|/)libjvector-x86_64\.so$')"
    [ "$(printf '%s\n' "$e" | wc -l)" = 1 ] || { echo "$1 holds several x86-64 libraries: $e" >&2; return 1; }
    printf '%s %s\n' "$e" "$(unzip -p "$1" "$e" | sha256sum | cut -c1-64)"
}
read -r ENTRY_MAIN SHA_MAIN <<<"$(libsum "$W/dist/jvector-main.jar")"
read -r ENTRY_402 SHA_402 <<<"$(libsum "$W/dist/jvector-4.0.2.jar")"
BUILT="$(sha256sum <"$W/src/jvector-native/target/meson-build/libjvector-x86_64.so" | cut -c1-64)"
[ "$SHA_MAIN" = "$BUILT" ] || { echo "the library in the main jar ($SHA_MAIN) is not the built one ($BUILT)" >&2; exit 1; }
[ "$SHA_MAIN" != "$SHA_402" ] || { echo "main and 4.0.2 carry the same library" >&2; exit 1; }
comment() { unzip -p "$1" "$2" | strings -n 8 | grep -m3 '^GCC: ' | tr '\n' ' '; }

# 5. data
if [ ! -s "$W/data/sizes" ] || [ "$(cat "$W/data/sizes")" != "$N128 $Q128 $N768 $Q768 $NGT numpy $NUMPY" ]; then
    rm -rf "$W/data"
    uv run --no-project --python 3.12 --with "numpy==$NUMPY" python -I -B "$HERE/prepare.py" "$SIFT_DIR/sift_train.npy" "$SIFT_DIR/sift_test.npy" \
        "$W/data" "$N128" "$Q128" "$N768" "$Q768" "$NGT"
    printf '%s %s %s %s %s numpy %s\n' "$N128" "$Q128" "$N768" "$Q768" "$NGT" "$NUMPY" >"$W/data/sizes"
fi

# 6. classes: JvBench, Prov and the JMH benchmark, compiled once against each jvector jar
deps="$(printf '%s:' "$D"/*.jar)"
for pair in main:jvector-main.jar 402:jvector-4.0.2.jar; do
    arm=${pair%%:*} jar=$W/dist/${pair#*:}
    rm -rf "$W/classes/$arm"
    mkdir -p "$W/classes/$arm"
    "$W/jdk25/bin/javac" -J-Xmx1g --release 25 --add-modules jdk.incubator.vector -proc:full --processor-path "$deps" -cp "$jar:$deps" \
        -d "$W/classes/$arm" "$HERE"/java/*.java >"$W/javac-$arm.log" 2>&1 || { cat "$W/javac-$arm.log" >&2; exit 1; }
    grep -q NativeDistanceBenchmark "$W/classes/$arm/META-INF/BenchmarkList" || { echo "no JMH benchmark list for $arm" >&2; exit 1; }
done

# 7. the pins
{
    printf 'jvector main %s (%s)\n' "$COMMIT_MAIN" "$(git -C "$W/src" log -1 --format='%ci %s')"
    printf 'upstream main at pin time %s\n' "$(git ls-remote "$REPO_URL" refs/heads/main | cut -c1-40)"
    printf 'build image %s\n' "$MVN_IMG"
    cat "$W/out-main/toolchain.txt"
    printf 'main library %s sha256 %s %s\n' "$ENTRY_MAIN" "$SHA_MAIN" "$(comment "$W/dist/jvector-main.jar" "$ENTRY_MAIN")"
    printf '4.0.2 library %s sha256 %s %s\n' "$ENTRY_402" "$SHA_402" "$(comment "$W/dist/jvector-4.0.2.jar" "$ENTRY_402")"
    printf 'oneDNN add-on not built (native.onednn=false; ASH only, no path of this study)\n'
    printf 'data source sift_train.npy %s\ndata source sift_test.npy %s\n' "$(sha256sum <"$SIFT_DIR/sift_train.npy" | cut -c1-64)" "$(sha256sum <"$SIFT_DIR/sift_test.npy" | cut -c1-64)"
    printf 'jdk %s from %s sha256 %s\n' "$JDK_RUNTIME" "$JDK_URL" "$(cut -c1-64 <"$W/dl/$JDK_TGZ.sha256.txt")"
} >"$HERE/BUILD-INFO.txt.new"
mv "$HERE/BUILD-INFO.txt.new" "$HERE/BUILD-INFO.txt"
(cd "$W" && { find dist classes data -type f; printf '%s\n' jdk25/release jdk25/bin/java jdk25/lib/server/libjvm.so jdk25/lib/modules; } |
    LC_ALL=C sort | xargs -d '\n' sha256sum) >"$HERE/artifacts.sha256.new"
mv "$HERE/artifacts.sha256.new" "$HERE/artifacts.sha256"
cat >"$HERE/config.env.new" <<CFG
# jv771-main: the pins of the study (README.md). Written by pin.sh, sourced by run_ab.sh (every line exported). A pin that changes is a new study.
JV_COMMIT_MAIN=$COMMIT_MAIN
JV_W=\$HOME/build-scratch/jv771
JV_RUNTIME=$JDK_RUNTIME
JV_JAR_MAIN=jvector-main.jar
JV_JAR_402=jvector-4.0.2.jar
JV_LIB_MAIN_SHA256=$SHA_MAIN
JV_LIB_402_SHA256=$SHA_402
JV_N128=$N128
JV_Q128=$Q128
JV_N768=$N768
JV_Q768=$Q768
JV_NGT=$NGT
# a run starts after a pause of JV_SETTLE_S seconds and then when the package is at most JV_GATE_C, after at most JV_GATE_MAX_S seconds
# in all; the wait is recorded
JV_SETTLE_S=20
JV_GATE_C=70
JV_GATE_MAX_S=120
# rounds 0..JV_ROUNDS (round 0 is dropped), then +2 up to JV_MAXR while a figure has fewer than JV_WANT clean pairs
JV_ROUNDS=10
JV_MAXR=14
JV_WANT=7
# no unit starts that is not expected to end within this many hours of one launch (nor within 10 minutes of the Worker's NIGHT_DEADLINE)
JV_DEADLINE_H=3.0
CFG
mv "$HERE/config.env.new" "$HERE/config.env"
(cd "$HERE" && sha256sum config.env BUILD-INFO.txt artifacts.sha256 run_ab.sh pin.sh study.py analyze.py ab.py lanes_idle.py prepare.py java/*.java >SHA256SUMS.new &&
    mv SHA256SUMS.new SHA256SUMS)
echo "pinned $COMMIT_MAIN"
cat "$HERE/config.env" "$HERE/BUILD-INFO.txt"
