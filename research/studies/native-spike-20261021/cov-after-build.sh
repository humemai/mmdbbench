#!/usr/bin/env bash
# Waits for the native-cov image build (cov-build.sh full 1 b1, started 2026-10-22 08:56 in the heavy-slot queue), then runs the
# full parity suite on it (cores 12-15) into parity-native-7.tsv. Started by the native-cov agent; safe to kill.
N=$(cd "$(dirname "$0")" && pwd)
LIB=$HOME/build-scratch/native-lib/cov/b1/libarcadedb.so
until [ -s $HOME/build-scratch/native-lib/cov-b1.out ]; do sleep 30; done
cat $HOME/build-scratch/native-lib/cov-b1.out > $N/parity-native-7.build.out
[ -f "$LIB" ] || { echo "no library: build failed, see ~/build-scratch/native-lib/cov/build-b1.log" >> $N/parity-native-7.build.out; exit 1; }
cd $HOME/build-scratch/wt-native-cov
ARCADEDB_NATIVE_LIB=$LIB $HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python $N/parity.py --repo $PWD \
  --python $HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python --backend native --out $N/parity-native-7.tsv --cores 12-15 > $N/parity-native-7.run.log 2>&1
