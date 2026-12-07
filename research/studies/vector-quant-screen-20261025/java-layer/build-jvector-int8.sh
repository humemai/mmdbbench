#!/usr/bin/env bash
# build-jvector-int8.sh: build datastax/jvector PR #709 ("Add int8 / byte-vector support", branch int8-support) at the pinned head and write JVECTOR-INT8-JARS.txt (sha256 of every jar the INT8 arm runs on).
# Replaces the 2026-10-13 build of head 33ab1c2 (which did not compile as pushed and needed int8-branch-patch.diff): head 575dcee1b builds as pushed, no patch.
# Heavy-ish (Maven, downloads into a private local repo): through quiet_build.   NEED_GB=3 JOB_MEM_GB=4 bash ../../../tools/quiet_build.sh bash $PWD/build-jvector-int8.sh
# Output: $JV_SRC/mrjar/jvector-<version>.jar, a multi-release jar (base + the JDK 20 Panama classes; the layout of the wheel's jvector-4.0.1.jar minus the native part).
# REMOVE WHEN: the INT8 arm is decided in ../../../DECISIONS.md or jvector releases INT8 and the arm moves to the release jar.
set -euo pipefail; . "$(dirname "$0")/env.sh"
PIN=575dcee1b81d019d7ee7146dbdb59b8f4e222766
SRC=${JV_SRC:-$HOME/build-scratch/jvector-int8-575dcee}; M2=${JV_M2:-$HOME/build-scratch/jv-int8-575dcee-m2}
cd "$SRC"; [ "$(git rev-parse HEAD)" = "$PIN" ] || { echo "not at $PIN: $(git rev-parse HEAD)" >&2; exit 4; }
[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "working tree is not clean (no patch allowed)" >&2; exit 4; }
mkdir -p "$M2"
# Maven builds the two module jars (base, twenty). The multi-release jar is then assembled HERE exactly as jvector-multirelease/src/assembly/mrjar.xml describes (base at the root, twenty under META-INF/versions/20 without its META-INF,
# Multi-Release: true), because on this machine the Maven assembly step of the multirelease module (`-pl ... jvector-multirelease`, 2 tries, 2026-10-26 14:26 and 14:28) wrote an EMPTY jar (371 bytes) and then failed in its sources
# execution. jvector-native (meson, jextract) is not built: no META-INF/versions/22 (the wheel's jvector-4.0.1.jar has one, but its .so is not shipped either: the harness runs the Panama provider, README Layer 1).
# -Dmdep.skip: not needed by these two modules but kept so the command is the same one the failed tries used.
JAVA_HOME=$BUILD_JDK "$MVN" -B -DskipTests -Dmdep.skip=true -Dmaven.javadoc.skip=true -Dmaven.repo.local="$M2" -pl jvector-base,jvector-twenty package
MR=$SRC/mrjar; rm -rf "$MR"; mkdir -p "$MR"; V=$(ls jvector-base/target/jvector-base-*.jar | grep -v -e sources -e javadoc | head -1 | sed -E 's/.*jvector-base-(.*)\.jar/\1/')
python3 -I - "jvector-base/target/jvector-base-$V.jar" "jvector-twenty/target/jvector-twenty-$V.jar" "$MR/jvector-$V.jar" << 'PY'
import sys, zipfile
base, twenty, out = sys.argv[1:4]; n_entries = 0
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as o:
    o.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\r\nCreated-By: build-jvector-int8.sh (mrjar.xml layout)\r\nMulti-Release: true\r\n\r\n")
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
LST=$(unzip -l "$J")   # (grep -q on a pipe would SIGPIPE unzip and fail under pipefail: the 14:30 try reported a false "no InlineByteVectors")
grep -q 'graph/disk/feature/InlineByteVectors.class' <<< "$LST" || { echo "no InlineByteVectors in $J" >&2; exit 5; }
grep -q 'META-INF/versions/20/.*PanamaVectorUtilSupport.class' <<< "$LST" || { echo "no Panama classes in $J" >&2; exit 5; }
ls -l jvector-base/target/jvector-base-$V.jar jvector-twenty/target/jvector-twenty-$V.jar "$J"
{ echo "# jvector PR #709 (branch int8-support) head $PIN, built $(date -u +%FT%TZ) with $("$BUILD_JDK/bin/javac" -version 2>&1), Maven $("$MVN" -v 2>&1 | head -1), local repo $M2, tests skipped, no patch"
  echo "# sha256  path (relative to $SRC); the mrjar/ file is the one on the INT8 classpath (assembled by this script, see its header)"
  sha256sum jvector-base/target/jvector-base-$V.jar jvector-twenty/target/jvector-twenty-$V.jar "mrjar/jvector-$V.jar"
  echo "# versions inside the multi-release jar:"; grep -o 'META-INF/versions/[0-9]*/' <<< "$LST" | sort | uniq -c
} | tee "$JL/JVECTOR-INT8-JARS.txt"
echo "BUILD ok"
# then the layer compile in the int8 profile and the 10k plumbing smoke (one quiet_build job in total)
bash "$JL/build-int8-layer.sh" && echo "LAYER ok" || echo "LAYER FAILED rc=$?"
