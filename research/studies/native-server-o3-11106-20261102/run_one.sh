#!/usr/bin/env bash
# REMOVE WHEN: the native-server-o3-11106 study is finished. Copy of ../server-jvm-native-ab-20261022/laptop_run_one.sh. run_one.sh ARM[:insub]: ONE fresh container (A native server image at -O2, B at -O3), driven by srvrun.py;
# stdout = its RESULT/INFO/CHECK/FAIL lines. Called only by laptop_run_ab.sh, which holds the shared timed lock and has run night_gate. Env (all required, no defaults here): CPUS = the container's cpuset, HELPERS = the client's cores,
# REF_A, REF_B, MEM, CACHE, SRVAB_OWNER (the runner's pid, the label that cleans up).
set -u
D=$(cd "$(dirname "$0")" && pwd); ARG=$1; ARM=${ARG%%:*}; MODE=; [ "${ARG#*:}" = insub ] && MODE=--insub
: "${CPUS:?}" "${HELPERS:?}" "${REF_A:?}" "${REF_B:?}" "${MEM:?}" "${CACHE:?}" "${SRVAB_OWNER:?}"
trap 'exit 143' TERM INT HUP
trap 'docker rm -f -v $(docker ps -aq --filter "label=srvab.owner=$SRVAB_OWNER") > /dev/null 2>&1' EXIT   # a container left behind would hold cores 6,7
export CPUS HELPERS REF_A REF_B MEM CACHE SRVAB_OWNER VER INSUB_CAP_S
taskset -c "$HELPERS" nice -n 0 python3 -I "$D/srvrun.py" "$ARM" $MODE 2>&1
