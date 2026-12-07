#!/usr/bin/env bash
# REMOVE WHEN: the native-server-o3-11106 study is finished. build.sh A|B: builds the native SERVER image of one arm (README "Builds"), untimed heavy work run
# through MEASURE-QUEUE.txt (MEASURE 1: it reports build seconds). Steps:
#   1. a detached worktree $WORK/wt-ARM at SHA_ARM (made once, checked clean and at the pin on every run);
#   2. upstream's step 2 of native/scripts/build-native-docker.sh, the same docker run of the same builder image (arcadedb-native-builder:<pom pin>-amd64) and the
#      same `./mvnw -B -ntp -Pnative -pl :arcadedb-native -am -DskipTests -Dnative.static=true package`, plus --cpuset-cpus/-m so cores 0-3 stay free and both
#      arms build alike (upstream's script has no cpuset option); the builder heap and parallelism through NATIVE_IMAGE_OPTIONS as its --builder-memory/-parallelism do;
#   3. upstream's script itself with --skip-binary-build --no-e2e --tag IMG_ARM: stages the context and builds the shipped scratch image from that binary;
#   4. $WORK/build-ARM/result.txt: RESULT lines (wall seconds, native-image's own generation time, binary and image MiB) and INFO lines (image id, binary sha256).
# Refuses (exit 1) when the build log does not report "optimization level: LVL_ARM" (the arm would not be the arm). Exit 0 = result.txt written.
# 2026-11-02 08:3x: CI=true and no -J-Xmx unless BUILDER_HEAP is set: upstream CI builds in native-image's CI mode ("12.66GB of memory (75.6% of system
# memory, $CI set to 'true')", 4 threads, Peak RSS 15.63GB); three builds here with a forced -J-Xmx (12g, 13g, 16g) all ran out of heap in [6/8].
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); . "$H/version.conf"
ARM=${1:?A or B}; case $ARM in A) SHA=$SHA_A IMG=$IMG_A LVL=$LVL_A;; B) SHA=$SHA_B IMG=$IMG_B LVL=$LVL_B;; *) echo "arm must be A or B"; exit 2;; esac
WT=$WORK/wt-$ARM; O=$WORK/build-$ARM; mkdir -p "$O"; rm -f "$O/result.txt"
M2=${ARCADEDB_NATIVE_M2:-$HOME/.cache/arcadedb-native-m2}; mkdir -p "$M2"
[ -d "$WT" ] || git -C "$REPO" worktree add -q --detach "$WT" "$SHA"
[ "$(git -C "$WT" rev-parse HEAD)" = "$SHA" ] || { echo "$WT is not at $SHA"; exit 1; }
[ -z "$(git -C "$WT" status --porcelain --untracked-files=no)" ] || { echo "$WT has local changes"; exit 1; }
PIN=$(sed -n 's:.*<native\.graalvm\.version>\(.*\)</native\.graalvm\.version>.*:\1:p' "$WT/native/pom.xml" | head -1)
BUILDER=arcadedb-native-builder:$PIN-amd64
docker image inspect "$BUILDER" > /dev/null 2>&1 || { echo "builder image $BUILDER missing (run upstream's build-native-docker.sh once to make it)"; exit 1; }
GIT_COMMON=$(git -C "$WT" rev-parse --git-common-dir)
rm -rf "$WT/native/target"
echo "$(date '+%F %T') arm $ARM sha $SHA builder $BUILDER cpus $BUILD_CPUS mem $BUILD_MEM heap $BUILDER_HEAP parallelism $BUILD_PAR"
t0=$(date +%s)
docker run --rm --name "ni11106-$ARM-$$" --cpuset-cpus "$BUILD_CPUS" -m "$BUILD_MEM" --memory-swap "$BUILD_MEM" \
  --user "$(id -u):$(id -g)" -e HOME=/m2 -e CI=true -e "NATIVE_IMAGE_OPTIONS=${BUILDER_HEAP:+-J-Xmx$BUILDER_HEAP }--parallelism=$BUILD_PAR" \
  -v "$WT:/workspace" -v "$M2:/m2" -v "$GIT_COMMON:$GIT_COMMON" -w /workspace "$BUILDER" \
  ./mvnw -B -ntp -Pnative -pl :arcadedb-native -am -DskipTests -Dnative.static=true package > "$O/build.log" 2>&1 \
  || { echo "maven/native-image build failed (tail of $O/build.log):"; tail -n 30 "$O/build.log"; exit 1; }
t1=$(date +%s)
grep -a -q -i "optimization level: $LVL\b" "$O/build.log" \
  || { echo "build log does not report optimization level $LVL; it reports: $(grep -a -o -i 'optimization level: [^,]*' "$O/build.log" | head -1)"; exit 1; }
GEN=$(grep -a -o "Finished generating '[^']*' in [0-9hms ]*" "$O/build.log" | tail -1)
[ -n "$GEN" ] || { echo "no 'Finished generating' line in $O/build.log"; exit 1; }
GEN_S=$(printf '%s\n' "${GEN##* in }" | awk '{s=0; for(i=1;i<=NF;i++){v=$i+0; if($i~/h$/)s+=v*3600; else if($i~/m$/)s+=v*60; else if($i~/s$/)s+=v} print s}')
(cd "$WT" && bash native/scripts/build-native-docker.sh --skip-binary-build --no-e2e --tag "$IMG") > "$O/image.log" 2>&1 \
  || { echo "image staging failed (tail of $O/image.log):"; tail -n 20 "$O/image.log"; exit 1; }
BIN=$(find "$WT/native/target" -maxdepth 1 -type f -name 'arcadedb*' -perm -u+x ! -name '*.jar' | head -1)
[ -n "$BIN" ] || { echo "no binary in $WT/native/target"; exit 1; }
{ echo "INFO arm $ARM sha $SHA builder $BUILDER cpus $BUILD_CPUS mem $BUILD_MEM heap $BUILDER_HEAP parallelism $BUILD_PAR"
  echo "INFO native_image_report $(grep -a -o -i 'Graal compiler: [^|]*' "$O/build.log" | head -1)"
  echo "INFO generation_line $GEN"
  echo "RESULT build_wall_s $((t1 - t0)) s"
  echo "RESULT image_generation_s $GEN_S s"
  echo "RESULT binary_mib $(stat -c %s "$BIN" | awk '{printf "%.1f", $1/1048576}') MiB"
  echo "RESULT image_mib $(docker image inspect -f '{{.Size}}' "$IMG" | awk '{printf "%.1f", $1/1048576}') MiB"
  echo "INFO binary $(basename "$BIN") sha256 $(sha256sum "$BIN" | cut -c1-64)"
  echo "INFO image $IMG id $(docker image inspect -f '{{.Id}}' "$IMG")"; } > "$O/result.txt.new"
mv "$O/result.txt.new" "$O/result.txt"
cat "$O/result.txt"; echo "$(date '+%F %T') BUILD-DONE arm $ARM"
