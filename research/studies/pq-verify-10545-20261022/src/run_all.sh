#!/bin/bash
# REMOVE WHEN: ArcadeData/arcadedb#10545 is merged and verified on a release (or closed).
# Every container goes through quiet_build.sh (waits for free memory, one heavy job at a time). Runs PqVerify on the head of #10545 (classes in /head) over SIFT-1M, sequentially, cores 12-13, untimed.
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/pq-verify-10545-20261022
W=$BUILD_SCRATCH/pr10545-work
S=$BUILD_SCRATCH
dk() { # name main-class args...
  N=$1; shift
  $REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh docker run --rm --name "$N" --cpuset-cpus 12,13 --user 1000:1000 --memory 6g \
    -v $S/jars-7691ae7571/arcadedb-lib:/alib:ro -v $S/pr10545-classes:/head:ro -v $S/pr10545-vclasses:/vc:ro \
    -v ~/bench-data/dense1m:/data:ro -v $D/out:/out -v $W:/work eclipse-temurin:25-jdk \
    java -Xmx4g -Xms1g --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/vc:/head:/alib/*" "$@"
}
mkdir -p $W
[ -d $W/base ] || dk pq10545-load ArcadeLoad /work/base /data/sift_train.npy 1000000 0 > $D/out/load.log 2>&1
run() { # name quant m trainLimit rerankIdx
  echo "== $1 $(date +%T) $(free -m | awk '/Mem/{print $7}') MB available" >> $D/out/run_all.log
  rm -rf $W/run_$1; cp -r $W/base $W/run_$1
  dk pq10545-$1 PqVerify /work/run_$1 $1 $2 $3 $4 $5 /data/sift_train.npy /data/sift_test.npy /data/sift_neighbors.npy /out/head.jsonl > $D/out/head_$1.log 2>&1
  rm -rf $W/run_$1
}
[ -n "$SKIP_NONE" ] || run none NONE 0 0 -1
run pq32 PRODUCT 32 128000 -1
run pq32_tl20k PRODUCT 32 20000 -1
echo finished >> $D/out/run_all.log; touch $D/out/run_all.done
