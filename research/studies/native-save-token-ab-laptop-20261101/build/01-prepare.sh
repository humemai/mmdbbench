#!/usr/bin/env bash
# Step 1 (native): the bindings source and the engine, ready for the image build. Light, no compile.
#  - $N/src = `git archive` of arcadedb-python 8e11677 (never a working tree); $N/commit.git = a bare git dir whose HEAD is that commit (build_wheel.py reads it for SOURCE_COMMIT);
#    the archive is checked to equal the commit.
#  - $N/m2 = the private Maven repo with the engine modules of ArcadeData/arcadedb e353330c5c (26.11.1-SNAPSHOT). The matched pair's native tree ($OLD_NATIVE, 04.done) holds exactly that engine
#    in its m2 (and recorded its jar sha256); this step copies that repo after checking the jar byte for byte, instead of compiling the engine a second time.
# Queue: MEASURE 0, light: NEED_GB 2, JOB_MEM_GB 4. Refuses to start when $N/01.done exists.
set -euo pipefail
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-save-token-ab-laptop-20261101/build/common.sh
[ ! -e "$N/01.done" ] || { echo "$N/01.done exists: this step already ran (move $N away on purpose to redo it)" >&2; exit 1; }
grep -q '25.4.4' "$G/release" || { echo "GraalVM release file does not say 25.4.4" >&2; exit 1; }
mkdir -p "$N/logs" "$N/record"
archive_to "$N/src"
make_gitdir "$N/commit.git"
tree_is_commit "$N/commit.git" "$N/src"
grep -q 'static long token(final Document d)' "$N/src/native/src/main/java/org/humemai/nativelib/NativeCodec.java" && grep -q 'arcadedb_n_rec' "$N/src/native/src/main/java/org/humemai/nativelib/NativeExtras.java" || { echo "the archive of $WANT_PY does not carry the save-token change" >&2; exit 1; }
grep -q -e '-Dnative.opt=-O3' "$N/src/native/scripts/build-image.sh" || { echo "build-image.sh of $WANT_PY does not pass -Dnative.opt=-O3" >&2; exit 1; }
grep -q 'GRAALVM_VERSION = "25.4.4.1.1"' "$N/src/scripts/select_native_matrix.py" || { echo "select_native_matrix.py does not pin GraalVM 25.4.4.1.1" >&2; exit 1; }
OLDJAR=$OLD_NATIVE/m2/repository/com/arcadedb/arcadedb-engine/$ENGINE_VER/arcadedb-engine-$ENGINE_VER.jar
[ -f "$OLDJAR" ] || { echo "previous engine repo missing: $OLDJAR (the matched pair's native tree is not there: run its queue lines first, or build the engine e353330c5c into $N/m2 yourself)" >&2; exit 1; }
[ "$(engine_bn "$OLDJAR")" = "$WANT_ENGINE" ] || { echo "buildNumber of $OLDJAR is not $WANT_ENGINE" >&2; exit 1; }
[ "$(sha256sum "$OLDJAR" | cut -d' ' -f1)" = "$(cut -d' ' -f1 "$OLD_NATIVE/engine-jar.sha256")" ] || { echo "$OLDJAR differs from the sha256 the old step recorded" >&2; exit 1; }
rm -rf "$N/m2"
cp -a --reflink=auto "$OLD_NATIVE/m2" "$N/m2"
[ "$(sha256sum "$ENGINE_JAR" | cut -d' ' -f1)" = "$(cut -d' ' -f1 "$OLD_NATIVE/engine-jar.sha256")" ] || { echo "the copied engine jar differs" >&2; exit 1; }
[ "$(engine_bn "$ENGINE_JAR")" = "$WANT_ENGINE" ] || { echo "buildNumber of the copied engine jar is not $WANT_ENGINE" >&2; exit 1; }
for a in engine network server integration console postgresw redisw bolt graphql mcp; do
  j=$(ls "$M2/com/arcadedb/arcadedb-$a/$ENGINE_VER/"arcadedb-$a-$ENGINE_VER*.jar 2> /dev/null | grep -v -e sources -e javadoc -e tests | head -1)
  [ -n "$j" ] || { echo "arcadedb-$a $ENGINE_VER is not in $N/m2" >&2; exit 1; }
done
[ -f "$M2/io/github/jbellis/jvector/4.0.2/jvector-4.0.2.jar" ] || echo "note: jvector-4.0.2.jar is not in the private m2; the image build downloads it before build-image.sh reads it"
echo "$WANT_ENGINE" > "$N/ENGINE-COMMIT.txt"
cp "$OLD_NATIVE/engine-jar.sha256" "$N/engine-jar.sha256"
echo "prepared: bindings $WANT_PY_FULL (git archive in $N/src), engine $WANT_ENGINE (m2 copied from $OLD_NATIVE)" | tee "$N/01.done"
