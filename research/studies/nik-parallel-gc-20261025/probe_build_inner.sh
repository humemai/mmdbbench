#!/usr/bin/env bash
# Runs INSIDE the container (image nik-pgc-build). Builds the ArcadeDB native server with native/scripts/build-native.sh against the NIK (--allow-version-skew:
# the script's check greps "GraalVM CE <pin>" in `native-image --version`, which a Liberica NIK never prints). Serial first (control), then parallel.
set -euo pipefail
W=/work; O=$W/out; GH=$(cat $O/graalvm_home); export JAVA_HOME=$GH GRAALVM_HOME=$GH HOME=/work/home
cd $W/arcadedb-src
# git archive has no .git; arcadedb-engine's buildnumber-maven-plugin runs `git log -1` and fails without it (this probe died on it 2026-10-25 07:53).
[ -d .git ] || { git init -q . && git add -A && git -c user.name=probe -c user.email=probe@localhost commit -qm "archive of $(cat $O/arcadedb-src.sha 2>/dev/null)" ; } >/dev/null 2>&1
for arm in serial parallel; do
  echo "last: native-$arm" > $O/last_step; echo "=== [$(date -Is)] native server, $arm"
  rm -rf native/target/arcadedb* 2>/dev/null || true
  export NATIVE_IMAGE_OPTIONS="--gc=$arm -J-Xmx14g"
  native/scripts/build-native.sh --link-mode dynamic --allow-version-skew 2>&1 | tee $W/logs/native-$arm.log
  BIN=$(find native/target -maxdepth 2 -type f -perm -u+x -size +60M ! -name '*.so' ! -name '*.jar' -printf '%T@ %p\n' | sort -rn | head -1 | cut -d' ' -f2-)
  [ -n "$BIN" ] || { echo "ERROR: no native binary under native/target for $arm"; exit 7; }
  grep -m1 "Garbage collector:" $W/logs/native-$arm.log | tee $O/gc-line-$arm.txt || echo "WARN: no 'Garbage collector:' line in the $arm build log (probe.sh still checks the runtime thread line)"
  cp "$BIN" $O/arcadedb-$arm; ls -la $O/arcadedb-$arm; file $O/arcadedb-$arm | cut -c1-200
done
grep -q "Parallel GC" $O/gc-line-parallel.txt 2>/dev/null && grep -q "Serial GC" $O/gc-line-serial.txt 2>/dev/null || echo "WARN: build logs do not show Serial GC / Parallel GC as expected: $(cat $O/gc-line-serial.txt $O/gc-line-parallel.txt 2>/dev/null | tr '\n' '|')"
