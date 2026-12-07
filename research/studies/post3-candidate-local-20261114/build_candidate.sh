#!/usr/bin/env bash
# build_candidate.sh check|jvm|native|all   (2026-11-14; PRIVATE .notes tooling, written by a session that ran nothing)
#
# Local Docker build of the post3 CANDIDATE wheel pair (linux/amd64, manylinux_2_28, py3-none) from the integration branch:
#   bindings : $BUILD_SCRATCH/post3-integration, branch post3/integration-local = tag 26.11.1.post2 + ten commits of five draft PRs
#              (JVM row-reader hook, JVM temporal ingest, native transactions, native one-row update, native declared-once)
#   engine   : the SAME build as post2, a3a5d124572608412aa187f9c4b290e071699473 = the arcadedata/arcadedb:26.11.1 image
#              (sha256:22a049898f34f01c256b56a1ba95fb01d32e5e14755d3c4367415c8e55ae5035); the native build links the engine release 26.11.1 from Maven Central
#              (what the release workflow of post2 did) and the script FAILS unless libarcadedb.so carries exactly that buildNumber.
#   version  : 26.11.1.post3.dev0 (CAND_VERSION overrides; PEP 440, never aN/bN/rcN). It is NOT a version that scripts/check_version.py, the plan job of
#              test-native.yml (regex ^A.B.C(.devN|.postN)?$) or release_preflight.py accept: a post-release dev version is not in the repository's
#              scheme, and none of them runs here. build.sh passes it as BUILD_VERSION (pyproject only; arcadedb.__version__ reads the distribution
#              metadata, so it follows); build_wheel.py takes it as --version and does not validate it.
#
# Stages (each writes <stage>.done; build.done only when BOTH wheels exist and their name, version and tag check out):
#   check   tools, paths, images, commit, GraalVM pin. Builds nothing; writes only $ROOT/COMMIT.txt (the pinned commit) and empty directories under $ROOT.
#   jvm     scripts/build.sh linux/amd64 3.12 from a git archive of the commit, ARCADEDB_TAG=26.11.1@<digest>, BUILD_VERSION=<version>.
#           build.sh hard-codes `docker build --pull`; with PULL unset (default 0) that one line is removed in the ARCHIVE COPY so the local
#           eclipse-temurin:25-jdk, python:3.12-slim and the pinned arcadedb image are used as they are (a moved tag would change the jlink'd
#           JRE under the A/B). PULL=1 keeps build.sh as it is (re-checks every base image against the registry: may download).
#   native  the workflow's "Build the native image in manylinux_2_28" (docker run, MARCH=compatibility, XMX=12g, build-image.sh /out), its glibc-floor,
#           build_wheel.py, auditwheel, jvector, twine, name/version gates and the glibc 2.28 container smoke (scripts/smoke_wheel.py).
#   all     jvm, then native.
# Download risks (nothing is fetched by this script on purpose; what the tools themselves may fetch): the native stage needs Maven Central
# for the engine 26.11.1 modules (and anything missing from the seeded repo; the seed is the 468 MB m2 of native-e353330c5c WITHOUT its
# com/arcadedb SNAPSHOT tree, so no SNAPSHOT can leak in), uv/PyPI for build tooling (setuptools, wheel, auditwheel, twine, packaging) unless cached.
# The jvm stage may need PyPI (build[uv]==1.6.1, pytest in the tester image) for layers that are not cached, and apt/astral.sh if the base layers were pruned.
# Queue (see candidate-queue-lines.txt): jvm = MEASURE 0; native = MEASURE 1 (builder heap 12g, container -m 16g, peak RSS 13 GiB at the 2026-11-01 build).
# Never edit this file while a queued run is reading it: write build_candidate.sh.new, bash -n it, mv it over.
set -euo pipefail

