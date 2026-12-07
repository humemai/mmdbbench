#!/usr/bin/env bash
# REMOVE WHEN: PR #10260 is verified on its merge f5b6f7d0fb (done: see *-f5b6f7d0fb.txt). Copy of run.sh for the head d353448464 (after lvca merged main; #10247 is now main's own fix) AND main 6d7e4400a3 side by side,
# on cores away from the running regression sweep (driver 10-11, containers 14-15): servers on 4-5,8-9, SchemaScale on 12-13. So compare within this run only. Pre-verification of its head for our #10234 (many-dbs.sh) and #10218 (first-request.sh), both
# served, on images that are the official 26.10.2 image with lib/ replaced by the CI jars of the head and of main a2c54ef20f; #10247 (SchemaScale,
# 5000 types in blocks of 1000) on the head. Cores 8-11 for the servers, 12-15 for SchemaScale.
R=$(cd "$(dirname "$0")/.." && pwd); H=$(cd "$(dirname "$0")" && pwd); B=6d7e4400a3; S=f5b6f7d0fb; RUN=39265542824
until [ "$(gh run view $RUN -R humemai/arcadedb-embedded-python --json status --jq .status)" = completed ]; do sleep 60; done
L=$HOME/build-scratch/jars-$S/arcadedb-lib; [ -f $L/BUILD-INFO.txt ] || gh run download $RUN -R humemai/arcadedb-embedded-python -n arcadedb-lib -D $L; grep commit $L/BUILD-INFO.txt
for sha in $S $B; do C=$(mktemp -d ~/build-scratch/img-XXXX); cp -r $HOME/build-scratch/jars-$sha/arcadedb-lib $C/lib
  printf 'FROM arcadedata/arcadedb:26.10.2\nUSER root\nRUN rm -rf /home/arcadedb/lib && mkdir /home/arcadedb/lib\nCOPY --chown=arcadedb:arcadedb lib/ /home/arcadedb/lib/\nUSER arcadedb\n' > $C/Dockerfile
  taskset -c 12-13 docker build -q -t arcadedb-snap:pv-$sha $C > /dev/null && echo "image arcadedb-snap:pv-$sha built"; rm -rf $C; done
for sha in $S $B; do echo "== many-dbs $sha $(date +%T)"; (cd "$R/many-databases-20261018/me" && CPUSET=4-5,8-9 DATA=$HOME/build-scratch ./many-dbs.sh arcadedb-snap:pv-$sha "100 500" > "$H/many-$sha.txt" 2>&1); tail -8 "$H/many-$sha.txt" | cut -c1-160; done
for sha in $S $B; do echo "== first-request $sha $(date +%T)"; (cd "$R/served-cold-20261018/me" && CPUSET=4-5,8-9 ./first-request.sh arcadedb-snap:pv-$sha 3 > "$H/first-$sha.txt" 2>&1); tail -6 "$H/first-$sha.txt" | cut -c1-160; done
echo "== schema $(date +%T)"; for sha in $S $B; do D=$(mktemp -d ~/build-scratch/pv60s-XXXX)
  timeout 3600 docker run --rm --name pv60s-$$ --cpuset-cpus 12-13 -m 4g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v "$HOME/build-scratch/jars-$sha/arcadedb-lib:/alib:ro" -v "$R/schema-scaling-20261018:/src:ro" \
    eclipse-temurin:25-jdk java -Xmx2g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector -cp '/alib/*' /src/SchemaScale.java /d doc 5000 1000 > "$H/schema-$sha.txt" 2>&1
  rm -rf "$D"; grep -aE "block|RESULT|reopen|bytes" "$H/schema-$sha.txt" | tail -8 | cut -c1-160; done
echo PV60-DONE
