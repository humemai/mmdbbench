#!/usr/bin/env bash
# REMOVE WHEN: the server-jvm-native-ab study is finished. test_driver.sh SCRATCH: LAPTOP dry test (UNTIMED, tiny sizes, ROUNDS=1) of mini_driver.sh in a fake HOME: the real lane_lib.sh / lane_check.py / stage_lib.sh / mini_noise.py / ab.py, real docker containers on laptop cores 12,13,
# client on 14,15. Start it through tools/quiet_build.sh (README). Needs the two images on the laptop. Result: SCRATCH/fakehome/ab-2610/out/<study>/ (markers, A|B|C|X|Y.K.txt, summary.txt) and SCRATCH/driver.out. Not for mini.
set -u
B=$REPOS/humemai/arcadedb-embedded-python/.notes/bench; D=$B/repros/server-jvm-native-ab-20261022; SP=${1:?SCRATCH}; REAL=~
export HOME=$SP/fakehome; AB=$HOME/ab-2610; rm -rf "$HOME"; mkdir -p $AB/{lib,conf,tools,out/mini-lanes-aa-20261022,scratch,lanes,repros}
cp $B/mini-ab-prep/lib/stage_lib.sh $AB/lib/; sed -e 's/^export AB_CPUS.*/export AB_CPUS="14,15" AB_HELPERS="14-15"/' -e '/UV_CACHE_DIR/d' $B/mini-ab-prep/lib/env.sh > $AB/conf/env.sh
cp $B/mini-ab-prep/bundle/tools/mini_noise.py $AB/tools/; cp $B/tools/ab.py $AB/tools/; printf 'import sys\nsys.exit(0)\n' > $AB/tools/quiet_gate.py
printf 'figure total\n  t3-l1: PASS\n  t3-l2: PASS\n  t3-l3: PASS\nfigure other\n' > $AB/out/mini-lanes-aa-20261022/score-on-mini.txt; echo "rc=0 fake" > $AB/out/mini-lanes-aa-20261022/DONE
touch $AB/conf/lanes-allow-pinned-overlap; mkdir -p $AB/repros/$(basename $D); ( cd $D && cp *.sh *.py *.conf insub_T.json.gz $AB/repros/$(basename $D)/ )
export WITH_C=1 LANE_CPUS=12,13 LANE_HELPERS=14-15 LANE_BUSY_MAX=0.97 ROUNDS=1 MAXR=1 INSUB_ROUNDS=1 INSUB_CAP_S=60 INSUB_ROWS=3000 RUN_TIMEOUT_S=900
export N_ITEM=2000 CHUNK=1000 N_SQL=300 N_LOOKUP=200 PASSES=3 N_P=500 N_CY=20 N_VEC=500 DIM=32 N_VQ=20 VPASS=2 VCHUNK=250 TPUT_S=2 TPUT_WARM_S=1
bash $AB/repros/$(basename $D)/mini_driver.sh > $SP/driver.out 2>&1; echo "driver rc=$?" >> $SP/driver.out
[ -s $AB/scratch/sampler.pid ] && kill "$(cat $AB/scratch/sampler.pid)" 2> /dev/null   # the noise sampler this test's driver started
touch $SP/TEST-DONE
