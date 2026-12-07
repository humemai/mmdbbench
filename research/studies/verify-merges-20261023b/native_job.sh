#!/usr/bin/env bash
# REMOVE WHEN: see mvn_job.sh. usage: native_job.sh   (behind quiet_build, NEED_GB=14 JOB_MEM_GB=13 HEAVY_CPUS=4,5,8-15)
# Builds the native server image of #10630 + #10624 (merge a9d0dd382e, contains 486af00a9f) with the merge's own native/scripts/build-native-docker.sh (patched COPY: the build container gets --cpuset-cpus and -m), tag arcadedb:vmb-486af00a9f-native.
set -u
R=$HOME/repos/humemai/arcadedb-embedded-python; N=$R/.notes/bench/repros/verify-merges-20261023b; L=$N/logs; V=$HOME/build-scratch/vmb; mkdir -p $V; S=a9d0dd382e
FULL=$(git -C $R rev-parse $S); WT=$V/wt-$S; ST=$L/native.state; : > $ST
rm -rf $WT; git -C $R worktree prune; git -C $R worktree add --detach $WT $FULL >> $ST 2>&1
sed -i 's|^  docker run --rm \\$|  docker run --rm --cpuset-cpus 4,5,8-15 -m 16g \\|' $WT/native/scripts/build-native-docker.sh
# this laptop has no docker buildx plugin: patched COPY uses the classic builder (no --platform/--load; the host is amd64)
python3 - "$WT/native/scripts/build-native-docker.sh" "$WT/native" >> $ST <<'PY'
import sys,re,os
p=sys.argv[1]; s=open(p).read()
# the classic builder has no COPY --chmod (BuildKit only, attempt 3 failed on it); the native-image output is already 0755
for d,_,fs in os.walk(sys.argv[2]):
    for f in fs:
        if f.startswith('Dockerfile'):
            q=os.path.join(d,f); t=open(q).read(); u=re.sub(r' --chmod=[0-7]+','',t)
            if u!=t: open(q,'w').write(u); print('dropped --chmod in',q)
s=re.sub(r'^docker buildx version.*\n','',s,flags=re.M)
s=s.replace('docker buildx build \\\n    --platform "linux/$ARCH" \\\n','docker build \\\n').replace('docker buildx build \\\n  --platform "linux/$ARCH" \\\n','docker build \\\n')
s=s.replace('    --load \\\n','').replace('  --load \\\n','')
open(p,'w').write(s)
PY
grep -n "cpuset\|docker build\|buildx\|--load" $WT/native/scripts/build-native-docker.sh >> $ST
echo "$(date +%T) native build start" >> $ST
bash $WT/native/scripts/build-native-docker.sh --no-e2e --tag arcadedb:vmb-$S-native --builder-memory 14g --builder-parallelism 6 > $L/native-build.log 2>&1
rc=$?; echo "$(date +%T) native build rc=$rc" >> $ST
docker image inspect arcadedb:vmb-$S-native --format '{{.Id}} {{.Size}}' >> $ST 2>&1; img=$?
git -C $R worktree remove --force $WT >> $ST 2>&1
# only a built image lets native_finish.sh go on; a failed build stops the chain loudly
[ $rc = 0 ] && [ $img = 0 ] || { echo "$(date +%T) NATIVE FAILED rc=$rc img=$img" >> $ST; touch $L/native.failed; exit 1; }
touch $L/native.done
