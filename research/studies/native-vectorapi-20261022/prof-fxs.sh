#!/usr/bin/env bash
# fx-s probe: after fx-chain.done and fx-s/build.done, provider default + gdb samples through quiet_build NEED_GB=4 (prof-hw2.sh with IMGDIR). Outputs hw2-fx-s-default-*, marker hw2-fx-s-default.done, fxs-chain.done.
H=$(cd "$(dirname "$0")" && pwd); cd $H; QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
while [ ! -f fx-chain.done ] || [ ! -f $HOME/build-scratch/native-lib/fx-s/build.done ]; do sleep 30; done
IMGDIR=$HOME/build-scratch/native-lib/fx-s NEED_GB=4 JOB_MEM_GB=6 $QB bash $H/prof-hw2.sh fx-s-default fx-s default
echo all > fxs-chain.done
