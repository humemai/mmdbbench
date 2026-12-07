#!/usr/bin/env bash
# parity suite of the native backend (branch native-ft = native-perf + the free-threading fixes) on 3.14t with PYTHON_GIL=0 and on 3.14 with the GIL; cores 8-11 and 12-15, untimed
D=$(cd "$(dirname "$0")" && pwd); E=$HOME/build-scratch/ft-env; P=$D/../native-spike-20261021/parity.py
LIB=${NATIVE_LIB:-$HOME/build-scratch/native-lib/p7perf/img2/libarcadedb.so}; TAG=${TAG:-}
export ARCADEDB_NATIVE_LIB=$LIB
for v in ft gil; do
  if [ $v = ft ]; then export PYTHON_GIL=0; else unset PYTHON_GIL; fi
  $E/$v/.venv/bin/python $P --repo $HOME/build-scratch/wt-native-ft --python $E/$v/.venv/bin/python --backend native --out $D/parity-native-$v$TAG.tsv --cores 8-15 > $D/parity-native-$v$TAG.run.log 2>&1
done
echo NATIVE_CHAIN_DONE
