#!/usr/bin/env bash
# the whole bindings suite on the JPype backend (branch ft-free-threading) on 3.14t with PYTHON_GIL=0 and on 3.14 with the GIL, untimed
D=$(cd "$(dirname "$0")" && pwd); E=$HOME/build-scratch/ft-env; P=$D/../native-spike-20261021/parity.py; TAG=${TAG:-}
until [ -z "$(git -C $HOME/build-scratch/wt-ft-bindings stash list)" ]; do sleep 3; done
for v in ft gil; do
  if [ $v = ft ]; then export PYTHON_GIL=0; else unset PYTHON_GIL; fi
  $E/$v/.venv/bin/python $P --repo $HOME/build-scratch/wt-ft-bindings --python $E/$v/.venv/bin/python --backend jpype --out $D/parity-jpype-$v$TAG.tsv --cores 8-15 --timeout 1500 > $D/parity-jpype-$v$TAG.run.log 2>&1
done
echo JPYPE_CHAIN_DONE
