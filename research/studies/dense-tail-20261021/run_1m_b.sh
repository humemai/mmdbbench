#!/bin/bash
# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
# Batch 2 on the 1M f32 database built by run_1m.sh: page-cache pressure, raw jvector build baseline, build profile. usage: run_1m_b.sh <jars-sha> <label>
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/dense-tail-20261021
W=$BUILD_SCRATCH/dense-tail-work; J=${1:-2eed9d4a93}; L=${2:-main}; O=$D/out/$L
while [ ! -f $O/done ]; do sleep 30; done
R() { local name=$1 opts=$2; shift 2; echo "== $name $(date +%T) $(free -m | awk '/Mem/{print $7}') MB avail" >> $O/run.log
  $D/run.sh $J dt-$L-$name "-Dout=/out/$L $opts" "$@" > $O/$name.log 2>&1; }
Q() { python3 -I $D/evict.py $W/$3 >> $O/run.log; R $1 "$2" DenseTail query /work/$3 /data/sift_test.npy $1; }
$D/compile.sh $J >> $O/run.log 2>&1
R jv1m "" JvBuild /data/sift_train.npy 1000000 3 jv1m
Q f32-pg64 "-Dpasses=3 -Darcadedb.maxPageRAM=64" f32
Q f32-pg256 "-Dpasses=3 -Darcadedb.maxPageRAM=256" f32
R f32-buildjfr400k "-Dpasses=0 -Djfr=/out/$L/build400k.jfr -Djfrpass=0" DenseTail build /work/b400k /data/sift_train.npy 400000 NONE false f32-buildjfr400k
R jv400k "" JvBuild /data/sift_train.npy 400000 3 jv400k
echo finished-b >> $O/run.log; touch $O/done-b
