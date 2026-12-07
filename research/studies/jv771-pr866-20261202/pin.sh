#!/usr/bin/env bash
# REMOVE WHEN: datastax/jvector#771 is closed and the figures of this study are posted there (or the reply is dropped).
# jv771-pr866: pin the kit. Everything lands in ~/build-scratch/jv771-pr866: a clone of datastax/jvector at the PR head (COMMIT_PR, whose
# parent is COMMIT_MAIN), the jar of the PR built from it WITH ITS OWN libjvector-x86_64.so (GCC 13 on Ubuntu 24.04, as for main in the first
# study), the main jar, the dependencies, the data and the JDK of the first study (jv771-main-20261201) copied byte for byte and checked against
# that kit's artifacts.sha256, and one class tree per jvector jar. Then writes config.env, artifacts.sha256, BUILD-INFO.txt and SHA256SUMS.
# Each step is skipped when its output exists (remove the output to redo it). It is a build: run it as
#   flock ~/build-scratch/heavy-N.lock flock -s -w 600 ~/build-scratch/laptop-timed.lock nice -n 19 taskset -c 12-15 bash pin.sh
# never while a timed study runs. The Maven build runs in docker on cpus 12-15, nice 19, 6 GB cap.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
W=$HOME/build-scratch/jv771-pr866
OLD_W=$HOME/build-scratch/jv771
OLD_KIT=$HOME/repos/humemai/mmdbbench/.notes/bench/repros/jv771-main-20261201
REPO_URL=https://github.com/datastax/jvector.git
PR=866
COMMIT_MAIN=1d3995ba1b9ff4bab419270d5c801075c5469e9a
COMMIT_PR=e0caa8daa79379cf50ec9f761492b6b5a9c151bf
SHA_MAIN_PIN=5178ed80c30997b2693587cb91cbe0eaf4e7654bd3a0d92783c325ef05dfad0e
MVN_IMG=maven@sha256:93b8a14ea2f412782e4e842651273b4d903e35cc496284f178fbbe2d67d00976
JDK_RUNTIME=25.0.5+8-LTS
# the sizes of the study (a change is a new study)
N128=100000 Q128=10000 N768=30000 Q768=2000 NGT=1000
export PATH="$HOME/.local/bin:$PATH"
mkdir -p "$W/dist" "$W/m2"

# 1. source: the PR head, checked to sit directly on COMMIT_MAIN
if [ ! -d "$W/src/.git" ]; then
    git clone -q "$OLD_W/src" "$W/src"
    git -C "$W/src" remote set-url origin "$REPO_URL"
fi
git -C "$W/src" cat-file -e "$COMMIT_PR^{commit}" 2>/dev/null || git -C "$W/src" fetch -q origin "refs/pull/$PR/head"
git -C "$W/src" checkout -q --detach "$COMMIT_PR"
[ "$(git -C "$W/src" rev-parse HEAD)" = "$COMMIT_PR" ] || { echo "src is not at $COMMIT_PR" >&2; exit 1; }
[ "$(git -C "$W/src" rev-parse HEAD^)" = "$COMMIT_MAIN" ] || { echo "$COMMIT_PR does not sit directly on $COMMIT_MAIN" >&2; exit 1; }
[ -z "$(git -C "$W/src" status --porcelain)" ] || { echo "$W/src has changes" >&2; exit 1; }

# 2. what the first study already pinned: main jar, dependencies, data, JDK; copied, then checked file by file against the first kit's sums
if [ ! -s "$W/.seeded" ]; then
    mkdir -p "$W/dist" "$W/data"
    cp -a "$OLD_W/dist/deps" "$W/dist/deps"
    cp -a "$OLD_W/dist/jvector-main.jar" "$W/dist/jvector-main.jar"
    cp -a "$OLD_W/data/." "$W/data/"
    rm -rf "$W/jdk25"
    cp -a "$OLD_W/jdk25" "$W/jdk25"
    mkdir -p "$W/dl"
    cp -a "$OLD_W/dl/." "$W/dl/"
    (cd "$W" && grep -E '  (dist/deps/|dist/jvector-main\.jar|data/|jdk25/)' "$OLD_KIT/artifacts.sha256" | sha256sum --quiet -c) || { echo "a seeded file differs from the first kit's sums" >&2; exit 1; }
    [ "$(cd "$W" && find dist/deps data -type f | wc -l)" = "$(grep -cE '  (dist/deps/|data/)' "$OLD_KIT/artifacts.sha256")" ] || { echo "seeded file count differs" >&2; exit 1; }
    date -Is >"$W/.seeded"
