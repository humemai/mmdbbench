#!/usr/bin/env bash
# cand.sh: build and test the post4 candidate branches of the Python bindings ON THE MINI, with Docker, in idle windows. A BULK job (DECISIONS #338): untimed, it REFUSES to start
# while a solo cell, a compare lane or any campaign work is alive, and a watcher stops it within seconds when one appears.
# REMOVE WHEN: post4 is released or the mini stops being shared. PREPARED 2026-11-14, NEVER RUN ON THE MINI. Runs as user tk ON THE MINI, only after the owner's word. README.md here has the design.
#
#   cand.sh check [--net]                    read-only: tools, images, GraalVM, repo, disk, memory, the guard; --net also asks origin for the queue's branches
#   cand.sh fetch                            the ONLY step that downloads outside a build: manylinux image, GraalVM tarball (sha256 from the repo's select_native_matrix.py); guard first
#   cand.sh guard                            the refusal guard alone (exit 1 and the reasons)
#   cand.sh build BRANCH[@SHA]               fresh worktree, JVM wheel, native wheel (when native/ Java changed): the way CI builds them
#   cand.sh test BRANCH[@SHA] [changed|full|all]   the test selection CI runs for each wheel, always the changed test files
#   cand.sh run BRANCH[@SHA]                 build, then test all
#   cand.sh queue FILE                       the lines `branch[@sha] | side | note` in file order (priority order), one job at a time, then the summary table
#   cand.sh status                           guard, slots, running jobs, the table of every job directory
#   cand.sh stop [BRANCH[@SHA] | all]        kill switch for one job (touch STOP, then kill) or for everything (all = kill-switch on)
#   cand.sh kill-switch on|off               $CAND_ROOT/STOP: every job stops within seconds, none starts
#   cand.sh clean BRANCH[@SHA]               remove the work/ folder and the worktree of one job (wheels and results stay)
# Environment: CAND_UNTIL='YYYY-MM-DD HH:MM' (MANDATORY for build/test/run/queue: the dead-man deadline, at most 14 h ahead), CAND_ROOT (~/cand-builds), CAND_REPO (default $CAND_ROOT/repo.git, the bare mirror),
#   CAND_REMOTE (origin), CAND_VERSION (26.11.1.post4.dev0), CAND_SIDE (jvm|native|both, default both), CAND_NATIVE (auto|always|never), CAND_PYTHONS ("3.12"),
#   CAND_CPU_SLOTS ("12-17": one cpuset per concurrent stage; the bulk lane of #338 is E cores 12-17), CAND_FLOOR_GB (12), CAND_MEM_* (stage reservations), CAND_PULL=1 (let build.sh pull base images).
# Writes only under $CAND_ROOT (and the docker image/layer store). The repository is a bare mirror $CAND_ROOT/repo.git of ArcadeData/arcadedb-python made by `fetch`; no checkout of the
# owner is touched (a CAND_REPO pointing at a checkout works too: only its refs/cand/* and worktree metadata are written, never a pull or a checkout there).
set -euo pipefail

KIT=$(cd "$(dirname "$0")" && pwd)
export PATH="$HOME/.local/bin:$PATH"
CB=${CAND_ROOT:-$HOME/cand-builds}
export CAND_ROOT=$CB
PY=${CAND_PY:-python3}
REPO=${CAND_REPO:-$CB/repo.git}   # the mini has NO checkout of the bindings repo (read 2026-11-14: ~/repos/humemai/arcadedb-embedded-python there is the ENGINE fork): `cand.sh fetch` makes this bare mirror
REPO_URL=${CAND_REPO_URL:-https://github.com/ArcadeData/arcadedb-python.git}
REMOTE=${CAND_REMOTE:-origin}
BASE_TAG=${CAND_BASE_TAG:-26.11.1.post3}
BASE_SHA=${CAND_BASE_SHA:-55b427a51d2e0b7a6c8c4a95c97c06ded38fb10d}       # the tag of the post3 release (DECISIONS #324)
VERSION=${CAND_VERSION:-26.11.1.post4.dev0}
ENGINE_VER=26.11.1
ENGINE_SHA=${CAND_ENGINE_SHA:-a3a5d124572608412aa187f9c4b290e071699473}     # the engine of post2 and post3 = the 26.11.1 image
IMAGE_TAG=arcadedata/arcadedb:26.11.1
IMAGE_DIGEST=${CAND_IMAGE_DIGEST:-sha256:22a049898f34f01c256b56a1ba95fb01d32e5e14755d3c4367415c8e55ae5035} # the three CAND_BASE_*/ENGINE/IMAGE overrides exist for the laptop dry run only
PLAT_RE=manylinux_2_28_x86_64
PYTHONS=${CAND_PYTHONS:-3.12}
NATIVE_PY=${CAND_NATIVE_PY:-3.12}
SIDE=${CAND_SIDE:-both}
NATIVE_MODE=${CAND_NATIVE:-auto}
SLOTS=${CAND_CPU_SLOTS:-12-17}
FLOOR_GB=${CAND_FLOOR_GB:-12}
MEM_JVM_BUILD=${CAND_MEM_JVM_BUILD:-6}
MEM_NATIVE_BUILD=${CAND_MEM_NATIVE_BUILD:-16}
MEM_JVM_TEST=${CAND_MEM_JVM_TEST:-8}
MEM_NATIVE_TEST=${CAND_MEM_NATIVE_TEST:-8}
PULL=${CAND_PULL:-0}
WHEEL_J=arcadedb_jvm-$VERSION-py3-none-$PLAT_RE.whl
WHEEL_N=arcadedb-$VERSION-py3-none-$PLAT_RE.whl
export UV_PYTHON_DOWNLOADS=never UV_CACHE_DIR=$CB/uv-cache

CL() { "$PY" -I "$KIT/candlib.py" "$@"; }
stamp() { date -Is; }
die() { echo "cand: $*" >&2; exit "${2:-1}"; }
JD= TAG= BRANCH= SHA= SHA10= PIN_SHA= CPUS= STAGE=
fail() { # the failing stage is recorded, the first compile error printed, the job ends
    echo "cand: $*" >&2
    if [ -n "$JD" ] && [ -d "$JD" ]; then CL record "$JD" "failed=$*" > /dev/null 2>&1 || true; fi
    exit 1
}
sha() { sha256sum "$1" | cut -d' ' -f1; }
under_work() { case "$1" in "$JD"/work/?*) ;; *) fail "refusing to remove $1: not under $JD/work" ;; esac; }