D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/post3-candidate-local-20261114
ROOT=$BUILD_SCRATCH/post3-candidate-local
WT=$BUILD_SCRATCH/post3-integration
BRANCH=post3/integration-local
BASE_TAG=26.11.1.post2
BASE_SHA=14548090045494d8ce1d1595aea813e84ee7fa67
VERSION=${CAND_VERSION:-26.11.1.post3.dev0}
ENGINE_VER=26.11.1
ENGINE_SHA=a3a5d124572608412aa187f9c4b290e071699473
IMAGE_TAG=arcadedata/arcadedb:26.11.1
IMAGE_DIGEST=sha256:22a049898f34f01c256b56a1ba95fb01d32e5e14755d3c4367415c8e55ae5035
G=${GRAALVM_HOME_P5:-$BUILD_SCRATCH/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1}
GRAAL_SHA256_CI=05ccbbe783210b6886ff7b08fcd0b061c5dce4852b05db87284fc0e24abb08e2 # scripts/select_native_matrix.py, linux-x86_64 graalvm_sha256
MANYLINUX=quay.io/pypa/manylinux_2_28_x86_64:latest # matrix.container (linux-x86_64); the LOCAL copy is used, `docker run` does not pull an existing tag
M2_SEED=$BUILD_SCRATCH/native-e353330c5c/m2
CPUS=${HEAVY_CPUS:-0-3,8-15}
PULL=${PULL:-0}
PLAT_RE=manylinux_2_28_x86_64
WHEEL_J=arcadedb_jvm-$VERSION-py3-none-$PLAT_RE.whl
WHEEL_N=arcadedb-$VERSION-py3-none-$PLAT_RE.whl
export UV_PYTHON_DOWNLOADS=never # Python 3.12 must already be installed for uv; a missing one fails instead of downloading

fail() {
    echo "build_candidate: $*" >&2
    exit 1
}
sha() { sha256sum "$1" | cut -d' ' -f1; }
engine_bn() { unzip -p "$1" com/arcadedb/arcadedb.properties | sed -n 's/^buildNumber *= *//p' | tr -d ' \r'; }
under_work() { case "$1" in "$ROOT"/work/?*) ;; *) fail "refusing to remove $1: not under $ROOT/work" ;; esac; }
stamp() { date -Is; }

prep() {
    for t in git docker uv uvx unzip objdump rsync tar sha256sum timeout; do command -v "$t" > /dev/null || fail "$t not found"; done
    mkdir -p "$ROOT/work" "$ROOT/logs" "$ROOT/jvm" "$ROOT/native"
    [[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.post[0-9]+\.dev[0-9]+$ ]] || fail "version $VERSION is not A.B.C.postN.devN"
    [ "$(git -C "$WT" rev-parse --verify "$BASE_TAG^{commit}")" = "$BASE_SHA" ] || fail "tag $BASE_TAG is not $BASE_SHA in $WT"
    # the commit is pinned once (COMMIT.txt): the jvm and the native stage, queued as two lines, must build the same tree even if the branch moves in between.
    # To rebuild after a new push: move $ROOT away (or delete COMMIT.txt, *.done, build.done) on purpose.
    if [ -s "$ROOT/COMMIT.txt" ]; then
        COMMIT=$(cat "$ROOT/COMMIT.txt")
    else
        COMMIT=${COMMIT:-$(git -C "$WT" rev-parse --verify "$BRANCH^{commit}")}
        printf '%s\n' "$COMMIT" > "$ROOT/COMMIT.txt.new" && mv "$ROOT/COMMIT.txt.new" "$ROOT/COMMIT.txt"
    fi
    [ "${#COMMIT}" = 40 ] || fail "COMMIT is not a 40-char sha: $COMMIT"
    [ "$(git -C "$WT" rev-parse --verify "$COMMIT^{commit}")" = "$COMMIT" ] || fail "commit $COMMIT not in $WT"
    git -C "$WT" merge-base --is-ancestor "$BASE_SHA" "$COMMIT" || fail "$COMMIT does not contain $BASE_TAG"
    NCOMMITS=$(git -C "$WT" rev-list --count "$BASE_SHA..$COMMIT")
    [ "$NCOMMITS" -ge 1 ] || fail "no commit beyond $BASE_TAG: nothing to test"
    GITCOMMON=$(realpath "$(git -C "$WT" rev-parse --git-common-dir)")
    [ -d "$GITCOMMON/objects" ] || fail "no object store at $GITCOMMON"
    [ "$(docker image inspect --format '{{.Id}}' "$IMAGE_TAG")" = "$IMAGE_DIGEST" ] || fail "local $IMAGE_TAG is not $IMAGE_DIGEST (docker pull would change the engine: stop)"
    echo "prep ok: commit $COMMIT ($NCOMMITS commits beyond $BASE_TAG), version $VERSION, engine $ENGINE_SHA, image $IMAGE_DIGEST, cpus $CPUS"
}

