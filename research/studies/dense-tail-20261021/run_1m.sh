#!/bin/bash
# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
# The 1M SIFT plan (laptop, cores 12-15, through quiet_build.sh): builds + reopen controls. usage: run_1m.sh <jars-sha> <label>
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/dense-tail-20261021
W=$BUILD_SCRATCH/dense-tail-work; J=${1:-2eed9d4a93}; L=${2:-main}; O=$D/out/$L; mkdir -p $O
N=${N:-1000000}
R() { # name opts class args...
  local name=$1 opts=$2; shift 2
  echo "== $name $(date +%T) $(free -m | awk '/Mem/{print $7}') MB avail" >> $O/run.log
  $D/run.sh $J dt-$L-$name "-Dout=/out/$L $opts" "$@" > $O/$name.log 2>&1
}
Q() { # name opts db  (reopen query run; evicts the OS cache first unless NOEVICT=1)
  [ -z "${NOEVICT:-}" ] && python3 -I $D/evict.py $W/$3 >> $O/run.log
  R $1 "$2" DenseTail query /work/$3 /data/sift_test.npy $1
}
R f32 "-Dpasses=3" DenseTail build /work/f32 /data/sift_train.npy $N NONE false f32 /data/sift_test.npy
Q f32-reopen "-Dpasses=3" f32
Q f32-reopen-jfr "-Dpasses=2 -Djfr=/out/$L/f32-reopen.jfr -Djfrpass=1" f32
Q f32-pretouch "-Dpasses=3 -Dwarm=pretouch" f32
Q f32-warmup "-Dpasses=3 -Dwarm=warmUp" f32
Q f32-nocache "-Dpasses=3 -Darcadedb.vectorIndex.searchCacheSize=-1" f32
NOEVICT=1 Q f32-oshot "-Dpasses=3" f32
R sig "-Dpasses=3" DenseTail build /work/sig /data/sift_train.npy $N NONE true sig /data/sift_test.npy
Q sig-reopen "-Dpasses=3" sig
R int8 "-Dpasses=3" DenseTail build /work/int8 /data/sift_train.npy $N INT8 false int8 /data/sift_test.npy
Q int8-reopen "-Dpasses=3" int8
echo finished >> $O/run.log; touch $O/done
