# sourced by the 0N-*.sh scripts of $BUILD_SCRATCH/native-e353330c5c
B=$BUILD_SCRATCH/native-e353330c5c
NWT=$BUILD_SCRATCH/wt-native-e353330c5c        # arcadedb-python 4d012f3114 (bindings + Java glue)
EWT=$BUILD_SCRATCH/wt-arcadedb-e353330c5c      # ArcadeData/arcadedb e353330c5c (engine)
G=$BUILD_SCRATCH/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1
WANT_ENGINE=e353330c5c802419c58aa6590c0ac45a997caa51
WANT_PY=4d012f3114
ENGINE_VER=26.11.1-SNAPSHOT
WHEEL_VER=26.11.1.dev0
IMAGE=quay.io/pypa/manylinux_2_28_x86_64:latest      # matrix.container of scripts/select_native_matrix.py (linux-x86_64)
M2=$B/m2/repository
ENGINE_JAR=$M2/com/arcadedb/arcadedb-engine/$ENGINE_VER/arcadedb-engine-$ENGINE_VER.jar
# give root-owned output of a container back to the user (the workflow does it with sudo; here a throwaway container, no sudo)
give_back() {
  docker run --rm -v "$B:$B" -v "$NWT:$NWT" "$IMAGE" chown -R "$(id -u):$(id -g)" "$B/lib" "$B/m2" "$NWT" 2> /dev/null || true
}
check_trees() {
  [ "$(git -C "$NWT" rev-parse HEAD | cut -c1-10)" = "$WANT_PY" ] || { echo "bindings worktree is not at $WANT_PY" >&2; return 1; }
  [ -z "$(git -C "$NWT" status --porcelain --untracked-files=no)" ] || { echo "bindings worktree has tracked changes" >&2; return 1; }
  [ -f "$ENGINE_JAR" ] || { echo "engine jar missing: $ENGINE_JAR (run 01-engine-install.sh)" >&2; return 1; }
  [ "$(unzip -p "$ENGINE_JAR" com/arcadedb/arcadedb.properties | sed -n 's/^buildNumber *= *//p' | tr -d ' \r')" = "$WANT_ENGINE" ] ||
    { echo "buildNumber of $ENGINE_JAR is not $WANT_ENGINE" >&2; return 1; }
}
