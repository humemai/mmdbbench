#!/usr/bin/env bash
# REMOVE WHEN: the jvm-flags-ab-laptop study is finished. tiny.sh ARM...: untimed plumbing check of run_one.sh at tiny sizes (no gate, cores 14,15 unless CPUS is set); prints the lines of each run. Run through quiet_build.
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; export MIX_ND=${MIX_ND:-20000} MIX_NVEC=${MIX_NVEC:-3000} MIX_NV=${MIX_NV:-5000} MIX_NE=${MIX_NE:-15000} MIX_NLOOK=${MIX_NLOOK:-2000} MIX_NSTART=${MIX_NSTART:-100} MIX_NQ=${MIX_NQ:-200}
for A in "$@"; do echo "##### arm $A"; s=$(date +%s); GATE=0 CPUS=${CPUS:-14,15} ./run_one.sh "$A"; echo "wall_s $(( $(date +%s) - s ))"; done
