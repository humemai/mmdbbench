#!/usr/bin/env bash
# REMOVE WHEN: the native-server-o3-11106 study is finished. stage.sh A|B: turns the binary build.sh left in $WORK/wt-ARM/native/target into the
# arm's Docker image and writes $WORK/build-ARM/result.txt, without rebuilding (README "Builds", 2026-11-02 amendment). Why not upstream's script:
# its step 3 needs `docker buildx` (the Dockerfile uses COPY --chmod), which this laptop does not have, and installing it means downloading a
# binary. So each image is built with the legacy builder FROM the published arcadedata/arcadedb 26.11.1-SNAPSHOT-native-amd64 image (same scratch
# layout, directories, CA bundle, user, entrypoint), pinned by id, with only the arm's binary and config copied over. Both arms get the same base,
# so the A/B is fair; the image size is NOT meaningful (the base keeps its own binary in a lower layer), so the binary size is reported instead.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); . "$H/version.conf"
ARM=${1:?A or B}; case $ARM in A) SHA=$SHA_A IMG=$IMG_A LVL=$LVL_A;; B) SHA=$SHA_B IMG=$IMG_B LVL=$LVL_B;; *) echo "arm must be A or B"; exit 2;; esac
WT=$WORK/wt-$ARM; O=$WORK/build-$ARM; L=$O/build.log
BASE_TAG=arcadedata/arcadedb:26.11.1-SNAPSHOT-native-amd64
BASE_ID=sha256:388daa18957e78e2c707b1659b0b86356f68d968371ecdb411ec6f6c3ac3bf9e   # published 2026-10-24; checked by id below
[ "$(git -C "$WT" rev-parse HEAD)" = "$SHA" ] || { echo "$WT is not at $SHA"; exit 1; }
grep -a -q 'BUILD SUCCESS' "$L" || { echo "no successful build in $L (run build.sh $ARM)"; exit 1; }
grep -a -q -i "optimization level: $LVL\b" "$L" || { echo "build log does not report optimization level $LVL"; exit 1; }
[ "$(docker image inspect -f '{{.Id}}' "$BASE_TAG" 2> /dev/null)" = "$BASE_ID" ] || { echo "base image $BASE_TAG is not $BASE_ID"; exit 1; }
BIN=$(find "$WT/native/target" -maxdepth 1 -type f -name 'arcadedb-*-linux-x86_64' -perm -u+x | head -1)
[ -n "$BIN" ] || { echo "no binary in $WT/native/target"; exit 1; }
CTX=$O/ctx; rm -rf "${CTX:?}"; mkdir -p "$CTX/config"
cp "$BIN" "$CTX/arcadedb"; chmod 0755 "$CTX/arcadedb"
# the config include set of upstream's script and of native-image.yml's "Stage build context" step
cp "$WT"/package/src/main/config/*.yaml "$WT"/package/src/main/config/*.json "$WT"/package/src/main/config/*.groovy "$WT"/package/src/main/config/*.properties "$CTX/config/"
printf '%s\n' "FROM $BASE_TAG@$BASE_ID" "COPY --chown=1000:1000 config /home/arcadedb/config" "COPY --chown=1000:1000 arcadedb /home/arcadedb/bin/arcadedb" > "$CTX/Dockerfile"
docker build -q -t "$IMG" "$CTX" > "$O/image.log" 2>&1 || { echo "docker build failed:"; tail -n 20 "$O/image.log"; exit 1; }
GEN=$(grep -a -o "Finished generating '[^']*' in [0-9hms ]*" "$L" | tail -1)
GEN_S=$(printf '%s\n' "${GEN##* in }" | awk '{s=0; for(i=1;i<=NF;i++){v=$i+0; if($i~/h$/)s+=v*3600; else if($i~/m$/)s+=v*60; else if($i~/s$/)s+=v} print s}')
TOT=$(grep -a -o 'Total time: *[0-9:.]* *[a-z]*' "$L" | tail -1)
TOT_S=$(printf '%s\n' "$TOT" | awk '{t=$3; u=$4; n=split(t,p,":"); if(n==2) s=p[1]*60+p[2]; else s=t+0; if(u=="h") s=s*60; print int(s+0.5)}')
PEAK=$(grep -a -o 'Peak RSS: [0-9.]*GB' "$L" | tail -1 | grep -o '[0-9.]*')
{ echo "INFO arm $ARM sha $SHA builder log $L (built by build.sh, staged by stage.sh on base $BASE_TAG@$BASE_ID)"
  echo "INFO native_image_report $(grep -a -o -i 'Graal compiler: [^|]*' "$L" | head -1)"
  echo "INFO build_resources $(grep -a -A2 'Build resources:' "$L" | tr -s ' \n' ' ' | cut -c1-200)"
  echo "INFO generation_line $GEN"
  echo "RESULT build_wall_s $TOT_S s"
  echo "RESULT image_generation_s $GEN_S s"
  echo "RESULT peak_rss_gb $PEAK GB"
  echo "RESULT binary_mib $(stat -c %s "$BIN" | awk '{printf "%.1f", $1/1048576}') MiB"
  echo "INFO binary $(basename "$BIN") sha256 $(sha256sum "$BIN" | cut -c1-64)"
  echo "INFO image $IMG id $(docker image inspect -f '{{.Id}}' "$IMG")"; } > "$O/result.txt.new"
mv "$O/result.txt.new" "$O/result.txt"
cat "$O/result.txt"; echo "$(date '+%F %T') STAGE-DONE arm $ARM"
