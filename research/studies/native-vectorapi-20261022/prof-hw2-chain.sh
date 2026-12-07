#!/usr/bin/env bash
# Runs prof-hw2.sh three times one after the other, each through quiet_build (NEED_GB=4): scalar control on image a, Highway on a (unpatched), Highway on b (patched jvector).
# Waits for the image marker BEFORE asking quiet_build for a slot (a waiting job must not hold budget the build needs).
H=$(cd "$(dirname "$0")" && pwd); cd $H; QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
for s in "a-default a default" "a-native a native" "b-native b native"; do
  set -- $s; while [ ! -f $HOME/build-scratch/native-lib/hw-$2/build.done ]; do sleep 20; done
  NEED_GB=4 JOB_MEM_GB=6 $QB bash $H/prof-hw2.sh $s
done
echo all > hw2-chain.done
