# sourced by the 0N-*.sh scripts of $BUILD_SCRATCH/graal-master-e9274fd5f8
# MEASUREMENT-ONLY toolchain: GraalVM CE built from oracle/graal master at the merge of PR #14786 (fix for our oracle/graal#14751), used to build a
# native ArcadeDB wheel WITHOUT -H:-VectorAPISupport. Never shipped: we do not release a wheel built with an unreleased toolchain.
# Licence rule: GraalVM CE only (GPLv2 + Classpath Exception); labsjdk-ce is the CE base JDK. No Oracle GraalVM anywhere.
B=$BUILD_SCRATCH/graal-master-e9274fd5f8
SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)   # the scripts' own folder (repo; not S: 05-verify.sh uses S); B holds only outputs (2026-10-31: scripts moved out of B on 2026-10-30)
N=$BUILD_SCRATCH/native-e353330c5c                  # the existing local native build (flag ON): reference wheel in $N/dist, engine jars in $N/m2
OLD_WHEEL_DIR=$N/dist
OLD_LIB=$N/lib/libarcadedb.so
NWT=$BUILD_SCRATCH/wt-native-e353330c5c             # arcadedb-python worktree of that build (read only here; $BWT is our own worktree)
BWT=$B/bindings                                             # new detached worktree of the same commit (01-fetch.sh), so native/target is not shared with $N
WANT_ENGINE=e353330c5c802419c58aa6590c0ac45a997caa51
WANT_PY=4d012f3114
ENGINE_VER=26.11.1-SNAPSHOT
WHEEL_VER=26.11.1.dev0
# the toolchain
GRAAL_URL=https://github.com/oracle/graal.git
GRAAL_SHA=e9274fd5f87c23621c2d9611a915bc2e315ed0b8          # merge commit of oracle/graal#14786 ("Stop Vector API stamp propagation at phis requiring boxing"), 2026-10-28 03:09 UTC
MX_TAG=7.88.0                                               # common.json mx_version at GRAAL_SHA
JDK_TAG=jvmci-25.5-b24                                      # common.json jdks.labsjdk-ce-latest at GRAAL_SHA
JDK_FILE=labsjdk-ce-25.0.4.1.1+1-jvmci-25.5-b24-linux-amd64.tar.gz
COMPONENTS=ni,tflsm                                         # as the G1 study (repros/graal-g1-20261024): native-image plus the Truffle SVM macro
IMAGE=quay.io/pypa/manylinux_2_28_x86_64:latest             # builds the toolchain AND the image: binaries must run on glibc 2.28 (an ubuntu-built GraalVM cannot run in the manylinux container)
G=$B/graalvm                                                # the finished GraalVM CE home (02), mounted at /graalvm in the image build
M2=$B/m2/repository
ENGINE_JAR=$M2/com/arcadedb/arcadedb-engine/$ENGINE_VER/arcadedb-engine-$ENGINE_VER.jar
mkdir -p "$B/logs" "$B/record"
# give root-owned output of a container back to the user (a throwaway container, no sudo), as in $N/common.sh
give_back() {
  docker run --rm -v "$B:$B" "$IMAGE" chown -R "$(id -u):$(id -g)" "$B" 2> /dev/null || true
}
check_trees() {
  [ "$(git -C "$BWT" rev-parse HEAD | cut -c1-10)" = "$WANT_PY" ] || { echo "bindings worktree $BWT is not at $WANT_PY (run 01-fetch.sh)" >&2; return 1; }
  [ -z "$(git -C "$BWT" status --porcelain --untracked-files=no)" ] || { echo "bindings worktree $BWT has tracked changes" >&2; return 1; }
  [ -f "$ENGINE_JAR" ] || { echo "engine jar missing: $ENGINE_JAR (01-fetch.sh copies com/arcadedb of $N/m2)" >&2; return 1; }
  [ "$(unzip -p "$ENGINE_JAR" com/arcadedb/arcadedb.properties | sed -n 's/^buildNumber *= *//p' | tr -d ' \r')" = "$WANT_ENGINE" ] ||
    { echo "buildNumber of $ENGINE_JAR is not $WANT_ENGINE" >&2; return 1; }
}
need_done() { [ -f "$B/$1.done" ] || { echo "$1.done missing: run the earlier step first" >&2; exit 1; }; }
# 03/04/05 build and verify one variant each: VARIANT=compat (MARCH=compatibility, what the shipped wheel promises) or VARIANT=v3 (MARCH=x86-64-v3; gergo- on
# oracle/graal#14751: compatibility is not a good mode for SIMD code). Outputs are kept apart: lib-<V>, dist-<V>, wheel-<V>, record/<V>, 0N-<V>.done.
variant_init() {
  case "${VARIANT:-}" in
    compat) MARCH=compatibility ;;
    v3) MARCH=x86-64-v3 ;;
    *) echo "set VARIANT=compat or VARIANT=v3" >&2; return 1 ;;
  esac
  LIBD=$B/lib-$VARIANT; DIST=$B/dist-$VARIANT; WHLD=$B/wheel-$VARIANT; REC=$B/record/$VARIANT
  mkdir -p "$REC" "$LIBD"
}
