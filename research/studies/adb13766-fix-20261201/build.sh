#!/usr/bin/env bash
# adb13766-fix: build the engine jars of A (upstream main at the branch point of the fix) and B (the fix branch head,
# ArcadeData/arcadedb#13766) and assemble one library per arm: the sweep's newest library (tb-lib/1527488fb5) with its
# engine jar replaced, as regression-sweep-1527488fb5-laptop-20261201-full/build.sh does. Then writes config.env and
# SHA256SUMS, which run_ab.sh checks. With TESTS=1 it also runs the engine's Match*Test classes on B, and the new
# MatchPatternRegressionTest on A (the test file of B over A's tree, put back afterwards): the new tests must pass on both.
# It is a build: run it as
#   flock ~/build-scratch/heavy-N.lock flock -s -w 600 ~/build-scratch/laptop-timed.lock nice -n 19 taskset -c 12-15 bash build.sh A_SHA B_SHA
# never while a timed study runs. Maven runs in docker (maven:3.9-eclipse-temurin-21, as the sweep) on cpus 12-15, nice 19, 6 GB cap.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
[ $# = 2 ] || { echo "usage: build.sh A_SHA B_SHA" >&2; exit 2; }
REPO=$HOME/repos/humemai/arcadedb
B=$HOME/build-scratch/adb13766
TEMPLATE_LIB=$HOME/build-scratch/tb-lib/1527488fb5/arcadedb-lib
TEST_FILE=engine/src/test/java/com/arcadedb/query/sql/executor/MatchPatternRegressionTest.java
[ -d "$TEMPLATE_LIB" ] || { echo "no template library $TEMPLATE_LIB" >&2; exit 2; }
a_full="$(git -C "$REPO" rev-parse --verify "$1^{commit}")"
b_full="$(git -C "$REPO" rev-parse --verify "$2^{commit}")"
G="$(git -C "$REPO" rev-parse --path-format=absolute --git-common-dir)"
mkdir -p "$B"

mvn() { # mvn WORKTREE LOG ARGS...: Maven of the sweep's recipe, confined to cpus 12-15
    local w=$1 log=$2
    shift 2
    docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 6g --memory-swap 6g -e HOME=/tmp/h \
        -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" -v "$HOME/.m2:/tmp/h/.m2" -v "$w:$w" -v "$G:$G" -w "$w" \
        maven:3.9-eclipse-temurin-21 nice -n 19 ./mvnw -B "$@" >"$log" 2>&1
}

build() { # build ARM FULL: worktree at FULL, engine jar stamped FULL, library $B/lib-ARM-SHA10/arcadedb-lib
    local arm=$1 full=$2 short=${2:0:10} w lib jar bn tmp e1
    w=$B/wt-$arm-$short
    lib=$B/lib-$arm-$short
    [ -d "$w" ] || git -C "$REPO" worktree add --detach "$w" "$full" >/dev/null
    [ "$(git -C "$w" rev-parse HEAD)" = "$full" ] || { echo "worktree $w is not at $full" >&2; exit 1; }
    [ -z "$(git -C "$w" status --porcelain)" ] || { echo "worktree $w has changes" >&2; exit 1; }
    if [ ! -d "$lib/arcadedb-lib" ]; then
        mvn "$w" "$B/build-$arm-$short.log" -q -DskipTests -Dmaven.buildNumber.skip=true -DbuildNumber="$full" -pl engine -am package ||
            { echo "BUILD FAILED $arm $short" >&2; tail -20 "$B/build-$arm-$short.log" >&2; exit 1; }
        jar="$(ls "$w"/engine/target/arcadedb-engine-*.jar | grep -vE 'sources|tests|javadoc' | head -1)"
        [ -n "$jar" ] || { echo "no engine jar for $arm" >&2; exit 1; }
        bn="$(unzip -p "$jar" com/arcadedb/arcadedb.properties | grep -E '^buildNumber' || true)"
        case "$bn" in *"$full"*) ;; *) echo "engine jar stamp '$bn' does not name $full" >&2; exit 1 ;; esac
        tmp=$lib.tmp
        rm -rf "$tmp"
        mkdir -p "$tmp/arcadedb-lib"
        cp -al "$TEMPLATE_LIB/." "$tmp/arcadedb-lib/"
        e1="$(ls "$tmp"/arcadedb-lib/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1)"
        rm -f "$e1"
        cp "$jar" "$e1"
        printf 'arm %s commit %s; template %s; engine jar sha256 %s\n' "$arm" "$full" "$TEMPLATE_LIB" "$(sha256sum <"$jar" | cut -c1-64)" >"$tmp/BUILD-INFO.txt"
        mv "$tmp" "$lib"
    fi
    echo "$lib/arcadedb-lib"
}

LA="$(build A "$a_full")"
LB="$(build B "$b_full")"
ea="$(ls "$LA"/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1)"
eb="$(ls "$LB"/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1)"

if [ "${TESTS:-0}" = 1 ]; then
    wb=$B/wt-B-${b_full:0:10} wa=$B/wt-A-${a_full:0:10}
    mvn "$wb" "$B/test-B.log" -Dmaven.buildNumber.skip=true -DbuildNumber="$b_full" -pl engine test '-Dtest=Match*Test' \
        -Dsurefire.failIfNoSpecifiedTests=false && echo "TESTS B ok" || echo "TESTS B FAILED (see $B/test-B.log)"
    git -C "$REPO" show "$b_full:$TEST_FILE" >"$wa/$TEST_FILE"
    mvn "$wa" "$B/test-A.log" -Dmaven.buildNumber.skip=true -DbuildNumber="$a_full" -pl engine test -Dtest=MatchPatternRegressionTest \
        -Dsurefire.failIfNoSpecifiedTests=false && echo "TESTS A (B's test file) ok" || echo "TESTS A (B's test file) FAILED (see $B/test-A.log)"
    git -C "$wa" checkout -- "$TEST_FILE"
fi

img25="$(docker image inspect eclipse-temurin:25-jdk --format '{{.Id}}')"
img21="$(docker image inspect eclipse-temurin:21-jdk --format '{{.Id}}')"
cat >"$HERE/config.env.new" <<EOF
# adb13766-fix: the pinned inputs of the A/B of the fix for ArcadeData/arcadedb#13766. Written by build.sh, sourced by run_ab.sh.
K_A_FULL=$a_full
K_B_FULL=$b_full
K_LIB_A=$LA
K_LIB_B=$LB
K_ENGINE_A_SHA256=$(sha256sum <"$ea" | cut -c1-64)
K_ENGINE_B_SHA256=$(sha256sum <"$eb" | cut -c1-64)
K_IMG25=$img25
K_IMG21=$img21
K_JDKS="25 21"
K_ARGS="200000 5 100"
K_XMX=2g
K_MEM=3g
K_TMO=900
K_ROUNDS0=12
K_WANT=10
K_MAXR=22
EOF
mv "$HERE/config.env.new" "$HERE/config.env"
(cd "$HERE" && sha256sum config.env run_ab.sh build.sh run1.sh ab_jsonl.py ab_stats.py ab.py score.py summarize.py lanes_idle.py TraverseCost.java >SHA256SUMS.new && mv SHA256SUMS.new SHA256SUMS)
echo "pinned A $a_full B $b_full"
cat "$HERE/config.env"
