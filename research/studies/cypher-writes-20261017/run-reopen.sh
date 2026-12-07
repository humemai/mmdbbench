#!/usr/bin/env bash
# REMOVE WHEN: the reopen differential (2026-10-20) is read. The write cases through 58e00054b1 / JDK 25 with REOPEN=1 (close and reopen the
# database after each write, before the read-back), cores 12-15: w1, min, min2 in tx and auto mode, and the property-free w1 cases with R and S
# LIGHTWEIGHT and UNIDIRECTIONAL LIGHTWEIGHT (tx) -> out-reopen/; compare_reopen.sh against the same runs without REOPEN.
set -u; cd "$(dirname "$0")"; L=$HOME/build-scratch/jars-58e00054b1/arcadedb-lib; export REOPEN=1 LIB=$L ARC_CPUS=12-15
for m in tx auto; do for s in w1 min min2; do
  TAG=58e00054b1-ro ./arc2.sh out-58e00054b1/$s.jsonl out-reopen/$s.$m.arc.jsonl $m > out-reopen/$s.$m.log 2>&1; echo "$s $m $(wc -l < out-reopen/$s.$m.arc.jsonl)"
done; done
TAG=58e00054b1-ro-lw EDGEDECL=LIGHTWEIGHT ./arc2.sh out-decl/w1-noprop.jsonl out-reopen/np.lw.arc.jsonl tx > out-reopen/np.lw.log 2>&1; echo "np lw $(wc -l < out-reopen/np.lw.arc.jsonl)"
TAG=58e00054b1-ro-ulw EDGEDECL="UNIDIRECTIONAL LIGHTWEIGHT" ./arc2.sh out-decl/w1-noprop.jsonl out-reopen/np.ulw.arc.jsonl tx > out-reopen/np.ulw.log 2>&1; echo "np ulw $(wc -l < out-reopen/np.ulw.arc.jsonl)"
echo REOPEN-DONE
