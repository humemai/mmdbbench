# sourced by the 0N-*.sh scripts of the matched dev pair, bindings dd45b53947 + engine e353330c5c (2026-11-01).
# Run order: 01-prepare, 02-native-image, 03-wheel, 04-verify (native, outputs in $N), 05-jvm-build, 06-jvm-verify (JVM, outputs in $P), 07-pair (assembles $P).
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/matched-pair-dd45b53947-e353330c5c-20261101
N=$BUILD_SCRATCH/native-dd45b53947-e353330c5c                    # native build tree (disk, never /tmp)
P=$BUILD_SCRATCH/merged-wheels-pair-dd45b53947-e353330c5c        # JVM build tree and the assembled pair
PYREPO=$REPOS/humemai/arcadedb-python                            # clone of ArcadeData/arcadedb-python; only read through git archive / alternates
WANT_PY=dd45b53947
WANT_PY_FULL=dd45b539473b74e66baaf447ee89ece68c79ee65
WANT_ENGINE=e353330c5c802419c58aa6590c0ac45a997caa51
ENGINE_VER=26.11.1-SNAPSHOT
WHEEL_VER=26.11.1.dev0
G=$BUILD_SCRATCH/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1   # GraalVM CE 25.4.4.1.1, scripts/select_native_matrix.py GRAALVM_VERSION
IMAGE=quay.io/pypa/manylinux_2_28_x86_64:latest                          # matrix.container of scripts/select_native_matrix.py (linux-x86_64)
OLD_NATIVE=$BUILD_SCRATCH/native-e353330c5c                      # the previous pair's native tree: its private Maven repo holds the engine e353330c5c
JARS=$BUILD_SCRATCH/jars-e353330c5c/arcadedb-lib                 # engine e353330c5c distribution lib (JVM wheel input, JAR_LIB_DIR)
WHEEL_N=arcadedb-$WHEEL_VER-py3-none-manylinux_2_28_x86_64.whl
WHEEL_J=arcadedb_jvm-$WHEEL_VER-py3-none-manylinux_2_28_x86_64.whl
M2=$N/m2/repository
ENGINE_JAR=$M2/com/arcadedb/arcadedb-engine/$ENGINE_VER/arcadedb-engine-$ENGINE_VER.jar
# buildNumber of an engine jar (com/arcadedb/arcadedb.properties inside it); no JVM
engine_bn() { unzip -p "$1" com/arcadedb/arcadedb.properties | sed -n 's/^buildNumber *= *//p' | tr -d ' \r'; }
# git archive of the bindings commit into an empty directory $1 (never a working tree)
archive_to() {
  [ "$(git -C "$PYREPO" rev-parse --verify "$WANT_PY_FULL^{commit}")" = "$WANT_PY_FULL" ] || { echo "$WANT_PY_FULL is not in $PYREPO (git fetch origin there)" >&2; return 1; }
  rm -rf "$1" && mkdir -p "$1" && git -C "$PYREPO" archive "$WANT_PY_FULL" | tar -x -C "$1"
}
# a bare git dir whose HEAD is the bindings commit (objects borrowed from $PYREPO through alternates): native/wheel/build_wheel.py asks `git rev-parse HEAD`
# for SOURCE_COMMIT and a git archive has no .git; with GIT_DIR=$1 set it reads the real commit while the source tree stays exactly the archive
make_gitdir() {
  rm -rf "$1" && git init -q --bare "$1" && echo "$PYREPO/.git/objects" > "$1/objects/info/alternates" &&
    git --git-dir="$1" update-ref --no-deref HEAD "$WANT_PY_FULL" && [ "$(git --git-dir="$1" rev-parse HEAD)" = "$WANT_PY_FULL" ]
}
# the tree $2 equals the commit of git dir $1: no tracked file differs (and, unless $3 = tracked, nothing extra: the archive is exact)
tree_is_commit() {
  local idx diff extra=""; idx=$(mktemp "$(dirname "$1")/index.XXXXXX") && rm -f "$idx" || return 1
  GIT_INDEX_FILE=$idx git --git-dir="$1" --work-tree="$2" read-tree HEAD || return 1
  diff=$(GIT_INDEX_FILE=$idx git --git-dir="$1" --work-tree="$2" diff --name-only)
  [ "${3:-}" = tracked ] || extra=$(GIT_INDEX_FILE=$idx git --git-dir="$1" --work-tree="$2" ls-files --others)
  rm -f "$idx"
  [ -z "$diff" ] && [ -z "$extra" ] || { echo "tree $2 differs from the commit: $diff $extra" | head -c 600 >&2; return 1; }
}
# give root-owned output of a container back to the user (the workflow does it with sudo; here a throwaway container, no sudo)
give_back() {
  docker run --rm -v "$N:$N" "$IMAGE" chown -R "$(id -u):$(id -g)" "$N/lib" "$N/m2" "$N/src" 2> /dev/null || true
}
check_trees() {   # native tree sane: archive = commit, engine jar = e353330c5c
  [ -f "$N/01.done" ] || { echo "01-prepare.sh did not finish ($N/01.done missing)" >&2; return 1; }
  [ "$(git --git-dir="$N/commit.git" rev-parse HEAD)" = "$WANT_PY_FULL" ] || { echo "$N/commit.git is not at $WANT_PY_FULL" >&2; return 1; }
  tree_is_commit "$N/commit.git" "$N/src" tracked || return 1
  [ -f "$ENGINE_JAR" ] || { echo "engine jar missing: $ENGINE_JAR (run 01-prepare.sh)" >&2; return 1; }
  [ "$(engine_bn "$ENGINE_JAR")" = "$WANT_ENGINE" ] || { echo "buildNumber of $ENGINE_JAR is not $WANT_ENGINE" >&2; return 1; }
}