fi
D=$W/dist/deps
grep -qF "JAVA_RUNTIME_VERSION=\"$JDK_RUNTIME\"" "$W/jdk25/release" || { echo "$W/jdk25 is not $JDK_RUNTIME" >&2; exit 1; }

# 3. the PR: Java and native library from the same checkout, in a container (the library by build_native_lib.sh, which Maven runs)
if [ ! -s "$W/dist/jvector-pr$PR.jar" ]; then
    cat >"$W/build-pr.sh.new" <<'IN'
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
    bash -n "$W/build-pr.sh.new"
    mv "$W/build-pr.sh.new" "$W/build-pr.sh"
    rm -rf "$W/out-pr"
    mkdir -p "$W/out-pr"
    docker run --rm --name "jv771pr-build-$$" --cpuset-cpus 12-15 -m 6g --memory-swap 6g -e BUID="$(id -u)" -e BGID="$(id -g)" \
        -v "$W/src:/src" -v "$W/m2:/m2" -v "$W/out-pr:/out" -v "$W/build-pr.sh:/build-pr.sh:ro" "$MVN_IMG" \
        nice -n 19 bash /build-pr.sh >"$W/build-pr.log" 2>&1 || { echo "BUILD FAILED" >&2; tail -40 "$W/build-pr.log" >&2; exit 1; }
    jar="$(find "$W/src/jvector-multirelease/target" -maxdepth 1 -name 'jvector-*.jar' ! -name '*sources*' ! -name '*javadoc*')"
    [ "$(printf '%s\n' "$jar" | wc -l)" = 1 ] && [ -s "$jar" ] || { echo "not exactly one PR jar: $jar" >&2; exit 1; }
    printf 'jar %s\n' "$(basename "$jar")" >>"$W/out-pr/toolchain.txt"
    cp "$jar" "$W/dist/jvector-pr$PR.jar.part"
    mv "$W/dist/jvector-pr$PR.jar.part" "$W/dist/jvector-pr$PR.jar"
fi
[ -z "$(git -C "$W/src" status --porcelain)" ] || { echo "the build left changes in $W/src" >&2; git -C "$W/src" status --short >&2; exit 1; }

# the library each jar carries (exactly one entry for x86-64), and for the PR the proof that it is the one just built
libsum() { # libsum JAR: "ENTRY SHA256"
    local e
    e="$(unzip -Z1 "$1" | grep -E '(^|/)libjvector-x86_64\.so$')"
    [ "$(printf '%s\n' "$e" | wc -l)" = 1 ] || { echo "$1 holds several x86-64 libraries: $e" >&2; return 1; }
    printf '%s %s\n' "$e" "$(unzip -p "$1" "$e" | sha256sum | cut -c1-64)"
}
read -r ENTRY_MAIN SHA_MAIN <<<"$(libsum "$W/dist/jvector-main.jar")"
read -r ENTRY_PR SHA_PR <<<"$(libsum "$W/dist/jvector-pr$PR.jar")"
BUILT="$(sha256sum <"$W/src/jvector-native/target/meson-build/libjvector-x86_64.so" | cut -c1-64)"
[ "$SHA_MAIN" = "$SHA_MAIN_PIN" ] || { echo "the main library ($SHA_MAIN) is not the first study's ($SHA_MAIN_PIN)" >&2; exit 1; }
[ "$SHA_PR" = "$BUILT" ] || { echo "the library in the PR jar ($SHA_PR) is not the built one ($BUILT)" >&2; exit 1; }
[ "$SHA_MAIN" != "$SHA_PR" ] || { echo "main and the PR carry the same library" >&2; exit 1; }
comment() { unzip -p "$1" "$2" | strings -n 8 | grep -m3 '^GCC: ' | tr '\n' ' '; }