# ---------------------------------------------------------------- target, deadline, admission
parse_target() { # BRANCH[@SHA]
    BRANCH=${1%%@*}
    PIN_SHA=
    case "$1" in *@*) PIN_SHA=${1#*@} ;; esac
    [ -n "$BRANCH" ] || die "no branch given"
    case "$BRANCH" in *..* | /* | *' '*) die "refusing the branch name '$BRANCH'" ;; esac
}

need_until() {
    [ -n "${CAND_UNTIL:-}" ] || die "CAND_UNTIL='YYYY-MM-DD HH:MM' is mandatory (the dead-man deadline)"
    UNTIL_E=$(date -d "$CAND_UNTIL" +%s) || die "cannot read CAND_UNTIL '$CAND_UNTIL'"
    [ "$UNTIL_E" -gt "$(date +%s)" ] || die "CAND_UNTIL is in the past"
    [ $((UNTIL_E - $(date +%s))) -le $(( ${CAND_MAX_HOURS:-14} * 3600 )) ] || die "CAND_UNTIL is more than ${CAND_MAX_HOURS:-14} h away"
}

guard_or_refuse() {
    local g
    g=$(CL guard) || {
        printf '%s\n' "$g" >&2
        die "REFUSED: not an idle window for bulk work" 4
    }
    echo "$g"
}

before_deadline() { [ "$(date +%s)" -le "$UNTIL_E" ] || fail "the dead-man deadline $CAND_UNTIL has passed: no stage starts after it"; }

stage_begin() { # NAME MEM_GB : admission (a free cpuset slot and the memory floor), then the stage is on record
    STAGE=$1
    before_deadline
    [ ! -e "$JD/STOP" ] || fail "job kill switch $JD/STOP exists"
    CPUS=$(CL admit --job "$TAG-$1" --pid $$ --mem-gb "$2" --floor-gb "$FLOOR_GB" --slots "$SLOTS" --stage "$1") || fail "admission refused for stage $1 (see above)"
    echo "$(stamp) stage $1 start (cpus $CPUS, reserve $2 GiB)" | tee -a "$JD/stages.log"
    echo "$1 since $(stamp) cpus $CPUS" > "$JD/STATE"
}
stage_end() {
    CL release --job "$TAG-$STAGE" || true
    echo "$(stamp) stage $STAGE end" | tee -a "$JD/stages.log"
    echo "idle since $(stamp)" > "$JD/STATE"
}

first_error_of() { # LOG : print it clearly and keep it
    CL first-error "$1" | tee "$JD/FIRST_ERROR.txt" >&2 || true
    CL record "$JD" "first_error=$(sed -n 2p "$JD/FIRST_ERROR.txt" | tr -s ' ' | cut -c1-200)" > /dev/null || true
}

# ---------------------------------------------------------------- the job: fetch, worktree, plan
prep_job() {
    git -C "$REPO" rev-parse --git-dir > /dev/null 2>&1 || fail "no repository at $REPO (CAND_REPO): run 'cand.sh fetch' (it clones $REPO_URL as a bare mirror)"
    git -C "$REPO" remote -v | grep -qi 'ArcadeData/arcadedb-python' || fail "no remote of $REPO points at ArcadeData/arcadedb-python: set CAND_REMOTE or CAND_REPO"
    # private refs only: nothing of the live checkout's branches, index or working tree is touched
    git -C "$REPO" fetch --no-tags --quiet "$REMOTE" "+refs/heads/$BRANCH:refs/cand/heads/$BRANCH" "+refs/tags/$BASE_TAG:refs/cand/base/$BASE_TAG" || fail "git fetch $REMOTE $BRANCH failed"
    [ "$(git -C "$REPO" rev-parse --verify "refs/cand/base/$BASE_TAG^{commit}")" = "$BASE_SHA" ] || fail "tag $BASE_TAG is not $BASE_SHA"
    if [ -n "$PIN_SHA" ]; then
        SHA=$(git -C "$REPO" rev-parse --verify "$PIN_SHA^{commit}") || fail "pinned sha $PIN_SHA is not in $REPO after the fetch"
    else
        SHA=$(git -C "$REPO" rev-parse --verify "refs/cand/heads/$BRANCH^{commit}")
    fi
    [ "${#SHA}" = 40 ] || fail "sha is not 40 characters: $SHA"
    SHA10=${SHA:0:10}
    TAG=${BRANCH//\//_}-$SHA10
    JD=$CB/$BRANCH/$SHA10
    git -C "$REPO" merge-base --is-ancestor "$BASE_SHA" "$SHA" || [ -n "${CAND_ALLOW_ANY_BASE:-}" ] || fail "$SHA does not contain $BASE_TAG ($BASE_SHA)"
    mkdir -p "$JD/logs" "$JD/test-logs" "$JD/work" "$CB/tools" "$CB/cache/m2" "$CB/uv-cache"
    if [ -d "$JD/wt" ] && [ "$(git -C "$JD/wt" rev-parse HEAD 2> /dev/null || true)" = "$SHA" ]; then
        echo "worktree $JD/wt already at $SHA"
    else
        [ ! -e "$JD/wt" ] || fail "$JD/wt exists but is not at $SHA (cand.sh clean $BRANCH@$SHA10, on purpose)"
        git -C "$REPO" worktree add --detach "$JD/wt" "$SHA" > /dev/null || fail "git worktree add failed"
    fi
    printf '%s\n' "$SHA" > "$JD/COMMIT.txt"
    CL plan --repo "$JD/wt" --base "$BASE_SHA" --commit "$SHA" > "$JD/plan.json" || fail "plan failed"
    CL record "$JD" "branch=\"$BRANCH\"" "sha=\"$SHA\"" "version=\"$VERSION\"" "side=\"$SIDE\"" "base=\"$BASE_SHA\"" "plan=@$JD/plan.json" "started=\"$(stamp)\"" > /dev/null
    rm -f "$JD/STOPPED" "$JD/FIRST_ERROR.txt"
}

plan_get() { "$PY" -I -c 'import json,sys; v=json.load(open(sys.argv[1]))[sys.argv[2]]; print("\n".join(map(str,v)) if isinstance(v,list) else v)' "$JD/plan.json" "$1"; }

native_needed() {
    case "$NATIVE_MODE" in
        always) return 0 ;;
        never) return 1 ;;
        *) [ "$(plan_get native_build_needed)" = True ] ;;
    esac
}

start_job() { # sets up the session, the guard, the deadline and the watcher; the caller has parsed the target
    need_until
    guard_or_refuse > /dev/null
    prep_job
    echo $$ > "$JD/job.pid"
    setsid nohup "$PY" -I "$KIT/candlib.py" watch --job-dir "$JD" --tag "$TAG" --until "$UNTIL_E" > "$JD/watch.out" 2>&1 < /dev/null &
    trap 'on_exit' EXIT
    echo "job $TAG: branch $BRANCH, commit $SHA ($(plan_get commits) commits beyond $BASE_TAG), side $SIDE, version $VERSION, until $CAND_UNTIL, dir $JD"
}
on_exit() {
    local rc=$?
    CL release --job "$TAG-$STAGE" > /dev/null 2>&1 || true
    # the watcher is not killed here: when it stopped the job it is still writing STOPPED and the stop into RESULT.json; it exits on its own once the session is empty
    rm -f "$JD/job.pid"
    echo "idle: job ended rc=$rc $(stamp)" > "$JD/STATE"
    exit "$rc"
}

# ---------------------------------------------------------------- tools of a build: GraalVM, images, the matrix of the branch
prep_native_inputs() {
    local mx
    mx=$(CL matrix "$1") || fail "reading the native matrix of the branch failed"
    eval "$mx"
    G=$(dirname "$(find "$CB/tools/graalvm-$MX_GRAALVM_VERSION" -maxdepth 3 -name release 2> /dev/null | head -1)" 2> /dev/null || true)
    [ -f "$G/release" ] && grep -q "GRAALVM_VERSION=\"$MX_GRAALVM_VERSION\"" "$G/release" || fail "GraalVM $MX_GRAALVM_VERSION is not in $CB/tools: run 'cand.sh fetch'"
    [ -x "$G/bin/native-image" ] || fail "$G/bin/native-image missing"
    [ "$(cat "$CB/tools/graalvm-$MX_GRAALVM_VERSION.sha256" 2> /dev/null | tr -d ' \n')" = "$MX_SHA256" ] || fail "the GraalVM tarball sha256 on record is not the one of the branch's select_native_matrix.py: run 'cand.sh fetch'"
    docker image inspect "$MX_CONTAINER" > /dev/null 2>&1 || fail "$MX_CONTAINER is not local: run 'cand.sh fetch' (a docker run would pull it in the middle of a build)"
}

# ---------------------------------------------------------------- JVM wheel (scripts/build.sh as CI runs it)
build_jvm() {
    if [ -e "$JD/jvm.done" ]; then
        echo "jvm.done exists: the JVM wheel of $SHA10 is reused (remove $JD/jvm.done, $JD/jvm and $JD/work/jvm to redo it)"
        return 0
    fi
    [ "$(docker image inspect --format '{{.Id}}' "$IMAGE_TAG")" = "$IMAGE_DIGEST" ] || fail "local $IMAGE_TAG is not $IMAGE_DIGEST (a pull would change the engine: stop)"
    if [ "$PULL" != 1 ]; then docker image inspect eclipse-temurin:25-jdk python:3.12-slim > /dev/null 2>&1 || fail "a base image of scripts/Dockerfile.build is not local: CAND_PULL=1 (downloads)"; fi
    stage_begin jvm-build "$MEM_JVM_BUILD"
    local W=$JD/work/jvm w
    under_work "$W"
    rm -rf "$W" && mkdir -p "$W/src"
    git -C "$JD/wt" archive "$SHA" | tar -x -C "$W/src"
    cd "$W/src"
    if [ "$PULL" != 1 ]; then
        [ "$(grep -c -x -F '        --pull \' scripts/build.sh)" = 1 ] || fail "scripts/build.sh does not have exactly one '        --pull \\' line: the repo's build changed, read it"
        sed -i '/^        --pull \\$/d' scripts/build.sh
        echo "note: --pull removed from the archive copy of scripts/build.sh (CAND_PULL=0): the local base images are used as they are" | tee "$JD/logs/jvm-pull-removed.txt"
    fi
    echo "$(stamp) jvm: scripts/build.sh linux/amd64 3.12, ARCADEDB_TAG=26.11.1@$IMAGE_DIGEST, BUILD_VERSION=$VERSION (the docker daemon does the work: not pinned to $CPUS)"
    ARCADEDB_TAG="26.11.1@$IMAGE_DIGEST" BUILD_VERSION="$VERSION" timeout --kill-after=60 "${CAND_T_JVM_BUILD:-3600}" nice -n 10 bash scripts/build.sh linux/amd64 3.12 > "$JD/logs/jvm-build.log" 2>&1 || {
        first_error_of "$JD/logs/jvm-build.log"
        CL record "$JD" 'jvm.state="BUILD FAILED"' > /dev/null
        fail "scripts/build.sh failed (log $JD/logs/jvm-build.log)"
    }
    shopt -s nullglob
    w=("$W"/src/dist/*.whl)
    [ "${#w[@]}" = 1 ] || fail "expected one wheel in $W/src/dist, got ${#w[@]}"
    [ "$(basename "${w[0]}")" = "$WHEEL_J" ] || fail "unexpected wheel name $(basename "${w[0]}"), wanted $WHEEL_J"
    uv run --no-project --python 3.12 --with packaging python -I "$KIT/check_wheel.py" "${w[0]}" arcadedb-jvm "$VERSION" "$PLAT_RE"
    local br bn miss
    br=$(CL wheel "${w[0]}" --list | grep -E '^arcadedb/jars/arcadedb-python-bridge[^/]*\.jar$' || true)
    [ "$(printf '%s\n' "$br" | grep -c .)" = 1 ] || fail "not exactly one bridge jar in the wheel: [$br]"
    bn=$(CL wheel "${w[0]}" --engine-bn "arcadedb/jars/arcadedb-engine-$ENGINE_VER.jar")
    [ "$bn" = "$ENGINE_SHA" ] || fail "JVM wheel engine buildNumber is [$bn], not $ENGINE_SHA"
    # provenance (memory wheel-jars-come-from-image): the engine jars come from the image; the branch's own Java is the bridge jar, built from this archive
    miss=0
    # shellcheck disable=SC2046
    CL wheel "${w[0]}" --bridge-classes $(plan_get bridge_classes | tr '\n' ' ') > "$JD/logs/jvm-bridge-classes.txt" || miss=1
    cat "$JD/logs/jvm-bridge-classes.txt"
    [ "$miss" = 0 ] || fail "the bridge jar lacks a class of a changed Java file: the wheel does not carry this branch's Java"
    local jre
    jre=$(CL wheel "${w[0]}" --read arcadedb/jre/release | sed -n 's/^JAVA_VERSION=//p' | head -1)
    uvx twine check --strict "${w[0]}"
    mkdir -p "$JD/jvm"
    cp "${w[0]}" "$JD/jvm/$WHEEL_J.new" && mv "$JD/jvm/$WHEEL_J.new" "$JD/jvm/$WHEEL_J"
    [ "$(sha "${w[0]}")" = "$(sha "$JD/jvm/$WHEEL_J")" ] || fail "copy of the JVM wheel differs"
    echo "jvm wheel $WHEEL_J sha256 $(sha "$JD/jvm/$WHEEL_J") engine $bn jre $jre commit $SHA $(stamp)" > "$JD/jvm.done"
    cat "$JD/jvm.done"
    CL record "$JD" 'jvm.state="built"' "jvm.sha256=\"$(sha "$JD/jvm/$WHEEL_J")\"" "jvm.engine=\"$bn\"" "jvm.jre=\"$jre\"" > /dev/null
    cd "$JD"
    stage_end
}

# ---------------------------------------------------------------- native wheel (the workflow's image build and gates)
give_back() { # the container ran as root: give the files back with a throwaway container, no sudo
    docker rm -f -v "cand-$TAG-native" > /dev/null 2>&1 || true # a timeout kills the client, not the container
    docker run --rm --name "cand-$TAG-chown" -v "$JD/work/native:$JD/work/native" "$MX_CONTAINER" chown -R "$(id -u):$(id -g)" "$JD/work/native/lib" "$JD/work/native/m2" "$JD/work/native/src" 2> /dev/null || true
}

build_native() {
    if [ -e "$JD/native.done" ]; then
        echo "native.done exists: the native wheel of $SHA10 is reused"
        return 0
    fi
    if ! native_needed; then
        echo "native: no Java change under native/ (CAND_NATIVE=$NATIVE_MODE): no native image built for $BRANCH"
        CL record "$JD" 'native.state="not built (no native Java change)"' > /dev/null
        return 0
    fi
    local N=$JD/work/native w exe so top lbn psrc X
    under_work "$N"
    rm -rf "$N" && mkdir -p "$N/src" "$N/lib" "$N/record" "$N/m2"
    git -C "$JD/wt" archive "$SHA" | tar -x -C "$N/src"
    prep_native_inputs "$N/src"
    stage_begin native-build "$MEM_NATIVE_BUILD"
    # a bare git dir whose HEAD is the commit: build_wheel.py asks `git rev-parse HEAD` for SOURCE_COMMIT and a git archive has no .git
    git init -q --bare "$N/commit.git"
    printf '%s\n' "$(realpath "$(git -C "$JD/wt" rev-parse --git-common-dir)")/objects" > "$N/commit.git/objects/info/alternates"
    git --git-dir="$N/commit.git" update-ref --no-deref HEAD "$SHA"
    [ "$(git --git-dir="$N/commit.git" rev-parse HEAD)" = "$SHA" ] || fail "commit.git HEAD is not $SHA"
    grep -q -e '-Dnative.opt=-O3' "$N/src/native/scripts/build-image.sh" || fail "build-image.sh of $SHA does not pass -Dnative.opt=-O3"
    # a private Maven repo: the cache of earlier builds minus every com/arcadedb artifact (no SNAPSHOT engine can be reached; the release comes from Central)
    rsync -a --exclude='/repository/com/arcadedb/' "$CB/cache/m2/" "$N/m2/"
    [ ! -e "$N/m2/repository/com/arcadedb" ] || fail "a com/arcadedb tree is in the seeded repo"
    { echo "image $MX_CONTAINER $(docker image inspect --format '{{.Id}}' "$MX_CONTAINER")"; stamp; } > "$JD/logs/native-image-id.txt"
    local memcap=$(( ${MX_XMX%g} + 4 ))g
    trap 'give_back; on_exit' EXIT
    echo "$(stamp) native: docker run $MX_CONTAINER, cpus $CPUS, -m $memcap, XMX=$MX_XMX, MARCH=compatibility, engine $ENGINE_VER from Central"
    timeout --kill-after=60 "${CAND_T_NATIVE_BUILD:-9000}" docker run --rm --name "cand-$TAG-native" --cpuset-cpus "$CPUS" -m "$memcap" --memory-swap "$memcap" \
        -v "$N/src:/work" -v "$G:/graalvm:ro" -v "$N/lib:/out" -v "$N/m2:/root/.m2" \
        -e GRAALVM_HOME_P5=/graalvm -e ARCADEDB_ENGINE_VERSION="$ENGINE_VER" -e MARCH=compatibility -e XMX="$MX_XMX" -e NI_EXTRA="$MX_NI_EXTRA" \
        "$MX_CONTAINER" bash -euo pipefail -c '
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
    ' > "$JD/logs/native-image-run.log" 2>&1 || {
        give_back
        first_error_of "$N/lib/build.log"
        tail -n 40 "$JD/logs/native-image-run.log" >&2 || true
        CL record "$JD" 'native.state="BUILD FAILED"' > /dev/null
        fail "the native image build failed (logs: $JD/logs/native-image-run.log, $N/lib/build.log)"
    }
    give_back
    trap 'on_exit' EXIT
    cat "$N/lib/build.done" "$N/lib/sha256.txt"
    [ -f "$N/lib/libarcadedb.so" ] && [ -f "$N/lib/libjvector-x86_64.so" ] || fail "libarcadedb.so or libjvector-x86_64.so missing in $N/lib"
    exe=$(grep -a -m1 'Executing: .*native-image' "$N/lib/build.log" | tr ' ' '\n' | grep -E '^-O[0-9sS]$' | sort -u | tr '\n' ' ' || true)
    echo "native-image optimisation flags in build.log: [$exe]" | tee "$JD/logs/native-optflags.txt"
    { [ -z "$exe" ] || [ "$exe" = "-O3 " ]; } || fail "the image was not built with exactly -O3 (saw: $exe)"
    for so in "$N"/lib/*.so; do # the workflow's "Glibc floor of the libraries" gate
        top="$(objdump -T "$so" | grep -Eo 'GLIBC_[0-9]+\.[0-9]+(\.[0-9]+)?' | sort -uV | tail -n 1)"
        echo "$(basename "$so"): highest $top"
        [ "$(printf '%s\nGLIBC_2.28\n' "$top" | sort -V | tail -n 1)" = "GLIBC_2.28" ] || fail "$so needs $top, above the manylinux_2_28 floor"
    done
    lbn=$(grep -a -o 'buildNumber = [0-9a-fA-F]*' "$N/lib/libarcadedb.so" | sort -u)
    [ "$(printf '%s\n' "$lbn" | grep -c .)" = 1 ] || fail "libarcadedb.so carries not exactly one buildNumber: $lbn"
    [ "${lbn#buildNumber = }" = "$ENGINE_SHA" ] || fail "libarcadedb.so carries [$lbn], not $ENGINE_SHA: Central's $ENGINE_VER is not the post2/post3 engine build"
    cd "$N/src"
    build_wheel() {
        GIT_DIR="$N/commit.git" uv run --no-project --python 3.12 python native/wheel/build_wheel.py --lib-dir "$N/lib" --version "$VERSION" --engine "$ENGINE_VER" \
            --graalvm-home "$G" --m2-repo "$N/m2/repository" --notices-out "$N/record/THIRD_PARTY_NOTICES.generated.md" --modules-out "$N/record/jdk-modules.txt" --out "$N/wheel" "$@"
    }
    if ! build_wheel > "$JD/logs/native-wheel.log" 2>&1; then
        tail -n 30 "$JD/logs/native-wheel.log" >&2
        grep -q "THIRD_PARTY_NOTICES.md is out of date" "$JD/logs/native-wheel.log" || fail "the wheel build failed for a reason other than the notices check"
        echo "notices check failed: wheel built with --skip-notices-check (licence metadata only, not a tested property)" | tee "$JD/NOTICES-CHECK-SKIPPED.txt"
        rm -rf "$N/wheel"
        build_wheel --skip-notices-check > "$JD/logs/native-wheel-skipnotices.log" 2>&1 || fail "the wheel build failed again with --skip-notices-check"
    fi
    shopt -s nullglob
    w=("$N"/wheel/dist/*.whl)
    [ "${#w[@]}" = 1 ] || fail "expected one wheel in $N/wheel/dist, got ${#w[@]}"
    [ "$(basename "${w[0]}")" = "$WHEEL_N" ] || fail "unexpected wheel name $(basename "${w[0]}"), wanted $WHEEL_N"
    uvx auditwheel show "${w[0]}" | tee "$N/record/auditwheel.txt"
    tr -s '[:space:]' ' ' < "$N/record/auditwheel.txt" > "$N/record/auditwheel.flat"
    grep -F 'consistent with the following platform tag' "$N/record/auditwheel.flat" > /dev/null || fail "auditwheel does not grant a platform tag"
    if grep -Eiq 'instruction set|x86_64_v[0-9]' "$N/record/auditwheel.flat"; then fail "auditwheel reports an ISA warning: the image is not baseline x86-64"; fi
    CL wheel "${w[0]}" --list > "$N/record/wheel-files.txt"
    grep -Fx "arcadedb/_native/libarcadedb.so" "$N/record/wheel-files.txt" > /dev/null || fail "libarcadedb.so is not in the wheel"
    grep -Fx "arcadedb/_native/libjvector-x86_64.so" "$N/record/wheel-files.txt" > /dev/null || fail "libjvector-x86_64.so is not in the wheel"
    uvx twine check --strict "${w[0]}"
    uv run --no-project --python 3.12 --with packaging python -I "$KIT/check_wheel.py" "${w[0]}" arcadedb "$VERSION" "$PLAT_RE"
    X=$N/verify
    rm -rf "$X" && mkdir -p "$X"
    CL wheel "${w[0]}" --extract "$X" arcadedb/_build_info.py arcadedb/_native/libarcadedb.so
    psrc=$(sed -n 's/^SOURCE_COMMIT = "\([0-9a-f]*\)".*/\1/p' "$X/arcadedb/_build_info.py")
    [ "$psrc" = "$SHA" ] || fail "SOURCE_COMMIT of the wheel is [$psrc], not $SHA"
    cmp "$X/arcadedb/_native/libarcadedb.so" "$N/lib/libarcadedb.so" || fail "the wheel's library differs from the image build's"
    docker run --rm --name "cand-$TAG-smoke" --cpuset-cpus "$CPUS" -e UV_PYTHON_DOWNLOADS=never -v "$(command -v uv):/usr/local/bin/uv:ro" -v "$N/wheel/dist:/wheel:ro" \
        -v "$N/src/scripts/smoke_wheel.py:/smoke_wheel.py:ro" "$MX_CONTAINER" bash -euo pipefail -c '
      ldd --version | sed -n 1p
      cd /tmp
      uv run --no-project --no-index --python /opt/python/cp312-cp312/bin/python --with /wheel/*.whl python /smoke_wheel.py'
    mkdir -p "$JD/native"
    cp "${w[0]}" "$JD/native/$WHEEL_N.new" && mv "$JD/native/$WHEEL_N.new" "$JD/native/$WHEEL_N"
    [ "$(sha "${w[0]}")" = "$(sha "$JD/native/$WHEEL_N")" ] || fail "copy of the native wheel differs"
    rsync -a --exclude='/repository/com/arcadedb/' "$N/m2/" "$CB/cache/m2/" || true
    echo "native wheel $WHEEL_N sha256 $(sha "$JD/native/$WHEEL_N") engine $ENGINE_SHA source $psrc $(stamp)" > "$JD/native.done"
    cat "$JD/native.done"
    CL record "$JD" 'native.state="built"' "native.sha256=\"$(sha "$JD/native/$WHEEL_N")\"" > /dev/null
    cd "$JD"
    stage_end
}

# ---------------------------------------------------------------- tests: the selection CI runs for each wheel
SRC=
RED=0
note() { echo "$*" | tee -a "$JD/test-logs/SUMMARY.txt"; }
scope() { # MEM_GB : the command prefix of a memory-capped, pinned host stage (a user scope exists on the mini; a laptop dry run has no cgroup)
    if [ -z "${CAND_NOSCOPE:-}" ] && command -v systemd-run > /dev/null; then
        printf '%s\0' systemd-run --user --scope --quiet --collect -p "MemoryMax=${1}G" -p MemorySwapMax=0 --
    fi
    printf '%s\0' taskset -c "$CPUS" nice -n 10
}

stage_jvm() { # NAME PY TIMEOUT_S ARGS...
    local name=$1 py=$2 limit=$3 rc=0 grc=0 jw=$JD/jvm/$WHEEL_J L=$JD/test-logs
    shift 3
    stage_begin "test-$name" "$MEM_JVM_TEST"
    note "$(stamp) stage $name start (python $py, cpus $CPUS)"
    local pre=()
    while IFS= read -r -d '' x; do pre+=("$x"); done < <(scope "$MEM_JVM_TEST")
    (cd "$SRC" && timeout --kill-after=60 "$limit" "${pre[@]}" uv run --no-project --python "$py" --reinstall-package arcadedb-jvm --with "${jw}[test]" \
        python -m pytest "$@" -p no:cacheprovider --tb=short --junitxml="$L/$name.xml") > "$L/$name.log" 2>&1 || rc=$?
    jvm_guards "$name" > "$L/$name.guards.txt" 2>&1 || grc=$?
    tee -a "$L/SUMMARY.txt" < "$L/$name.guards.txt"
    CL junit "$L/$name.xml" > "$L/$name.json" 2> /dev/null || echo '{}' > "$L/$name.json"
    CL record "$JD" "tests.$name=@$L/$name.json" "tests.$name.rc=$rc" "tests.$name.guard_rc=$grc" > /dev/null
    note "$(stamp) stage $name end: pytest rc=$rc guards rc=$grc"
    if [ "$rc" != 0 ] || [ "$grc" != 0 ]; then RED=1; fi
    stage_end
}

jvm_guards() { # NAME : the skip guards of test-jvm.yml on the junit XML, and the counts
    local xml=$JD/test-logs/$1.xml total failed skipped errors imp
    [ -s "$xml" ] || { echo "no junit XML for $1"; return 1; }
    total=$(grep -oE 'tests="[0-9]+"' "$xml" | grep -oE '[0-9]+' | head -1)
    failed=$(grep -oE 'failures="[0-9]+"' "$xml" | grep -oE '[0-9]+' | head -1)
    skipped=$(grep -oE 'skipped="[0-9]+"' "$xml" | grep -oE '[0-9]+' | head -1)
    errors=$(grep -oE 'errors="[0-9]+"' "$xml" | grep -oE '[0-9]+' | head -1)
    echo "$1: tests=${total:-0} failures=${failed:-0} errors=${errors:-0} skipped=${skipped:-0}"
    [ "${total:-0}" -gt 0 ] || { echo "$1: no test ran (an empty run passes for nothing)"; return 1; }
    imp=$(grep -oE 'could not import .[a-zA-Z0-9_.]+.' "$xml" | sort -u || true)
    if [ -n "$imp" ]; then echo "$1: tests skipped because dependencies are missing: $imp"; return 1; fi
    uv run --no-project --python 3.12 python -I "$SRC/scripts/check_test_skips.py" "$xml" --platform linux/amd64 || return 1
    [ "${failed:-0}" = 0 ] && [ "${errors:-0}" = 0 ] || return 1
}

parity_gate() { # TSV KEY PY : the awk gate of test-native.yml
    [ -s "$1" ] || { echo "no parity table $1"; return 1; }
    KEY=$2 PY=$3 awk -F'\t' '
    NR == 1 { next }
    $1 == "TOTAL" { passed = $2; failed = $3; err = $4; notyet = $5; na = $6; skipped = $7; tot = 1; next }
    $8 ~ /^FLAKY-CRASH/ { flaky = flaky " " $1 "(" $8 ")"; next }
    $8 != "" { bad = bad " " $1 "(" $8 ")" }
    END {
      if (!tot) { print "no TOTAL row" > "/dev/stderr"; exit 1 }
      printf "parity %s py%s: passed=%s failed=%s error=%s notyet=%s na_jvm=%s skipped=%s\n", ENVIRON["KEY"], ENVIRON["PY"], passed, failed, err, notyet, na, skipped
      if (flaky != "") printf "FLAKY-CRASH (passed on the one retry):%s\n", flaky
      if (bad != "") { print "files with a status:" bad > "/dev/stderr"; exit 1 }
      if (passed + 0 == 0 || failed + 0 != 0 || err + 0 != 0) exit 1
      if (skipped + 0 != 0) { print "skipped tests that are neither NOTYET nor NA-JVM: " skipped > "/dev/stderr"; exit 1 }
    }' "$1"
}

stage_native() { # NAME TIMEOUT_S FILES_CSV_OR_EMPTY
    local name=$1 limit=$2 files=$3 rc=0 grc=0 L=$JD/test-logs nw=$JD/native/$WHEEL_N tsv=$JD/test-logs/$1.tsv
    stage_begin "test-$name" "$MEM_NATIVE_TEST"
    note "$(stamp) stage $name start (python $NATIVE_PY, cpus $CPUS)"
    local files_arg=() pre=()
    [ -z "$files" ] || files_arg=(--files "$files")
    while IFS= read -r -d '' x; do pre+=("$x"); done < <(scope "$MEM_NATIVE_TEST")
    (cd "$SRC" && timeout --kill-after=60 "$limit" "${pre[@]}" uv run --no-project --python "$NATIVE_PY" --reinstall-package arcadedb --with "$nw" --with pytest --with setuptools --with numpy --with requests \
        --with jpype1 --with pyarrow --with polars --with pandas --with duckdb --with networkx --with "psycopg[binary]" --with adbc-driver-postgresql \
        --with redis --with neo4j --with ladybug \
        python native/wheel/parity_wheel.py --repo "$SRC" --out "$tsv" --cores "$CPUS" ${files_arg[@]+"${files_arg[@]}"}) > "$L/$name.log" 2>&1 || rc=$?
    parity_gate "$tsv" linux-x86_64 "$NATIVE_PY" > "$L/$name.guards.txt" 2>&1 || grc=$?
    tee -a "$L/SUMMARY.txt" < "$L/$name.guards.txt"
    CL junit --tsv "$tsv" "${tsv%.tsv}-xml" > "$L/$name.json" 2> /dev/null || echo '{}' > "$L/$name.json"
    CL record "$JD" "tests.$name=@$L/$name.json" "tests.$name.rc=$rc" "tests.$name.guard_rc=$grc" > /dev/null
    note "$(stamp) stage $name end: parity rc=$rc gate rc=$grc"
    if [ "$rc" != 0 ] || [ "$grc" != 0 ]; then RED=1; fi
    stage_end
}

skip_stage() { # NAME REASON
    note "$(stamp) stage $1 SKIPPED: $2"
    CL record "$JD" "tests.$1.skipped_stage=\"$2\"" > /dev/null
}

run_tests() { # WHICH: changed | full | all
    local which=${1:-all} py f
    SRC=$JD/work/test-src
    under_work "$SRC"
    rm -rf "$SRC" && mkdir -p "$SRC"
    git -C "$JD/wt" archive "$SHA" | tar -x -C "$SRC" || fail "git archive of $SHA failed"
    [ -f "$SRC/tests/conftest.py" ] && [ -f "$SRC/native/wheel/parity_wheel.py" ] || fail "the archive in $SRC is not the repository"
    local CHANGED JVM_FILES NATIVE_FILES NATIVE_CSV
    mapfile -t CHANGED < <(plan_get changed_tests)
    [ "${#CHANGED[@]}" -ge 1 ] && [ -n "${CHANGED[0]}" ] || fail "no changed test file between $BASE_TAG and $SHA (an empty list would pass for nothing)"
    mapfile -t JVM_FILES < <(uv run --no-project --python 3.12 python -I "$KIT/select_tests.py" "$SRC" jvm "${CHANGED[@]}" 2> "$JD/test-logs/select-jvm.txt")
    mapfile -t NATIVE_FILES < <(uv run --no-project --python 3.12 python -I "$KIT/select_tests.py" "$SRC" native "${CHANGED[@]}" 2> "$JD/test-logs/select-native.txt")
    { [ -n "${JVM_FILES[0]:-}" ] || [ -n "${NATIVE_FILES[0]:-}" ]; } || fail "no changed test file is collected by either wheel (see $JD/test-logs/select-*.txt)"
    NATIVE_CSV=$(IFS=,; echo "${NATIVE_FILES[*]:-}")
    {
        echo "commit $SHA, version $VERSION, side $SIDE, started $(stamp)"
        echo "changed test files (${#CHANGED[@]}): ${CHANGED[*]}"
        echo "JVM changed: ${JVM_FILES[*]:-}"
        echo "native changed: ${NATIVE_FILES[*]:-}"
        cat "$JD/test-logs/select-jvm.txt" "$JD/test-logs/select-native.txt"
    } | tee "$JD/test-logs/SUMMARY.txt"
    if [ "$which" != full ]; then
        if [ ! -s "$JD/jvm/$WHEEL_J" ]; then skip_stage jvm-changed "no JVM wheel"
        elif [ -z "${JVM_FILES[0]:-}" ]; then skip_stage jvm-changed "no changed test file is collected by the JVM wheel"
        else for py in $PYTHONS; do stage_jvm "jvm-changed-py${py//./}" "$py" "${CAND_T_JVM_CHANGED:-3600}" "${JVM_FILES[@]/#/tests/}"; done; fi
        if [ ! -s "$JD/native/$WHEEL_N" ]; then skip_stage native-changed "no native wheel (no Java change under native/, or CAND_NATIVE=never)"
        elif [ -z "${NATIVE_FILES[0]:-}" ]; then skip_stage native-changed "no changed test file is collected by the native wheel"
        else stage_native native-changed "${CAND_T_NATIVE_CHANGED:-3600}" "$NATIVE_CSV"; fi
    fi
    if [ "$which" != changed ]; then
        if [ "$SIDE" = jvm ] || [ "$SIDE" = both ]; then
            if [ -s "$JD/jvm/$WHEEL_J" ]; then for py in $PYTHONS; do stage_jvm "jvm-full-py${py//./}" "$py" "${CAND_T_JVM_FULL:-7200}" tests/; done; else skip_stage jvm-full "no JVM wheel"; fi
        fi
        if [ "$SIDE" = native ] || [ "$SIDE" = both ]; then
            if [ -s "$JD/native/$WHEEL_N" ]; then stage_native native-full "${CAND_T_NATIVE_FULL:-9000}" ""; else skip_stage native-full "no native wheel (no Java change under native/, or CAND_NATIVE=never)"; fi
        fi
    fi
    note "$(stamp) test stages ran; red=$RED"
    CL record "$JD" "tests_ran=\"$(stamp)\"" "red=$RED" > /dev/null
    CL finish "$JD" | tee -a "$JD/test-logs/SUMMARY.txt" > /dev/null
    if [ "$RED" = 0 ]; then echo "all green $(stamp)" > "$JD/tests.pass"; else rm -f "$JD/tests.pass"; fi
    return "$RED"
}

# ---------------------------------------------------------------- queue
cmd_queue() {
    local file=${1:?queue file} line b side n=0 rc id qd
    [ -f "$file" ] || die "no queue file $file"
    need_until
    guard_or_refuse > /dev/null
    id=$(date +%Y%m%d-%H%M%S)
    qd=$CB/queue/$id
    mkdir -p "$qd"
    echo $$ > "$qd/queue.pid"
    echo "queue $id: $file until $CAND_UNTIL (kill switch: touch $qd/STOP or $CB/STOP)"
    while IFS= read -r line || [ -n "$line" ]; do
        case "$line" in '' | \#*) continue ;; esac
        b=$(printf '%s' "$line" | cut -d'|' -f1 | tr -d ' ')
        side=$(printf '%s' "$line" | cut -d'|' -f2 | tr -d ' ')
        n=$((n + 1))
        if [ -e "$qd/STOP" ] || [ -e "$CB/STOP" ]; then echo "queue stopped by a kill switch file before $b"; break; fi
        if [ "$(date +%s)" -gt "$UNTIL_E" ]; then echo "queue: the deadline $CAND_UNTIL has passed before $b: the rest is not run"; break; fi
        if ! CL guard > "$qd/guard.txt" 2>&1; then echo "queue: the host is no longer idle before $b: the rest is not run"; cat "$qd/guard.txt"; break; fi
        echo "$(stamp) queue item $n: $b (side ${side:-both})"
        rc=0
        env -u CAND_SESSION CAND_SIDE=${side:-both} CAND_UNTIL="$CAND_UNTIL" bash "$0" run "$b" > "$qd/$n-$(printf '%s' "${b%%@*}" | tr '/' '_').log" 2>&1 || rc=$?
        echo "$(stamp) queue item $n: $b ended rc=$rc"
    done < "$file"
    echo "queue $id finished $(stamp)"
    CL table --order "$file" | tee "$qd/SUMMARY.md"
    rm -f "$qd/queue.pid"
}

# ---------------------------------------------------------------- the rest
cmd_check() {
    local bad=0 net=${1:-}
    ok() { echo "PASS  $*"; }
    no() { echo "FAIL  $*"; bad=1; }
    for t in git docker uv uvx timeout tar sha256sum rsync objdump taskset systemd-run setsid curl flock "$PY"; do command -v "$t" > /dev/null 2>&1 && ok "$t found" || no "$t not found"; done
    command -v unzip > /dev/null 2>&1 && echo "INFO  unzip present (not used: wheels are read with zipfile)" || echo "INFO  no unzip on this host (not needed: wheels are read with zipfile)"
    for p in $PYTHONS 3.12; do uv python find "$p" > /dev/null 2>&1 && ok "uv finds python $p (UV_PYTHON_DOWNLOADS=never)" || no "no python $p for uv (a download is off)"; done
    [ "$(docker image inspect --format '{{.Id}}' "$IMAGE_TAG" 2> /dev/null)" = "$IMAGE_DIGEST" ] && ok "$IMAGE_TAG is the post2/post3 engine image" || no "local $IMAGE_TAG is not $IMAGE_DIGEST"
    for i in eclipse-temurin:25-jdk python:3.12-slim; do docker image inspect "$i" > /dev/null 2>&1 && ok "base image $i is local" || no "base image $i is not local (CAND_PULL=1 downloads)"; done
    docker image inspect quay.io/pypa/manylinux_2_28_x86_64:latest > /dev/null 2>&1 && ok "manylinux_2_28 image is local" || no "manylinux_2_28 image missing: cand.sh fetch"
    ls -d "$CB"/tools/graalvm-*/ > /dev/null 2>&1 && ok "a GraalVM is under $CB/tools" || no "no GraalVM under $CB/tools: cand.sh fetch"
    if git -C "$REPO" rev-parse --git-dir > /dev/null 2>&1; then git -C "$REPO" remote -v | grep -qi 'ArcadeData/arcadedb-python' && ok "repo $REPO has a remote at ArcadeData/arcadedb-python ($REMOTE used)" || no "repo $REPO has no remote at ArcadeData/arcadedb-python (CAND_REPO, CAND_REMOTE)"; else no "no repository at $REPO: cand.sh fetch clones $REPO_URL (bare)"; fi
    local free
    free=$(df --output=avail -BG "$(dirname "$CB")" | tail -1 | tr -dc 0-9)
    [ "${free:-0}" -ge 60 ] && ok "disk free ${free} GiB beside $CB" || no "disk free ${free:-?} GiB < 60"
    echo "INFO  MemAvailable $(awk '/MemAvailable/{printf "%.1f", $2/1048576}' /proc/meminfo) GiB; floor $FLOOR_GB; slots [$SLOTS]; reserves jvm-build $MEM_JVM_BUILD native-build $MEM_NATIVE_BUILD tests $MEM_JVM_TEST/$MEM_NATIVE_TEST GiB"
    if [ -z "${CAND_NOSCOPE:-}" ]; then systemd-run --user --scope --quiet --collect -p MemoryMax=64M -p MemorySwapMax=0 -- true && ok "systemd-run --user --scope with MemoryMax works" || no "no memory-capped user scope"; fi
    if CL guard > /dev/null 2>&1; then ok "guard: the host is idle right now"; else echo "INFO  guard refuses right now (expected while a cell or lane runs):"; CL guard | sed 's/^/        /'; fi
    if [ "$net" = --net ]; then
        for b in $(grep -v '^#' "$KIT/queue-post4.txt" | cut -d'|' -f1 | tr -d ' '); do git -C "$REPO" ls-remote --exit-code "$REMOTE" "refs/heads/$b" > /dev/null 2>&1 && ok "origin has $b" || no "origin has no $b"; done
    fi
    return "$bad"
}

