#!/usr/bin/env bash
# REMOVE WHEN: the server-jvm-native-ab study is finished. mini_run_one.sh ARM (A JVM image defaults, B native image, C JVM image with -Xmx = $OUT/c_xmx_mb): ONE fresh container on the lane's CPUs ($CPUS), driven by srvrun.py on the helper cores;
# stdout = its RESULT/INFO/CHECK/FAIL lines. gate_process (lane_lib.sh) = sampler + lane free + quiet window.
set -u
. "$(dirname "$0")/mini_env.sh"; ARG=$1; ARM=${ARG%%:*}; MODE=; [ "${ARG#*:}" = insub ] && MODE=--insub; CPUS=${CPUS:?CPUS (the lane) must be set}   # ARM or ARM:insub (the IN / NOT IN statements only)
trap 'exit 143' TERM INT HUP
trap 'docker rm -f -v $(docker ps -aq --filter "label=srvab.owner=${SRVAB_OWNER:-0}") > /dev/null 2>&1' EXIT   # a container left behind would hold the lane
CXMX=; [ "$ARM" = C ] && { CXMX=$(cat "$OUT/c_xmx_mb" 2> /dev/null) || { echo "FAIL arm C without c_xmx_mb"; exit 1; }; }
gate_process
CPUS=$CPUS HELPERS=$AB_HELPERS CXMX=$CXMX SRVAB_OWNER=${SRVAB_OWNER:-0} RAW=${RAW:-} taskset -c "$AB_HELPERS" nice -n 0 python3 -I "$H/srvrun.py" "$ARM" $MODE 2>&1