# 4. classes: JvBench, Prov and the JMH benchmark, compiled once against each jvector jar
deps="$(printf '%s:' "$D"/*.jar)"
for pair in main:jvector-main.jar pr:jvector-pr$PR.jar; do
    arm=${pair%%:*} jar=$W/dist/${pair#*:}
    rm -rf "$W/classes/$arm"
    mkdir -p "$W/classes/$arm"
    "$W/jdk25/bin/javac" -J-Xmx1g --release 25 --add-modules jdk.incubator.vector -proc:full --processor-path "$deps" -cp "$jar:$deps" \
        -d "$W/classes/$arm" "$HERE"/java/*.java >"$W/javac-$arm.log" 2>&1 || { cat "$W/javac-$arm.log" >&2; exit 1; }
    grep -q NativeDistanceBenchmark "$W/classes/$arm/META-INF/BenchmarkList" || { echo "no JMH benchmark list for $arm" >&2; exit 1; }
done

# 5. the pins
{
    printf 'jvector main %s (%s)\n' "$COMMIT_MAIN" "$(git -C "$W/src" log -1 --format='%ci %s' "$COMMIT_MAIN")"
    printf 'jvector PR %s head %s (%s), parent %s\n' "$PR" "$COMMIT_PR" "$(git -C "$W/src" log -1 --format='%ci %s' "$COMMIT_PR")" "$(git -C "$W/src" rev-parse "$COMMIT_PR^")"
    printf 'PR diff against main: %s\n' "$(git -C "$W/src" diff --shortstat "$COMMIT_MAIN" "$COMMIT_PR")"
    printf 'upstream PR head at pin time %s\n' "$(git ls-remote "$REPO_URL" "refs/pull/$PR/head" | cut -c1-40)"
    printf 'build image %s\n' "$MVN_IMG"
    cat "$W/out-pr/toolchain.txt"
    printf 'main library %s sha256 %s %s (jar reused byte for byte from the first study, sha256 %s)\n' "$ENTRY_MAIN" "$SHA_MAIN" "$(comment "$W/dist/jvector-main.jar" "$ENTRY_MAIN")" "$(sha256sum <"$W/dist/jvector-main.jar" | cut -c1-64)"
    printf 'PR library %s sha256 %s %s\n' "$ENTRY_PR" "$SHA_PR" "$(comment "$W/dist/jvector-pr$PR.jar" "$ENTRY_PR")"
    printf 'oneDNN add-on not built (native.onednn=false; ASH only, no path of this study)\n'
    grep -E '^(data source|jdk )' "$OLD_KIT/BUILD-INFO.txt"
} >"$HERE/BUILD-INFO.txt.new"
mv "$HERE/BUILD-INFO.txt.new" "$HERE/BUILD-INFO.txt"
(cd "$W" && { find dist classes data -type f; printf '%s\n' jdk25/release jdk25/bin/java jdk25/lib/server/libjvm.so jdk25/lib/modules; } |
    LC_ALL=C sort | xargs -d '\n' sha256sum) >"$HERE/artifacts.sha256.new"
mv "$HERE/artifacts.sha256.new" "$HERE/artifacts.sha256"
cat >"$HERE/config.env.new" <<CFG
# jv771-pr866: the pins of the study (README.md). Written by pin.sh, sourced by run_ab.sh (every line exported). A pin that changes is a new study.
JV_COMMIT_MAIN=$COMMIT_MAIN
JV_COMMIT_PR=$COMMIT_PR
JV_W=\$HOME/build-scratch/jv771-pr866
JV_RUNTIME=$JDK_RUNTIME
JV_JAR_MAIN=jvector-main.jar
JV_JAR_PR=jvector-pr$PR.jar
JV_LIB_MAIN_SHA256=$SHA_MAIN
JV_LIB_PR_SHA256=$SHA_PR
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
(cd "$HERE" && sha256sum config.env BUILD-INFO.txt artifacts.sha256 run_ab.sh pin.sh study.py analyze.py ab.py lanes_idle.py java/*.java >SHA256SUMS.new &&
    mv SHA256SUMS.new SHA256SUMS)
echo "pinned $COMMIT_PR"
cat "$HERE/config.env" "$HERE/BUILD-INFO.txt"
