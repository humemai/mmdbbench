#!/usr/bin/env bash
# Probes for the fx images (build-fx-chain.sh), after the hw probes (hw2-chain.done). Per image: a scalar control on the SAME image (provider default) and the Panama run (provider panama),
# each through quiet_build NEED_GB=4 -> prof-hw2.sh with IMGDIR. Outputs hw2-fx-<tag>-{default,panama}-*; markers hw2-fx-<tag>-<prov>.done, fx-chain.done.
H=$(cd "$(dirname "$0")" && pwd); cd $H; QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
while [ ! -f hw2-chain.done ]; do sleep 30; done
for t in i c; do
  while [ ! -f $HOME/build-scratch/native-lib/fx-$t/build.done ]; do sleep 20; done
  for p in default panama; do IMGDIR=$HOME/build-scratch/native-lib/fx-$t NEED_GB=4 JOB_MEM_GB=6 $QB bash $H/prof-hw2.sh fx-$t-$p fx-$t $p; done
done
echo all > fx-chain.done
