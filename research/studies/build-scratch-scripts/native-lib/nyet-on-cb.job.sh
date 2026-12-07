#!/usr/bin/env bash
cd $BUILD_SCRATCH/wt-ap-nyet-on-cb
export XMX=12g NEED_GB=13 JOB_MEM_GB=14 HEAVY_CPUS=8-15
$REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh bash native/scripts/build-image.sh $BUILD_SCRATCH/native-lib/nyet-on-cb > $BUILD_SCRATCH/native-lib/nyet-on-cb.quiet.out 2>&1
echo "rc=$?" > $BUILD_SCRATCH/native-lib/nyet-on-cb.done
