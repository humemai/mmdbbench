#!/usr/bin/env bash
# Step 5 (JVM): the arcadedb-jvm wheel from a `git archive` of arcadedb-python dd45b53947 with the LOCAL engine jars of e353330c5c embedded: scripts/build.sh linux/amd64 3.12 JAR_LIB_DIR
# (the third argument; without it the wheel would carry the jars of the arcadedata/arcadedb image, not ours). build.sh's own check compares the embedded integration jar's sha256 with
# the staged one. Docker builds (jlink JRE, wheel, tester image); the same call that built merged-wheels-4d012f3114/jvm-e353330c5c on 2026-10-29. ARCADEDB_TAG is left at its default
# (latest): the Dockerfile still starts FROM that image but takes no jar from it when USE_LOCAL_JARS=1. Online (Docker Hub, PyPI, Maven Central through the image build).
# Queue: MEASURE 0, NEED_GB 4, JOB_MEM_GB 6, HEAVY_CPUS 8-15 (no old queue line exists for this build; the values are an assumption, see README). The docker daemon runs the build,
# so the cpuset of HEAVY_CPUS does not bind it. Refuses to start when $P/05.done exists.
# Output: $P/jvm/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl (build tree $P/jvm-src, kept for 06-jvm-verify.sh)
set -euo pipefail
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/matched-pair-dd45b53947-e353330c5c-20261101/common.sh
[ ! -e "$P/05.done" ] || { echo "$P/05.done exists: this step already ran (move $P/jvm, $P/jvm-src and $P/05.done away on purpose to redo it)" >&2; exit 1; }
command -v docker > /dev/null || { echo "docker is not installed" >&2; exit 1; }
[ -f "$JARS/arcadedb-engine-$ENGINE_VER.jar" ] || { echo "engine jar missing in $JARS" >&2; exit 1; }
[ "$(engine_bn "$JARS/arcadedb-engine-$ENGINE_VER.jar")" = "$WANT_ENGINE" ] || { echo "buildNumber of $JARS/arcadedb-engine-$ENGINE_VER.jar is not $WANT_ENGINE" >&2; exit 1; }
grep -q "^commit: $WANT_ENGINE" "$(dirname "$JARS")/BUILD-INFO.txt" || { echo "$(dirname "$JARS")/BUILD-INFO.txt does not name commit $WANT_ENGINE" >&2; exit 1; }
mkdir -p "$P/logs" "$P/jvm"
archive_to "$P/jvm-src"
make_gitdir "$P/commit.git"
tree_is_commit "$P/commit.git" "$P/jvm-src"
cd "$P/jvm-src"
bash scripts/build.sh linux/amd64 3.12 "$JARS"
shopt -s nullglob
wheels=("$P"/jvm-src/dist/*.whl)
[ "${#wheels[@]}" = 1 ] || { echo "expected one wheel in $P/jvm-src/dist, got ${#wheels[@]}" >&2; exit 1; }
[ "$(basename "${wheels[0]}")" = "$WHEEL_J" ] || { echo "unexpected wheel name $(basename "${wheels[0]}")" >&2; exit 1; }
rm -f "$P/jvm/$WHEEL_J.new" && cp "${wheels[0]}" "$P/jvm/$WHEEL_J.new" && mv "$P/jvm/$WHEEL_J.new" "$P/jvm/$WHEEL_J"
rm -rf "$P/jvm-src/local-jars"   # the staged copy of the engine jars (JARS stays the source of truth); only after the wheel is safe
(cd "$P/jvm" && sha256sum "$WHEEL_J") | tee "$P/logs/05-wheel.sha256"
echo "jvm build done: $P/jvm/$WHEEL_J" | tee "$P/05.done"
