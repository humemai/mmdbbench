#!/usr/bin/env bash
# Runs INSIDE the container (same image as build.sh). Builds the ArcadeDB native server with native/scripts/build-native.sh against the new GraalVM CE.
set -euo pipefail
W=/work; O=$W/out; GH=$(cat $O/graalvm_home); export JAVA_HOME=$GH GRAALVM_HOME=$GH HOME=/work/home
cd $W/arcadedb-src
LP=$O/g1lib/linux-amd64
# git archive has no .git; arcadedb-engine'"'"'s buildnumber-maven-plugin runs `git log -1` and fails without it (NIK probe died on this 2026-10-25).
[ -d .git ] || { git init -q . && git add -A && git -c user.name=probe -c user.email=probe@localhost commit -qm "archive of $(cat $O/arcadedb-src.sha 2>/dev/null)" ; } >/dev/null 2>&1
# 2026-10-25: the polyglot mode comes from build_inner.sh's truffle-precheck (out/polyglot-mode): `truffle` = build as is (builder has --macro:truffle-svm via
# component tflsm); `exclude` = the builder's Truffle SVM (25.5.5-dev) cannot take truffle-api 25.0.2, so BOTH arms are built without Truffle/JS (exclude_polyglot.py).
# G1_POLYGLOT in the host environment overrides the verdict (probe_build.sh passes it as -e).
MODE=${G1_POLYGLOT:-$(cat $O/polyglot-mode 2>/dev/null || echo truffle)}; echo "polyglot mode: $MODE"
if [ "$MODE" = exclude ]; then python3 -I /scripts/exclude_polyglot.py native/pom.xml; fi
for arm in serial g1; do
  echo "last: native-$arm" > $O/last_step; echo "=== [$(date -Is)] native server, $arm"
  rm -rf native/target/arcadedb* 2>/dev/null || true
  if [ $arm = serial ]; then export NATIVE_IMAGE_OPTIONS="--gc=serial -J-Xmx14g -H:+EnableFallbackCompilation"; else export NATIVE_IMAGE_OPTIONS="--gc=G1 -H:CLibraryPath=$LP -J-Xmx14g -H:+EnableFallbackCompilation"; fi  # 2026-10-25 11:00: the dev Graal compiler crashed on jvector Vector API code (SIMD guarantee); fallback compilation in BOTH arms (last attempt)
  native/scripts/build-native.sh --link-mode dynamic --allow-version-skew 2>&1 | tee $W/logs/native-$arm.log
  BIN=$(find native/target -maxdepth 2 -type f -perm -u+x -size +60M ! -name '*.so' ! -name '*.jar' -printf '%T@ %p\n' | sort -rn | head -1 | cut -d' ' -f2-)
  [ -n "$BIN" ] || { echo "ERROR: no native binary under native/target for $arm"; exit 7; }
  cp "$BIN" $O/arcadedb-$arm; ls -la $O/arcadedb-$arm; file $O/arcadedb-$arm | cut -c1-200
done
