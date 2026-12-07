#!/usr/bin/env bash
# native-cov chain 8, detached (-H:-VectorAPISupport is the known CE 25.4.4.1.1 workaround, REPORT-3 phase 5): build image b2 (Java fixes: failures null, upcall error logging, async new_edge/new_edge_by_keys/scan_type), then,
# once the Python edits are done (marker file cov-b2.go), the full parity suite on it (cores 12-15) into parity-native-8.tsv.
N=$(cd "$(dirname "$0")" && pwd); B=$HOME/build-scratch/native-lib
rm -f $B/cov-b2.out
NATIVE_WT=$HOME/build-scratch/wt-native-cov NATIVE_OUT=$B/cov bash $HOME/build-scratch/wt-native-cov/native-spike/scripts/cov-build.sh full 1 b2 -H:-VectorAPISupport > $B/cov-b2.out 2>&1
cat $B/cov-b2.out > $N/parity-native-8.build.out
LIB=$B/cov/b2/libarcadedb.so
[ -f "$LIB" ] || { echo "no library: build failed, see $B/cov/build-b2.log" >> $N/parity-native-8.build.out; echo CHAIN8_FAILED > $B/cov-b2.done; exit 1; }
until [ -f $B/cov-b2.go ]; do sleep 10; done
cd $HOME/build-scratch/wt-native-cov
ARCADEDB_NATIVE_LIB=$LIB $HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python $N/parity.py --repo $PWD \
  --python $HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python --backend native --out $N/parity-native-8.tsv --cores 12-15 > $N/parity-native-8.run.log 2>&1
echo CHAIN8_DONE > $B/cov-b2.done
