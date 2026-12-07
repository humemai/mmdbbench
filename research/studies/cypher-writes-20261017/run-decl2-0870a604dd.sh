#!/usr/bin/env bash
# REMOVE WHEN: see run-decl.sh. The w1 cases with property-free setup relationships (out-decl/w1-noprop.jsonl) through 58e00054b1 / JDK 25
# / tx three times: plain types (the base), R and S LIGHTWEIGHT, and UNIDIRECTIONAL LIGHTWEIGHT; cores 14-15.
set -u; cd "$(dirname "$0")"; L=$HOME/build-scratch/jars-0870a604dd/arcadedb-lib
LIB=$L TAG=0870a604dd ARC_CPUS=14-15 ./arc2.sh out-decl/w1-noprop.jsonl out-decl-0870a604dd/np.plain.arc.jsonl tx > out-decl-0870a604dd/np.plain.log 2>&1
LIB=$L TAG=0870a604dd-lw EDGEDECL=LIGHTWEIGHT ARC_CPUS=14-15 ./arc2.sh out-decl/w1-noprop.jsonl out-decl-0870a604dd/np.lw.arc.jsonl tx > out-decl-0870a604dd/np.lw.log 2>&1
LIB=$L TAG=0870a604dd-ulw EDGEDECL="UNIDIRECTIONAL LIGHTWEIGHT" ARC_CPUS=14-15 ./arc2.sh out-decl/w1-noprop.jsonl out-decl-0870a604dd/np.ulw.arc.jsonl tx > out-decl-0870a604dd/np.ulw.log 2>&1
echo DECL2-DONE
