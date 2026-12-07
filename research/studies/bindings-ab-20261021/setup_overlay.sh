#!/usr/bin/env bash
# REMOVE WHEN: the bindings A/B study (README.md here) is finished, or #390/#391 are merged and a released wheel replaces the overlays.
# setup_overlay.sh NAME WORKTREE [java]: build ~/build-scratch/bindings-ab-overlay/NAME/arcadedb_embedded = the main checkout's installed
# wheel (jre, jars, _version.py symlinked) with WORKTREE's bindings/python/src/arcadedb_embedded/*.py laid over it. With `java`, the bridge
# jar is rebuilt from WORKTREE/bindings/python/src/java in a JDK 25 container (as $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/tools/wt-bridge-jar.sh does) into a private
# copy of the jar dir. Use it with PYTHONPATH=<that dir> (run_ab.sh: OVERLAY=<dir>), only for UNTIMED smoke runs: timed runs use the merged wheels.
set -euo pipefail
N=${1:?name}; W=$(readlink -f "${2:?worktree}"); J=${3:-}
P=$(~/repos/humemai/arcadedb-embedded-python/.venv/bin/python -c "import arcadedb_embedded,os; print(os.path.dirname(arcadedb_embedded.__file__))" 2>/dev/null)
O=$HOME/build-scratch/bindings-ab-overlay/$N; rm -rf "$O"; mkdir -p "$O/arcadedb_embedded"; D=$O/arcadedb_embedded
ln -s "$P/jre" "$D/jre"; ln -s "$P/_version.py" "$D/_version.py"
if [ "$J" = java ]; then
  mkdir -p "$O/jars"; for j in "$P"/jars/*.jar; do [ "$(basename "$j")" = arcadedb-python-bridge.jar ] || cp --no-preserve=links "$(readlink -f "$j")" "$O/jars/$(basename "$j")"; done
  T=$(mktemp -d "$HOME/build-scratch/bridge-XXXXXX"); mkdir -p "$T/cls" "$T/src"; cp -r "$W/bindings/python/src/java/." "$T/src/"
  docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus "${CPUS:-4,5}" -e HOME=/w -v "$T:/w" -v "$O/jars:/alib:ro" -w /w eclipse-temurin:25-jdk \
    bash -c 'javac -nowarn -cp "/alib/*" -d /w/cls $(find /w/src -name "*.java") && jar cf /w/bridge.jar -C /w/cls .'
  cp "$T/bridge.jar" "$O/jars/arcadedb-python-bridge.jar"; rm -rf "$T"; ln -s "$O/jars" "$D/jars"
else ln -s "$P/jars" "$D/jars"; fi
cp "$W"/bindings/python/src/arcadedb_embedded/*.py "$D/"; [ -f "$D/_version.py" ] || true
echo "overlay $O (PYTHONPATH)"
