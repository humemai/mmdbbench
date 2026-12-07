#!/usr/bin/env bash
# REMOVE WHEN: the server-jvm-native-ab study is finished. smoke_direct.sh OUTDIR: LAPTOP, UNTIMED. One srvrun.py run per arm at tiny size (A, B, C with -Xmx512m) plus the insub mode (3000 rows, cap 60 s) for A and B, lane CPUs 12,13, client on 14,15.
# Start it through quiet_build.sh (README). Everything it starts is a docker container named srvab-*, removed by srvrun.py itself.
set -u; D=$(cd "$(dirname "$0")" && pwd); O=${1:?OUTDIR}; mkdir -p "$O"
export CPUS=12,13 HELPERS=14,15 MEM=4g N_ITEM=2000 CHUNK=1000 N_SQL=300 N_LOOKUP=200 PASSES=3 N_P=500 N_CY=20 N_VEC=500 DIM=32 N_VQ=20 VPASS=2 VCHUNK=250 TPUT_S=2 TPUT_WARM_S=1 CACHE=$O/cache INSUB_ROWS=3000 INSUB_CAP_S=60 PROBE_SIZES=300,1000,3000 PROBE_CAP_S=120 CXMX=512
for a in A B C; do echo "=== $a"; taskset -c 14,15 python3 -I "$D/srvrun.py" $a 2>&1 | cut -c1-300; done > "$O/main.log" 2>&1
for a in A B; do echo "=== $a insub"; taskset -c 14,15 python3 -I "$D/srvrun.py" $a --insub 2>&1 | cut -c1-300; done > "$O/insub.log" 2>&1
touch "$O/DONE"