cmd_fetch() { # the only step that downloads outside a build; guard first, niced
    need_until
    guard_or_refuse > /dev/null
    mkdir -p "$CB/tools/dl" "$CB/tools/matrix-src"
    if ! git -C "$REPO" rev-parse --git-dir > /dev/null 2>&1; then nice -n 19 git clone --bare --quiet "$REPO_URL" "$REPO" || die "git clone --bare $REPO_URL failed"; fi
    git -C "$REPO" fetch --no-tags --quiet "$REMOTE" "+refs/tags/$BASE_TAG:refs/cand/base/$BASE_TAG" || die "git fetch of $BASE_TAG failed"
    rm -rf "$CB/tools/matrix-src" && mkdir -p "$CB/tools/matrix-src"
    git -C "$REPO" archive "refs/cand/base/$BASE_TAG" scripts/select_native_matrix.py .github/workflows/test-native.yml | tar -x -C "$CB/tools/matrix-src"
    local mx
    mx=$(CL matrix "$CB/tools/matrix-src") || die "reading the native matrix of $BASE_TAG failed"
    eval "$mx"
    if docker image inspect "$MX_CONTAINER" > /dev/null 2>&1; then echo "image $MX_CONTAINER is local"; else nice -n 19 docker pull "$MX_CONTAINER"; fi
    local gd=$CB/tools/graalvm-$MX_GRAALVM_VERSION
    if [ -f "$gd.sha256" ] && [ "$(tr -d ' \n' < "$gd.sha256")" = "$MX_SHA256" ] && [ -n "$(find "$gd" -maxdepth 3 -name release 2> /dev/null | head -1)" ]; then
        echo "GraalVM $MX_GRAALVM_VERSION is in place"
    else
        nice -n 19 curl -fsSL --retry 5 --retry-all-errors --retry-delay 5 -o "$CB/tools/dl/graalvm.archive" "$MX_GRAALVM_BASE/$MX_ASSET" || die "download of $MX_GRAALVM_BASE/$MX_ASSET failed"
        echo "$MX_SHA256  $CB/tools/dl/graalvm.archive" | sha256sum -c - || die "the GraalVM tarball does not match the sha256 of select_native_matrix.py"
        rm -rf "$gd" && mkdir -p "$gd"
        nice -n 19 tar -xzf "$CB/tools/dl/graalvm.archive" -C "$gd"
        echo "$MX_SHA256" > "$gd.sha256"
        rm -f "$CB/tools/dl/graalvm.archive"
    fi
    echo "fetch ok: $(stamp). The builds themselves still reach Maven Central (engine $ENGINE_VER), PyPI and astral.sh (uv), Debian apt, the AlmaLinux mirror (dnf) for what is not cached."
}

