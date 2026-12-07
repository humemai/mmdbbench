#!/usr/bin/env bash
# build-jvector-int8.sh: build datastax/jvector PR #709 ("Add int8 / byte-vector support", branch int8-support) at the RE-PINNED head 934c13a1519e1a33dc4b513ef8793f1c83bded55 (2026-11-05, "Fix flaky int8 cosine tests
# on all-zero random vectors"; the head 575dcee1b of the first run is in ../java-layer/build-jvector-int8.sh) and write JVECTOR-INT8-JARS-r934c13.txt (sha256 of every jar the INT8 arm runs on), then the layer build (build-int8-layer.sh).
# Copy of ../java-layer/build-jvector-int8.sh with: own clone and Maven repo (~/build-scratch/jvector-int8-934c13a, jv-int8-934c13a-m2; nothing of the 575dcee1b build is touched), a clone/fetch/checkout step
# (the first run's clone existed already), the Python step through `uv run --no-project python -I` (no system python3), and a final build-r934c13.OK marker that the release script checks.
# The head's pom revision is 4.1.0-SNAPSHOT (was 4.0.3-SNAPSHOT): the jar is jvector-4.1.0-SNAPSHOT.jar, found by glob below.
# Run as a MEASURE-QUEUE line (untimed, cores 14,15, wrapped in quiet_build by tools/measure_queue.sh): do not call quiet_build in here.
# Output: $JV_SRC/mrjar/jvector-<version>.jar, a multi-release jar (base + the JDK 20 Panama classes; the layout of the wheel's jvector-4.0.1.jar minus the native part).
# REMOVE WHEN: the re-run is decided in ../../../DECISIONS.md or jvector releases INT8 and the arm moves to the release jar.
set -euo pipefail; . "$(dirname "$0")/env.sh"
PIN=934c13a1519e1a33dc4b513ef8793f1c83bded55
SRC=${JV_SRC:-$HOME/build-scratch/jvector-int8-934c13a}; M2=${JV_M2:-$HOME/build-scratch/jv-int8-934c13a-m2}
rm -f "$JL/build-r934c13.OK"
[ -d "$SRC/.git" ] || git clone -q --filter=blob:none https://github.com/datastax/jvector.git "$SRC"
cd "$SRC"
if [ "$(git rev-parse HEAD)" != "$PIN" ]; then
  { git fetch -q origin "$PIN" || git fetch -q origin refs/pull/709/head; } && git checkout -q --detach "$PIN"
fi
[ "$(git rev-parse HEAD)" = "$PIN" ] || { echo "not at $PIN: $(git rev-parse HEAD)" >&2; exit 4; }
[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "working tree is not clean (no patch allowed)" >&2; exit 4; }
mkdir -p "$M2"
# Maven builds the two module jars (base, twenty). The multi-release jar is then assembled HERE exactly as jvector-multirelease/src/assembly/mrjar.xml describes (base at the root, twenty under META-INF/versions/20 without its META-INF,
# Multi-Release: true), because on this machine the Maven assembly step of the multirelease module wrote an EMPTY jar on 2026-10-26 (see the first build). jvector-native (meson, jextract) is not built: no META-INF/versions/22 (the harness runs the Panama provider).
JAVA_HOME=$BUILD_JDK "$MVN" -B -DskipTests -Dmdep.skip=true -Dmaven.javadoc.skip=true -Dmaven.repo.local="$M2" -pl jvector-base,jvector-twenty package
MR=$SRC/mrjar; rm -rf "$MR"; mkdir -p "$MR"; V=$(ls jvector-base/target/jvector-base-*.jar | grep -v -e sources -e javadoc | head -1 | sed -E 's/.*jvector-base-(.*)\.jar/\1/')
uv run --no-project python -I - "jvector-base/target/jvector-base-$V.jar" "jvector-twenty/target/jvector-twenty-$V.jar" "$MR/jvector-$V.jar" << 'PY'
import sys, zipfile
base, twenty, out = sys.argv[1:4]; n_entries = 0
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as o:
    o.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\r\nCreated-By: build-jvector-int8.sh r934c13 (mrjar.xml layout)\r\nMulti-Release: true\r\n\r\n")
    for src, prefix in ((base, ""), (twenty, "META-INF/versions/20/")):
        with zipfile.ZipFile(src) as z:
            for i in z.infolist():
                n = i.filename
                if i.is_dir() or n == "META-INF/MANIFEST.MF" or n.startswith("META-INF/maven/"): continue
                if prefix and n.startswith("META-INF/"): continue
                o.writestr(prefix + n, z.read(n)); n_entries += 1
print("assembled", out, n_entries, "entries")
PY
J=$MR/jvector-$V.jar
LST=$(unzip -l "$J")   # (grep -q on a pipe would SIGPIPE unzip and fail under pipefail)
grep -q 'graph/disk/feature/InlineByteVectors.class' <<< "$LST" || { echo "no InlineByteVectors in $J" >&2; exit 5; }
grep -q 'vector/ByteVectorSimilarityFunction.class' <<< "$LST" || { echo "no ByteVectorSimilarityFunction in $J" >&2; exit 5; }
grep -q 'graph/VectorValues.class' <<< "$LST" || { echo "no VectorValues (the head's shared interface) in $J" >&2; exit 5; }
grep -q 'META-INF/versions/20/.*PanamaVectorUtilSupport.class' <<< "$LST" || { echo "no Panama classes in $J" >&2; exit 5; }
# env.sh found no jar when it was sourced (first build): the jar built here is the one on the classpath from now on; later scripts find it by the glob in env.sh
export INT8_JAR=$J
ls -l jvector-base/target/jvector-base-$V.jar jvector-twenty/target/jvector-twenty-$V.jar "$J"
{ echo "# jvector PR #709 (branch int8-support) head $PIN, built $(date -u +%FT%TZ) with $("$BUILD_JDK/bin/javac" -version 2>&1), Maven $("$MVN" -v 2>&1 | head -1), local repo $M2, tests skipped, no patch"
  echo "# sha256  path (relative to $SRC); the mrjar/ file is the one on the INT8 classpath (assembled by this script, see its header)"
  sha256sum jvector-base/target/jvector-base-$V.jar jvector-twenty/target/jvector-twenty-$V.jar "mrjar/jvector-$V.jar"
  echo "# versions inside the multi-release jar:"; grep -o 'META-INF/versions/[0-9]*/' <<< "$LST" | sort | uniq -c
} | tee "$JL/JVECTOR-INT8-JARS-r934c13.txt"
echo "BUILD ok"
# then the layer compile and the 10k plumbing smoke (one MEASURE-QUEUE job in total); the OK marker only when both passed
bash "$JL/build-int8-layer.sh" || { echo "LAYER FAILED rc=$?" >&2; exit 6; }
date -Is > "$JL/build-r934c13.OK"; echo "BUILD+LAYER ok"
