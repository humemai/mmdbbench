#!/usr/bin/env bash
# measure.sh LABEL LIBDIR BUILD_ARMS REOPEN_SPECS...  (run detached through tools/quiet_build.sh; untimed laptop probe, not ab.py)
# LABEL names the output files; LIBDIR holds the engine jars. BUILD_ARMS is a space list of arms to build (or "-"),
# each REOPEN_SPEC is ARM:DBNAME (repeated 5 times, fresh JVM each). DBs live in work/db-<DBNAME>; a reopen of a DB built by another
# engine works on a copy (db-<DBNAME>-<LABEL>) so the original stays pristine.
set -u
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/pq-reopen-fastpath-20261022; W=$N/work
LABEL=$1; LIB=$2; BUILD=$3; shift 3
ROWS=${ROWS:-1000000}; REPS=${REPS:-5}
JOPTS="-Xmx8g -XX:+UseG1GC --add-opens java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens java.base/java.lang=ALL-UNNAMED --add-opens java.base/java.nio=ALL-UNNAMED --add-opens java.base/sun.nio.ch=ALL-UNNAMED --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false"
J() { java $JOPTS -cp "$LIB/*" "$@"; }
echo "== $(date +%T) $LABEL start lib=$LIB"
for arm in $BUILD; do
  [ "$arm" = "-" ] && continue
  rm -rf "$W/db-$arm-$LABEL"
  J $N/PqReopenProbe.java build "$arm" "$W/db-$arm-$LABEL" "$ROWS" > "$W/build-$arm-$LABEL.log" 2>&1
  echo "== $(date +%T) built $arm-$LABEL: $(grep -h '^PROBE' "$W/build-$arm-$LABEL.log")"
done
for spec in "$@"; do
  arm=${spec%%:*}; db=${spec#*:}
  src="$W/db-$db"; run="$W/run-$db-$LABEL"
  rm -rf "$run"; cp -a "$src" "$run"
  for r in $(seq 1 "$REPS"); do
    J $N/PqReopenProbe.java reopen "$arm" "$run" 0 > "$W/reopen-$db-$LABEL-$r.log" 2>&1
    echo "== $(date +%T) reopen $db-$LABEL #$r: $(grep -h '^PROBE' "$W/reopen-$db-$LABEL-$r.log") falseLine=$(grep -c 'Deleted vectors detected' "$W/reopen-$db-$LABEL-$r.log")"
  done
  rm -rf "$run"
done
echo "== $(date +%T) $LABEL DONE"