cmd_status() {
    echo "kill switch: $([ -e "$CB/STOP" ] && echo "ON ($CB/STOP)" || echo off); lane-kit switch: $([ -e "${CAND_AB_LANES:-$HOME/ab-lanes}/STOP" ] && echo ON || echo off)"
    CL guard | sed 's/^/guard: /' || true
    echo "slots:"
    for f in "$CB"/.slots/*.json; do if [ -e "$f" ]; then sed 's/^ *//' "$f" | tr -d '\n'; echo; fi; done
    echo "jobs:"
    for f in $(find "$CB" -maxdepth 5 -name job.pid 2> /dev/null); do echo "  running: $(dirname "$f")  $(cat "$(dirname "$f")/STATE" 2> /dev/null || true)"; done
    CL table
}

cmd_stop() {
    local what=${1:-}
    [ -n "$what" ] || die "stop BRANCH[@SHA] | all"
    if [ "$what" = all ]; then mkdir -p "$CB" && : > "$CB/STOP" && echo "kill switch ON: $CB/STOP (every job stops within seconds; none starts; cand.sh kill-switch off clears it)"; return 0; fi
    parse_target "$what"
    local d t0=$SECONDS
    for d in $(find "$CB/$BRANCH" -maxdepth 2 -name job.pid -printf '%h\n' 2> /dev/null); do
        : > "$d/STOP"
        while [ $((SECONDS - t0)) -lt 90 ] && [ -e "$d/job.pid" ]; do sleep 2; done
        echo "$d: $([ -e "$d/job.pid" ] && echo 'STILL RUNNING after 90 s' || echo stopped)"
    done
}

