#!/usr/bin/env bash
# Runs INSIDE the container (same image as build.sh). Builds the ArcadeDB native server with native/scripts/build-native.sh against the Shenandoah-capable GraalVM CE.
# Adapted from ../probe_build_inner.sh: one arm (Shenandoah); the serial and G1 binaries already exist as the images arcadedb:g1probe-serial / g1probe-g1.
set -euo pipefail
W=/work; O=$W/out; GH=$(cat $O/graalvm_home); export JAVA_HOME=$GH GRAALVM_HOME=$GH HOME=/work/home
cd $W/arcadedb-src
LP=$O/shenlib/linux-amd64
# git archive has no .git; arcadedb-engine's buildnumber-maven-plugin runs `git log -1` and fails without it (see ../probe_build_inner.sh).
[ -d .git ] || { git init -q . && git add -A && git -c user.name=probe -c user.email=probe@localhost commit -qm "archive of $(cat $O/arcadedb-src.sha 2>/dev/null)" ; } >/dev/null 2>&1
# Polyglot mode is forced by probe_build.sh to the G1 study's verdict (SHEN_POLYGLOT); `exclude` = both arms without Truffle/JS (exclude_polyglot.py of the G1 study).
MODE=${SHEN_POLYGLOT:?SHEN_POLYGLOT not set (probe_build.sh passes the G1 study verdict)}; echo "polyglot mode: $MODE"
if [ "$MODE" = exclude ]; then python3 -I /g1study/exclude_polyglot.py native/pom.xml; fi
arm=shenandoah
echo "last: native-$arm" > $O/last_step; echo "=== [$(date -Is)] native server, $arm"
rm -rf native/target/arcadedb* 2>/dev/null || true
# Same options as the G1 arms (-J-Xmx14g, -H:+EnableFallbackCompilation: the dev Graal compiler crashed on jvector Vector API code, 2026-10-25), selector and lib path swapped.
export NATIVE_IMAGE_OPTIONS="--gc=shenandoah -H:ShenandoahGCMode=${SHEN_MODE:-satb} -H:CLibraryPath=$LP -J-Xmx14g -H:+EnableFallbackCompilation"
native/scripts/build-native.sh --link-mode dynamic --allow-version-skew 2>&1 | tee $W/logs/native-$arm.log
BIN=$(find native/target -maxdepth 2 -type f -perm -u+x -size +60M ! -name '*.so' ! -name '*.jar' -printf '%T@ %p\n' | sort -rn | head -1 | cut -d' ' -f2-)
[ -n "$BIN" ] || { echo "ERROR: no native binary under native/target for $arm"; exit 7; }
cp "$BIN" $O/arcadedb-$arm; ls -la $O/arcadedb-$arm; file $O/arcadedb-$arm | cut -c1-200