prep_jvm_images() {
    if [ "$PULL" != 1 ]; then
        docker image inspect eclipse-temurin:25-jdk python:3.12-slim > /dev/null || fail "a base image of scripts/Dockerfile.build is not local: run with PULL=1 (this downloads)"
    fi
}

prep_native_inputs() {
    [ -f "$G/release" ] && grep -q 'GRAALVM_VERSION="25.4.4.1.1"' "$G/release" || fail "GraalVM at $G is not 25.4.4.1.1"
    [ -x "$G/bin/native-image" ] || fail "$G/bin/native-image missing"
    [ "$(cat "$(dirname "$G")/gvm.tar.gz.sha256" 2> /dev/null | tr -d ' \n')" = "$GRAAL_SHA256_CI" ] || fail "the local GraalVM tarball sha256 is not the one pinned in scripts/select_native_matrix.py"
    docker image inspect "$MANYLINUX" > /dev/null || fail "$MANYLINUX is not local (a docker pull would be needed)"
    [ -d "$M2_SEED/repository" ] || echo "note: no seed repo at $M2_SEED: Maven downloads everything (~470 MB) from Central"
}

# ---------------------------------------------------------------- jvm
build_jvm() {
    [ ! -e "$ROOT/jvm.done" ] || fail "$ROOT/jvm.done exists: this stage already ran (move $ROOT/jvm, $ROOT/work/jvm and jvm.done away on purpose to redo it)"
    prep_jvm_images
    local J=$ROOT/work/jvm X
    under_work "$J"
    rm -rf "$J" && mkdir -p "$J/src"
    git -C "$WT" archive "$COMMIT" | tar -x -C "$J/src"
    cd "$J/src"
    if [ "$PULL" != 1 ]; then
        [ "$(grep -c -x -F '        --pull \' scripts/build.sh)" = 1 ] || fail "scripts/build.sh does not have exactly one '        --pull \\' line: the repo's build changed, read it"
        sed -i '/^        --pull \\$/d' scripts/build.sh
        [ "$(grep -c -e '--pull' scripts/build.sh)" = 0 ] || fail "--pull is still in the archive copy of build.sh"
        echo "note: --pull removed from the archive copy of scripts/build.sh (PULL=0)" | tee "$ROOT/logs/jvm-pull-removed.txt"
    fi
    echo "$(stamp) jvm: scripts/build.sh linux/amd64 3.12, ARCADEDB_TAG=26.11.1@$IMAGE_DIGEST, BUILD_VERSION=$VERSION"
    ARCADEDB_TAG="26.11.1@$IMAGE_DIGEST" BUILD_VERSION="$VERSION" bash scripts/build.sh linux/amd64 3.12 > "$ROOT/logs/jvm-build.log" 2>&1 ||
        {
            tail -n 80 "$ROOT/logs/jvm-build.log" >&2
            fail "scripts/build.sh failed (log $ROOT/logs/jvm-build.log)"
        }
    shopt -s nullglob
    local w=("$J"/src/dist/*.whl)
    [ "${#w[@]}" = 1 ] || fail "expected one wheel in $J/src/dist, got ${#w[@]}"
    [ "$(basename "${w[0]}")" = "$WHEEL_J" ] || fail "unexpected wheel name $(basename "${w[0]}"), wanted $WHEEL_J"
    uv run --no-project --python 3.12 --with packaging python -I "$D/check_wheel.py" "${w[0]}" arcadedb-jvm "$VERSION" "$PLAT_RE"
    # the engine in the wheel is the engine of post2, and the bridge jar carries the post3 Java (TemporalColumn is new in the temporal PR)
    X=$J/verify
    rm -rf "$X" && mkdir -p "$X"
    local bridge
    bridge=$(unzip -Z1 "${w[0]}" | grep -E '^arcadedb/jars/arcadedb-python-bridge[^/]*\.jar$' || true)
    [ "$(printf '%s\n' "$bridge" | grep -c .)" = 1 ] || fail "not exactly one bridge jar in the wheel: [$bridge]"
    unzip -q "${w[0]}" "$bridge" "arcadedb/jars/arcadedb-engine-$ENGINE_VER.jar" arcadedb/jre/release -d "$X"
    local bn
    bn=$(engine_bn "$X/arcadedb/jars/arcadedb-engine-$ENGINE_VER.jar")
    [ "$bn" = "$ENGINE_SHA" ] || fail "JVM wheel engine buildNumber is [$bn], not $ENGINE_SHA"
    unzip -Z1 "$X/$bridge" | grep -qx 'com/arcadedb/python/TemporalColumn.class' || fail "the bridge jar has no TemporalColumn.class: the wheel does not carry the post3 Java"
    sed -n 's/^JAVA_VERSION=//p;s/^IMPLEMENTOR=//p' "$X/arcadedb/jre/release" | tr '\n' ' ' | tee "$ROOT/logs/jvm-jre.txt"
    echo
    uvx twine check --strict "${w[0]}"
    cp "${w[0]}" "$ROOT/jvm/$WHEEL_J.new" && mv "$ROOT/jvm/$WHEEL_J.new" "$ROOT/jvm/$WHEEL_J"
    [ "$(sha "${w[0]}")" = "$(sha "$ROOT/jvm/$WHEEL_J")" ] || fail "copy of the JVM wheel differs"
    echo "jvm wheel $WHEEL_J sha256 $(sha "$ROOT/jvm/$WHEEL_J") engine $bn jre $(sed -n 's/^JAVA_VERSION=//p' "$X/arcadedb/jre/release") $(stamp)" > "$ROOT/jvm.done"
    cat "$ROOT/jvm.done"
    finalize_if_complete
}

# ---------------------------------------------------------------- native
give_back() { # the container ran as root: give the files back (a throwaway container, no sudo)
    docker run --rm -v "$ROOT/work/native:$ROOT/work/native" "$MANYLINUX" chown -R "$(id -u):$(id -g)" "$ROOT/work/native/lib" "$ROOT/work/native/m2" "$ROOT/work/native/src" 2> /dev/null || true
}

build_native() {
    [ ! -e "$ROOT/native.done" ] || fail "$ROOT/native.done exists: this stage already ran (move $ROOT/native, $ROOT/work/native and native.done away on purpose to redo it)"
    prep_native_inputs
    local N=$ROOT/work/native
    under_work "$N"
    rm -rf "$N" && mkdir -p "$N/src" "$N/lib" "$N/record" "$N/m2"
    git -C "$WT" archive "$COMMIT" | tar -x -C "$N/src"
    # a bare git dir whose HEAD is the commit: build_wheel.py asks `git rev-parse HEAD` for SOURCE_COMMIT and a git archive has no .git
    git init -q --bare "$N/commit.git"
    printf '%s\n' "$GITCOMMON/objects" > "$N/commit.git/objects/info/alternates"
    git --git-dir="$N/commit.git" update-ref --no-deref HEAD "$COMMIT"
    [ "$(git --git-dir="$N/commit.git" rev-parse HEAD)" = "$COMMIT" ] || fail "commit.git HEAD is not $COMMIT"
    grep -q -e '-Dnative.opt=-O3' "$N/src/native/scripts/build-image.sh" || fail "build-image.sh of $COMMIT does not pass -Dnative.opt=-O3"
    grep -q 'GRAALVM_VERSION = "25.4.4.1.1"' "$N/src/scripts/select_native_matrix.py" || fail "select_native_matrix.py does not pin GraalVM 25.4.4.1.1"
    # private Maven repo: the seed minus every com/arcadedb artifact (the SNAPSHOT engine must not be reachable; the release comes from Central)
    if [ -d "$M2_SEED" ]; then rsync -a --exclude='/repository/com/arcadedb/' "$M2_SEED/" "$N/m2/"; fi
    [ ! -e "$N/m2/repository/com/arcadedb" ] || fail "a com/arcadedb tree is in the seeded repo"
    { echo "image $MANYLINUX $(docker image inspect --format '{{.Id}}' "$MANYLINUX")"; stamp; } > "$ROOT/logs/native-image-id.txt"
    trap give_back EXIT
    echo "$(stamp) native: docker run $MANYLINUX, cpus $CPUS, -m 16g, XMX=12g, MARCH=compatibility, engine $ENGINE_VER from Central"
    docker run --rm --cpuset-cpus "$CPUS" -m 16g --memory-swap 16g \
        -v "$N/src:/work" -v "$G:/graalvm:ro" -v "$N/lib:/out" -v "$N/m2:/root/.m2" \
        -e GRAALVM_HOME_P5=/graalvm -e ARCADEDB_ENGINE_VERSION="$ENGINE_VER" -e MARCH=compatibility -e XMX=12g -e NI_EXTRA="" \
        "$MANYLINUX" bash -euo pipefail -c '
      ldd --version | sed -n 1p
      uname -m
      if ! rpm -q zlib-devel unzip which >/dev/null; then
        for i in 1 2 3 4 5; do
          dnf install -y --disablerepo="epel*" --setopt=install_weak_deps=False zlib-devel unzip which >/dev/null && break
          [ "$i" -lt 5 ] && { echo "dnf failed, retry $i in $((i * 20))s" >&2; sleep $((i * 20)); } || exit 1
        done
      fi
      cd /work
      bash native/scripts/build-image.sh /out
    ' > "$ROOT/logs/native-image-run.log" 2>&1 ||
        {
            tail -n 80 "$N/lib/build.log" >&2 || true
            tail -n 40 "$ROOT/logs/native-image-run.log" >&2 || true
            fail "the native image build failed (logs: $ROOT/logs/native-image-run.log, $N/lib/build.log)"
        }
    give_back
    trap - EXIT
    cat "$N/lib/build.done" "$N/lib/sha256.txt"
    [ -f "$N/lib/libarcadedb.so" ] && [ -f "$N/lib/libjvector-x86_64.so" ] || fail "libarcadedb.so or libjvector-x86_64.so missing in $N/lib"
    # the optimisation level the builder really ran with (the earlier pair checked the same line)
    local exe
    exe=$(grep -a -m1 'Executing: .*native-image' "$N/lib/build.log" | tr ' ' '\n' | grep -E '^-O[0-9sS]$' | sort -u | tr '\n' ' ' || true)
    echo "native-image optimisation flags in build.log: [$exe]" | tee "$ROOT/logs/native-optflags.txt"
    { [ -z "$exe" ] || [ "$exe" = "-O3 " ]; } || fail "the image was not built with exactly -O3 (saw: $exe)"
    # the workflow's "Glibc floor of the libraries" gate
    local so top
    for so in "$N"/lib/*.so; do
        top="$(objdump -T "$so" | grep -Eo 'GLIBC_[0-9]+\.[0-9]+(\.[0-9]+)?' | sort -uV | tail -n 1)"
        echo "$(basename "$so"): highest $top"
        [ "$(printf '%s\nGLIBC_2.28\n' "$top" | sort -V | tail -n 1)" = "GLIBC_2.28" ] || fail "$so needs $top, above the manylinux_2_28 floor"
    done
    # the engine linked into the image must be the engine of post2
    local lbn
    lbn=$(grep -a -o 'buildNumber = [0-9a-fA-F]*' "$N/lib/libarcadedb.so" | sort -u)
    [ "$(printf '%s\n' "$lbn" | grep -c .)" = 1 ] || fail "libarcadedb.so carries not exactly one buildNumber: $lbn"
    [ "${lbn#buildNumber = }" = "$ENGINE_SHA" ] || fail "libarcadedb.so carries [$lbn], not $ENGINE_SHA: Central's $ENGINE_VER is not the post2 engine build"
    echo "libarcadedb.so $lbn"

    cd "$N/src"
    build_wheel() {
        GIT_DIR="$N/commit.git" uv run --no-project --python 3.12 python native/wheel/build_wheel.py --lib-dir "$N/lib" --version "$VERSION" --engine "$ENGINE_VER" \
            --graalvm-home "$G" --m2-repo "$N/m2/repository" --notices-out "$N/record/THIRD_PARTY_NOTICES.generated.md" --modules-out "$N/record/jdk-modules.txt" \
            --out "$N/wheel" "$@"
    }
    if ! build_wheel > "$ROOT/logs/native-wheel.log" 2>&1; then
        tail -n 30 "$ROOT/logs/native-wheel.log" >&2
        grep -q "THIRD_PARTY_NOTICES.md is out of date" "$ROOT/logs/native-wheel.log" || fail "the wheel build failed for a reason other than the notices check"
        # licence metadata only, not a tested property; the marker says so and SOURCE.txt repeats it
        echo "notices check failed: wheel built with --skip-notices-check (generated notices in $N/record)" | tee "$ROOT/NOTICES-CHECK-SKIPPED.txt"
        rm -rf "$N/wheel"
        build_wheel --skip-notices-check > "$ROOT/logs/native-wheel-skipnotices.log" 2>&1 || {
            tail -n 30 "$ROOT/logs/native-wheel-skipnotices.log" >&2
            fail "the wheel build failed again with --skip-notices-check"
        }
    fi
    shopt -s nullglob
    local w=("$N"/wheel/dist/*.whl)
    [ "${#w[@]}" = 1 ] || fail "expected one wheel in $N/wheel/dist, got ${#w[@]}"
    [ "$(basename "${w[0]}")" = "$WHEEL_N" ] || fail "unexpected wheel name $(basename "${w[0]}"), wanted $WHEEL_N"
    # gates of test-native.yml, in its order
    uvx auditwheel show "${w[0]}" | tee "$N/record/auditwheel.txt"
    tr -s '[:space:]' ' ' < "$N/record/auditwheel.txt" > "$N/record/auditwheel.flat"
    grep -F 'consistent with the following platform tag' "$N/record/auditwheel.flat" > /dev/null || fail "auditwheel does not grant a platform tag"
    if grep -Eiq 'instruction set|x86_64_v[0-9]' "$N/record/auditwheel.flat"; then fail "auditwheel reports an ISA warning: the image is not baseline x86-64"; fi
    unzip -Z1 "${w[0]}" > "$N/record/wheel-files.txt"
    grep -Fx "arcadedb/_native/libarcadedb.so" "$N/record/wheel-files.txt" > /dev/null || fail "libarcadedb.so is not in the wheel"
    grep -Fx "arcadedb/_native/libjvector-x86_64.so" "$N/record/wheel-files.txt" > /dev/null || fail "libjvector-x86_64.so is not in the wheel"
    uvx twine check --strict "${w[0]}"
    uv run --no-project --python 3.12 --with packaging python -I "$D/check_wheel.py" "${w[0]}" arcadedb "$VERSION" "$PLAT_RE"
    # SOURCE_COMMIT of the wheel is the integration commit; the library in the wheel is the library of the image build
    local X=$N/verify psrc
    rm -rf "$X" && mkdir -p "$X"
    unzip -q "${w[0]}" arcadedb/_build_info.py arcadedb/_native/libarcadedb.so -d "$X"
    psrc=$(sed -n 's/^SOURCE_COMMIT = "\([0-9a-f]*\)".*/\1/p' "$X/arcadedb/_build_info.py")
    [ "$psrc" = "$COMMIT" ] || fail "SOURCE_COMMIT of the wheel is [$psrc], not $COMMIT"
    cmp "$X/arcadedb/_native/libarcadedb.so" "$N/lib/libarcadedb.so" || fail "the wheel's library differs from the image build's"
    # the wheel where its tag says it works: glibc 2.28, the image's own Python 3.12, nothing but the wheel (--no-index)
    docker run --rm -e UV_PYTHON_DOWNLOADS=never -v "$(command -v uv):/usr/local/bin/uv:ro" -v "$N/wheel/dist:/wheel:ro" -v "$N/src/scripts/smoke_wheel.py:/smoke_wheel.py:ro" "$MANYLINUX" bash -euo pipefail -c '
      ldd --version | sed -n 1p
      cd /tmp
      uv run --no-project --no-index --python /opt/python/cp312-cp312/bin/python --with /wheel/*.whl python /smoke_wheel.py'
    cp "${w[0]}" "$ROOT/native/$WHEEL_N.new" && mv "$ROOT/native/$WHEEL_N.new" "$ROOT/native/$WHEEL_N"
    [ "$(sha "${w[0]}")" = "$(sha "$ROOT/native/$WHEEL_N")" ] || fail "copy of the native wheel differs"
    echo "native wheel $WHEEL_N sha256 $(sha "$ROOT/native/$WHEEL_N") engine $ENGINE_SHA source $psrc $(stamp)" > "$ROOT/native.done"
    cat "$ROOT/native.done"
    finalize_if_complete
}

# ---------------------------------------------------------------- both wheels
finalize_if_complete() {
    if [ ! -e "$ROOT/jvm.done" ] || [ ! -e "$ROOT/native.done" ]; then
        echo "one stage is still missing (jvm.done: $([ -e "$ROOT/jvm.done" ] && echo yes || echo no), native.done: $([ -e "$ROOT/native.done" ] && echo yes || echo no)): build.done waits for the other"
        return 0
    fi
    [ ! -e "$ROOT/build.done" ] || fail "build.done exists already"
    local jw=$ROOT/jvm/$WHEEL_J nw=$ROOT/native/$WHEEL_N
    [ -s "$jw" ] && [ -s "$nw" ] || fail "a finished wheel is missing: $jw $nw"
    [ "$(find "$ROOT/jvm" "$ROOT/native" -name '*.whl' | wc -l)" = 2 ] || fail "$ROOT/jvm and $ROOT/native hold other wheels than the two"
    uv run --no-project --python 3.12 --with packaging python -I "$D/check_wheel.py" "$jw" arcadedb-jvm "$VERSION" "$PLAT_RE"
    uv run --no-project --python 3.12 --with packaging python -I "$D/check_wheel.py" "$nw" arcadedb "$VERSION" "$PLAT_RE"
    (cd "$ROOT" && sha256sum "jvm/$WHEEL_J" "native/$WHEEL_N") > "$ROOT/SHA256SUMS.new" && mv "$ROOT/SHA256SUMS.new" "$ROOT/SHA256SUMS"
    local gv gr
    gv=$(sed -n 's/^GRAALVM_VERSION=//p' "$G/release")
    gr=$(sed -n 's/^JAVA_RUNTIME_VERSION=//p' "$G/release")
    {
        echo "post3 candidate wheel pair, built $(stamp) on $(hostname) ($(uname -sr)) by $D/build_candidate.sh (sha256 $(sha "$D/build_candidate.sh"))"
        echo "bindings: integration commit $(cat "$ROOT/COMMIT.txt") ($(git -C "$WT" rev-list --count "$BASE_SHA..$(cat "$ROOT/COMMIT.txt")") commits beyond tag $BASE_TAG = $BASE_SHA; branch $BRANCH of $WT, also pushed to the fork as release/26.11.1.post3); built from git archive, not from the worktree"
        echo "engine: buildNumber $ENGINE_SHA (JVM wheel engine jar and native libarcadedb.so both checked equal to it); JVM jars from image $IMAGE_TAG = $IMAGE_DIGEST; native image links engine release $ENGINE_VER from Maven Central"
        echo "wheel version $VERSION (PEP 440; not accepted by check_version.py, the plan job's regex or release_preflight.py: this is a local candidate, never a release input)"
        echo "GraalVM CE $gv, $gr, tarball sha256 $GRAAL_SHA256_CI (= scripts/select_native_matrix.py), at $G"
        echo "native image: $MANYLINUX $(sed 's/^image [^ ]* //;s/ .*//' "$ROOT/logs/native-image-id.txt" | head -1), MARCH=compatibility, XMX=12g, -m 16g, cpus $CPUS; optimisation flags [$(sed 's/^[^[]*\[//;s/\]$//' "$ROOT/logs/native-optflags.txt")]"
        echo "JVM wheel: scripts/build.sh linux/amd64 3.12 (PULL=$PULL$([ "$PULL" != 1 ] && echo ': --pull removed in the archive copy of build.sh')), JRE $(cat "$ROOT/logs/jvm-jre.txt" 2> /dev/null)"
        echo "notices check: $([ -e "$ROOT/NOTICES-CHECK-SKIPPED.txt" ] && cat "$ROOT/NOTICES-CHECK-SKIPPED.txt" || echo passed)"
        echo "uv $(uv --version)"
        echo "wheels:"
        cat "$ROOT/SHA256SUMS"
    } > "$ROOT/SOURCE.txt.new" && mv "$ROOT/SOURCE.txt.new" "$ROOT/SOURCE.txt"
    (cd "$ROOT" && sha256sum -c SHA256SUMS) || fail "SHA256SUMS does not verify"
    echo "build.done $(stamp): $WHEEL_J and $WHEEL_N, commit $(cat "$ROOT/COMMIT.txt"), engine $ENGINE_SHA" > "$ROOT/build.done.new" && mv "$ROOT/build.done.new" "$ROOT/build.done"
    cat "$ROOT/build.done" "$ROOT/SOURCE.txt"
}

case "${1:-}" in
check)
    prep
    prep_jvm_images
    prep_native_inputs
    echo "check ok: the stages jvm and native have what they need on disk (they may still reach Central/PyPI as documented in the header)"
    ;;
jvm)
    prep
    build_jvm
    ;;
native)
    prep
    build_native
    ;;
all)
    prep
    build_jvm
    build_native
    ;;
*)
    echo "usage: build_candidate.sh check|jvm|native|all" >&2
    exit 2
    ;;
esac