cmd_clean() {
    parse_target "${1:?branch}"
    local d
    for d in $(find "$CB/$BRANCH" -maxdepth 1 -mindepth 1 -type d); do
        [ ! -e "$d/job.pid" ] || { echo "skip $d: a job runs"; continue; }
        [ -z "$PIN_SHA" ] || [ "$(basename "$d")" = "${PIN_SHA:0:10}" ] || continue
        case "$d" in "$CB"/*) ;; *) die "refusing $d" ;; esac
        rm -rf "${d:?}/work" 2> /dev/null || echo "note: $d/work has files this user cannot remove (a container ran as root); give_back chowns them at the end of a native build, so look at the log of that build"
        [ ! -e "$d/wt" ] || git -C "$REPO" worktree remove --force "$d/wt" 2> /dev/null || true
        git -C "$REPO" worktree prune
        echo "cleaned $d (wheels and results stay)"
    done
}

job_session() { # re-exec as a session leader once: the watcher kills the job's whole process group
    if [ -z "${CAND_SESSION:-}" ]; then export CAND_SESSION=1; exec setsid -w bash "$0" "$@"; fi
}

cmd=${1:-}
[ $# -gt 0 ] && shift
case $cmd in
check) cmd_check "${1:-}" ;;
fetch) cmd_fetch ;;
guard) CL guard ;;
build)
    job_session "$cmd" "$@"
    parse_target "${1:?branch}"; start_job
    build_jvm
    build_native
    CL record "$JD" "built=\"$(stamp)\"" > /dev/null
    ;;
test)
    job_session "$cmd" "$@"
    parse_target "${1:?branch}"; start_job
    [ -s "$JD/jvm/$WHEEL_J" ] || [ -s "$JD/native/$WHEEL_N" ] || fail "no wheel in $JD: cand.sh build first"
    run_tests "${2:-all}"
    ;;
run)
    job_session "$cmd" "$@"
    parse_target "${1:?branch}"; start_job
    build_jvm
    build_native
    CL record "$JD" "built=\"$(stamp)\"" > /dev/null
    run_tests all
    ;;
queue) job_session "$cmd" "$@"; cmd_queue "${1:-}" ;;
status) cmd_status ;;
stop) cmd_stop "${1:-}" ;;
kill-switch)
    case ${1:-} in on) mkdir -p "$CB" && : > "$CB/STOP" && echo "kill switch ON: $CB/STOP" ;; off) rm -f "$CB/STOP" && echo "kill switch off" ;; *) die "kill-switch on|off" ;; esac
    ;;
clean) cmd_clean "${1:-}" ;;
*) sed -n 2,20p "$0"; exit 2 ;;
esac
